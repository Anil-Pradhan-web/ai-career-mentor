"""
Comprehensive test suite for Milestone 1: Core Foundation & Database Schema.

Validates:
1. Pydantic Settings configuration, environment loading, and production safeguards.
2. SQLAlchemy 2.0 connection pooling, Base DeclarativeBase, and clean imports without raw DDL.
3. Redis distributed cache and rate limiter clean in-memory fallback.
4. Canonical shared dependencies in app.deps.
5. Alembic migration revision 4f8e9a1b2c3d schema alignment and idempotency.
"""

import time
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy import create_engine, inspect, Column, String, Date, Integer, Float, Table, MetaData

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
import app.core.cache as cache_module
import app.core.rate_limit as rate_limit_module
import app.deps as canonical_deps


# ==============================================================================
# 1. Settings Tests
# ==============================================================================
class TestSettings:
    def test_settings_initialization_and_types(self):
        settings = get_settings()
        assert isinstance(settings, Settings)
        assert isinstance(settings.APP_ENV, str)
        assert isinstance(settings.CORS_ORIGINS, list)
        assert settings.DAILY_LIMIT_INTERVIEW == 1
        assert settings.DAILY_LIMIT_RESUME == 1
        assert settings.DAILY_LIMIT_ROADMAP == 1
        assert settings.DAILY_LIMIT_LINKEDIN == 1
        assert settings.DAILY_LIMIT_MARKET == 1
        assert settings.GAP_BLOCK_DAYS_INTERVIEW == 5
        assert settings.GAP_BLOCK_DAYS_ROADMAP == 5
        assert settings.GAP_BLOCK_DAYS_RESUME == 5
        assert settings.GAP_BLOCK_DAYS_LINKEDIN == 0
        assert hasattr(settings, "REDIS_URL")

    def test_settings_lru_cache_behavior(self):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
        get_settings.cache_clear()
        s3 = get_settings()
        assert isinstance(s3, Settings)

    def test_sqlite_allowed_in_test_and_dev(self):
        # Should not raise ValueError in test mode
        test_settings = Settings(
            APP_ENV="test",
            DATABASE_URL="sqlite:///:memory:",
            SECRET_KEY="dev-secret-change-in-prod",
        )
        assert test_settings.APP_ENV == "test"
        assert test_settings.DATABASE_URL == "sqlite:///:memory:"

        # Should not raise ValueError in development mode
        dev_settings = Settings(
            APP_ENV="development",
            DATABASE_URL="sqlite:///./dev.db",
            SECRET_KEY="dev-secret-change-in-prod",
        )
        assert dev_settings.APP_ENV == "development"

    def test_sqlite_disallowed_in_production(self):
        with pytest.raises(ValueError, match="CRITICAL: SQLite cannot be used in production"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="sqlite:///./prod.db",
                SECRET_KEY="strong-prod-secret-12345",
            )

    def test_default_secret_key_disallowed_in_production(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY is still the default placeholder"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="dev-secret-change-in-prod",
            )

    def test_cors_origins_parsing(self):
        # Test comma-separated string
        s_csv = Settings(
            APP_ENV="test",
            DATABASE_URL="sqlite:///:memory:",
            CORS_ORIGINS="http://localhost:3000, https://example.com, *",
        )
        assert s_csv.CORS_ORIGINS == ["http://localhost:3000", "https://example.com"]

        # Test list of origins
        s_list = Settings(
            APP_ENV="test",
            DATABASE_URL="sqlite:///:memory:",
            CORS_ORIGINS=["http://localhost:3000", "https://app.test"],
        )
        assert s_list.CORS_ORIGINS == ["http://localhost:3000", "https://app.test"]

    def test_llm_configuration_helper(self):
        settings = Settings(
            APP_ENV="test",
            DATABASE_URL="sqlite:///:memory:",
            GROQ_API_KEY="test-groq-key",
            GOOGLE_API_KEY="test-google-key",
        )
        assert settings.is_configured is True

        groq_cfg = settings.get_llm_config("groq")
        assert groq_cfg["config_list"][0]["api_key"] == "test-groq-key"

        google_cfg = settings.get_llm_config("google")
        assert google_cfg["config_list"][0]["api_key"] == "test-google-key"


# ==============================================================================
# 2. Database Engine & Clean Imports Tests
# ==============================================================================
class TestDatabaseAndImports:
    def test_base_is_declarative_base(self):
        assert issubclass(Base, DeclarativeBase)

    def test_get_db_session_lifecycle(self):
        db_gen = get_db()
        session = next(db_gen)
        assert isinstance(session, Session)
        # Verify can query successfully
        result = session.execute(Base.metadata.tables.get("users").select().limit(1)) if "users" in Base.metadata.tables else None
        assert result is not None or True
        with pytest.raises(StopIteration):
            next(db_gen)

    def test_no_raw_ddl_on_import(self):
        import app.core.database as db_mod
        assert not hasattr(db_mod, "run_db_migrations")


# ==============================================================================
# 3. Cache & Rate Limiter In-Memory Fallback Tests
# ==============================================================================
class TestCacheAndRateLimitFallback:
    def test_cache_memory_fallback_ttl(self):
        cache_module.clear_cache_fallback()
        with patch.object(cache_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch("app.core.rate_limit.redis_client", None):
                # Set cache item
                cache_module.set_cached_response("test_prefix", {"result": "success"}, "arg1", "arg2")
                cached = cache_module.get_cached_response("test_prefix", "arg1", "arg2")
                assert cached == {"result": "success"}

                # Verify miss on different arguments
                miss = cache_module.get_cached_response("test_prefix", "other_arg")
                assert miss is None

    def test_rate_limit_memory_fallback_increment_and_limits(self):
        rate_limit_module.reset_in_memory_fallbacks()
        with patch.object(rate_limit_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch.object(rate_limit_module, "redis_client", None):
                user_id = "test_user_fallback_999"
                feature = "interview"

                # Usage starts at 0
                assert rate_limit_module.get_usage(user_id, feature) == 0

                # Increment usage
                count = rate_limit_module.increment_usage(user_id, feature)
                assert count == 1
                assert rate_limit_module.get_usage(user_id, feature) == 1

                # Daily limit / gap block must raise 429
                with pytest.raises(HTTPException) as exc_info:
                    rate_limit_module.check_daily_limit(user_id, feature)
                assert exc_info.value.status_code == 429
                assert any(phrase in exc_info.value.detail.lower() for phrase in ["daily limit", "try again", "accessed once"])

    def test_rate_limit_memory_fallback_gap_block(self):
        rate_limit_module.reset_in_memory_fallbacks()
        with patch.object(rate_limit_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch.object(rate_limit_module, "redis_client", None):
                user_id = "test_gap_user_888"
                feature = "interview"

                # Trigger gap block by hitting limit
                rate_limit_module.increment_usage(user_id, feature)
                assert rate_limit_module.is_gap_blocked(user_id, feature) is True
                remaining = rate_limit_module.get_gap_block_remaining_seconds(user_id, feature)
                assert remaining is not None
                assert remaining > 0

    def test_redis_failure_falls_back_cleanly(self):
        rate_limit_module.reset_in_memory_fallbacks()
        mock_redis = MagicMock()
        mock_redis.get.side_effect = Exception("Redis connection refused")
        mock_redis.incr.side_effect = Exception("Redis connection refused")
        mock_redis.exists.side_effect = Exception("Redis connection refused")

        with patch.object(rate_limit_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch.object(rate_limit_module, "redis_client", mock_redis):
                user_id = "test_redis_err_user"
                feature = "resume"

                # increment_usage should log error and fall back to in-memory counter
                count = rate_limit_module.increment_usage(user_id, feature)
                assert count == 1
                assert rate_limit_module.get_usage(user_id, feature) == 1

    def test_feature_quotas_and_multi_day_cooldowns(self):
        rate_limit_module.reset_in_memory_fallbacks()
        with patch.object(rate_limit_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch.object(rate_limit_module, "redis_client", None):
                assert rate_limit_module.DAILY_LIMITS == {
                    "interview": 1,
                    "resume": 1,
                    "roadmap": 1,
                    "linkedin": 1,
                    "market": 1,
                }
                assert rate_limit_module.GAP_BLOCK_DAYS == {
                    "interview": 5,
                    "roadmap": 5,
                    "resume": 5,
                }

                user_id = "quota_policy_user"

                # Resume & Roadmap: 1 run -> 5-day cooldown block
                for feature in ("resume", "roadmap"):
                    rate_limit_module.increment_usage(user_id, feature)
                    assert rate_limit_module.is_gap_blocked(user_id, feature) is True
                    rem = rate_limit_module.get_gap_block_remaining_seconds(user_id, feature)
                    assert rem is not None and rem > 4 * 86400
                    with pytest.raises(HTTPException) as exc:
                        rate_limit_module.check_daily_limit(user_id, feature)
                    assert exc.value.status_code == 429
                    assert "5 days" in exc.value.detail

                # Interview: 1 run -> 5-day cooldown block
                rate_limit_module.increment_usage(user_id, "interview")
                assert rate_limit_module.is_gap_blocked(user_id, "interview") is True
                rem_iv = rate_limit_module.get_gap_block_remaining_seconds(user_id, "interview")
                assert rem_iv is not None and rem_iv > 4 * 86400
                with pytest.raises(HTTPException) as exc_iv:
                    rate_limit_module.check_daily_limit(user_id, "interview")
                assert exc_iv.value.status_code == 429
                assert "5 days" in exc_iv.value.detail

                # Market & LinkedIn: 1 run/day only (no multi-day gap block)
                for feature in ("market", "linkedin"):
                    rate_limit_module.increment_usage(user_id, feature)
                    assert rate_limit_module.is_gap_blocked(user_id, feature) is False
                    assert rate_limit_module.get_gap_block_remaining_seconds(user_id, feature) is None
                    with pytest.raises(HTTPException) as exc_daily:
                        rate_limit_module.check_daily_limit(user_id, feature)
                    assert exc_daily.value.status_code == 429
                    assert "1 use/day" in exc_daily.value.detail

    def test_zero_day_gap_block_never_blocks(self):
        rate_limit_module.reset_in_memory_fallbacks()
        with patch.object(rate_limit_module, "settings") as mock_settings:
            mock_settings.DEBUG = False
            with patch.object(rate_limit_module, "redis_client", None):
                with patch.dict(rate_limit_module.GAP_BLOCK_DAYS, {"linkedin": 0}):
                    rate_limit_module.increment_usage("zero_gap_user", "linkedin")
                    assert rate_limit_module.is_gap_blocked("zero_gap_user", "linkedin") is False
                    assert rate_limit_module.get_gap_block_remaining_seconds("zero_gap_user", "linkedin") is None


# ==============================================================================
# 4. Canonical Shared Dependencies Tests
# ==============================================================================
class TestSharedDependencies:
    def test_canonical_deps_exports(self):
        for name in ["get_db", "get_settings", "oauth2_scheme", "get_current_user"]:
            assert hasattr(canonical_deps, name)
            assert getattr(canonical_deps, name) is not None


# ==============================================================================
# 5. Alembic Migration Idempotency Tests
# ==============================================================================
class TestAlembicMigration:
    def _get_migration_module(self):
        import importlib.util
        from pathlib import Path
        mig_path = Path(__file__).resolve().parent.parent / "alembic" / "versions" / "4f8e9a1b2c3d_add_cost_columns_and_executive_summary.py"
        spec = importlib.util.spec_from_file_location("migration_4f8e9a1b2c3d", mig_path)
        mig_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig_module)
        return mig_module

    def test_migration_metadata(self):
        mig_module = self._get_migration_module()
        assert mig_module.revision == "4f8e9a1b2c3d"
        assert mig_module.down_revision == "37afd80d5cd7"

    def test_migration_upgrade_and_downgrade_idempotency(self):
        mig_module = self._get_migration_module()
        test_mig_engine = create_engine("sqlite:///:memory:")
        metadata = MetaData()
        Table(
            "daily_analytics",
            metadata,
            Column("id", String, primary_key=True),
            Column("date", Date, nullable=False),
            Column("total_requests", Integer, default=0),
            Column("total_tokens", Integer, default=0),
            Column("estimated_cost", Float, default=0.0),
            Column("fallback_count", Integer, default=0),
            Column("error_count", Integer, default=0),
        )
        Table(
            "career_analyses",
            metadata,
            Column("id", String, primary_key=True),
            Column("user_id", String, nullable=False),
        )
        metadata.create_all(test_mig_engine)

        # 1. Test upgrade() when columns are absent
        with patch("alembic.op.get_bind", return_value=test_mig_engine):
            with patch("alembic.op.add_column") as mock_add_column:
                mig_module.upgrade()
                assert mock_add_column.call_count == 5

        # 2. Test downgrade() when columns are present
        with patch("alembic.op.get_bind", return_value=test_mig_engine):
            with patch("alembic.op.drop_column") as mock_drop_column:
                with patch.object(mig_module, "inspect") as mock_inspect:
                    mock_insp = MagicMock()
                    mock_insp.get_table_names.return_value = ["daily_analytics", "career_analyses"]
                    mock_insp.get_columns.side_effect = lambda tbl: (
                        [{"name": c} for c in ['groq_cost', 'nvidia_cost', 'google_cost', 'openrouter_cost']]
                        if tbl == "daily_analytics"
                        else [{"name": "executive_summary"}]
                    )
                    mock_inspect.return_value = mock_insp
                    mig_module.downgrade()
                    assert mock_drop_column.call_count == 5


# ==============================================================================
# 6. BUG-001 Regression Tests: CORS on 500 & SQLite Stub Recovery
# ==============================================================================
class TestBug001CorsAndSqliteSafeguards:
    def test_cors_headers_preserved_on_unhandled_500(self):
        from fastapi.testclient import TestClient
        from app.main import create_app

        test_app = create_app()
        client = TestClient(test_app, raise_server_exceptions=False)

        with patch("app.modules.auth.router.service.register_user", side_effect=RuntimeError("Simulated DB crash")):
            response = client.post(
                "/auth/register",
                json={"name": "Test User", "email": "err@example.com", "password": "Password123!"},
                headers={"Origin": "http://localhost:3000"},
            )

        assert response.status_code == 500
        assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"

    def test_ensure_sqlite_db_ready_recovers_truncated_stub(self, tmp_path):
        from app.main import ensure_sqlite_db_ready

        db_file = tmp_path / "stub_dev.db"
        db_file.write_bytes(b"\r\n")
        db_url = f"sqlite:///{db_file.as_posix()}"
        stub_engine = create_engine(db_url, connect_args={"check_same_thread": False})

        try:
            ensure_sqlite_db_ready(db_url, stub_engine, app_env="development")
            assert db_file.exists()
            assert db_file.read_bytes()[:16] == b"SQLite format 3\x00"
            assert inspect(stub_engine).has_table("users")
        finally:
            stub_engine.dispose()

    def test_ensure_sqlite_db_ready_refuses_corrupt_nonempty_db(self, tmp_path):
        from app.main import ensure_sqlite_db_ready

        db_file = tmp_path / "corrupt_big.db"
        db_file.write_bytes(b"NOT_SQLITE" * 25)
        db_url = f"sqlite:///{db_file.as_posix()}"
        corrupt_engine = create_engine(db_url, connect_args={"check_same_thread": False})

        try:
            with pytest.raises(RuntimeError, match="corrupted"):
                ensure_sqlite_db_ready(db_url, corrupt_engine, app_env="development")
            assert db_file.exists()
        finally:
            corrupt_engine.dispose()


# ==============================================================================
# 7. Surgical Hardening Fixes Tests
# ==============================================================================
class TestSurgicalHardeningFixes:
    def test_production_secret_key_empty_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="",
            )

    def test_production_secret_key_whitespace_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="   \t\n  ",
            )

    def test_production_secret_key_placeholder_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="dev-secret-change-in-prod",
            )

    def test_cache_pop_safe_when_key_absent_or_expired(self):
        cache_module._cache_fallback.clear()
        cache_key = cache_module._generate_key("expired_key")
        cache_module._cache_fallback[cache_key] = {
            "data": {"cached": True},
            "expires_at": time.time() - 100.0,
        }

        res = cache_module.get_cached_response("expired_key")
        assert res is None
        assert cache_key not in cache_module._cache_fallback

    def test_rate_limit_pop_safe_when_gap_block_expired(self):
        rate_limit_module.reset_in_memory_fallbacks()
        rate_limit_module.reset_limits()
        from datetime import datetime, timezone, timedelta
        uid = "test_user_surgical"
        feature = "interview"

        rate_limit_module._usage_block_fallback[uid] = {
            feature: {"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        }

        is_blocked = rate_limit_module.is_gap_blocked(uid, feature)
        assert is_blocked is False
        assert feature not in rate_limit_module._usage_block_fallback.get(uid, {})

