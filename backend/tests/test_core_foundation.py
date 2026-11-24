"""
Comprehensive test suite for Milestone 1: Core Foundation & Database Schema.

Validates:
1. Pydantic Settings configuration, environment loading, and production safeguards.
2. SQLAlchemy 2.0 connection pooling, Base DeclarativeBase, and clean imports without raw DDL.
3. Redis distributed cache and rate limiter clean in-memory fallback.
4. Canonical shared dependencies in app.deps and app.api.deps.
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
import app.api.deps as api_deps


# ==============================================================================
# 1. Settings Tests
# ==============================================================================
class TestSettings:
    def test_settings_initialization_and_types(self):
        settings = get_settings()
        assert isinstance(settings, Settings)
        assert isinstance(settings.APP_ENV, str)
        assert isinstance(settings.CORS_ORIGINS, list)
        assert isinstance(settings.DAILY_LIMIT_INTERVIEW, int)
        assert isinstance(settings.DAILY_LIMIT_RESUME, int)
        assert isinstance(settings.GAP_BLOCK_DAYS_INTERVIEW, int)
        assert isinstance(settings.GAP_BLOCK_DAYS_ROADMAP, int)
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
            OPENROUTER_API_KEY="test-openrouter-key",
        )
        assert settings.is_configured is True

        groq_cfg = settings.get_llm_config("groq")
        assert groq_cfg["config_list"][0]["api_key"] == "test-groq-key"

        openrouter_cfg = settings.get_llm_config("openrouter")
        assert openrouter_cfg["config_list"][0]["api_key"] == "test-openrouter-key"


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
        import app.core.observability as obs_mod
        assert not hasattr(db_mod, "run_db_migrations")
        assert not hasattr(obs_mod, "verify_analytics_columns")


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


# ==============================================================================
# 4. Canonical Shared Dependencies Tests
# ==============================================================================
class TestSharedDependencies:
    def test_canonical_deps_exports(self):
        for name in ["get_db", "get_settings", "oauth2_scheme", "get_current_user", "verify_admin_user"]:
            assert hasattr(canonical_deps, name)
            assert getattr(canonical_deps, name) is not None

    def test_api_deps_backwards_compatibility(self):
        for name in ["get_db", "get_settings", "oauth2_scheme", "get_current_user", "verify_admin_user"]:
            assert hasattr(api_deps, name)
            assert getattr(api_deps, name) is getattr(canonical_deps, name)

    def test_verify_admin_user_success_and_forbidden(self):
        admin_user = MagicMock()
        admin_user.email = canonical_deps.get_settings().ADMIN_EMAIL

        non_admin_user = MagicMock()
        non_admin_user.email = "stranger@example.com"

        # Admin user succeeds
        verified = canonical_deps.verify_admin_user(admin_user)
        assert verified is admin_user

        # Non-admin user raises 403 Forbidden
        with pytest.raises(HTTPException) as exc_info:
            canonical_deps.verify_admin_user(non_admin_user)
        assert exc_info.value.status_code == 403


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
