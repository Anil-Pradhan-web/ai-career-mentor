"""
Production readiness tests covering Alembic schema completeness and production Settings guards.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import Settings
from app.core.database import Base
from app.core.limiter import resolve_rate_limit_storage_uri
from app.models import models  # noqa: F401 - register all ORM tables on Base.metadata


def test_alembic_upgrade_head_creates_all_orm_tables(tmp_path, monkeypatch):
    """Fresh DB migrated via Alembic must contain every SQLAlchemy ORM table."""
    db_file = tmp_path / "fresh_prod.db"
    fresh_url = f"sqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    monkeypatch.setattr("app.core.config.settings.DATABASE_URL", fresh_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(fresh_url)
    try:
        migrated_inspector = inspect(engine)
        migrated_tables = set(migrated_inspector.get_table_names())
        expected_composite_indexes = {
            "resumes": "ix_resumes_user_uploaded",
            "career_roadmaps": "ix_roadmaps_user_created",
            "market_analyses": "ix_market_user_created",
            "interview_sessions": "ix_interview_user_created",
            "activity_logs": "ix_activity_user_created",
        }
        actual_indexes = {
            table: {idx["name"] for idx in migrated_inspector.get_indexes(table)}
            for table in expected_composite_indexes
            if table in migrated_tables
        }
    finally:
        engine.dispose()

    expected_orm_tables = set(Base.metadata.tables.keys())
    missing = expected_orm_tables - migrated_tables
    assert not missing, f"Alembic upgrade head missed ORM tables: {missing}"

    for table, expected_idx in expected_composite_indexes.items():
        assert expected_idx in actual_indexes.get(table, set()), (
            f"Missing composite index {expected_idx} on {table}"
        )


def test_production_settings_validation_and_postgres_normalization():
    """Production mode enforces PostgreSQL, non-default SECRET_KEY, and normalizes postgres:// URLs."""
    with pytest.raises(ValueError, match="SQLite cannot be used in production"):
        Settings(
            APP_ENV="production",
            DATABASE_URL="sqlite:///./dev.db",
            SECRET_KEY="a" * 64,
            _env_file=None,
        )

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            APP_ENV="production",
            DATABASE_URL="postgresql://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require",
            SECRET_KEY="dev-secret-change-in-prod",
            _env_file=None,
        )

    valid = Settings(
        APP_ENV="production",
        DATABASE_URL="postgres://user:pass@ep-pooler.aws.neon.tech/neondb?sslmode=require",
        SECRET_KEY="b" * 64,
        _env_file=None,
    )
    assert valid.DEBUG is False
    assert valid.DATABASE_URL.startswith("postgresql://")


def test_limiter_storage_resolution_uses_settings_and_falls_back_cleanly():
    """SlowAPI resolver uses settings.REDIS_URL and degrades cleanly to memory:// when unreachable."""
    dev_cfg = SimpleNamespace(DEBUG=True, APP_ENV="development", REDIS_URL="rediss://default:tok@localhost:6379")
    assert resolve_rate_limit_storage_uri(dev_cfg) == "memory://"

    empty_cfg = SimpleNamespace(DEBUG=False, APP_ENV="production", REDIS_URL="")
    assert resolve_rate_limit_storage_uri(empty_cfg) == "memory://"

    unreachable_cfg = SimpleNamespace(
        DEBUG=False,
        APP_ENV="production",
        REDIS_URL="redis://127.0.0.1:63999/0",
    )
    assert resolve_rate_limit_storage_uri(unreachable_cfg) == "memory://"
