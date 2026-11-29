# Copyright (c) 2026 Anil Pradhan. All rights reserved.
import datetime
import os
import time
import traceback
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.career import router as career_router
from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.core.observability import init_sentry, track_error
from app.deps import get_current_user, verify_admin_user
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.interview.router import router as interview_router
from app.modules.linkedin.router import router as linkedin_router
from app.modules.market.router import router as market_router
from app.modules.resume.router import router as resume_router
from app.modules.roadmap.router import router as roadmap_router
from app.modules.user.router import router as user_router

SQLITE_MAGIC_HEADER = b"SQLite format 3\x00"


def ensure_sqlite_db_ready(database_url: str, db_engine, app_env: str = "development") -> None:
    """Verify local SQLite file validity (recovering empty/stub files in dev) and initialize tables."""
    from app.models.models import Base

    url = make_url(database_url)
    db_file = url.database
    if db_file and db_file != ":memory:":
        db_path = Path(db_file)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        if db_path.exists():
            size = db_path.stat().st_size
            with db_path.open("rb") as f:
                header = f.read(16)
            if header != SQLITE_MAGIC_HEADER:
                if size < 100 and app_env in ("development", "test"):
                    logger.warning(f"Removing invalid {size}-byte SQLite stub at {db_path} before initialization.")
                    db_engine.dispose()
                    db_path.unlink()
                else:
                    raise RuntimeError(
                        f"SQLite file at {db_path} ({size} bytes) is corrupted (invalid header). "
                        "Back up and remove or replace the file before starting the server."
                    )

    Base.metadata.create_all(bind=db_engine)
    with db_engine.connect() as conn:
        conn.execute(text("SELECT 1"))


# ── Lifespan (startup/shutdown) ───────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_sentry()
    logger.info("=" * 50)
    logger.info("🚀 AI Career Mentor API starting...")
    logger.info(f"   Groq Model       : {settings.GROQ_MODEL}")
    logger.info(f"   Google Model     : {settings.GOOGLE_MODEL}")
    logger.info(f"   Database         : {settings.DATABASE_URL}")
    logger.info(f"   API Keys         : {'✅ Configured' if settings.is_configured else '❌ MISSING — check .env!'}")
    logger.info(f"   Docs             : http://localhost:8000/docs")
    logger.info("=" * 50)

    if not settings.is_configured:
        if os.getenv("CI") == "true" or os.getenv("TESTING") == "true" or os.getenv("BYPASS_KEY_CHECK") == "true":
            logger.warning("⚠️ Warning: Required LLM API Keys are missing, but continuing startup because CI/Testing/Bypass mode is enabled.")
        else:
            logger.error("❌ CRITICAL: One or more required LLM API Keys are missing or invalid!")
            raise ValueError("Missing required LLM API Keys for hybrid multi-provider features.")

    # Auto-initialize SQLite tables for local development
    if settings.DATABASE_URL.startswith("sqlite"):
        try:
            from app.core.database import engine
            ensure_sqlite_db_ready(settings.DATABASE_URL, engine, app_env=settings.APP_ENV)
            logger.info("✅ SQLite tables verified/created for local development.")
        except Exception as e:
            logger.error(f"Failed to auto-create SQLite tables: {e}")
            raise

    yield
    logger.info("🛑 AI Career Mentor API shutting down.")


openapi_tags = [
    {"name": "Auth",                 "description": "Authentication and user management."},
    {"name": "Resume",               "description": "AI-powered resume parsing and skill gap analysis."},
    {"name": "Roadmap",              "description": "Week-by-week career learning plans."},
    {"name": "Market",               "description": "Real-time job market research."},
    {"name": "Career Full Analysis", "description": "Parallel multi-agent pipeline via LangGraph."},
    {"name": "Interview",            "description": "Mock interview session management."},
    {"name": "LinkedIn",             "description": "LinkedIn profile optimization."},
    {"name": "User",                 "description": "User profile and dashboard stats."},
    {"name": "Observability",        "description": "Admin metrics and system monitoring."},
    {"name": "Health",               "description": "System health and configuration endpoints."},
]


def verify_prometheus_access(request: Request, db: Session = Depends(get_db)):
    """
    Authorizes Prometheus metric scraping:
    1. If PROMETHEUS_METRICS_TOKEN is set and matches Bearer or X-Prometheus-Token header, allow.
    2. Otherwise, requires standard admin JWT authorization.
    """
    token_config = settings.PROMETHEUS_METRICS_TOKEN.strip()
    auth_header = request.headers.get("authorization", "")
    custom_header = request.headers.get("x-prometheus-token", "")

    if token_config:
        if auth_header.startswith("Bearer "):
            bearer = auth_header[7:].strip()
            if bearer == token_config:
                return "scraper"
        if custom_header == token_config:
            return "scraper"

    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header[7:].strip()
    user = get_current_user(token=token, db=db)
    return verify_admin_user(user)


def create_app() -> FastAPI:
    """FastAPI Application Factory for AI Career Mentor."""
    import app.models.models  # noqa: F401 - ensure all ORM mappers are registered

    app = FastAPI(
        title="AI Career Mentor API",
        description="Multi-agent career coaching backend — LangGraph + Groq/Google Gemini.",
        version="1.0.0",
        lifespan=lifespan,
        openapi_tags=openapi_tags,
    )

    # ── Standardized Exception Handlers ───────────────────────────────────────
    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return _rate_limit_exceeded_handler(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": exc.errors()},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        headers = getattr(exc, "headers", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.error(f"✗ Unhandled Exception at {request.url.path} — {str(exc)}\n{traceback.format_exc()}")
        track_error(
            str(exc),
            traceback.format_exc(),
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred. Please try again later."},
        )

    # ── Logging Middleware ────────────────────────────────────────────────────
    # Registered before SlowAPI and CORSMiddleware (Starlette applies middlewares LIFO),
    # so CORS remains outermost and attaches headers even on 429/500 responses.
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)
        start_time = time.time()
        origin = request.headers.get("origin", "No Origin")
        logger.info(f"→ {request.method} {request.url.path} | Origin: {origin}")
        try:
            response = await call_next(request)
            logger.info(f"← {response.status_code} {request.url.path} ({time.time() - start_time:.3f}s)")
            return response
        except HTTPException as http_exc:
            logger.warning(f"← {http_exc.status_code} {request.url.path} ({time.time() - start_time:.3f}s) — {http_exc.detail}")
            return JSONResponse(
                status_code=http_exc.status_code,
                content={"detail": http_exc.detail},
                headers=getattr(http_exc, "headers", None),
            )
        except Exception as exc:
            logger.error(f"✗ {request.url.path} — {str(exc)}\n{traceback.format_exc()}")
            track_error(
                str(exc),
                traceback.format_exc(),
                exc_info=exc,
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "An internal server error occurred. Please try again later."},
            )

    # ── Rate Limiter Middleware ───────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    # ── CORS (Outermost middleware so error/rate-limit responses include CORS headers) ──
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1):\d+",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Centralized Router Registration (app.modules.*) ───────────────────────
    protected_dep = [Depends(get_current_user)]

    app.include_router(auth_router,      prefix="/auth",      tags=["Auth"])
    app.include_router(resume_router,    prefix="/resume",    tags=["Resume"],               dependencies=protected_dep)
    app.include_router(roadmap_router,   prefix="/roadmap",   tags=["Roadmap"],              dependencies=protected_dep)
    app.include_router(market_router,    prefix="/market",    tags=["Market"],               dependencies=protected_dep)
    app.include_router(career_router,    prefix="/career",    tags=["Career Full Analysis"], dependencies=protected_dep)
    app.include_router(linkedin_router,  prefix="/linkedin",  tags=["LinkedIn"],             dependencies=protected_dep)
    app.include_router(user_router,      prefix="/user",      tags=["User"],                 dependencies=protected_dep)
    app.include_router(interview_router, prefix="/interview", tags=["Interview"])
    app.include_router(admin_router,     prefix="/admin",     tags=["Observability"])

    # ── Prometheus Instrumentation ────────────────────────────────────────────
    if settings.ENABLE_OBSERVABILITY:
        Instrumentator().instrument(app).expose(
            app,
            endpoint="/admin/prometheus-metrics",
            dependencies=[Depends(verify_prometheus_access)],
            tags=["Health"],
        )

    # ── Health & Diagnostics ──────────────────────────────────────────────────
    @app.get("/health", tags=["Health"])
    async def health(request: Request, db: Session = Depends(get_db)):
        from app.core.rate_limit import redis_client

        t0 = time.time()
        db_status = "connected"
        db_latency_ms = 0.0
        try:
            db.execute(text("SELECT 1"))
            db_latency_ms = round((time.time() - t0) * 1000, 2)
        except Exception as e:
            logger.error(f"Health Check DB failed: {e}")
            db_status = "disconnected"

        redis_status = "disabled"
        if redis_client:
            try:
                redis_client.ping()
                redis_status = "connected"
            except Exception as e:
                logger.warning(f"Health Check Redis ping failed: {e}")
                redis_status = "degraded"
        else:
            redis_status = "in-memory-fallback"

        llm_configured = settings.is_configured
        sentry_status = "active" if bool(settings.SENTRY_DSN) else "disabled"

        is_healthy = db_status == "connected"
        status_text = "ok" if is_healthy else "unhealthy"
        status_code = 200 if is_healthy else 503

        payload = {
            "status": status_text,
            "service": "AI Career Mentor API",
            "version": "1.0.0",
            "provider": settings.LLM_PROVIDER,
            "model": settings.active_model,
            "database": {
                "status": db_status,
                "latency_ms": db_latency_ms,
            },
            "cache_redis": {
                "status": redis_status,
            },
            "llm_service": {
                "configured": llm_configured,
                "primary_provider": settings.LLM_PROVIDER,
                "active_model": settings.active_model,
            },
            "sentry": {
                "status": sentry_status,
                "environment": settings.APP_ENV,
            },
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }

        if not is_healthy:
            return JSONResponse(status_code=status_code, content=payload)
        return payload

    @app.get("/ping", tags=["Health"])
    async def ping():
        """Lightweight keep-alive for Render free tier cron."""
        return {"pong": True}

    @app.get("/", tags=["Health"])
    async def root():
        return {"message": "Welcome to AI Career Mentor API 🚀", "docs": "/docs", "health": "/health"}

    return app


# Canonical module-level application instance for ASGI servers (Uvicorn)
app = create_app()
