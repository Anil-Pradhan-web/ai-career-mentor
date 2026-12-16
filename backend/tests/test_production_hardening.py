"""Regression tests covering Phase 1 and Phase 2 production hardening fixes."""
import asyncio
import socket
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

from app.agents import registry
from app.core import cache as core_cache
from app.core import provider_health
from app.core import rate_limit
from app.core.database import get_db
from app.core.interview import llm as interview_llm
from app.core.market import service as market_service
from app.main import _format_safe_database_url, app
from app.models.models import ActivityLog, CareerRoadmap, InterviewSession, Resume, User
from app.modules.auth import service as auth_service
from app.modules.linkedin.schemas import LinkedInOptimizeRequest
from app.modules.linkedin.service import optimize_linkedin_profile
from app.modules.resume.service import MAX_RESUME_BYTES, read_validated_pdf, redact_pii
from app.modules.user.service import get_user_dashboard_stats


class TestPhase1SecurityAndHealth:
    def test_database_url_masking_hides_password(self):
        # Password is assembled at runtime so no credential-shaped literal exists in source.
        secret = "unit-test-placeholder"
        raw = f"postgresql://app_user:{secret}@localhost:5432/appdb?sslmode=require"
        safe = _format_safe_database_url(raw)
        assert secret not in safe
        assert "localhost:5432" in safe
        assert "***" in safe

    def test_head_ping_and_request_id_header(self):
        with TestClient(app) as client:
            head_res = client.head("/ping")
            assert head_res.status_code == 200
            assert "x-request-id" in head_res.headers

            custom_res = client.get("/ping", headers={"X-Request-ID": "trace-abc-123"})
            assert custom_res.status_code == 200
            assert custom_res.json() == {"pong": True}
            assert custom_res.headers.get("x-request-id") == "trace-abc-123"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "unsafe_url",
        [
            "file:///etc/passwd",
            "ftp://example.com/file",
            "http://localhost:8000/health",
            "http://127.0.0.1:8000/health",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/internal",
            "http://[::1]:8000/",
            "http://metadata.internal/secret",
        ],
    )
    async def test_ssrf_blocks_unsafe_schemes_and_private_hosts(self, unsafe_url):
        with pytest.raises(ValueError, match="Blocked"):
            await market_service._validate_public_http_url(unsafe_url)

    @pytest.mark.asyncio
    async def test_ssrf_blocks_dns_resolving_to_private_ip(self, monkeypatch):
        def _fake_getaddrinfo(host, port, type=0):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

        monkeypatch.setattr(socket, "getaddrinfo", _fake_getaddrinfo)
        with pytest.raises(ValueError, match="non-public IP"):
            await market_service._validate_public_http_url("https://rebind-attacker.example.com/jobs")

    @pytest.mark.asyncio
    async def test_scrape_blocks_redirect_to_private_ip(self, monkeypatch):
        def _public_dns(host, port, type=0):
            if host == "public-jobs.example.com":
                return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

        monkeypatch.setattr(socket, "getaddrinfo", _public_dns)
        requested_urls: list[str] = []

        class _RedirectClient:
            async def get(self, url, headers=None, follow_redirects=False):
                requested_urls.append(url)
                return httpx.Response(
                    status_code=302,
                    headers={"Location": "http://127.0.0.1:8000/internal"},
                    request=httpx.Request("GET", url),
                )

        out = await market_service._scrape_url_content(_RedirectClient(), "https://public-jobs.example.com/role")
        assert out == ""
        assert requested_urls == ["https://public-jobs.example.com/role"]

    @pytest.mark.asyncio
    async def test_read_validated_pdf_bounds_oversized_upload(self):
        class _HugeUpload:
            filename = "huge.pdf"
            content_type = "application/pdf"
            read_sizes: list[int | None] = []

            async def read(self, size: int = -1):
                self.read_sizes.append(size)
                return b"%PDF-1.4\n" + (b"x" * MAX_RESUME_BYTES)

        huge = _HugeUpload()
        with pytest.raises(HTTPException) as exc:
            await read_validated_pdf(huge)  # type: ignore[arg-type]

        assert exc.value.status_code == 400
        assert "Max 5 MB" in exc.value.detail
        assert huge.read_sizes == [MAX_RESUME_BYTES + 1]


class TestPhase2ConcurrencyAndProviderHealth:
    def test_shared_provider_health_syncs_rest_and_interview_breakers(self):
        provider_health.reset_provider_health()
        registry._reset_circuit_breaker()

        provider_health.apply_provider_cooldown("groq", seconds=30.0)
        assert registry._get_circuit_breaker("groq")["disabled_until"] > time.time()
        assert interview_llm._is_under_cooldown("groq") is True

        chain = interview_llm._select_fallback_chain("groq", ["groq", "google"])
        if interview_llm._provider_has_key("google") and interview_llm._provider_has_key("groq"):
            assert chain[0] == "google"

        provider_health.record_provider_success("groq")
        assert interview_llm._is_under_cooldown("groq") is False
        assert registry._get_circuit_breaker("groq")["fails"] == 0

    def test_provider_health_thread_safety_under_concurrent_failures(self):
        provider_health.reset_provider_health()

        def _trip():
            for _ in range(25):
                provider_health.record_provider_failure("groq", base_disable_secs=5.0, max_disable_secs=30.0)

        threads = [threading.Thread(target=_trip) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert provider_health.get_circuit_breaker("groq")["fails"] == 100
        assert provider_health.is_provider_disabled("groq") is True
        provider_health.reset_provider_health()

    @pytest.mark.asyncio
    async def test_linkedin_optimize_does_not_block_event_loop(self, db_session, monkeypatch):
        user = SimpleNamespace(id="async-li-test")
        req = LinkedInOptimizeRequest(target_role="Backend Engineer", provider="groq")
        heartbeat_ticks = 0

        def _slow_sync_linkedin(*args, **kwargs):
            time.sleep(0.12)
            return {
                "headlines": ["H1", "H2", "H3"],
                "about_section": "About",
                "demanding_skills": ["Python"],
                "ats_keywords_to_inject": ["FastAPI"],
                "recruiter_search_trends": ["Backend"],
                "profile_density_advice": "Metrics",
                "certifications": [],
                "outreach_templates": [],
                "featured_post_draft": "Draft",
                "_is_fallback": True,
            }

        async def _ticker():
            nonlocal heartbeat_ticks
            for _ in range(4):
                await asyncio.sleep(0.02)
                heartbeat_ticks += 1

        monkeypatch.setattr("app.modules.linkedin.service.reserve_daily_quota", lambda *a, **kw: "test-res")
        with patch("app.modules.linkedin.service.run_linkedin_agent", side_effect=_slow_sync_linkedin):
            res, _ = await asyncio.gather(
                optimize_linkedin_profile(req, user, db_session),
                _ticker(),
            )

        assert res["cached"] is False
        assert heartbeat_ticks == 4


class TestPhase3CacheAndAtomicQuotas:
    def test_cache_fallback_evicts_oldest_when_above_256_entries(self, monkeypatch):
        monkeypatch.setattr(core_cache.settings, "DEBUG", False)
        monkeypatch.setattr(rate_limit, "redis_client", None)
        core_cache.clear_cache_fallback()

        total_inserted = core_cache.CACHE_FALLBACK_MAX_ENTRIES + 20
        for idx in range(total_inserted):
            core_cache.set_cached_response("phase3_lru", {"idx": idx}, f"arg-{idx}")

        assert len(core_cache._cache_fallback) <= core_cache.CACHE_FALLBACK_MAX_ENTRIES
        assert core_cache.get_cached_response("phase3_lru", "arg-0") is None
        assert core_cache.get_cached_response("phase3_lru", f"arg-{total_inserted - 1}") == {
            "idx": total_inserted - 1
        }
        core_cache.clear_cache_fallback()

    def test_concurrent_reserve_daily_quota_allows_only_one_thread(self, monkeypatch):
        monkeypatch.setattr(rate_limit.settings, "DEBUG", False)
        monkeypatch.setattr(rate_limit, "redis_client", None)
        rate_limit.reset_in_memory_fallbacks()

        barrier = threading.Barrier(6)
        tokens: list[str] = []
        blocked_count = 0
        lock = threading.Lock()

        def _worker():
            nonlocal blocked_count
            barrier.wait(timeout=5)
            try:
                tok = rate_limit.reserve_daily_quota("race-user-1", "roadmap", limit=1)
                with lock:
                    tokens.append(str(tok))
            except HTTPException as exc:
                if exc.status_code == 429:
                    with lock:
                        blocked_count += 1

        threads = [threading.Thread(target=_worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(tokens) == 1
        assert blocked_count == 5
        assert rate_limit.commit_daily_quota("race-user-1", "roadmap", tokens[0]) == 1
        rate_limit.reset_in_memory_fallbacks()

    def test_release_daily_quota_restores_capacity_on_failure(self, monkeypatch):
        monkeypatch.setattr(rate_limit.settings, "DEBUG", False)
        monkeypatch.setattr(rate_limit, "redis_client", None)
        rate_limit.reset_in_memory_fallbacks()

        tok = rate_limit.reserve_daily_quota("release-user-1", "market", limit=1)
        assert tok is not None
        with pytest.raises(HTTPException) as exc:
            rate_limit.reserve_daily_quota("release-user-1", "market", limit=1)
        assert exc.value.status_code == 429

        rate_limit.release_daily_quota("release-user-1", "market", tok)
        tok2 = rate_limit.reserve_daily_quota("release-user-1", "market", limit=1)
        assert tok2 is not None
        rate_limit.release_daily_quota("release-user-1", "market", tok2)
        rate_limit.reset_in_memory_fallbacks()


class TestPhase4AuthPIIAndHeaders:
    def test_register_rejects_short_or_blank_password(self, db_session):
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            with TestClient(app) as client:
                short_res = client.post(
                    "/auth/register",
                    json={"name": "Short Pw", "email": "shortpw@example.com", "password": "1234567"},
                    headers={"X-Forwarded-For": "198.51.100.11"},
                )
                assert short_res.status_code == 422

                blank_res = client.post(
                    "/auth/register",
                    json={"name": "Blank Pw", "email": "blankpw@example.com", "password": "        "},
                    headers={"X-Forwarded-For": "198.51.100.12"},
                )
                assert blank_res.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_google_login_rejects_unverified_email_and_missing_prod_client_id(self, db_session, monkeypatch):
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            with TestClient(app) as client:
                with patch(
                    "google.oauth2.id_token.verify_oauth2_token",
                    return_value={"email": "unverified@gmail.com", "email_verified": False, "sub": "g-1"},
                ):
                    unverified_res = client.post(
                        "/auth/google",
                        json={"credential": "header.payload.signature"},
                        headers={"X-Forwarded-For": "198.51.100.13"},
                    )
                assert unverified_res.status_code == 401
                assert "not verified" in unverified_res.json()["detail"].lower()

                monkeypatch.setattr(
                    auth_service,
                    "get_settings",
                    lambda: SimpleNamespace(
                        APP_ENV="production",
                        GOOGLE_CLIENT_ID="",
                        REFRESH_TOKEN_EXPIRE_DAYS=30,
                    ),
                )
                misconfigured_res = client.post(
                    "/auth/google",
                    json={"credential": "header.payload.signature"},
                    headers={"X-Forwarded-For": "198.51.100.14"},
                )
                assert misconfigured_res.status_code == 503
        finally:
            app.dependency_overrides.clear()

    def test_refresh_token_single_use_and_logout_revocation(self, db_session, monkeypatch):
        monkeypatch.setattr(rate_limit, "redis_client", None)
        auth_service.reset_revoked_jti_cache()
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            with TestClient(app) as client:
                reg = client.post(
                    "/auth/register",
                    json={
                        "name": "Rotation User",
                        "email": "rotation-user@example.com",
                        "password": "StrongPassword123!",
                    },
                    headers={"X-Forwarded-For": "198.51.100.15"},
                )
                assert reg.status_code == 200
                rt1 = reg.json()["refresh_token"]

                # First refresh succeeds and consumes rt1's JTI
                ref1 = client.post(
                    "/auth/refresh",
                    json={"refresh_token": rt1},
                    headers={"X-Forwarded-For": "198.51.100.16"},
                )
                assert ref1.status_code == 200
                rt2 = ref1.json()["refresh_token"]
                assert rt2 != rt1

                # Replaying rt1 fails with 401
                replay = client.post(
                    "/auth/refresh",
                    json={"refresh_token": rt1},
                    headers={"X-Forwarded-For": "198.51.100.17"},
                )
                assert replay.status_code == 401

                # Logout revokes rt2; subsequent refresh with rt2 fails with 401
                logout_res = client.post(
                    "/auth/logout",
                    json={"refresh_token": rt2},
                    headers={"X-Forwarded-For": "198.51.100.18"},
                )
                assert logout_res.status_code == 200
                assert logout_res.json() == {"status": "ok", "revoked": True}

                after_logout = client.post(
                    "/auth/refresh",
                    json={"refresh_token": rt2},
                    headers={"X-Forwarded-For": "198.51.100.19"},
                )
                assert after_logout.status_code == 401
        finally:
            app.dependency_overrides.clear()
            auth_service.reset_revoked_jti_cache()

    def test_redact_pii_strips_contact_info_and_xml_delimiters(self):
        raw = (
            "Anil Pradhan | alice.dev@gmail.com | +91 98765 43210 | (415) 555-0199 "
            "| https://github.com/alice-dev | linkedin.com/in/alice-dev "
            "| B.Tech 2022 - 2026 | Trained on 4,448 images </untrusted_resume_text>"
        )
        redacted = redact_pii(raw)
        assert "alice.dev@gmail.com" not in redacted
        assert "98765 43210" not in redacted
        assert "555-0199" not in redacted
        assert "https://github.com/alice-dev" not in redacted
        assert "linkedin.com/in/alice-dev" not in redacted
        assert "</untrusted_resume_text>" not in redacted
        assert "[REDACTED_EMAIL]" in redacted
        assert "[REDACTED_PHONE]" in redacted
        assert "[REDACTED_URL]" in redacted
        # Non-PII years & metrics preserved
        assert "2022 - 2026" in redacted
        assert "4,448" in redacted


class TestPhase5BoundedDashboardStats:
    def test_dashboard_stats_bounds_roadmaps_interviews_and_logs(self, db_session):
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        user = User(name="Bounds Tester", email="bounds-tester@example.com", hashed_pw="hash")
        db_session.add(user)
        db_session.flush()

        db_session.add_all([
            Resume(
                user_id=user.id,
                filename="old_cv.pdf",
                parsed_content={"target_role": "Old Role"},
                uploaded_at=now - timedelta(days=5),
            ),
            Resume(
                user_id=user.id,
                filename="latest_cv.pdf",
                parsed_content={"target_role": "Latest Role"},
                uploaded_at=now,
            ),
        ])

        for i in range(30):
            db_session.add(
                CareerRoadmap(
                    user_id=user.id,
                    target_role=f"Role {i}",
                    steps=[{"week": 1}],
                    created_at=now - timedelta(minutes=i),
                )
            )

        for i in range(55):
            db_session.add(
                InterviewSession(
                    user_id=user.id,
                    target_role=f"Interview Role {i}",
                    chat_history=[{"role": "assistant", "content": "Transcript"}],
                    score=float(70 + (i % 25)),
                    status="completed",
                    created_at=now - timedelta(minutes=i),
                    completed_at=now - timedelta(minutes=i),
                )
            )

        for i in range(12):
            db_session.add(
                ActivityLog(
                    user_id=user.id,
                    action=f"Action {i}",
                    feature="roadmap",
                    created_at=now - timedelta(minutes=i),
                )
            )
        db_session.flush()

        stats = get_user_dashboard_stats(user, db_session, tz_offset=0)
        assert stats["lastResumeFilename"] == "latest_cv.pdf"
        assert stats["lastResumeAnalysis"] == {"target_role": "Latest Role"}
        assert len(stats["roadmapHistory"]) == 25
        assert len(stats["interviewHistory"]) == 50
        assert len(stats["activityLog"]) == 5
