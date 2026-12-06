# Deployment, Environments & CI/CD

## 1. Production Infrastructure Topology

| Service | Provider | Configuration Summary |
| :--- | :--- | :--- |
| **Frontend SPA** | **Vercel** | Root directory `frontend/`, build `npm run build` (`tsc && vite build`), output `dist/`. [`frontend/vercel.json`](../frontend/vercel.json) handles SPA history fallback (`/(.*) → /index.html`) and security headers. |
| **Backend API** | **Render Web Service** | Root directory `backend/`, runs FastAPI + Uvicorn with `APP_ENV=production`. Auto-deploys on push to `main`. |
| **Database** | **Neon PostgreSQL** | Serverless PostgreSQL with SSL (`sslmode=require`). Schema evolves strictly via Alembic migrations (`alembic upgrade head`). |
| **Cache & Quotas** | **Upstash Redis** | TLS Redis (`rediss://...`) storing SlowAPI IP counters, `usage:*` daily limits, `usage_block:*` 5-day gap blocks, and 7-day `ai_cache:*` entries. |
| **Keep-Alive Cron** | **cron-job.org** | Calls `GET https://ai-career-mentor-anil.onrender.com/ping` every 10 minutes to minimize Render free-tier spin-down delays. |
| **OAuth Provider** | **Google Cloud OAuth** | Web Client ID (`GOOGLE_CLIENT_ID`) must authorize `https://ai-career-mentor-anil.vercel.app` (and `http://localhost:3000` for dev) under **Authorized JavaScript origins**. |

---

## 2. Environment Variables Matrix

Committed templates: [`backend/.env.example`](../backend/.env.example) and [`frontend/.env.example`](../frontend/.env.example). **Never commit real credentials.**

### Backend (`backend/app/core/config.py`)
`Settings` loads `.env`, `backend/.env`, and Render Secret Files at `/etc/secrets/.env`.

| Variable | Prod Required | Default / Example | Production Behavior & Validation |
| :--- | :---: | :--- | :--- |
| `APP_ENV` | **Yes** | `production` | Enables strict startup guards (`DEBUG` defaults to `False`). |
| `DATABASE_URL` | **Yes** | `postgresql://...sslmode=require` | `postgres://` is normalized to `postgresql://`. Raises `ValueError` if SQLite is used when `APP_ENV=production`. |
| `SECRET_KEY` | **Yes** | 64-char hex string | HS256 JWT secret (`JWT_SECRET` fallback supported). Raises `ValueError` if empty or left as `"dev-secret-change-in-prod"`. |
| `CORS_ORIGINS` | Recommended | CSV or JSON array | Origin allowlist (explicit origins plus `https://*.vercel.app` and `http://(localhost\|127.0.0.1):\d+`). Wildcard `*` entries are stripped. |
| `GROQ_API_KEY` | **Yes*** | `gsk_...` | Primary Groq inference key (*at least one of `GROQ_API_KEY` or `GOOGLE_API_KEY` is required unless `CI=true` / `TESTING=true`). |
| `GROQ_MODEL` | No | `openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b` | Comma-separated pool rotated automatically on `429`/`404`. |
| `GOOGLE_API_KEY` | Recommended | `AIza...` | Automatic Google Gemini failover key. |
| `GOOGLE_MODEL` | No | `gemini-2.5-flash,gemini-2.5-flash-lite` | Comma-separated Gemini failover pool. |
| `GOOGLE_CLIENT_ID` | For Google OAuth | `*.apps.googleusercontent.com` | Verified by `/auth/google` ID-token verification. |
| `REDIS_URL` | Recommended | `rediss://default:...@upstash.io:6379` | Connects SlowAPI, rate quotas, and 7-day cache; falls back to in-memory storage if unreachable. |
| `TAVILY_API_KEY` | For Live Market | `tvly-...` | Live job search queries for `/market/trends`. |
| `DAILY_LIMIT_*` / `GAP_BLOCK_DAYS_*` | No | `1` / `5` (`linkedin` gap: `0`) | Feature quota overrides for `INTERVIEW`, `RESUME`, `ROADMAP`, `LINKEDIN`, `MARKET`. |

Per-agent runtime overrides are also supported by `LLMConfigManager`: `AGENT_<NAME>_PROVIDER`, `AGENT_<NAME>_MODEL`, `AGENT_<NAME>_TEMPERATURE`.

### Frontend (`frontend/vite.config.ts`)
| Variable | Purpose |
| :--- | :--- |
| `VITE_API_URL` | Backend HTTPS origin (`NEXT_PUBLIC_API_URL` fallback supported) |
| `VITE_WS_URL` | Backend WSS origin (`NEXT_PUBLIC_WS_URL` fallback supported) |
| `VITE_GOOGLE_CLIENT_ID` | Google OAuth Web Client ID (`NEXT_PUBLIC_GOOGLE_CLIENT_ID` fallback supported) |

---

## 3. Database Migrations (Alembic)

Migrations are located in `backend/alembic/versions/` and run via:

```bash
cd backend
alembic upgrade head
```

| Revision | Down Revision | Summary |
| :--- | :--- | :--- |
| `7bb65ff35ff3` | `None` | Initial tables: `users`, `resumes`, `career_roadmaps`, `interview_sessions` |
| `866f5c0d6e5d` | `7bb65ff35ff3` | Add `activity_logs` |
| `b4a0d9c8e7f2` | `866f5c0d6e5d` | Add `market_analyses` |
| `37afd80d5cd7` | `b4a0d9c8e7f2` | Add `daily_analytics` |
| `4f8e9a1b2c3d` | `37afd80d5cd7` | Idempotently add provider cost columns + `career_analyses.executive_summary` |
| `5a9c3e2d1f0a` | `4f8e9a1b2c3d` | Idempotently create `career_analyses` for fresh PostgreSQL databases |

---

## 4. CI/CD Pipeline & Branch Protection

### GitHub Actions ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml))
Triggered on `push` and `pull_request` to `main` (with `concurrency` auto-canceling stale commits):

| Job Name (Status Check) | Environment & Cache | Verification Gates |
| :--- | :--- | :--- |
| **`Backend Quality & Tests`** | Ubuntu, Python `3.13`, pip cache (`backend/requirements.txt`) | `pip check`, `python -m compileall -q app tests`, `ruff check app tests --select E9,F63,F7,F82`, `pytest -q` (`CI=true`, 193 tests) |
| **`PostgreSQL Migrations & Startup Smoke`** | Ubuntu, Python `3.13`, `postgres:16` service (`pg_isready` health check) | `alembic upgrade head` against PostgreSQL (`APP_ENV=production`) + `TestClient(app)` check asserting `GET /ping` (`200`) and `GET /health` (`200`, `database.status == "connected"`) |
| **`Frontend Typecheck, Build & Audit`** | Ubuntu, Node `22`, npm cache (`frontend/package-lock.json`) | `npm ci`, `npm run lint` (`tsc --noEmit`), `npm run build` (`tsc && vite build`), `ls -lh dist/assets`, `npm audit --omit=dev --audit-level=high` |

### Dependency Automation & Rulesets
* **Dependabot ([`.github/dependabot.yml`](../.github/dependabot.yml)):** Weekly grouped minor/patch PRs (`npm` in `/frontend`, `pip` in `/backend`, `github-actions` in `/`), ignoring `semver-major` breaking bumps.
* **Branch Protection Ruleset (`Protect main`):** Target the default branch (`main`), enable **Restrict deletions**, **Block force pushes**, and **Require status checks to pass** (`Backend Quality & Tests`, `PostgreSQL Migrations & Startup Smoke`, `Frontend Typecheck, Build & Audit`). Leave **Restrict code coverage** disabled unless coverage reports are uploaded in CI.
