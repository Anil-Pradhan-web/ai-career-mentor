import json
import time
from typing import Any, AsyncGenerator, Dict, List, Optional
import httpx
from loguru import logger

from app.core.config import settings
from app.ai.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError

try:
    from app.core.observability import (
        PROM_LLM_REQUESTS,
        PROM_FALLBACKS,
        PROM_LLM_LATENCY,
    )
except ImportError:
    PROM_LLM_REQUESTS = None
    PROM_FALLBACKS = None
    PROM_LLM_LATENCY = None


class UnifiedLLMClient:
    """
    Unified Resilient LLM Client.
    Features:
      - Primary: Groq LPU with llama-3.3-70b-versatile.
      - Failover: OpenRouter with nvidia/nemotron-3-super-120b-a12b:free.
      - Automatic failover on HTTP 429, 5xx, timeouts, connection errors, or circuit breaker trips.
      - Persistent httpx.AsyncClient with connection pooling.
      - Circuit breaker protection on both providers.
      - Streaming SSE support.
      - Prometheus observability metrics integration.
    """

    GROQ_BASE_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        groq_model: Optional[str] = None,
        openrouter_api_key: Optional[str] = None,
        openrouter_model: Optional[str] = None,
        openrouter_base_url: Optional[str] = None,
        timeout: float = 60.0,
    ):
        self.groq_api_key = groq_api_key if groq_api_key is not None else settings.GROQ_API_KEY
        self.groq_model = groq_model or settings.GROQ_MODEL or "llama-3.3-70b-versatile"

        self.openrouter_api_key = (
            openrouter_api_key if openrouter_api_key is not None else settings.OPENROUTER_API_KEY
        )
        self.openrouter_model = (
            openrouter_model or settings.OPENROUTER_MODEL or "nvidia/nemotron-3-super-120b-a12b:free"
        )
        base_or = openrouter_base_url or settings.OPENROUTER_BASE_URL or "https://openrouter.ai/api/v1"
        self.openrouter_url = f"{base_or.rstrip('/')}/chat/completions"

        self.timeout = timeout
        self.groq_breaker = CircuitBreaker("groq", failure_threshold=3, recovery_timeout=30.0)
        self.openrouter_breaker = CircuitBreaker("openrouter", failure_threshold=3, recovery_timeout=30.0)

        self._client: Optional[httpx.AsyncClient] = None

    def _get_http_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout, connect=10.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            )
        return self._client

    async def aclose(self) -> None:
        """Close persistent HTTP client session."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _build_groq_payload(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]],
        stream: bool = False,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.groq_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        if response_format:
            payload["response_format"] = response_format
        return payload

    def _build_openrouter_payload(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]],
        stream: bool = False,
    ) -> Dict[str, Any]:
        primary_model = self.openrouter_model.split(",")[0].strip()
        payload: Dict[str, Any] = {
            "model": primary_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        if "," in self.openrouter_model:
            payload["models"] = [m.strip() for m in self.openrouter_model.split(",") if m.strip()]
        if response_format:
            payload["response_format"] = response_format
        return payload

    def _should_failover(self, exc: Optional[Exception] = None, status_code: Optional[int] = None) -> bool:
        """Determine if an error triggers failover to secondary provider."""
        if status_code in (429, 500, 502, 503, 504):
            return True
        if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError, CircuitBreakerOpenError)):
            return True
        return False

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Execute non-streaming chat completion with primary Groq LPU and automated OpenRouter failover.
        """
        client = self._get_http_client()
        groq_err: Optional[Exception] = None
        should_try_groq = bool(self.groq_api_key and self.groq_breaker.allow_request())

        if should_try_groq:
            payload = self._build_groq_payload(messages, temperature, max_tokens, response_format)
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json",
            }
            start_time = time.time()
            try:
                if PROM_LLM_REQUESTS:
                    PROM_LLM_REQUESTS.labels(provider="groq").inc()

                response = await client.post(self.GROQ_BASE_URL, headers=headers, json=payload)
                elapsed = time.time() - start_time

                if response.status_code == 200:
                    if PROM_LLM_LATENCY:
                        PROM_LLM_LATENCY.labels(provider="groq").observe(elapsed)
                    self.groq_breaker.record_success()
                    data = response.json()
                    return data["choices"][0]["message"].get("content") or ""

                # Non-200 response
                self.groq_breaker.record_failure()
                err_msg = f"Groq returned HTTP {response.status_code}: {response.text[:200]}"
                logger.warning(f"[ai_client] {err_msg}. Triggering failover to OpenRouter.")
                groq_err = RuntimeError(err_msg)
            except Exception as exc:
                self.groq_breaker.record_failure()
                groq_err = exc
                logger.warning(f"[ai_client] Groq request failed ({exc}). Triggering failover to OpenRouter.")
        else:
            if not self.groq_api_key:
                groq_err = ValueError("Groq API key is not configured")
            else:
                groq_err = CircuitBreakerOpenError("Groq circuit breaker is OPEN")
            logger.warning(f"[ai_client] Bypassing Groq ({groq_err}). Directly invoking OpenRouter.")

        # Failover to OpenRouter
        if PROM_FALLBACKS:
            PROM_FALLBACKS.labels(from_provider="groq", to_provider="openrouter").inc()

        if not self.openrouter_api_key:
            raise RuntimeError(
                f"Groq failed ({groq_err}) and OpenRouter API key is not configured for failover."
            )

        if not self.openrouter_breaker.allow_request():
            raise CircuitBreakerOpenError(
                f"Both LLM providers unavailable: Groq ({groq_err}), OpenRouter breaker is OPEN."
            )

        payload = self._build_openrouter_payload(messages, temperature, max_tokens, response_format)
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://ai-career-mentor.vercel.app",
            "X-Title": "AI Career Mentor",
        }
        start_time = time.time()
        try:
            if PROM_LLM_REQUESTS:
                PROM_LLM_REQUESTS.labels(provider="openrouter").inc()

            response = await client.post(self.openrouter_url, headers=headers, json=payload)
            elapsed = time.time() - start_time

            if response.status_code == 200:
                if PROM_LLM_LATENCY:
                    PROM_LLM_LATENCY.labels(provider="openrouter").observe(elapsed)
                self.openrouter_breaker.record_success()
                data = response.json()
                return data["choices"][0]["message"].get("content") or ""

            self.openrouter_breaker.record_failure()
            raise RuntimeError(
                f"OpenRouter failover returned HTTP {response.status_code}: {response.text[:200]}"
            )
        except Exception as exc:
            self.openrouter_breaker.record_failure()
            logger.error(f"[ai_client] OpenRouter failover also failed: {exc}")
            raise RuntimeError(
                f"All LLM providers failed. Groq: {groq_err} | OpenRouter: {exc}"
            ) from exc

    async def stream_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion tokens via Server-Sent Events (SSE) with automated failover.
        """
        client = self._get_http_client()
        should_try_groq = bool(self.groq_api_key and self.groq_breaker.allow_request())
        groq_failed_pre_yield = False
        yielded_any = False
        groq_err: Optional[Exception] = None

        if should_try_groq:
            payload = self._build_groq_payload(messages, temperature, max_tokens, None, stream=True)
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json",
            }
            try:
                if PROM_LLM_REQUESTS:
                    PROM_LLM_REQUESTS.labels(provider="groq").inc()

                async with client.stream("POST", self.GROQ_BASE_URL, headers=headers, json=payload) as response:
                    if response.status_code != 200:
                        self.groq_breaker.record_failure()
                        body = await response.aread()
                        groq_err = RuntimeError(f"Groq stream HTTP {response.status_code}: {body.decode(errors='ignore')[:200]}")
                        groq_failed_pre_yield = True
                    else:
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if not line or not line.startswith("data:"):
                                continue
                            data_str = line[5:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                choices = chunk.get("choices") if isinstance(chunk, dict) else None
                                if not choices or not isinstance(choices, list) or len(choices) == 0:
                                    continue
                                first_choice = choices[0]
                                if not isinstance(first_choice, dict):
                                    continue
                                delta = first_choice.get("delta")
                                if not isinstance(delta, dict):
                                    continue
                                content = delta.get("content")
                                if content:
                                    yielded_any = True
                                    yield content
                            except (json.JSONDecodeError, IndexError, TypeError, AttributeError):
                                continue
                        self.groq_breaker.record_success()
                        return  # Successfully completed Groq stream
            except Exception as exc:
                self.groq_breaker.record_failure()
                groq_err = exc
                if yielded_any:
                    logger.error(f"[ai_client] Groq stream failed mid-stream after yielding tokens: {exc}")
                    raise
                groq_failed_pre_yield = True
        else:
            groq_failed_pre_yield = True
            groq_err = CircuitBreakerOpenError("Groq circuit breaker is OPEN or key missing")

        if not groq_failed_pre_yield or yielded_any:
            return

        # Failover streaming to OpenRouter
        logger.warning(f"[ai_client] Groq stream failed ({groq_err}). Failing over to OpenRouter stream.")
        if PROM_FALLBACKS:
            PROM_FALLBACKS.labels(from_provider="groq", to_provider="openrouter").inc()

        if not self.openrouter_api_key or not self.openrouter_breaker.allow_request():
            raise RuntimeError(f"Streaming failed: Groq ({groq_err}) and OpenRouter unavailable.")

        payload = self._build_openrouter_payload(messages, temperature, max_tokens, None, stream=True)
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://ai-career-mentor.vercel.app",
            "X-Title": "AI Career Mentor",
        }
        try:
            if PROM_LLM_REQUESTS:
                PROM_LLM_REQUESTS.labels(provider="openrouter").inc()

            async with client.stream("POST", self.openrouter_url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    self.openrouter_breaker.record_failure()
                    body = await response.aread()
                    raise RuntimeError(f"OpenRouter stream HTTP {response.status_code}: {body.decode(errors='ignore')[:200]}")

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        choices = chunk.get("choices") if isinstance(chunk, dict) else None
                        if not choices or not isinstance(choices, list) or len(choices) == 0:
                            continue
                        first_choice = choices[0]
                        if not isinstance(first_choice, dict):
                            continue
                        delta = first_choice.get("delta")
                        if not isinstance(delta, dict):
                            continue
                        content = delta.get("content")
                        if content:
                            yield content
                    except (json.JSONDecodeError, IndexError, TypeError, AttributeError):
                        continue
                self.openrouter_breaker.record_success()
        except Exception as exc:
            self.openrouter_breaker.record_failure()
            logger.error(f"[ai_client] OpenRouter stream failed: {exc}")
            raise RuntimeError(f"All stream providers failed. Groq: {groq_err} | OpenRouter: {exc}") from exc


_ai_client: Optional[UnifiedLLMClient] = None


def get_ai_client() -> UnifiedLLMClient:
    """Singleton provider for UnifiedLLMClient."""
    global _ai_client
    if _ai_client is None:
        _ai_client = UnifiedLLMClient()
    return _ai_client
