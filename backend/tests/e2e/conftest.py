"""
E2E Test Configuration and Shared Fixtures.

Configures an isolated in-memory SQLite database, offline mock handlers for LLM
and Edge-TTS voice generation, and FastAPI TestClient fixtures.
"""
import os
import sys
from pathlib import Path
import uuid
import pytest
from unittest.mock import patch, MagicMock

# ── 1. Force Test Environment Configuration BEFORE app imports ─────────────────
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'
os.environ["REDIS_URL"] = ""
os.environ["SENTRY_DSN"] = ""
os.environ["SECRET_KEY"] = "test-secret-key-32-chars-long-e2e-testing-key-123"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["BYPASS_KEY_CHECK"] = "true"
os.environ["TESTING"] = "true"
os.environ["ENABLE_OBSERVABILITY"] = "false"
os.environ["GROQ_API_KEY"] = "mock-groq-key"
os.environ["OPENROUTER_API_KEY"] = "mock-openrouter-key"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

# In-memory SQLite engine with StaticPool keeps data alive across connections in memory
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Patch app.core.database and rag_engine BEFORE importing main/app
import app.core.database
app.core.database.engine = test_engine
app.core.database.SessionLocal = TestingSessionLocal

from app.core.resume.rag_service import rag_engine
rag_engine.auto_seed = MagicMock()

# Disable SlowAPI IP rate limiting in test suite to avoid false-positive 429s
from app.core.limiter import limiter
limiter.enabled = False

from app.main import app
from app.core.database import Base, get_db
from app.models.models import User, Resume, CareerRoadmap, MarketAnalysis, InterviewSession, ActivityLog
from app.core.config import settings

settings.SENTRY_DSN = ""
settings.OPENROUTER_API_KEY = ""
settings.GROQ_API_KEY = ""
settings.ADMIN_EMAIL = "admin@example.com"


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create all database tables on the in-memory engine once for the session."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(autouse=True)
def clean_db_session(monkeypatch):
    """
    Ensure every test runs with a clean database and reset in-memory fallbacks.
    """
    # Keep auto_seed mocked permanently in all test runs
    monkeypatch.setattr("app.core.resume.rag_service.rag_engine.auto_seed", MagicMock())
    monkeypatch.setattr("app.core.database.SessionLocal", TestingSessionLocal)
    monkeypatch.setattr("app.core.database.engine", test_engine)
    monkeypatch.setattr("app.core.rate_limit.redis_client", None)
    monkeypatch.setattr("app.core.rate_limit._usage_fallback", {})
    monkeypatch.setattr("app.core.rate_limit._usage_block_fallback", {})

    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    # Override get_db dependency in FastAPI
    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    # Reset circuit breaker
    from app.agents.registry import _reset_circuit_breaker, _CIRCUIT_BREAKER
    _reset_circuit_breaker()
    _CIRCUIT_BREAKER["disabled_until"] = 0.0

    yield session

    session.close()
    transaction.rollback()
    connection.close()
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def db(clean_db_session):
    return clean_db_session


@pytest.fixture
def client():
    """FastAPI TestClient with lifespan context."""
    return TestClient(app)


@pytest.fixture
def sample_pdf_bytes():
    """Minimal valid PDF bytes with text content."""
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n"
        b"2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n"
        b"3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n"
        b"/Contents 4 0 R\n/Resources <<>>\n>>\nendobj\n"
        b"4 0 obj\n<<\n/Length 44\n>>\nstream\n"
        b"BT\n/F1 12 Tf\n72 712 Td\n(Senior Software Engineer Resume) Tj\nET\n"
        b"endstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n"
        b"0000000010 00000 n \n0000000060 00000 n \n"
        b"0000000117 00000 n \n0000000215 00000 n \n"
        b"trailer\n<<\n/Size 5\n/Root 1 0 R\n>>\nstartxref\n310\n%%EOF"
    )


@pytest.fixture
def register_user(client):
    """Helper fixture to register a fresh user and return auth credentials."""
    def _create_user(name="Test Candidate", email=None, password="Password123!"):
        user_email = email or f"user-{uuid.uuid4().hex[:8]}@example.com"
        payload = {"name": name, "email": user_email, "password": password}
        response = client.post("/auth/register", json=payload)
        assert response.status_code == 200, f"Registration failed: {response.text}"
        data = response.json()
        return {
            "name": name,
            "email": user_email,
            "password": password,
            "access_token": data["access_token"],
            "refresh_token": data["refresh_token"],
            "headers": {"Authorization": f"Bearer {data['access_token']}"},
        }
    return _create_user


@pytest.fixture
def register_admin(client):
    """Helper fixture to register the admin user."""
    def _create_admin():
        admin_email = settings.ADMIN_EMAIL.strip().lower()
        payload = {"name": "System Admin", "email": admin_email, "password": "AdminPassword123!"}
        # If user already exists in DB, register might fail with 400, so handle login
        response = client.post("/auth/register", json=payload)
        if response.status_code == 400:
            response = client.post("/auth/login", json={"email": admin_email, "password": payload["password"]})
        assert response.status_code == 200, f"Admin auth failed: {response.text}"
        data = response.json()
        return {
            "name": "System Admin",
            "email": admin_email,
            "access_token": data["access_token"],
            "refresh_token": data["refresh_token"],
            "headers": {"Authorization": f"Bearer {data['access_token']}"},
        }
    return _create_admin


@pytest.fixture
def mock_voice_engine(monkeypatch):
    """Mock offline voice generation for Edge-TTS."""
    fake_audio_base64 = "UklGRi4AAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA="
    async def _mock_generate_audio(text, voice="en-US-AndrewNeural"):
        return {"audio": fake_audio_base64, "voice": voice, "format": "mp3"}

    monkeypatch.setattr("app.core.voice.voice_engine.generate_audio_base64", _mock_generate_audio)
    return _mock_generate_audio
