# ADR-003: Neon PostgreSQL & Upstash Redis with Local Fallbacks

## Status
Accepted

## Date
2026-12-06

## Context
The application must run cleanly in three distinct environments:
1. **Local developer laptops** with zero infrastructure setup (`sqlite:///./dev.db`).
2. **Ephemeral CI pipelines** (in-memory SQLite for 193 unit/E2E tests + real `postgres:16` service container for Alembic migration parity).
3. **Production on Render Free tier** (`ai-career-mentor-anil`), where local container filesystems are ephemeral and workers restart/sleep, making in-memory state unsafe for user data or rate limiting.

## Decision
* **Primary Database:** Use **SQLAlchemy 2.0 + Alembic** targeting **Neon PostgreSQL** in production (`DATABASE_URL=postgresql://...sslmode=require`) and **SQLite** locally (`backend/app/core/config.py`). Enforce production startup guards when `APP_ENV=production`: `Settings.validate_and_normalize` raises `ValueError` on SQLite URLs or default placeholder `SECRET_KEY`, and normalizes `postgres://` to `postgresql://`.
* **Cache & Rate Limiting:** Use **Upstash Redis** (`REDIS_URL=rediss://...`) for:
  1. **SlowAPI IP rate limits** (`backend/app/core/limiter.py`, resolving real client IP from `cf-connecting-ip` / `x-forwarded-for`).
  2. **Per-user daily quotas & 5-day gap blocks** (`backend/app/core/rate_limit.py`: `usage:{uid}:{feature}:{date}` and `usage_block:{uid}:{feature}`).
  3. **7-day AI response cache** (`backend/app/core/cache.py`: `ai_cache:{prefix}:{sha256}`).
* **Graceful Degradation:** When `REDIS_URL` is unset/unreachable or `DEBUG=True`, both `limiter.py` (`memory://`) and `rate_limit.py`/`cache.py` (in-memory dictionaries) fall back automatically without crashing startup.

## Alternatives Considered

### SQLite in Production on Persistent Disk
* **Pros:** No external DB needed.
* **Cons:** Render free tier has no persistent disk across deploys, and SQLite write locks hinder concurrent async WebSocket updates.
* **Rejected:** Explicitly blocked by `Settings.validate_and_normalize` in production.

### PostgreSQL-Only Rate Limiting & Caching
* **Pros:** One fewer managed service (`Upstash`).
* **Cons:** Adds database round-trips on every request for transient TTL counters (`7-day` cache, `15/min` auth throttling, `5-day` TTL blocks) and burns Neon active compute hours.
* **Rejected:** Redis TTL keys fit rate-limiting and caching natively.

## Consequences
* **Positive:** Production restarts preserve both database history and rate-limit blocks; developers can onboard locally without installing Postgres or Redis; CI validates real PostgreSQL migrations in `backend-postgres-migrations`.
* **Negative / Trade-offs:** Schema changes require creating and running Alembic migrations (`alembic upgrade head`) and avoiding SQLite-only DDL assumptions (`5a9c3e2d1f0a` and `4f8e9a1b2c3d` use SQLAlchemy `inspect()` guards for idempotent PostgreSQL upgrades).
