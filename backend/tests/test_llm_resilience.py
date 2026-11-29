"""
Regression tests for multi-model LLM fallback, fast 404 skipping, and cache/quota
protection when deterministic fallbacks trigger during LLM outages.
"""

import io
import json
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from starlette.datastructures import UploadFile

from app.agents.registry import _reset_circuit_breaker, call_llm
from app.core import cache, rate_limit
from app.core.config import settings
from app.core.llm_config import DEFAULT_GOOGLE_MODEL, DEFAULT_GROQ_MODEL, parse_model_candidates
from app.modules.linkedin.schemas import LinkedInOptimizeRequest
from app.modules.linkedin.service import optimize_linkedin_profile
from app.modules.resume.service import process_resume_analysis


class TestModelConfigAndSequentialFallback:
    def test_parse_model_candidates_deduplicates_and_strips(self):
        assert parse_model_candidates("a, b , a,  c ,") == ["a", "b", "c"]
        assert parse_model_candidates("") == []
        assert parse_model_candidates(None) == []

    def test_defaults_exclude_retired_models(self):
        assert "llama-3.3-70b-versatile" not in settings.GROQ_MODEL
        assert "gemini-3.5-flash" not in settings.GOOGLE_MODEL
        assert not hasattr(settings, "OPENROUTER_API_KEY")
        assert DEFAULT_GROQ_MODEL == "openai/gpt-oss-120b"
        assert DEFAULT_GOOGLE_MODEL == "gemini-2.5-flash"

    def test_explicit_provider_override_moves_provider_first(self, monkeypatch):
        from app.core import llm_client

        captured = {}

        def fake_call_llm(**kwargs):
            captured.update(kwargs)
            return {"ok": True}

        monkeypatch.setattr("app.agents.registry.call_llm", fake_call_llm)
        out = llm_client.run_resume_analysis("sys", "usr", provider="google", response_model=None)
        assert out == {"ok": True}
        assert captured["provider"] == "google"
        assert captured["fallback_chain"][0] == "google"
        assert captured["model"] is None

    def test_404_model_not_found_rotates_same_provider_without_retries(self, monkeypatch):
        _reset_circuit_breaker()
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq")
        monkeypatch.setattr("app.agents.registry.settings.GOOGLE_API_KEY", "mock-google")
        monkeypatch.setattr(
            "app.agents.registry.settings.GROQ_MODEL",
            "dead-model-id,qwen/qwen3.8-27b",
        )

        called_models: list[str] = []
        sleeps: list[float] = []

        def mock_groq(sys_p, user_p, model=None, **kwargs):
            called_models.append(model)
            if model == "dead-model-id":
                raise ValueError('Groq API 404: {"error":{"code":"model_not_found"}}')
            return '{"ok": true}', 10, 5

        monkeypatch.setattr("app.agents.registry._call_groq", mock_groq)
        monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))

        res = call_llm("sys", "usr", provider="groq", model="dead-model-id")
        assert json.loads(res) == {"ok": True}
        assert called_models == ["dead-model-id", "qwen/qwen3.8-27b"]
        assert sleeps == []

    def test_google_rotates_gemini_models_sequentially_on_404(self, monkeypatch):
        _reset_circuit_breaker()
        monkeypatch.setattr("app.agents.registry.settings.GROQ_API_KEY", "mock-groq")
        monkeypatch.setattr("app.agents.registry.settings.GOOGLE_API_KEY", "mock-google")
        monkeypatch.setattr("app.agents.registry.settings.GROQ_MODEL", "dead-groq")
        monkeypatch.setattr(
            "app.agents.registry.settings.GOOGLE_MODEL",
            "dead-gemini-model,gemini-2.5-flash",
        )

        google_models: list[str] = []

        def mock_groq(*args, **kwargs):
            raise ValueError('Groq API 404: {"error":{"code":"model_not_found"}}')

        def mock_google(sys_p, user_p, model=None, **kwargs):
            google_models.append(model)
            if model == "dead-gemini-model":
                raise ValueError("Google Gemini API 404: Model not found")
            return '{"recovered": "gemini"}', 15, 10

        monkeypatch.setattr("app.agents.registry._call_groq", mock_groq)
        monkeypatch.setattr("app.agents.registry._call_google", mock_google)
        monkeypatch.setattr("time.sleep", lambda s: None)

        res = call_llm("sys", "usr", provider="groq", model="dead-groq")
        assert json.loads(res) == {"recovered": "gemini"}
        assert google_models == ["dead-gemini-model", "gemini-2.5-flash"]


class TestFallbackCacheAndQuotaProtection:
    @pytest.mark.asyncio
    async def test_resume_fallback_does_not_charge_quota_or_poison_cache(self, db_session, monkeypatch):
        user_id = f"res-fb-{uuid.uuid4().hex[:8]}"
        user = SimpleNamespace(id=user_id)
        cache.clear_cache_fallback()
        rate_limit.reset_in_memory_fallbacks()
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, "resume", 1)
        monkeypatch.setitem(rate_limit.GAP_BLOCK_DAYS, "resume", 1)

        upload = UploadFile(filename="resume.pdf", file=io.BytesIO(b"%PDF-1.4\nSample Resume"))

        with (
            patch("app.modules.resume.service.extract_text_from_pdf", return_value="Python FastAPI developer " * 20),
            patch("app.core.llm_client.run_resume_analysis", return_value=None),
        ):
            out = await process_resume_analysis(upload, "Software Engineer", user, db_session, provider="groq")

        assert "analysis" in out
        assert "_is_fallback" not in out["analysis"]
        assert rate_limit.get_usage(user_id, "resume") == 0
        assert rate_limit.is_gap_blocked(user_id, "resume") is False
        assert cache._cache_fallback == {}

    @pytest.mark.asyncio
    async def test_linkedin_fallback_does_not_charge_quota_or_poison_cache(self, db_session, monkeypatch):
        user_id = f"li-fb-{uuid.uuid4().hex[:8]}"
        user = SimpleNamespace(id=user_id)
        cache.clear_cache_fallback()
        rate_limit.reset_in_memory_fallbacks()
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, "linkedin", 2)

        req = LinkedInOptimizeRequest(target_role="Backend Developer", provider="groq")

        with patch("app.core.llm_client.run_linkedin_strategy", return_value=None):
            out = await optimize_linkedin_profile(req, user, db_session)

        assert "strategy" in out
        assert "_is_fallback" not in out["strategy"]
        assert rate_limit.get_usage(user_id, "linkedin") == 0
        assert cache._cache_fallback == {}
