# ADR-003: Neon PostgreSQL & Upstash Redis with Local Fallbacks

| Field | Value |
| :--- | :--- |
| **Status** | Accepted |
| **Date** | 2026-12-06 |
| **Primary Files** | [`config.py`](../../backend/app/core/config.py), [`rate_limit.py`](../../backend/app/core/rate_limit.py), [`cache.py`](../../backend/app/core/cache.py), [`limiter.py`](../../backend/app/core/limiter.py) |

## Context
The platform runs across three distinct environments: local laptops (zero-setup onboarding), automated CI (`pytest` on SQLite + `postgres:16` migration checks), and Render Free tier (ephemeral containers that restart on deploy/inactivity). Storing user records, AI caches, or multi-day rate limits in container memory or local SQLite files loses state in production.

## Decision
1. **Database (`Neon PostgreSQL` + `SQLite` dev):** Use SQLAlchemy 2.0 + Alembic with Neon PostgreSQL in production (`sslmode=require`) and SQLite locally (`dev.db` / `:memory:`). `Settings.validate_and_normalize` enforces non-SQLite `DATABASE_URL` and non-placeholder `SECRET_KEY` whenever `APP_ENV=production`.
2. **Distributed State (`Upstash Redis`):** Store SlowAPI IP limits (`limiter.py`), per-user `DAILY_LIMIT_*` / `GAP_BLOCK_DAYS_*` locks (`rate_limit.py`), and 7-day SHA-256 AI response caches (`cache.py`) in TLS Upstash Redis (`rediss://...`).
3. **Zero-Config Local/Test Fallback:** When `REDIS_URL` is unset/unreachable or `DEBUG=True`, `limiter.py` (`memory://`), `rate_limit.py`, and `cache.py` degrade cleanly to process-local in-memory structures.

## Alternatives Considered

| Alternative | Pros | Cons | Outcome |
| :--- | :--- | :--- | :--- |
| **SQLite in Production** | No external DB | Ephemeral container disk wipes data; poor concurrent async write handling | **Rejected** |
| **PostgreSQL for Rate Limits & Caching** | Single stateful service | Adds DB query latency to every API call and consumes Neon compute time for TTL keys | **Rejected** |

## Consequences
* **Positive:** User history, 7-day AI caches, and 5-day quota blocks survive Render deploys; local setup requires zero Docker/DB installation; GitHub Actions CI catches Postgres migration issues before merge.
* **Negative / Trade-offs:** Schema updates must be authored as PostgreSQL-compatible Alembic revisions (`4f8e9a1b2c3d` and `5a9c3e2d1f0a` use `sqlalchemy.inspect()` for idempotency).
