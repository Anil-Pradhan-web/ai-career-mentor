import os
from functools import lru_cache
from pathlib import Path
from typing import Optional, Union, List, Any
from dotenv import load_dotenv
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load environment variables if available
load_dotenv()
_backend_env = Path(__file__).resolve().parent.parent.parent / ".env"
if _backend_env.exists():
    load_dotenv(_backend_env)

# Render Secret Files mount path support
_render_secret_env = Path("/etc/secrets/.env")
if _render_secret_env.exists():
    load_dotenv(_render_secret_env)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "/etc/secrets/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM Provider Configuration ──────────────────────────────────────────
    LLM_PROVIDER: str = "groq"
    LLM_PROVIDERS_ORDER: Union[list[str], str] = ["groq", "google"]

    # ── GROQ (High-speed streaming & primary reasoning) ──────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b"

    # ── Google Gemini (Failover Inference & Remote Embeddings) ───────────────
    GOOGLE_API_KEY: str = ""
    GOOGLE_MODEL: str = "gemini-2.5-flash,gemini-2.5-flash-lite"
    GOOGLE_EMBEDDING_MODEL: str = "gemini-embedding-001"
    GOOGLE_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./dev.db"

    # ── Auth ─────────────────────────────────────────────────────────────────
    SECRET_KEY: str = "dev-secret-change-in-prod"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    GOOGLE_CLIENT_ID: str = ""

    # ── Search Engines ───────────────────────────────────────────────────────
    SERPER_API_KEY: str = ""
    TAVILY_API_KEY: str = ""
    BING_SEARCH_API_KEY: str = ""

    # ── App ──────────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    DEBUG: Optional[bool] = None

    # ── Observability & RBAC ──────────────────────────────────────────────────
    ADMIN_EMAIL: str = "anilpradhan9644@gmail.com"
    SENTRY_DSN: str = ""
    SENTRY_TRACES_SAMPLE_RATE: float = 0.2
    SENTRY_PROFILES_SAMPLE_RATE: float = 0.1
    PROMETHEUS_METRICS_TOKEN: str = ""
    ENABLE_OBSERVABILITY: bool = True
    CORS_ORIGINS: Union[list[str], str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "https://ai-career-mentor.vercel.app",
        "https://ai-career-mentor-anil.vercel.app",
    ]

    # ── Redis / Upstash ──────────────────────────────────────────────────────
    REDIS_URL: str = ""

    # ── Daily Limits ─────────────────────────────────────────────────────────
    DAILY_LIMIT_INTERVIEW: int = 1
    DAILY_LIMIT_RESUME: int = 1
    DAILY_LIMIT_ROADMAP: int = 1
    DAILY_LIMIT_LINKEDIN: int = 1
    DAILY_LIMIT_MARKET: int = 1

    # ── Gap Block Days ───────────────────────────────────────────────────────
    GAP_BLOCK_DAYS_INTERVIEW: int = 7
    GAP_BLOCK_DAYS_ROADMAP: int = 5
    GAP_BLOCK_DAYS_RESUME: int = 5
    GAP_BLOCK_DAYS_LINKEDIN: int = 0

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def resolve_secret_key(cls, v: Optional[str]) -> str:
        if v:
            return v
        return os.getenv("JWT_SECRET", "dev-secret-change-in-prod")

    @field_validator("CORS_ORIGINS", mode="after")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, list[str]]) -> list[str]:
        if isinstance(v, str):
            if not v.strip():
                return []
            if v.strip().startswith("["):
                try:
                    import json
                    parsed = json.loads(v)
                    if isinstance(parsed, list):
                        return [str(o).strip() for o in parsed if str(o).strip() and str(o).strip() != "*"]
                except Exception:
                    pass
            return [origin.strip() for origin in v.split(",") if origin.strip() and origin.strip() != "*"]
        elif isinstance(v, list):
            return [str(o).strip() for o in v if str(o).strip() and str(o).strip() != "*"]
        return []

    @field_validator("LLM_PROVIDERS_ORDER", mode="after")
    @classmethod
    def parse_llm_providers_order(cls, v: Union[str, list[str]]) -> list[str]:
        def _norm(item: str) -> str:
            cleaned = item.strip().lower()
            return "google" if cleaned == "gemini" else cleaned

        if isinstance(v, str):
            if not v.strip():
                return ["groq", "google"]
            if v.strip().startswith("["):
                try:
                    import json
                    parsed = json.loads(v)
                    if isinstance(parsed, list):
                        return [_norm(str(p)) for p in parsed if str(p).strip()]
                except Exception:
                    pass
            return [_norm(p) for p in v.split(",") if p.strip()]
        elif isinstance(v, list):
            return [_norm(str(p)) for p in v if str(p).strip()]
        return ["groq", "google"]

    @model_validator(mode="after")
    def validate_and_normalize(self) -> "Settings":
        if self.DEBUG is None:
            self.DEBUG = (self.APP_ENV == "development")

        # Normalize PostgreSQL URL schema (Render/Neon/Heroku compatibility)
        if self.DATABASE_URL.startswith("postgres://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgres://", "postgresql://", 1)

        # Resolve relative SQLite URL to absolute project root directory
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_file = self.DATABASE_URL.split("sqlite:///")[1]
            if db_file.startswith("./") or db_file.startswith(".\\"):
                db_file = db_file[2:]

            if db_file != ":memory:" and not db_file.startswith(":memory:") and not os.path.isabs(db_file):
                config_path = Path(os.path.abspath(__file__))
                root_dir = config_path.parent.parent.parent.parent
                abs_db_path = (root_dir / db_file).resolve().as_posix()
                self.DATABASE_URL = f"sqlite:///{abs_db_path}"

        if self.APP_ENV == "production":
            if self.DATABASE_URL.startswith("sqlite"):
                raise ValueError("CRITICAL: SQLite cannot be used in production! Please set a valid PostgreSQL DATABASE_URL.")
            if not self.SECRET_KEY or not self.SECRET_KEY.strip() or self.SECRET_KEY == "dev-secret-change-in-prod":
                raise ValueError("CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production! (CRITICAL: SECRET_KEY is still the default placeholder)")

        return self

    def get_llm_config(self, provider: Optional[str] = None) -> dict:
        """
        Returns technical parameters for LLM providers (Groq, Google Gemini).
        If provider is None, uses the default from LLM_PROVIDER env.
        """
        active_provider = (provider or self.LLM_PROVIDER or "groq").strip().lower()
        if active_provider == "gemini":
            active_provider = "google"

        primary_google_model = self.GOOGLE_MODEL.split(",")[0].strip() if self.GOOGLE_MODEL else ""
        primary_groq_model = self.GROQ_MODEL.split(",")[0].strip() if self.GROQ_MODEL else ""

        if active_provider == "google":
            return {
                "config_list": [{
                    "model": primary_google_model,
                    "api_key": self.GOOGLE_API_KEY,
                    "base_url": self.GOOGLE_BASE_URL,
                    "api_type": "openai",
                    "price": [0.000075, 0.0003],
                }],
                "temperature": 0.7,
                "timeout": 120,
                "max_tokens": 4096,
                "cache_seed": None,
            }

        elif active_provider == "groq":
            return {
                "config_list": [{
                    "model": primary_groq_model,
                    "api_key": self.GROQ_API_KEY,
                    "base_url": "https://api.groq.com/openai/v1",
                    "api_type": "openai",
                    "price": [0.00059, 0.00079],
                }],
                "temperature": 0.8,
                "timeout": 120,
                "max_tokens": 4096,
                "cache_seed": None,
            }

        else:
            default_key = self.GROQ_API_KEY or self.GOOGLE_API_KEY
            default_base = "https://api.groq.com/openai/v1" if self.GROQ_API_KEY else self.GOOGLE_BASE_URL
            default_model = primary_groq_model if self.GROQ_API_KEY else primary_google_model
            return {
                "config_list": [{
                    "model": default_model,
                    "api_key": default_key,
                    "base_url": default_base,
                    "api_type": "openai",
                    "price": [0.0, 0.0],
                }],
                "temperature": 0.7,
                "timeout": 120,
                "max_tokens": 4096,
                "cache_seed": None,
            }

    @property
    def llm_config(self) -> dict:
        """Default AutoGen-compatible LLM config."""
        return self.get_llm_config()

    @property
    def is_configured(self) -> bool:
        """Returns True if at least one LLM provider API key is set."""
        return bool(self.GROQ_API_KEY or self.GOOGLE_API_KEY)

    @property
    def active_model(self) -> str:
        """Returns the currently active primary model name for logging."""
        raw = self.GOOGLE_MODEL if self.LLM_PROVIDER in ("google", "gemini") else self.GROQ_MODEL
        return raw.split(",")[0].strip() if raw else ""


@lru_cache()
def get_settings() -> Settings:
    return Settings()


# Backwards-compatible settings object
settings: Settings = get_settings()
