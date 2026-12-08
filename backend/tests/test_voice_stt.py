"""Unit and HTTP endpoint tests for interview speech-to-text (Groq Whisper + Gemini failover)."""
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.rate_limit import reset_in_memory_fallbacks, get_usage
from app.core.voice import stt_engine
from app.api.deps import get_current_user
from app.main import app


VALID_WEBM_HEADER = b"\x1a\x45\xdf\xa3" + (b"\x00" * 512)
VALID_MP4_HEADER = b"\x00\x00\x00\x1cftypisom" + (b"\x00" * 512)


class _DummyResponse:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = "", headers: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text
        self.headers = headers or {}

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def _reset_stt_state(monkeypatch):
    reset_in_memory_fallbacks()
    monkeypatch.setattr(stt_engine, "_groq_stt_cooldown_until", 0.0)
    monkeypatch.setattr(stt_engine, "_google_stt_cooldown_until", 0.0)
    yield
    app.dependency_overrides.pop(get_current_user, None)
    reset_in_memory_fallbacks()


def test_resolve_audio_format_supports_chrome_webm_and_safari_mp4():
    fn, mime, gem_mime = stt_engine.resolve_audio_format(
        VALID_WEBM_HEADER, filename="clip.webm", content_type="audio/webm;codecs=opus"
    )
    assert fn == "interview_answer.webm"
    assert mime == "audio/webm"
    assert gem_mime == "audio/webm"

    fn2, mime2, gem_mime2 = stt_engine.resolve_audio_format(
        VALID_MP4_HEADER, filename="clip.mp4", content_type="audio/mp4; codecs=mp4a.40.2"
    )
    assert fn2 == "interview_answer.mp4"
    assert mime2 == "audio/mp4"
    assert gem_mime2 == "audio/mp4"


def test_resolve_audio_format_rejects_short_disguised_and_unsupported():
    with pytest.raises(stt_engine.InvalidAudioError):
        stt_engine.resolve_audio_format(b"123", filename="short.webm", content_type="audio/webm")

    with pytest.raises(stt_engine.UnsupportedAudioError):
        stt_engine.resolve_audio_format(b"%PDF-1.7\n" + b"0" * 400, filename="fake.webm", content_type="audio/webm")

    with pytest.raises(stt_engine.UnsupportedAudioError):
        stt_engine.resolve_audio_format(VALID_WEBM_HEADER, filename="doc.txt", content_type="text/plain")


@pytest.mark.asyncio
async def test_transcribe_audio_bytes_groq_primary_with_tech_prompt(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "AIza_test_key")

    captured = {}

    class _FakeClient:
        async def post(self, url, headers=None, data=None, files=None, json=None, timeout=None):
            captured["url"] = url
            captured["data"] = data
            captured["files"] = files
            return _DummyResponse(200, {"text": "  We   used FastAPI and Redis caching for lower latency. "})

    monkeypatch.setattr(stt_engine, "_get_stt_http_client", lambda: _FakeClient())

    result = await stt_engine.transcribe_audio_bytes(
        VALID_WEBM_HEADER,
        filename="answer.webm",
        content_type="audio/webm;codecs=opus",
        role="Backend Developer",
        company="Stripe",
    )

    assert result["provider"] == "groq"
    assert result["model"] == stt_engine.GROQ_STT_MODEL
    assert result["text"] == "We used FastAPI and Redis caching for lower latency."
    assert captured["url"] == stt_engine.GROQ_STT_URL
    assert "Backend Developer" in captured["data"]["prompt"]
    assert "Stripe" in captured["data"]["prompt"]
    assert captured["data"]["language"] == "en"


@pytest.mark.asyncio
async def test_transcribe_audio_bytes_fails_over_to_gemini_on_groq_429(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "AIza_test_key")
    monkeypatch.setattr(settings, "GOOGLE_MODEL", "gemini-2.5-flash,gemini-2.5-flash-lite")

    calls = []

    class _FakeClient:
        async def post(self, url, headers=None, data=None, files=None, json=None, timeout=None):
            calls.append((url, headers))
            if "api.groq.com" in url:
                return _DummyResponse(429, text="rate limited", headers={"retry-after": "15"})
            return _DummyResponse(
                200,
                {
                    "candidates": [
                        {"content": {"parts": [{"text": "I indexed PostgreSQL queries using B-tree indexes."}]}}
                    ]
                },
            )

    monkeypatch.setattr(stt_engine, "_get_stt_http_client", lambda: _FakeClient())

    result = await stt_engine.transcribe_audio_bytes(
        VALID_MP4_HEADER,
        filename="ios.mp4",
        content_type="audio/mp4",
        role="Software Engineer",
    )

    assert len(calls) == 2
    assert "api.groq.com" in calls[0][0]
    assert "generativelanguage.googleapis.com" in calls[1][0]
    assert calls[1][1]["x-goog-api-key"] == "AIza_test_key"
    assert result["provider"] == "google"
    assert result["model"] == "gemini-2.5-flash"
    assert "PostgreSQL" in result["text"]


def test_transcribe_endpoint_auth_validation_and_quota(monkeypatch):
    monkeypatch.setattr(settings, "DEBUG", False)
    client = TestClient(app)

    # 1. Requires valid JWT authentication
    unauth = client.post(
        "/interview/transcribe",
        files={"file": ("answer.webm", VALID_WEBM_HEADER, "audio/webm")},
    )
    assert unauth.status_code in (401, 403)

    # Override authenticated user
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="user-stt-1", name="Anil")

    # 2. Unsupported media type -> 415
    bad_type = client.post(
        "/interview/transcribe",
        files={"file": ("notes.txt", b"hello world " * 40, "text/plain")},
    )
    assert bad_type.status_code == 415

    # 3. Successful transcription increments daily quota; silent clip does NOT charge quota
    async def _mock_transcribe(audio_bytes, filename=None, content_type=None, role=None, company=None):
        if filename == "silent.webm":
            return {"text": "", "provider": "groq", "model": stt_engine.GROQ_STT_MODEL, "duration_ms": 120}
        return {
            "text": "Used JWT access tokens and refresh rotation.",
            "provider": "groq",
            "model": stt_engine.GROQ_STT_MODEL,
            "duration_ms": 210,
        }

    monkeypatch.setattr("app.modules.interview.service.transcribe_audio_bytes", _mock_transcribe)

    silent_resp = client.post(
        "/interview/transcribe",
        files={"file": ("silent.webm", VALID_WEBM_HEADER, "audio/webm")},
    )
    assert silent_resp.status_code == 200
    assert silent_resp.json()["text"] == ""
    assert get_usage("user-stt-1", "interview_stt") == 0

    ok_resp = client.post(
        "/interview/transcribe",
        data={"role": "Backend Developer", "company": "Google"},
        files={"file": ("answer.webm", VALID_WEBM_HEADER, "audio/webm")},
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["text"] == "Used JWT access tokens and refresh rotation."
    assert body["remaining_daily_clips"] == 59
    assert get_usage("user-stt-1", "interview_stt") == 1


def test_transcribe_endpoint_enforces_size_limit_daily_cap_and_503(monkeypatch):
    monkeypatch.setattr(settings, "DEBUG", False)
    client = TestClient(app)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="user-stt-cap", name="Anil")

    # 1. Oversized upload > MAX_STT_AUDIO_BYTES -> 413
    oversized = b"\x1a\x45\xdf\xa3" + (b"\x00" * (stt_engine.MAX_STT_AUDIO_BYTES + 100))
    too_big = client.post(
        "/interview/transcribe",
        files={"file": ("huge.webm", oversized, "audio/webm")},
    )
    assert too_big.status_code == 413

    # 2. All providers unavailable -> 503
    async def _fail_stt(*args, **kwargs):
        raise stt_engine.STTUnavailableError("Providers busy")

    monkeypatch.setattr("app.modules.interview.service.transcribe_audio_bytes", _fail_stt)
    down_resp = client.post(
        "/interview/transcribe",
        files={"file": ("answer.webm", VALID_WEBM_HEADER, "audio/webm")},
    )
    assert down_resp.status_code == 503

    # 3. Daily clip limit reached -> 429
    monkeypatch.setattr("app.modules.interview.service.get_usage", lambda uid, feat: 60)
    cap_resp = client.post(
        "/interview/transcribe",
        files={"file": ("answer.webm", VALID_WEBM_HEADER, "audio/webm")},
    )
    assert cap_resp.status_code == 429

