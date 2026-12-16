import asyncio
import json
import re
import time
import openai
from loguru import logger
from starlette.websockets import WebSocket, WebSocketState
from openai import AsyncOpenAI

from app.core.config import settings
from app.core.llm_config import LLMConfigManager, parse_model_candidates
from app.core import provider_health


_openai_clients: dict[tuple[str, str, str], AsyncOpenAI] = {}


def _provider_has_key(provider: str = "groq") -> bool:
    if provider in ("google", "gemini"):
        return bool((settings.GOOGLE_API_KEY or "").strip())
    return bool((settings.GROQ_API_KEY or "").strip())


def _get_openai_client(provider: str = "groq") -> AsyncOpenAI:
    """Get a pooled AsyncOpenAI client for Google Gemini or GROQ."""
    norm = "google" if provider in ("google", "gemini") else "groq"
    if norm == "google":
        api_key = settings.GOOGLE_API_KEY
        base_url = settings.GOOGLE_BASE_URL
    else:
        api_key = settings.GROQ_API_KEY
        base_url = "https://api.groq.com/openai/v1"

    cache_key = (norm, api_key, base_url)
    client = _openai_clients.get(cache_key)
    if client is None:
        timeout_cls = getattr(openai, "Timeout", None)
        client_timeout = timeout_cls(45.0, connect=8.0) if timeout_cls is not None else 45.0
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=client_timeout,
        )
        _openai_clients[cache_key] = client
    return client


# ── Provider rate-limit cooldowns (shared thread-safe breaker state) ─────────
def _is_under_cooldown(provider: str) -> bool:
    """True if a provider is resting due to a recent failure or 429 cooldown."""
    return provider_health.is_provider_disabled(provider)


def _apply_provider_cooldown(provider: str, seconds: float = 25.0) -> None:
    provider_health.apply_provider_cooldown(provider, seconds)
    logger.warning(f"[interview] Provider {provider} placed under {seconds}s cooldown (rate limit).")


def _extract_rate_limit_wait_secs(exc: Exception) -> float:
    """Parse the provider's 'try again in Xs' hint from a 429 response."""
    msg = str(exc)
    if not _is_rate_limit_error(exc):
        return 0.0
    match = re.search(r"try again in\s*([0-9.]+)\s*s", msg)
    if match:
        return min(float(match.group(1)) + 0.5, 30.0)
    return 15.0


def _is_rate_limit_error(exc: Exception) -> bool:
    """True only for genuine HTTP 429 / rate-limit errors (avoids matching words like 'generate')."""
    msg_lower = str(exc).lower()
    return any(
        tok in msg_lower
        for tok in ("429", "rate limit", "rate_limit", "too many requests", "tokens per minute", "requests per minute")
    )


def _is_retryable_model_error(exc: Exception) -> bool:
    """True when an LLM error warrants trying the next configured candidate model."""
    if isinstance(exc, (json.JSONDecodeError, ValueError, asyncio.TimeoutError)):
        return True
    if _is_rate_limit_error(exc):
        return True
    msg_lower = str(exc).lower()
    return any(
        tok in msg_lower
        for tok in (
            "404",
            "model_not_found",
            "unavailable for free",
            "json_validate_failed",
            "max completion tokens",
            "max_tokens",
            "timed out",
            "timeout",
        )
    )


def _extra_body_for_model(provider_name: str, model_name: str) -> dict | None:
    """Cap internal reasoning overhead on Groq GPT-OSS reasoning models for crisp turn latency."""
    if provider_name == "groq" and "gpt-oss" in (model_name or "").lower():
        return {"reasoning_effort": "low"}
    return None


def _select_fallback_chain(provider: str, config_fallback: list[str]) -> list[str]:
    """Order a provider-first chain, filtering unconfigured keys and skipping providers under cooldown."""
    if provider and provider not in config_fallback:
        chain = [provider] + config_fallback
    elif provider:
        chain = [provider] + [p for p in config_fallback if p != provider]
    else:
        chain = config_fallback
    configured = [p for p in chain if _provider_has_key(p)]
    if not configured:
        return []
    return [p for p in configured if not _is_under_cooldown(p)] or configured


def _models_for_provider(provider_name: str, agent_name: str = "interview") -> list[str]:
    """Return ordered list of active model candidates for a provider."""
    if provider_name in ("google", "gemini"):
        return parse_model_candidates(settings.GOOGLE_MODEL)
    agent_model = LLMConfigManager.get_model_for_agent(agent_name)
    primary = parse_model_candidates(agent_model)
    pool = parse_model_candidates(settings.GROQ_MODEL)
    return primary + [m for m in pool if m not in primary]


async def _safe_send_json_local(ws: WebSocket, payload: dict) -> bool:
    """Send JSON payload safely without throwing exceptions on closed sockets."""
    try:
        if ws.client_state != WebSocketState.CONNECTED:
            return False
        await ws.send_json(payload)
        return True
    except Exception:
        return False


async def _stream_llm_response(
    messages: list[dict],
    ws: WebSocket,
    system_prompt: str,
    provider: str = "groq",
    tts_queue: asyncio.Queue | None = None,
    tts_enabled: bool = True,
    tts_generation: int = 0,
) -> str:
    """
    Stream LLM response word-by-word over WebSocket for real-time feel.
    Enqueues sentences into persistent TTS worker when `tts_enabled` is True without
    blocking turn completion or question delivery.
    """
    interview_config = LLMConfigManager.get_agent_config("interview")
    fallback_chain = _select_fallback_chain(provider, interview_config["fallback_chain"])

    if not fallback_chain:
        raise RuntimeError("No LLM provider API keys configured.")

    stream = None
    last_err = None
    active_provider = None

    for provider_name in fallback_chain:
        client = _get_openai_client(provider_name)
        full_msgs = [{"role": "system", "content": system_prompt}] + messages
        provider_err = None
        for model_name in _models_for_provider(provider_name, "interview"):
            try:
                req_kwargs: dict = {
                    "model": model_name,
                    "messages": full_msgs,
                    "temperature": interview_config["temperature"],
                    "max_tokens": 800,
                    "stream": True,
                }
                extra_body = _extra_body_for_model(provider_name, model_name)
                if extra_body:
                    req_kwargs["extra_body"] = extra_body
                stream = await client.chat.completions.create(**req_kwargs)
                provider_health.record_provider_success(provider_name)
                active_provider = provider_name
                logger.info(f"Interview stream initiated with provider={active_provider}, model={model_name}")
                break
            except Exception as e:
                logger.warning(f"Interview stream failed for provider {provider_name} ({model_name}): {e}")
                last_err = e
                provider_err = e
                if _is_retryable_model_error(e):
                    continue
                break
        if stream is not None:
            break
        if provider_err and _is_rate_limit_error(provider_err):
            wait = _extract_rate_limit_wait_secs(provider_err) or 15.0
            _apply_provider_cooldown(provider_name, wait)

    if stream is None:
        logger.error(f"All providers failed to stream LLM response. Last error: {last_err}")
        if last_err:
            raise last_err
        raise RuntimeError("All providers failed to stream LLM response.")

    full_response = ""
    chunk_buffer = ""
    sentence_buffer = ""
    tts_paragraph_buffer = ""
    tts_sentence_count = 0
    TTS_BATCH_SENTENCES = 4
    TTS_BATCH_MIN_CHARS = 240
    CHUNK_SIZE = 8

    async def _enqueue_tts(text: str) -> None:
        if not tts_enabled or tts_queue is None or not text.strip():
            return
        await tts_queue.put((tts_generation, text.strip()))

    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.content:
            full_response += delta.content
            chunk_buffer += delta.content
            sentence_buffer += delta.content

            words = chunk_buffer.split(" ")
            if len(words) >= CHUNK_SIZE:
                text_to_send = " ".join(words[:CHUNK_SIZE])
                if not await _safe_send_json_local(ws, {"role": "interviewer_stream", "content": text_to_send, "fragment": text_to_send}):
                    break
                chunk_buffer = " ".join(words[CHUNK_SIZE:])

            if tts_enabled and any(p in sentence_buffer for p in (". ", "? ", "! ", "\n")):
                match = re.search(r"([.?!]\s+|\n+)", sentence_buffer)
                if match:
                    idx = match.end()
                    sentence = sentence_buffer[:idx].strip()
                    sentence_buffer = sentence_buffer[idx:]
                    if len(sentence) > 2:
                        tts_paragraph_buffer += " " + sentence if tts_paragraph_buffer else sentence
                        tts_sentence_count += 1

                    if tts_sentence_count >= TTS_BATCH_SENTENCES or len(tts_paragraph_buffer) >= TTS_BATCH_MIN_CHARS:
                        await _enqueue_tts(tts_paragraph_buffer)
                        tts_paragraph_buffer = ""
                        tts_sentence_count = 0

    if chunk_buffer.strip():
        await _safe_send_json_local(ws, {"role": "interviewer_stream", "content": chunk_buffer, "fragment": chunk_buffer})

    if tts_enabled:
        if sentence_buffer.strip():
            tts_paragraph_buffer += " " + sentence_buffer.strip() if tts_paragraph_buffer else sentence_buffer.strip()
        if tts_paragraph_buffer.strip():
            await _enqueue_tts(tts_paragraph_buffer)

    return full_response.strip()


async def _generate_json_non_stream(
    messages: list[dict],
    system_prompt: str,
    agent_name: str = "interview_evaluator",
    provider: str = "groq",
    max_tokens: int = 1024,
    timeout: float = 28.0,
) -> dict | None:
    """
    Provider-fallback, non-streaming JSON call for evaluator/feedback/briefs.

    Returns a parsed dict on success, None when all providers fail. Applies
    per-provider rate-limit cooldowns so follow-up calls bypass the exhausted
    provider.
    """
    agent_config = LLMConfigManager.get_agent_config(agent_name)
    chain = _select_fallback_chain(provider, agent_config["fallback_chain"])

    if not chain:
        return None

    last_err: Exception | None = None

    for provider_name in chain:
        client = _get_openai_client(provider_name)
        provider_err = None
        for model_name in _models_for_provider(provider_name, agent_name):
            try:
                req_kwargs: dict = {
                    "model": model_name,
                    "messages": [{"role": "system", "content": system_prompt}] + messages,
                    "response_format": {"type": "json_object"},
                    "temperature": agent_config["temperature"] if agent_config else 0.2,
                    "max_tokens": max_tokens,
                }
                extra_body = _extra_body_for_model(provider_name, model_name)
                if extra_body:
                    req_kwargs["extra_body"] = extra_body
                resp = await asyncio.wait_for(
                    client.chat.completions.create(**req_kwargs),
                    timeout=timeout,
                )
                content = (resp.choices[0].message.content or "").strip()

                if not content:
                    raise ValueError("JSON generator returned empty content")

                text = content.strip()
                m = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
                if m:
                    text = m.group(1).strip()
                start_t, end_t = text.find("{"), text.rfind("}")
                if start_t != -1 and end_t > start_t:
                    text = text[start_t : end_t + 1]
                parsed = json.loads(text)
                provider_health.record_provider_success(provider_name)
                return parsed
            except Exception as e:
                err_detail = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
                logger.warning(f"[interview] generate_json failed {provider_name} ({model_name}): {err_detail}")
                last_err = e
                provider_err = e
                if _is_retryable_model_error(e):
                    continue
                break

        if provider_err and _is_rate_limit_error(provider_err):
            wait = _extract_rate_limit_wait_secs(provider_err) or 15.0
            _apply_provider_cooldown(provider_name, wait)

    if last_err:
        logger.error(f"[interview] All providers failed for JSON generator: {last_err}")
    return None