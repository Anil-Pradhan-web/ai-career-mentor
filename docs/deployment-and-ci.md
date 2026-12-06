# Deployment, Environment & CI/CD

## 1. Production Infrastructure Topology

| Layer | Platform | Key Details |
| :--- | :--- | :--- |
| **Frontend** | Vercel | Builds `frontend/` (`tsc && vite build` → `dist/`). Uses [`frontend/vercel.json`](../frontend/vercel.json) for SPA history fallback rewrites (`/(.*) → /index.html`) and security headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`). |
| **Backend** | Render Web Service | Runs FastAPI + Uvicorn from `backend/` (`APP_ENV=production`). |
| **Database** | Neon PostgreSQL | Managed PostgreSQL with SSL (`sslmode=require`); schema managed via Alembic migrations. |
| **Cache & Quotas** | Upstash Redis | TLS Redis (`rediss://...`) storing SlowAPI IP counters, `usage:*` daily limits, `usage_block:*` 5-day gap blocks, and 7-day `ai_cache:*` entries. |
| **Keep-Alive Cron** | cron-job.org | Pings `GET https://ai-career-mentor-anil.onrender.com/ping` every 10 minutes to reduce Render free-tier cold starts. |

---

## 2. Environment Variables

Templates are committed as [`backend/.env.example`](../backend/.env.example) and [`frontend/.env.example`](../frontend/.env.example). Never commit `.env` or `.env.production` files with real credentials.

### Backend (`backend/app/core/config.py`)
`Settings` loads `.env`, `backend/.env`, and Render Secret Files at `/etc/secrets/.env`.

| Variable | Required in Prod | Default / Example | Purpose |
| :--- | :---: | :--- | :--- |
| `APP_ENV` | Yes | `production` | Enables strict PostgreSQL + `SECRET_KEY` startup validation. |
| `DATABASE_URL` | Yes | `postgresql://...sslmode=require` | Neon Postgres URL (`postgres://` is auto-normalized to `postgresql://`). SQLite raises `ValueError` when `APP_ENV=production`. |
| `SECRET_KEY` | Yes | 64-char hex string | HS256 JWT signing key (`JWT_SECRET` fallback supported). Default placeholder raises `ValueError` in production. |
| `CORS_ORIGINS` | Recommended | CSV or JSON array | Allowed browser origins (e.g. `https://ai-career-mentor-anil.vercel.app`). |
| `GROQ_API_KEY` | Yes* | `gsk_...` | Primary Groq inference key (*at least one of `GROQ_API_KEY` or `GOOGLE_API_KEY` is required unless `CI=true` / `TESTING=true`). |
| `GROQ_MODEL` | No | `openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b` | Ordered candidate pool rotated on `429`/`404`. |
| `GOOGLE_API_KEY` | Recommended | `AIza...` | Automatic Gemini failover inference key. |
| `GOOGLE_MODEL` | No | `gemini-2.5-flash,gemini-2.5-flash-lite` | Ordered Gemini fallback pool. |
| `GOOGLE_CLIENT_ID` | For Google login | `*.apps.googleusercontent.com` | Verified by `/auth/google` (also configure Authorized JS Origins in Google Cloud Console). |
| `REDIS_URL` | Recommended | `rediss://default:...@upstash.io:6379` | Enables distributed rate limits + cache across workers; degrades cleanly to in-memory if unreachable. |
| `TAVILY_API_KEY` | For Market | `tvly-...` | Live search source for `/market/trends`. |
| `DAILY_LIMIT_*` / `GAP_BLOCK_DAYS_*` | No | `1` / `5` (`linkedin`: `0`) | Override per-user daily limits and multi-day cooldowns. |

Optional per-agent overrides supported via `LLMConfigManager`: `AGENT_<NAME>_PROVIDER`, `AGENT_<NAME>_MODEL`, `AGENT_<NAME>_TEMPERATURE`.

### Frontend (`frontend/vite.config.ts`)
| Variable | Purpose |
| :--- | :--- |
| `VITE_API_URL` | Backend REST base URL (falls back to `NEXT_PUBLIC_API_URL` or `http://localhost:8000`) |
| `VITE_WS_URL` | Backend WebSocket base URL (falls back to `NEXT_PUBLIC_WS_URL`) |
| `VITE_GOOGLE_CLIENT_ID` | Google OAuth Web Client ID |

---

## 3. Database Migrations (Alembic)

Migrations live in `backend/alembic/versions/` and must be run against production/staging PostgreSQL before deploying schema changes:

```bash
cd backend
alembic upgrade head
```

Applied migration chain:
1. `7bb65ff35ff3` — Initial tables (`users`, `resumes`, `career_roadmaps`, `interview_sessions`)
2. `866f5c0d6e5d` — `activity_logs`
3. `b4a0d9c8e7f2` — `market_analyses`
4. `37afd80d5cd7` — `daily_analytics`
5. `4f8e9a1b2c3d` — Idempotent provider cost columns + `career_analyses.executive_summary`
6. `5a9c3e2d1f0a` — Idempotent `career_analyses` table creation for fresh PostgreSQL databases

---

## 4. CI/CD Pipeline (`.github/workflows/ci.yml` & `dependabot.yml`)

Every `push` or `pull_request` targeting `main` triggers 3 parallel GitHub Actions jobs (using `concurrency` auto-cancellation):

| Job | Runner & Cache | Checks Executed |
| :--- | :--- | :--- |
| **`backend-quality`** | `ubuntu-latest`, Python `3.13` (`pip` cache on `backend/requirements.txt`) | `pip check`, `python -m compileall -q app tests`, `ruff check app tests --select E9,F63,F7,F82`, `pytest -q` (`CI=true`, 193 tests) |
| **`backend-postgres-migrations`** | `ubuntu-latest`, Python `3.13` + `postgres:16` service (`pg_isready` health check) | `alembic upgrade head` against real PostgreSQL, then `TestClient(app)` startup smoke test checking `GET /ping` and `GET /health` (`APP_ENV=production`) |
| **`frontend-quality`** | `ubuntu-latest`, Node `22` (`npm` cache on `frontend/package-lock.json`) | `npm ci`, `npm run lint` (`tsc --noEmit`), `npm run build` (`tsc && vite build`), `ls -lh dist/assets`, `npm audit --omit=dev --audit-level=high` |

### Dependency Automation & Branch Protection
* **Dependabot ([`.github/dependabot.yml`](../.github/dependabot.yml)):** Weekly grouped minor/patch update PRs for `npm` (`/frontend`), `pip` (`/backend`), and `github-actions` (`/`), ignoring `semver-major` breaking bumps.
* **Branch Protection Ruleset (`main`):** Require the 3 CI status checks above (`PostgreSQL Migrations & Startup Smoke`, `Backend Quality & Tests`, `Frontend Typecheck, Build & Audit`) before merging PRs, block force pushes, and restrict branch deletions.

---

## 5. Operational Notes & Known Gotchas

* **Groq Free Plan 8K TPM Spike Limit:** Free-tier Groq models (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) allow `200,000 TPD` and `8,000 TPM` per model. Heavy prompts are capped (e.g., `MAX_RESUME_CHARS=6000`, Market `_compact_llm_context(..., max_chars=7500)`, `reasoning_effort: "low"` on GPT-OSS models in interview turns), and 429s automatically rotate across all 3 Groq models before failing over to Google Gemini.
* **Edge-TTS Cloud Throttling:** `backend/app/core/voice/voice_engine.py` uses `edge-tts` (`en-US-AvaNeural` / `en-US-AriaNeural`) first and automatically switches to Groq Orpheus (`canopylabs/orpheus-v1-english`, voice `diana`) with a `300s` cooldown if Edge-TTS returns an error/block.
* **Frontend `tsconfig.json` `typeRoots`:** Explicitly pinned to `["./node_modules/@types"]` so parent `node_modules` on developer machines cannot inject stray `@types/*` packages into `tsc --noEmit`.
