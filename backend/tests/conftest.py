import os
import sys
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

# 1. Enforce test environment variables BEFORE importing application modules
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-12345-very-secure-test-environment"
os.environ["DEBUG"] = "false"
os.environ["REDIS_URL"] = ""

# 2. Ensure backend root is in sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.core.config import get_settings
get_settings.cache_clear()

from app.core import database
from app.core.database import Base
from app.models import models  # noqa: F401 - register models

# Configure isolated in-memory SQLite with StaticPool so all connections share the same memory instance
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
database.engine = test_engine
database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create all database schema tables in the in-memory database."""
    Base.metadata.create_all(bind=database.engine)
    yield


@pytest.fixture
def db_session():
    """Yield an isolated DB session that rolls back after each test."""
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
