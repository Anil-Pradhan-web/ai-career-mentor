"""Speech-to-Text Engine — Groq Whisper Turbo primary with Google Gemini audio failover."""
from __future__ import annotations

import asyncio
import base64
import re
import time
from typing import Optional

import httpx
from loguru import logger

from app.core.config import settings
from app.core.llm_config import parse_model_candidates

GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_STT_MODEL = "whisper-large-v3-turbo"
GEMINI_GENERATE_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

MAX_STT_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB upper bound (~10+ min Opus/AAC)
MIN_STT_AUDIO_BYTES = 256
STT_GROQ_TIMEOUT_SECS = 18.0
STT_GEMINI_TIMEOUT_SECS = 25.0
STT_SEMAPHORE = asyncio.Semaphore(4)

_groq_stt_cooldown_until = 0.0
_google_stt_cooldown_until = 0.0
_DEFAULT_COOLDOWN_SECONDS = 30.0
_AUTH_COOLDOWN_SECONDS = 300.0

_http_client: Optional[httpx.AsyncClient] = None

_ALLOWED_MIME_MAP: dict[str, tuple[str, str]] = {
    "audio/webm": (".webm", "audio/webm"),
    "video/webm": (".webm", "audio/webm"),
    "audio/mp4": (".mp4", "audio/mp4"),
    "video/mp4": (".mp4", "audio/mp4"),
    "audio/m4a": (".m4a", "audio/mp4"),
    "audio/x-m4a": (".m4a", "audio/mp4"),
    "audio/aac": (".aac", "audio/aac"),
    "audio/ogg": (".ogg", "audio/ogg"),
    "audio/opus": (".ogg", "audio/ogg"),
    "audio/mpeg": (".mp3", "audio/mp3"),
    "audio/mp3": (".mp3", "audio/mp3"),
    "audio/mpga": (".mp3", "audio/mp3"),
    "audio/wav": (".wav", "audio/wav"),
    "audio/wave": (".wav", "audio/wav"),
    "audio/x-wav": (".wav", "audio/wav"),
    "audio/flac": (".flac", "audio/flac"),
}

_EXT_TO_MIME_MAP: dict[str, tuple[str, str]] = {
    ".webm": ("audio/webm", "audio/webm"),
    ".mp4": ("audio/mp4", "audio/mp4"),
    ".m4a": ("audio/mp4", "audio/mp4"),
    ".aac": ("audio/aac", "audio/aac"),
    ".ogg": ("audio/ogg", "audio/ogg"),
    ".mp3": ("audio/mpeg", "audio/mp3"),
    ".mpeg": ("audio/mpeg", "audio/mp3"),
    ".mpga": ("audio/mpeg", "audio/mp3"),
    ".wav": ("audio/wav", "audio/wav"),
    ".flac": ("audio/flac", "audio/flac"),
}

_DISGUISED_PAYLOAD_PREFIXES = (
    b"%pdf-",
    b"<!doctype",
    b"<html",
    b"<?xml",
    b"mz",
)

_HALLUCINATED_PHRASES = {
    "thank you for watching",
    "thank you for watching.",
    "thanks for watching",
    "thanks for watching.",
    "please subscribe",
    "please subscribe.",
    "subscribe to my channel",
    "[blank_audio]",
    "(blank audio)",
}


class AudioValidationError(ValueError):
    """Base validation error for uploaded interview audio."""


class AudioTooLargeError(AudioValidationError):
    """Raised when uploaded audio exceeds MAX_STT_AUDIO_BYTES."""


class UnsupportedAudioError(AudioValidationError):
    """Raised when MIME type, filename suffix, or bytes do not represent supported audio."""


class InvalidAudioError(AudioValidationError):
    """Raised when audio payload is empty or too short."""


class STTUnavailableError(RuntimeError):
    """Raised when all configured STT providers fail or are cooling down."""


def _get_stt_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=8.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=25),
        )
    return _http_client


def _clean_label(value: Optional[str], max_len: int = 64) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[\r\n\t{}<>`\"']+", " ", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def build_stt_prompt(role: Optional[str] = None, company: Optional[str] = None) -> str:
    """Concise glossary prompt that steers Whisper toward engineering terminology without prompting prose."""
    safe_role = _clean_label(role, 64)
    safe_company = _clean_label(company, 64)
    role_ctx = f"for {safe_role}" if safe_role else "for a software engineering role"
    company_ctx = f" at {safe_company}" if safe_company else ""
    return (
        f"Technical interview response {role_ctx}{company_ctx}. "
        "Terms: API, REST, GraphQL, WebSocket, FastAPI, Django, Flask, React, Next.js, TypeScript, "
        "Python, Java, C++, SQL, PostgreSQL, MySQL, MongoDB, Redis, Docker, Kubernetes, CI/CD, "
        "AWS, microservice, cache, latency, throughput, JWT, OAuth, O(n), O(n log n), Git, LangGraph."
    )


def resolve_audio_format(
    audio_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> tuple[str, str, str]:
    """
    Validate size, payload sanity, MIME type / extension and return:
    (upload_filename, upload_mime, gemini_inline_mime).
    """
    if not audio_bytes or len(audio_bytes) < MIN_STT_AUDIO_BYTES:
        raise InvalidAudioError("Recorded audio clip is empty or too short.")

    if len(audio_bytes) > MAX_STT_AUDIO_BYTES:
        raise AudioTooLargeError("Audio clip exceeds the 10 MB maximum upload size.")

    head_lower = audio_bytes[:32].lstrip().lower()
    if any(head_lower.startswith(prefix) for prefix in _DISGUISED_PAYLOAD_PREFIXES):
        raise UnsupportedAudioError("Uploaded file is not valid audio data.")

    if head_lower.startswith((b"{", b"[")) and b'"' in audio_bytes[:128]:
        raise UnsupportedAudioError("Uploaded JSON/text payload is not valid audio data.")

    base_mime = (content_type or "").split(";", 1)[0].strip().lower()
    ext = ""
    if filename and "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].strip().lower()

    if base_mime in _ALLOWED_MIME_MAP:
        target_ext, gemini_mime = _ALLOWED_MIME_MAP[base_mime]
        upload_mime = "audio/webm" if base_mime == "video/webm" else (
            "audio/mp4" if base_mime == "video/mp4" else base_mime
        )
        safe_ext = ext if ext in _EXT_TO_MIME_MAP else target_ext
        return f"interview_answer{safe_ext}", upload_mime, gemini_mime

    if (not base_mime or base_mime == "application/octet-stream") and ext in _EXT_TO_MIME_MAP:
        upload_mime, gemini_mime = _EXT_TO_MIME_MAP[ext]
        return f"interview_answer{ext}", upload_mime, gemini_mime

    raise UnsupportedAudioError(
        f"Unsupported audio format '{base_mime or ext or 'unknown'}'. Use WebM, MP4/M4A, OGG, WAV, MP3, or FLAC."
    )


def clean_transcript_text(raw_text: Optional[str]) -> str:
    """Normalize whitespace and suppress Whisper silence/YouTube outro hallucinations."""
    text = re.sub(r"\s+", " ", (raw_text or "")).strip()
    if not text:
        return ""
    if text.lower() in _HALLUCINATED_PHRASES:
        return ""
    return text


def _parse_retry_after(resp: httpx.Response, default_secs: float = _DEFAULT_COOLDOWN_SECONDS) -> float:
    raw = resp.headers.get("retry-after")
    if raw:
        try:
            return min(max(float(raw), 5.0), 120.0)
        except ValueError:
            pass
    return default_secs


async def _transcribe_with_groq(
    audio_bytes: bytes,
    upload_filename: str,
    upload_mime: str,
    role: Optional[str],
    company: Optional[str],
) -> Optional[str]:
    global _groq_stt_cooldown_until
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key or time.time() < _groq_stt_cooldown_until:
        return None

    client = _get_stt_http_client()
    prompt = build_stt_prompt(role, company)

    try:
        resp = await client.post(
            GROQ_STT_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            data={
                "model": GROQ_STT_MODEL,
                "language": "en",
                "temperature": "0",
                "response_format": "json",
                "prompt": prompt,
            },
            files={"file": (upload_filename, audio_bytes, upload_mime)},
            timeout=STT_GROQ_TIMEOUT_SECS,
        )
    except Exception as exc:
        logger.warning(f"[stt] Groq Whisper request failed ({type(exc).__name__}): {exc}")
        _groq_stt_cooldown_until = time.time() + 15.0
        return None

    if resp.status_code == 200:
        try:
            payload = resp.json()
            return clean_transcript_text(payload.get("text"))
        except Exception as exc:
            logger.warning(f"[stt] Failed to parse Groq Whisper JSON: {exc}")
            return None

    if resp.status_code in (401, 403):
        _groq_stt_cooldown_until = time.time() + _AUTH_COOLDOWN_SECONDS
        logger.warning(f"[stt] Groq auth/access failed (HTTP {resp.status_code}); cooling down 300s.")
    elif resp.status_code == 429:
        wait = _parse_retry_after(resp, _DEFAULT_COOLDOWN_SECONDS)
        _groq_stt_cooldown_until = time.time() + wait
        logger.warning(f"[stt] Groq Whisper rate-limited (429); cooling down {wait:.0f}s.")
    else:
        if resp.status_code >= 500:
            _groq_stt_cooldown_until = time.time() + 15.0
        logger.warning(f"[stt] Groq Whisper returned HTTP {resp.status_code}: {resp.text[:180]}")

    return None


async def _transcribe_with_gemini(
    audio_bytes: bytes,
    gemini_mime: str,
    role: Optional[str],
    company: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    global _google_stt_cooldown_until
    api_key = (settings.GOOGLE_API_KEY or "").strip()
    if not api_key or time.time() < _google_stt_cooldown_until:
        return None, None

    client = _get_stt_http_client()
    candidates = parse_model_candidates(settings.GOOGLE_MODEL) or ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    safe_role = _clean_label(role, 64) or "Software Engineer"
    safe_company = _clean_label(company, 64)
    company_note = f" at {safe_company}" if safe_company else ""

    instruction = (
        f"Transcribe the candidate's spoken answer for a {safe_role} technical interview{company_note} "
        "verbatim into clean, punctuated English text. Preserve technical terms, programming keywords, and numbers. "
        "Do not answer, summarize, translate into non-English scripts, or add commentary. "
        "Output ONLY the transcript text; if no speech is audible, return an empty string."
    )

    encoded_audio = base64.b64encode(audio_bytes).decode("ascii")
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": instruction},
                    {"inlineData": {"mimeType": gemini_mime, "data": encoded_audio}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 2048,
        },
    }

    for model_name in candidates:
        url = f"{GEMINI_GENERATE_BASE_URL}/{model_name}:generateContent"
        try:
            resp = await client.post(
                url,
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=STT_GEMINI_TIMEOUT_SECS,
            )
        except Exception as exc:
            logger.warning(f"[stt] Gemini ({model_name}) audio request failed: {exc}")
            continue

        if resp.status_code == 200:
            try:
                data = resp.json()
                cands = data.get("candidates") or []
                parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                joined = " ".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                return clean_transcript_text(joined), model_name
            except Exception as exc:
                logger.warning(f"[stt] Failed to parse Gemini ({model_name}) STT JSON: {exc}")
                continue

        if resp.status_code in (401, 403):
            _google_stt_cooldown_until = time.time() + _AUTH_COOLDOWN_SECONDS
            logger.warning(f"[stt] Gemini auth failed (HTTP {resp.status_code}); cooling down 300s.")
            return None, None
        if resp.status_code == 429:
            logger.warning(f"[stt] Gemini ({model_name}) rate-limited (429); trying next model.")
            continue
        if resp.status_code == 404:
            logger.warning(f"[stt] Gemini model '{model_name}' unavailable (404); trying next model.")
            continue
        logger.warning(f"[stt] Gemini ({model_name}) returned HTTP {resp.status_code}: {resp.text[:180]}")

    return None, None


async def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    role: Optional[str] = None,
    company: Optional[str] = None,
) -> dict:
    """
    Transcribe uploaded audio bytes strictly in-memory via Groq Whisper Turbo,
    failing over automatically to Google Gemini Flash if Groq is unavailable.
    """
    upload_filename, upload_mime, gemini_mime = resolve_audio_format(
        audio_bytes=audio_bytes,
        filename=filename,
        content_type=content_type,
    )

    if not ((settings.GROQ_API_KEY or "").strip() or (settings.GOOGLE_API_KEY or "").strip()):
        raise STTUnavailableError("No speech-to-text API provider key is configured.")

    t0 = time.monotonic()
    async with STT_SEMAPHORE:
        groq_text = await _transcribe_with_groq(
            audio_bytes=audio_bytes,
            upload_filename=upload_filename,
            upload_mime=upload_mime,
            role=role,
            company=company,
        )
        if groq_text is not None:
            return {
                "text": groq_text,
                "provider": "groq",
                "model": GROQ_STT_MODEL,
                "duration_ms": int((time.monotonic() - t0) * 1000),
            }

        gemini_text, gemini_model = await _transcribe_with_gemini(
            audio_bytes=audio_bytes,
            gemini_mime=gemini_mime,
            role=role,
            company=company,
        )
        if gemini_text is not None:
            return {
                "text": gemini_text,
                "provider": "google",
                "model": gemini_model or "gemini-2.5-flash",
                "duration_ms": int((time.monotonic() - t0) * 1000),
            }

    raise STTUnavailableError(
        "Speech transcription is temporarily busy. Please try again in a few seconds or type your response."
    )
