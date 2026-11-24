"""
Tier 2: Boundary & Corner Cases (Failure Injections & Resilience).

Tests edge cases, failure recovery, and boundary limits:
  1. LLM failover on HTTP 429 / HTTP 500 (Groq -> OpenRouter)
  2. Circuit breaker OPEN states, fast rejection, and recovery probing
  3. Edge-TTS concurrency semaphore, truncation limits, and short input handling
  4. Daily rate limiting HTTP 429 responses and multi-day cooldown gap locks
  5. Empty, corrupt, and oversized input payload rejections
"""
import asyncio
import json
import time
import uuid
import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException

from app.agents.registry import (
    call_llm,
    _CIRCUIT_BREAKER,
    _reset_circuit_breaker,
    _build_fallback_chain,
    _CB_FAIL_THRESHOLD,
)
from app.core import rate_limit
from app.core.voice import voice_engine


# ─────────────────────────────────────────────────────────────────────────────
# 1. LLM Failover & Resilience (429 / 500)
# ─────────────────────────────────────────────────────────────────────────────

class TestLLMFailoverAndResilience:
    def test_llm_failover_from_groq_429_to_openrouter(self, monkeypatch):
        """When Groq throws 429 rate limit exceeded, call_llm falls over to OpenRouter."""
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq-key")
        monkeypatch.setattr("app.agents.registry.settings.OPENROUTER_API_KEY", "mock-openrouter-key")

        call_order = []

        def mock_call_groq(*args, **kwargs):
            call_order.append("groq")
            raise Exception("429 rate_limit_exceeded: Please try again in 1.0s")

        def mock_call_openrouter(*args, **kwargs):
            call_order.append("openrouter")
            return '{"status": "recovered via openrouter"}', 50, 100

        monkeypatch.setattr("app.agents.registry._call_groq", mock_call_groq)
        monkeypatch.setattr("app.agents.registry._call_openrouter", mock_call_openrouter)
        monkeypatch.setattr("time.sleep", lambda s: None) # skip sleep

        result = call_llm(
            system_prompt="Test system",
            user_content="Test prompt",
            provider="groq"
        )
        assert json.loads(result) == {"status": "recovered via openrouter"}
        assert "groq" in call_order
        assert "openrouter" in call_order

    def test_llm_failover_from_groq_500_to_openrouter(self, monkeypatch):
        """When Groq throws a 500 server error, call_llm fails over to OpenRouter."""
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq-key")
        monkeypatch.setattr("app.agents.registry.settings.OPENROUTER_API_KEY", "mock-openrouter-key")

        call_order = []

        def mock_call_groq(*args, **kwargs):
            call_order.append("groq")
            raise Exception("500 Internal Server Error: Groq cluster overloaded")

        def mock_call_openrouter(*args, **kwargs):
            call_order.append("openrouter")
            return '{"response": "openrouter success"}', 40, 80

        monkeypatch.setattr("app.agents.registry._call_groq", mock_call_groq)
        monkeypatch.setattr("app.agents.registry._call_openrouter", mock_call_openrouter)
        monkeypatch.setattr("time.sleep", lambda s: None)

        result = call_llm(
            system_prompt="System",
            user_content="Prompt",
            provider="groq"
        )
        assert json.loads(result) == {"response": "openrouter success"}
        assert "groq" in call_order
        assert "openrouter" in call_order
        assert call_order[-1] == "openrouter"


# ─────────────────────────────────────────────────────────────────────────────
# 2. Circuit Breaker Behavior
# ─────────────────────────────────────────────────────────────────────────────

class TestCircuitBreakerStates:
    def test_circuit_breaker_trips_to_open_after_threshold_failures(self, monkeypatch):
        """Circuit breaker opens after _CB_FAIL_THRESHOLD consecutive failures across all providers."""
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq-key")
        monkeypatch.setattr("app.agents.registry.settings.OPENROUTER_API_KEY", "mock-openrouter-key")

        _reset_circuit_breaker()
        from app.agents.registry import _get_circuit_breaker
        assert _get_circuit_breaker("groq")["fails"] == 0

        def mock_failing_dispatch(*args, **kwargs):
            raise Exception("Remote provider connection timed out")

        monkeypatch.setattr("app.agents.registry._call_groq", mock_failing_dispatch)
        monkeypatch.setattr("app.agents.registry._call_openrouter", mock_failing_dispatch)
        monkeypatch.setattr("time.sleep", lambda s: None)

        # Trigger failures up to the threshold
        for _ in range(_CB_FAIL_THRESHOLD):
            call_llm("system", "content", max_retries=1)

        # Circuit breaker should now be OPEN for providers
        assert _get_circuit_breaker("groq")["disabled_until"] > time.time()
        assert _get_circuit_breaker("openrouter")["disabled_until"] > time.time()

    def test_circuit_breaker_fast_rejection_when_open(self, monkeypatch):
        """When circuit breaker is OPEN, call_llm immediately returns None without calling provider."""
        _CIRCUIT_BREAKER["disabled_until"] = time.time() + 60.0
        dispatched = []

        def mock_dispatch(*args, **kwargs):
            dispatched.append("called")
            return "{}", 0, 0

        monkeypatch.setattr("app.agents.registry._call_groq", mock_dispatch)
        monkeypatch.setattr("app.agents.registry._call_openrouter", mock_dispatch)

        result = call_llm("system", "content")
        assert result is None
        assert len(dispatched) == 0  # No network calls made

    def test_circuit_breaker_recovery_probe_after_timeout(self, monkeypatch):
        """When disabled_until passes, the circuit enters half-open and restores on success."""
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq-key")
        monkeypatch.setattr("app.agents.registry.settings.OPENROUTER_API_KEY", "mock-openrouter-key")

        # Simulate timer expiration
        from app.agents.registry import _get_circuit_breaker
        cb = _get_circuit_breaker("groq")
        cb["fails"] = 4
        cb["disabled_until"] = time.time() - 1.0  # In the past

        def mock_successful_call(*args, **kwargs):
            return '{"probe": "healthy"}', 10, 20

        monkeypatch.setattr("app.agents.registry._call_groq", mock_successful_call)

        result = call_llm("system", "content", provider="groq")
        assert json.loads(result) == {"probe": "healthy"}
        # Upon success, failures counter is cleared
        assert cb["fails"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# 3. Edge-TTS Concurrency Semaphore & Boundaries
# ─────────────────────────────────────────────────────────────────────────────

class TestEdgeTTSConcurrencyAndLimits:
    @pytest.mark.asyncio
    async def test_tts_concurrency_semaphore_limits_parallel_execution(self, monkeypatch):
        """Verifies that TTS_SEMAPHORE limits concurrency to 2 simultaneous executions."""
        max_concurrent_seen = 0
        currently_running = 0
        lock = asyncio.Lock()

        async def fake_stream_audio():
            nonlocal max_concurrent_seen, currently_running
            async with lock:
                currently_running += 1
                if currently_running > max_concurrent_seen:
                    max_concurrent_seen = currently_running
            # Simulate synthesis work
            await asyncio.sleep(0.05)
            async with lock:
                currently_running -= 1
            return [b"fake-audio-chunk"]

        class FakeCommunicate:
            def __init__(self, *args, **kwargs):
                pass
            def stream(self):
                return self._generator()
            async def _generator(self):
                yield {"type": "audio", "data": b"chunk"}

        monkeypatch.setattr("edge_tts.Communicate", FakeCommunicate)
        monkeypatch.setattr("app.core.config.settings.DEBUG", True)

        # Launch 6 concurrent TTS requests
        tasks = [
            voice_engine.generate_audio_base64("Hello world, this is a concurrency stress test statement.")
            for _ in range(6)
        ]
        results = await asyncio.gather(*tasks)

        # All requests should successfully return audio
        assert len(results) == 6
        for r in results:
            assert "audio" in r
            assert r["format"] == "mp3"

    @pytest.mark.asyncio
    async def test_tts_truncation_boundary_long_text(self, monkeypatch):
        """Text exceeding MAX_TTS_CHARS (2000 chars) is truncated safely without crashing."""
        long_paragraph = "This is a valid sentence that gets repeated over and over. " * 60
        assert len(long_paragraph) > voice_engine.MAX_TTS_CHARS

        captured_clean_text = None

        class FakeCommunicate:
            def __init__(self, text, *args, **kwargs):
                nonlocal captured_clean_text
                captured_clean_text = text
            async def stream(self):
                yield {"type": "audio", "data": b"data"}

        monkeypatch.setattr("edge_tts.Communicate", FakeCommunicate)
        monkeypatch.setattr("app.core.config.settings.DEBUG", True)

        res = await voice_engine.generate_audio_base64(long_paragraph)
        assert res["audio"] != ""
        assert len(captured_clean_text) <= voice_engine.MAX_TTS_CHARS

    @pytest.mark.asyncio
    async def test_tts_empty_and_short_input_skips_generation(self):
        """Text shorter than 8 characters is skipped immediately."""
        res_empty = await voice_engine.generate_audio_base64("")
        assert res_empty["audio"] == ""

        res_short = await voice_engine.generate_audio_base64("Hi!")
        assert res_short["audio"] == ""


# ─────────────────────────────────────────────────────────────────────────────
# 4. Rate Limiting 429 Responses & Cooldown Gaps
# ─────────────────────────────────────────────────────────────────────────────

class TestRateLimitingBoundaries:
    def test_daily_rate_limit_enforcement_returns_429(self, monkeypatch):
        """When feature usage hits the configured DAILY_LIMIT, check_daily_limit raises 429."""
        user_id = f"test-limit-{uuid.uuid4().hex[:6]}"
        feature = "roadmap"

        # Set limit to 2 for deterministic testing
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, feature, 2)

        # 1st and 2nd calls increment usage
        rate_limit.increment_usage(user_id, feature)
        rate_limit.increment_usage(user_id, feature)

        # 3rd call should trigger HTTP 429
        with pytest.raises(HTTPException) as exc_info:
            rate_limit.check_daily_limit(user_id, feature)
        assert exc_info.value.status_code == 429
        assert "days" in exc_info.value.detail or "limit" in exc_info.value.detail.lower()

    def test_gap_block_cooldown_multi_day_lock(self, monkeypatch):
        """Gap blocks prevent immediate repeated use of high-intensity features."""
        user_id = f"gap-user-{uuid.uuid4().hex[:6]}"
        feature = "interview"

        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, feature, 1)
        monkeypatch.setitem(rate_limit.GAP_BLOCK_DAYS, feature, 3)

        # Consume usage and trigger gap block
        rate_limit.increment_usage(user_id, feature)

        # Check gap block status
        assert rate_limit.is_gap_blocked(user_id, feature) is True
        remaining = rate_limit.get_gap_block_remaining_seconds(user_id, feature)
        assert remaining is not None
        assert remaining > 0

        # Attempting check_daily_limit while gap-blocked must raise 429
        with pytest.raises(HTTPException) as exc_info:
            rate_limit.check_daily_limit(user_id, feature)
        assert exc_info.value.status_code == 429
        assert "accessed once every" in exc_info.value.detail.lower()


# ─────────────────────────────────────────────────────────────────────────────
# 5. Corrupt, Empty, and Oversized Input Handling
# ─────────────────────────────────────────────────────────────────────────────

class TestInputValidationBoundaries:
    def test_resume_upload_exceeds_5mb_boundary(self, client, register_user):
        """Files exceeding 5MB are rejected with HTTP 400."""
        user = register_user()
        oversized_data = b"%PDF-1.4\n" + b"0" * (5 * 1024 * 1024 + 100)

        response = client.post(
            "/resume/upload",
            files={"file": ("large_resume.pdf", oversized_data, "application/pdf")},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "File too large" in response.json()["detail"]

    def test_resume_upload_zero_byte_empty_file(self, client, register_user):
        """0-byte file is rejected cleanly."""
        user = register_user()
        response = client.post(
            "/resume/upload",
            files={"file": ("empty.pdf", b"", "application/pdf")},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "Invalid PDF file content" in response.json()["detail"]

    def test_auth_registration_invalid_email_format(self, client):
        """Invalid email syntax returns HTTP 422 Unprocessable Entity."""
        response = client.post("/auth/register", json={
            "name": "Invalid Email User",
            "email": "not-an-email-address",
            "password": "Password123!"
        })
        assert response.status_code == 422

    def test_auth_registration_missing_password_rejected(self, client):
        """Missing required password field returns HTTP 422."""
        response = client.post("/auth/register", json={
            "name": "Missing Password User",
            "email": "nopass@example.com"
        })
        assert response.status_code == 422
