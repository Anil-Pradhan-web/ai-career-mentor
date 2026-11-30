import base64
import asyncio
import time
from collections import OrderedDict
import edge_tts
import httpx
import re
from app.core.config import settings
from loguru import logger

# ── Voice Config ──────────────────────────────────────────────────────────────
VOICE_NAME = "en-US-AvaNeural"              # Fast, warm natural interviewer voice (~1.8-2.5s)
FALLBACK_VOICE_NAME = "en-US-AriaNeural"    # Secondary fast Edge-TTS voice on transient timeout
SPEECH_RATE = "+0%"                         # Natural speaking pace (no sluggish pitch slowdown)
GROQ_TTS_MODEL = "canopylabs/orpheus-v1-english"
GROQ_TTS_VOICE = "diana"
MAX_TTS_CHARS = 2000               # Truncation limit (increased for feedback)
TTS_TIMEOUT = 10                   # Fast fail before secondary voice / Orpheus fallback
TTS_SEMAPHORE = asyncio.Semaphore(2)  # Allow 2 concurrent TTS calls for pipelining
TTS_MAX_RETRIES = 2                # Fast retry on transient issues
TTS_CACHE: OrderedDict[str, dict] = OrderedDict()
TTS_CACHE_MAX_ENTRIES = 80
TTS_CACHE_MAX_BYTES = 50 * 1024 * 1024  # 50MB max cache size
_tts_cache_bytes = 0
_tts_cooldown_until = 0.0
_groq_tts_cooldown_until = 0.0
_TTS_403_COOLDOWN_SECONDS = 300.0


async def _generate_groq_orpheus_fallback(clean_text: str) -> dict:
    """Secondary neural voice synthesis via Groq Orpheus if Edge-TTS is temporarily blocked."""
    global _groq_tts_cooldown_until
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key or time.time() < _groq_tts_cooldown_until:
        return {"audio": "", "voice": GROQ_TTS_VOICE, "format": "wav"}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/audio/speech",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_TTS_MODEL,
                    "voice": GROQ_TTS_VOICE,
                    "input": clean_text[:600],
                    "response_format": "wav",
                },
            )
        if resp.status_code == 200 and resp.content:
            return {
                "audio": base64.b64encode(resp.content).decode("utf-8"),
                "voice": GROQ_TTS_VOICE,
                "format": "wav",
            }
        if resp.status_code in (400, 401, 403, 404, 429):
            _groq_tts_cooldown_until = time.time() + _TTS_403_COOLDOWN_SECONDS
            logger.debug(f"Groq Orpheus TTS fallback unavailable (HTTP {resp.status_code}); cooling down.")
    except Exception as e:
        logger.debug(f"Groq Orpheus TTS fallback skipped: {e}")
    return {"audio": "", "voice": GROQ_TTS_VOICE, "format": "wav"}


async def generate_audio_base64(text: str, voice: str = VOICE_NAME) -> dict:
    """
    Generates natural speech audio from text using Edge-TTS (with Groq Orpheus fallback)
    and returns base64 audio + format metadata.
    """
    global _tts_cooldown_until
    # 1. CLEANING & NOISE REMOVAL
    clean_text = text
    # Normalize unicode punctuation that confuses Microsoft TTS (e.g. non-breaking hyphens, smart quotes)
    clean_text = re.sub(r'[\u2011\u2012\u2013\u2014\u2015\u2212]', '-', clean_text)
    clean_text = re.sub(r'[\u201c\u201d]', '"', clean_text)
    clean_text = re.sub(r'[\u2018\u2019]', "'", clean_text)
    clean_text = re.sub(r'\u2026', '...', clean_text)
    # Remove markdown
    clean_text = re.sub(r'[*#_~`]', '', clean_text)
    # Remove URLs
    clean_text = re.sub(r'https?://\S+', '', clean_text)
    # Remove code blocks
    clean_text = re.sub(r'```.*?```', '', clean_text, flags=re.DOTALL)
    # Remove excessive whitespace
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    # Final safety: normalize remaining unicode to closest ASCII equivalents
    import unicodedata
    clean_text = unicodedata.normalize('NFKD', clean_text).encode('ascii', 'ignore').decode('ascii')
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()

    # Skip tiny text
    if len(clean_text) < 8:
        return {"audio": "", "voice": voice, "format": "mp3"}

    # 2. SMART TRUNCATION (By Sentences)
    if len(clean_text) > MAX_TTS_CHARS:
        sentences = re.split(r'(?<=[.!?]) +', clean_text)
        final_text = ""
        for s in sentences:
            if len(final_text + s) > MAX_TTS_CHARS:
                break
            final_text += s + " "
        clean_text = final_text.strip()

    if time.time() < _tts_cooldown_until:
        return await _generate_groq_orpheus_fallback(clean_text)

    # 3. CACHING CHECK (Bypass in DEBUG mode for local testing)
    cache_key = f"{voice}:{clean_text}:{SPEECH_RATE}"
    if not settings.DEBUG and cache_key in TTS_CACHE:
        TTS_CACHE.move_to_end(cache_key)
        return TTS_CACHE[cache_key]

    # 4. GENERATION WITH CONCURRENCY LIMIT + RETRY (Secondary Edge voice on retry)
    async with TTS_SEMAPHORE:
        for attempt in range(1, TTS_MAX_RETRIES + 1):
            active_voice = voice if attempt == 1 or voice == FALLBACK_VOICE_NAME else FALLBACK_VOICE_NAME
            try:
                communicate = edge_tts.Communicate(
                    text=clean_text,
                    voice=active_voice,
                    rate=SPEECH_RATE,
                    volume="+0%"
                )

                async def _collect_audio():
                    chunks = []
                    async for chunk_msg in communicate.stream():
                        if chunk_msg["type"] == "audio":
                            chunks.append(chunk_msg["data"])
                    return chunks

                audio_chunks = await asyncio.wait_for(_collect_audio(), timeout=TTS_TIMEOUT)

                if not audio_chunks:
                    raise ValueError("Edge-TTS returned no audio data")

                audio_bytes = b"".join(audio_chunks)
                audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')

                result = {
                    "audio": audio_base64,
                    "voice": active_voice,
                    "format": "mp3"
                }

                # Update bounded LRU cache (only in non-DEBUG mode)
                if not settings.DEBUG:
                    global _tts_cache_bytes
                    entry_bytes = len(audio_base64)
                    if cache_key in TTS_CACHE:
                        old_entry = TTS_CACHE.pop(cache_key)
                        _tts_cache_bytes = max(0, _tts_cache_bytes - len(old_entry.get("audio", "")))
                    while TTS_CACHE and (
                        len(TTS_CACHE) >= TTS_CACHE_MAX_ENTRIES
                        or _tts_cache_bytes + entry_bytes > TTS_CACHE_MAX_BYTES
                    ):
                        _, evicted = TTS_CACHE.popitem(last=False)
                        _tts_cache_bytes = max(0, _tts_cache_bytes - len(evicted.get("audio", "")))
                    TTS_CACHE[cache_key] = result
                    _tts_cache_bytes += entry_bytes

                return result

            except asyncio.TimeoutError:
                logger.warning(f"TTS attempt {attempt}/{TTS_MAX_RETRIES} timed out after {TTS_TIMEOUT}s for: {clean_text[:50]}...")
                if attempt < TTS_MAX_RETRIES:
                    await asyncio.sleep(0.2 * attempt)
            except Exception as e:
                err_name = type(e).__name__
                err_str = str(e)
                if "403" in err_str or err_name == "WSServerHandshakeError":
                    _tts_cooldown_until = time.time() + _TTS_403_COOLDOWN_SECONDS
                    logger.warning(
                        f"Edge-TTS rejected handshake ({err_name}); cooling down Edge-TTS for "
                        f"{int(_TTS_403_COOLDOWN_SECONDS)}s and trying fallback audio."
                    )
                    return await _generate_groq_orpheus_fallback(clean_text)
                if attempt < TTS_MAX_RETRIES:
                    backoff = 0.2 * attempt
                    logger.warning(f"TTS attempt {attempt}/{TTS_MAX_RETRIES} failed, retrying in {backoff}s: {err_name}")
                    await asyncio.sleep(backoff)
                else:
                    logger.warning(f"TTS unavailable after {TTS_MAX_RETRIES} attempts for: {clean_text[:50]}... | {err_name}: {e}")

        return await _generate_groq_orpheus_fallback(clean_text)


