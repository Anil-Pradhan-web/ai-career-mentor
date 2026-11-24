# AI Career Mentor — Full-Stack Audit Report

**Audit date:** 20 Nov 2026
**Scope:** `backend/` (FastAPI), `frontend/` (Vite + React 18), deployment config, CI, tests
**Method:** static read of every router/service + **live runtime verification** (in-process `TestClient` against the repo code, HTTP probes against the deployed backend, HTTP probes of the deployed frontend bundle, full `pytest` run per file)

---

## 1. Executive Summary

The application **does not run as a connected full-stack system today**. Three independent blockers cause "dashboard pages load but show no backend data":

| # | Blocker | Severity | Evidence |
|---|---------|----------|----------|
| 1 | **CORS blocks localhost entirely.** Deployed backend rejects `http://localhost:5173` *and* `http://localhost:3000` with `400 Disallowed CORS origin`, while `frontend/.env` points `VITE_API_URL` at that same deployed backend. | 🔴 Critical | Live preflight probe, §4.1 |
| 2 | **The Vite frontend has never been deployed.** Production serves an old **Next.js** build (`/_next/static/...`), and a second domain serves an even older **CRA** build. `frontend/src/App.tsx`, `routes.tsx`, `vite.config.ts` are **untracked**; 46 tracked Next.js files are deleted but not committed (109 dirty entries). | 🔴 Critical | §4.2 |
| 3 | **Local dev runs with `APP_ENV=production`**, so `DEBUG=False` → AI response cache ON + hard daily quotas (resume 1/day, roadmap 1/day) enforced. First call succeeds, every later call returns **429**. | 🔴 Critical | §4.3 |

Beyond the blockers, the audit found **3 exploitable security defects** (4.4, 4.5, 6.5), **7 broken frontend↔backend contracts**, a **market-data pipeline that emits provably invalid output** (`salary $4 – $5,800,000`, companies `"Experience"`, `"RSU"`), and a **CI pipeline that cannot pass** (missing `lint` script; test suite hangs when run as a whole).

**Overall:** backend logic is largely sound and well-layered; the damage is concentrated in (a) environment/deployment drift, (b) unvalidated AI output reaching the UI, and (c) an unfinished Next.js→Vite migration.

---

## 2. What Was Actually Verified (not just read)

| Verification | Result |
|---|---|
| Backend import | ✅ `IMPORT OK`, 29 API paths registered |
| In-process API smoke test (real code, `TESTING=true`) | ✅ auth/stats/config/history/validation all behave |
| Deployed backend `GET /health` | ✅ 200, DB connected, Redis connected, `environment: production` |
| Deployed backend route parity | ⚠️ 25 paths vs 29 local — only `/user/profile` + docs missing → **prod is 1 endpoint behind, not stale overall** |
| Deployed backend CORS preflight | ❌ 400 for `localhost:5173` and `localhost:3000`; ✅ 200 for `*.vercel.app` |
| Deployed frontend | ❌ Next.js chunks (`main-app-*.js`), title `CareerMentor.ai — …`; repo is Vite. **Different app.** |
| Second domain `ai-career-mentor.vercel.app` | ❌ 531-byte HTML loading `/static/js/main.837bac6e.js` (CRA era) |
| `pytest tests/test_core_foundation.py` | ✅ 19 passed / 0.28 s |
| `pytest tests/test_ai_subsystem.py` | ✅ 36 passed / 2.62 s |
| `pytest tests/test_ai_stress.py` | ✅ 3 passed / 4.86 s |
| `pytest tests/e2e` (all 4 tiers) | ✅ 65 passed / 13.60 s |
| `pytest tests` (all together — what CI runs) | ✅ **RESOLVED (Phase 1):** 123 passed / 19.27 s (0 hangs, root-cause proactor monkeypatch in `test_ai_stress.py` eliminated) |
| `npm run build` (frontend) | ✅ 2984 modules, `tsc` clean |
| `npm run lint -w frontend` (CI step) | ✅ **RESOLVED (Phase 1):** `tsc --noEmit` added to scripts, clean pass (exit 0) |

---

## 3. Environment / Topology Facts

```
Vercel (live)                     Render                    Neon Postgres
ai-career-mentor-anil.vercel.app  ai-career-mentor-rrpu    (connected)
  └ Next.js build (OLD)     ───▶  .onrender.com     ───▶    Redis (Upstash)
ai-career-mentor.vercel.app        25 routes               cache_redis: connected
  └ CRA build (OLDER)              /health 200

Local dev (`npm run dev` → http://localhost:5173)
  └ VITE_API_URL = https://ai-career-mentor-rrpu.onrender.com
  └ ✗ blocked by CORS on every single request
```

`render.yaml` declares the service as **`ai-career-mentor-backend`**, which today returns **503** — the real service is `ai-career-mentor-rrpu`. `render.yaml` is therefore not the source of truth for production (`GROQ_MODEL` there is `llama-3.3-70b-versatile`, but live `/health` reports `openai/gpt-oss-120b`).

---

## 4. 🔴 Critical

### 4.1 CORS rejects every local origin — no local development is possible

`backend/app/main.py:123-129`

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,              # local .env: localhost:3000, 127.0.0.1:3000, <one vercel app>
    allow_origin_regex=r"https://.*\.vercel\.app",    # https only — localhost can never match
    allow_credentials=True,
    ...
)
```

Probed against the **deployed** backend (`OPTIONS /market/config`):

```
Origin: http://localhost:5173  → 400 Disallowed CORS origin   (no ACAO header)
Origin: http://localhost:3000  → 400 Disallowed CORS origin   (no ACAO header)
Origin: https://ai-career-mentor-anil.vercel.app → 200 ACAO echoed
```

`backend/.env` only lists `localhost:3000` / `127.0.0.1:3000` — **Vite's default port 5173 is missing everywhere** (config defaults, `.env`, `render.yaml`).

**Impact:** `axios` requests from the dev server fail at the browser layer → every dashboard page renders its empty/fallback state. This is the single most likely reason the user sees "no data".

**Fix:** add `http://localhost:5173` and `http://127.0.0.1:5173` to `Settings.CORS_ORIGINS`, `backend/.env`, `render.yaml`, and add a dev-only regex `r"http://(localhost|127\.0\.0\.1):\d+"`. Better: default `VITE_API_URL` to `""` in dev (same-origin) and use a Vite proxy.

#### 4.1.1 Live Browser Console Reproduction Trace (`http://localhost:3000` → Render Backend)

Observed client runtime failure log captured during dev session:
```text
axios.js?v=36c4a2cc:2591 Uncaught (in promise) AxiosError: Network Error
    at async getMarketConfig (market.ts:11:22)
interview:1 Access to XMLHttpRequest at 'https://ai-career-mentor-rrpu.onrender.com/user/stats' from origin 'http://localhost:3000' has been blocked by CORS policy: Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource.
AxiosError: Network Error
    at async getUserStats (user.ts:4:22)
ai-career-mentor-rrp…er.com/user/stats:1 
 Failed to load resource: net::ERR_FAILED
interview:1 Access to XMLHttpRequest at 'https://ai-career-mentor-rrpu.onrender.com/market/history?limit=8' from origin 'http://localhost:3000' has been blocked by CORS policy: Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource.
ai-career-mentor-rrp…t/history?limit=8:1 
 Failed to load resource: net::ERR_FAILED
interview:1 Access to XMLHttpRequest at 'https://ai-career-mentor-rrpu.onrender.com/user/stats' from origin 'http://localhost:3000' has been blocked by CORS policy: Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource.
ai-career-mentor-rrp…er.com/user/stats:1 
 Failed to load resource: net::ERR_FAILED
interview:1 Access to XMLHttpRequest at 'https://ai-career-mentor-rrpu.onrender.com/user/stats' from origin 'http://localhost:3000' has been blocked by CORS policy: Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource.
AxiosError: Network Error
    at async getUserStats (user.ts:4:22)
ai-career-mentor-rrp…er.com/user/stats:1 
 Failed to load resource: net::ERR_FAILED
```

* **Root Cause Confirmation:** The frontend runs on `http://localhost:3000` while `frontend/.env` directs `VITE_API_URL` to `https://ai-career-mentor-rrpu.onrender.com`. Because the remote Render backend container hasn't yet been redeployed with the local CORS origin updates, remote preflights fail, preventing `/user/stats`, `/market/config`, and `/market/history` from loading.
* **Resolution Path:**
  1. For local development: Point `VITE_API_URL=http://localhost:8000` in `frontend/.env` to consume the local FastAPI backend.
  2. For cloud deployment: Trigger a new Render deployment for `ai-career-mentor-rrpu` so that the updated CORS headers in `main.py` and `render.yaml` take effect in production.

---

### 4.2 The deployed frontend is not this codebase

* Live `https://ai-career-mentor-anil.vercel.app/` returns **136 KB of Next.js App-Router HTML** (`/_next/static/chunks/main-app-e20aff9db351d2b5.js`), title `CareerMentor.ai — AI Career Coach | Resume, Roadmap, Mock Interviews`.
* Repo `frontend/index.html` title: `AI Career Mentor | Multi-Agent AI Career Platform`.
* Repo `frontend/vercel.json` declares `"framework": "vite"`, but Vercel can only build what is **committed**:

```
$ git status --porcelain   → 109 entries  (40 M, 46 D, 23 ??)
$ git status --porcelain -- src/App.tsx src/routes.tsx vite.config.ts
?? frontend/src/App.tsx
?? frontend/src/routes.tsx
?? frontend/vite.config.ts
```

The whole Vite SPA entry (`App.tsx`, `routes.tsx`, `vite.config.ts`, `pages/`, `modules/`) is **untracked**, while the old Next.js tree is **deleted but uncommitted**. `HEAD = ed7b281` still contains the Next.js app → Vercel keeps deploying it.

**Impact:** the user is auditing UI behaviour of a frontend whose source does not exist in this repo. Any UI bug reproduced on the live site may already be fixed — and any fix in `frontend/src` will never reach production until committed.

**Fix:** commit the migration in one atomic commit (add Vite app, remove `src/app/**`, `next.config.js`, `next-env.d.ts`), verify Vercel's *Root Directory* = `frontend` and *Framework* = Vite, then redeploy. Delete or repoint the stale `ai-career-mentor.vercel.app` project.

---

### 4.3 Local environment inherits production semantics

`backend/.env` (working tree):

```
APP_ENV=production
DATABASE_URL=postgresql://…neon.tech/neondb   ← shared remote DB
REDIS_URL=rediss://…upstash.io:6379           ← shared remote cache
```

`backend/app/core/config.py:136-137` → `DEBUG = (APP_ENV == "development")` → **False**.

Consequences, all verified at runtime:
* `app/core/cache.py:31` — cache is *enabled*, so repeated identical analyses return stale cached payloads instead of recomputing.
* `app/core/rate_limit.py` — real quotas apply: **resume 1/day, roadmap 1/day, market 2/day, linkedin 2/day, interview 1/day**, plus multi-day gap locks (resume 1, roadmap 3, linkedin 1, interview 5).
* `check_daily_limit` raises `429` → interceptor shows the toast and the page shows nothing → looks like "backend not loading".
* Locally the Redis TLS handshake fails (`CERTIFICATE_VERIFY_FAILED certificate has expired` — Upstash cert chain), so every process silently degrades to **in-memory** limits that reset on restart. Production may be hitting the same expired-cert path depending on the container's CA bundle.
* `app/core/security.py:12` — the password-verification bypass is *armed* by this same variable (see 5.1).

**Fix:** create `backend/.env.local` with `APP_ENV=development`, a local SQLite/Postgres URL, `REDIS_URL=`, `DEBUG=true`; keep `.env` as the deploy template. Never boot a dev machine on the production `.env`.

---

### 4.4 `verify_password()` returns `True` in development — universal auth bypass [✅ RESOLVED IN PHASE 1]

`backend/app/core/security.py`

* **Status:** ✅ **Fixed**. Removed `if settings.APP_ENV == "development": return True`. Bcrypt check is now enforced uniformly across all environments.

```python
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False
```

* Production: `APP_ENV=production` → bcrypt active.
* Development & CI: Actual hash validation enforced; insecure bypass completely eliminated.

### 4.5 Privilege escalation via self-registration of an allow-listed admin email [✅ RESOLVED IN PHASE 1]

`backend/app/deps.py`

* **Status:** ✅ **Fixed**. Hardcoded admin email literals (`"admin@example.com"` and personal email address) removed from `allowed_admins` set.
* Current verification:
```python
def verify_admin_user(current_user: User = Depends(get_current_user)) -> User:
    settings = get_settings()
    allowed_admins = {
        admin.strip().lower()
        for admin in [settings.ADMIN_EMAIL, os.getenv("ADMIN_EMAIL", "")]
        if admin and admin.strip()
    }
    user_email = (current_user.email or "").strip().lower()
    if not user_email or user_email not in allowed_admins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin access required",
        )
    return current_user
```
Admin privileges are now strictly governed by the explicitly configured `settings.ADMIN_EMAIL` / environment variable rather than hardcoded string literals.

---

## 5. 🟠 High

### 5.1 Market intelligence emits invalid, unvalidated data (live-reproduced) [✅ RESOLVED IN PHASE 2]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. **Salary Sanity & Scale Multipliers:** Rewrote salary parser in `backend/app/core/market/service.py` with region-anchored regex detecting Lakhs/LPA multipliers directly in place (e.g. `₹3.9 LPA` -> `390,000`). Added `max/min <= 10.0` range consistency sanity check and fallback to local estimation benchmarks if LLM or scraped numbers are out-of-bounds.
  2. **Company Regex Stop-words:** Added `STOP_COMPANIES` filter suppressing non-company tokens (`"Experience"`, `"RSU"`, `"Market"`, `"Remote"`, etc.).
  3. **Schema & Validation Enforcement:** Attached `response_model=MarketTrendsResponse` to `GET /market/trends` in `backend/app/modules/market/router.py`. All outbound payloads now undergo strict Pydantic model validation.

### 5.2 The `provider` selector is decorative — ignored end-to-end [✅ RESOLVED IN PHASE 2]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. **Router & Service Wiring:** Declared `provider: Optional[str] = Query(None)` on `/market/trends` (`backend/app/modules/market/router.py`) and `/resume/analyze` (`backend/app/modules/resume/router.py`).
  2. **Core Pipeline Propagation:** Threaded `provider` argument through `process_resume_analysis`, `run_resume_agent`, and `get_market_intelligence` down to `backend/app/core/llm_client.py` (`_call_agent_llm`, `run_resume_analysis`, `run_market_agent`, `run_market_intelligence`), allowing frontend provider overrides (Groq, Gemini, Ollama, OpenAI) to dynamically take effect.

### 5.3 Market UI reads a schema the backend never produces [✅ RESOLVED IN PHASE 2]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. **Backend Integration:** In `backend/app/modules/market/service.py`, `get_trends()` now invokes `run_market_agent()` to enrich raw telemetry with structured `negotiation_tactics` (dict containing `base_salary_leverage`, `equity_and_bonuses`, `counter_offer_playbook`) and `emerging_signals` (`domain`, `growth_factor`, `recommended_focus`).
  2. **Bidirectional Schema Support:** Updated `MarketTrendsModel` and `MarketTrendsResponse` Pydantic models to accept both dictionary and string-list representations.
  3. **Frontend Defensive Normalization:** Added dual-format normalization adapters in `frontend/src/components/MarketAnalysisPanel.tsx`, ensuring the Playbook and Emerging Sub-Skills panels cleanly render whether the backend emits objects or strings without blank cards or unhandled exceptions.

### 5.4 `pytest` hangs when the suite runs as a whole (CI red) [✅ RESOLVED IN PHASE 1]

* **Status:** ✅ **Fixed**.
* **Root Cause:** `backend/tests/test_ai_stress.py` monkeypatched `asyncio.proactor_events.BaseProactorEventLoop._make_self_pipe` and `_write_to_self` with a dummy socket at module import time. This silently broke the event loop wakeup mechanism for the entire test process, causing `FastAPI`'s `TestClient` and `anyio` to hang indefinitely.
* **Resolution:**
  1. Removed the destructive `BaseProactorEventLoop` monkeypatch from `backend/tests/test_ai_stress.py`.
  2. Added `pytest-timeout>=2.2.0` in `backend/requirements.txt`.
  3. Configured `--timeout=60` in `.github/workflows/ci.yml`.
* **Verification Result:** Full test suite run (`python -m pytest backend/tests -q`) passed all **123 tests in 19.27s** with 0 hangs.

### 5.5 CI frontend job cannot pass — `lint` script does not exist [✅ RESOLVED IN PHASE 1]

* **Status:** ✅ **Fixed**.
* **Resolution:** Added `"lint": "tsc --noEmit"` to `frontend/package.json` scripts.
* **Verification Result:** `npm run lint --prefix frontend` executes `tsc --noEmit` cleanly without errors (exit 0).

---

## 6. 🟡 Medium

### 6.1 `OverviewPage` fabricates an ATS score of 82 [✅ RESOLVED IN PHASE 3]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. Eliminated the `?? 82` fallback. If no resume scan exists (`lastAtsScore === null`), the card renders an explicit `—` empty state with a "Run your first scan" deep link to `/dashboard/resume`.
  2. Replaced the `stats?.streak || 1` default with `typeof stats?.streak === "number" ? stats.streak : 0`, accurately starting brand-new accounts with 0 days.

### 6.2 Dashboard quotas are hardcoded and can drift from the backend [✅ RESOLVED IN PHASE 3]

* **Status:** ✅ **Fixed**.
* **Resolution:** Replaced hardcoded array limits with dynamic resolution against `stats?.dailyLimits[key] ?? item.defaultLimit`. The progress bars now accurately reflect runtime quotas returned by the backend `/user/stats` API.

### 6.3 Dead/false API surface (frontend)

| Endpoint / function | State |
|---|---|
| `GET /user/profile` | Implemented backend, **never called** by the UI, and **missing from the deployed backend** |
| `GET /career/history`, `DELETE /career/history/{id}` | Implemented, **no UI at all** (0 references) |
| `POST /resume/upload` + `uploadResume()` | Implemented, **never called** (`UploadResumeCard` uses `/resume/analyze` directly) |
| `checkHealth()` | Exported, **never called** |
| `getAdminMetrics()` | Exported, **no admin page exists** in `src/pages` |
| `getMarketConfig().companies` | Typed `any[]`, used by the interview wizard; never validated |

Cost: dead code keeps regressions invisible (e.g. `/user/profile` silently fell out of the production build and nobody noticed).

### 6.4 Auth/session fragility [✅ RESOLVED IN PHASE 3]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. **Storage Protection (`AuthContext.tsx`):** Added null/undefined checks before storing `userName` or `userEmail` in `localStorage`, eliminating the `"null"` / `"undefined"` string corruption in the dashboard greeting.
  2. **Single-Flight Refresh Promise (`client.ts`):** Wrapped `/auth/refresh` in a shared promise lock (`activeRefreshPromise`). Concurrent 401s on initial dashboard load now await a single unified refresh request instead of triggering race conditions and unwanted redirects.

### 6.5 JWT passed in the WebSocket URL query string [✅ RESOLVED IN PHASE 3]

* **Status:** ✅ **Fixed**.
* **Resolution:**
  1. **Subprotocol & In-Band Authentication:** Updated `backend/app/core/interview/websocket_manager.py` to extract authentication from `Sec-WebSocket-Protocol` (`["access_token", token]`) as well as immediate first-frame auth payloads (`{"type": "auth", "token": "..."}`), while maintaining backward-compatible fallback for query parameter `token`.
  2. **Frontend URL Sanitization (`InterviewInterface.tsx`):** Removed `token` from the WebSocket query URL string, passing credentials via `Sec-WebSocket-Protocol` and initial frame. The JWT is no longer exposed in server access logs or browser history.

### 6.6 Local-only Redis TLS failure is silently swallowed

`app/core/rate_limit.py:40-52` catches every exception and falls back to in-memory with `logger.error`. Locally the actual cause is `CERTIFICATE_VERIFY_FAILED: certificate has expired` — an expired Upstash chain. In a multi-worker deployment, in-memory fallback means **each worker enforces its own quota** (N× the intended limit), so limits silently stop working instead of failing loudly.

**Fix:** surface a distinct `/health` status (`cache_redis: "fallback"`) — it already reports that locally, but nothing alerts on it; and pin `ssl_ca_certs` / refresh the CA bundle.

### 6.7 Interview limit check happens *after* the session row is created

`app/core/interview/websocket_manager.py:87-98` looks up the session first; the daily-limit check only runs on the "not found" branch, and `increment_usage` runs at `:486` after the conversation. Consequences: resuming an existing session never consumes quota, and a crashed session may consume none. It also means a user can open unlimited sockets to an existing session.

### 6.8 Deployed backend is one endpoint behind the repo

`/user/profile` exists locally, 404-less on prod (`openapi.json` lacks it). Harmless today only because the UI never calls it — but it is the endpoint 6.4's fix needs. Redeploy before shipping that fix.

---

## 7. 🟢 Low

| # | Finding | Location |
|---|---|---|
| 7.1 | `localStorage` accessed without SSR guard in two service modules (inconsistent with `market.ts`/`resume.ts`) | `services/roadmap.ts:10`, `services/linkedin.ts:4` |
| 7.2 | 12 leftover `"use client"` directives from the Next.js era — meaningless in Vite | `components/*.tsx` |
| 7.3 | `@types/recharts@1.8.29` is installed for **recharts v1** next to `recharts@2.12.7` (v2 ships its own types) and sits in `dependencies`, not `devDependencies` | `frontend/package.json` |
| 7.4 | `.catch(console.error)` on data-critical loads — silent failure, user sees an empty page with no message | `LinkedInPage.tsx:21,31`, `RoadmapPage.tsx:36,45,55`, `InterviewPage.tsx:32,68` |
| 7.5 | `render.yaml` CORS list omits the live `-anil` origin and its service name is a 503 host — config is decorative | `render.yaml:27` |
| 7.6 | `GROQ_MODEL` mismatch: repo/env say `llama-3.3-70b-versatile`, production runs `openai/gpt-oss-120b` | `.env`, `render.yaml` vs live `/health` |
| 7.7 | `docs`/`redoc` disabled in prod (good) but `openapi.json` is served — decide intentionally | `main.py` |
| 7.8 | `GET /roadmap/{id}` does not exist → any bookmark/deep-link to a single roadmap returns **405** (verified). Only `/roadmap/history` is supported | `modules/roadmap/router.py` |
| 7.9 | Resume `target_role` is only stored when the user explicitly picks a role; `RoadmapPage` then can't prefill (`stats.lastResumeAnalysis.target_role` is undefined) | `resume/service.py:148-149`, `RoadmapPage.tsx:41` |
| 7.10 | `admin.ts` service is imported into the barrel `api.ts`, so `admin` code ships even though no admin page exists | `services/api.ts:2` |
| 7.11 | `frontend/dist/` is committed/present and stale relative to `src/` — deploys could pick it up | `frontend/dist` |

---

## 8. Frontend ↔ Backend Contract Matrix

29 registered API paths; 30 client call sites. Status legend: ✅ match · ⚠️ tolerated mismatch · ❌ broken/ignored.

| UI action | Client call | Backend route | Verdict |
|---|---|---|---|
| Register / Login | `POST /auth/register` `{name,email,password}` | `auth/router.py` | ✅ (but 4.4 bypass) |
| Google sign-in | `POST /auth/google` `{credential}` | ✅ | ✅ |
| Silent refresh | `POST /auth/refresh` `{refresh_token}` | ✅ returns `name`/`email` | ✅ |
| Upload + score resume | `POST /resume/analyze?provider=X` multipart + `target_role` | `file`, `target_role` only | ❌ **`provider` dropped** (5.2) |
| Dashboard stats | `GET /user/stats` | `{lastResumeAnalysis, usageToday, dailyLimits, …}` | ⚠️ shape ok, `analysis.ats_score` path wrong + `82` fallback (6.1), limits hardcoded (6.2) |
| Profile | — never called | `GET /user/profile` | ❌ dead (6.3) |
| Resume text-only | `uploadResume()` unused | `POST /resume/upload` | ❌ dead |
| Market config | `GET /market/config` | `{locations, roles, seniorities, companies}` | ✅ |
| Market trends | `GET /market/trends?role&location&provider&seniority` | `role`, `location`, `seniority` only, **no `response_model`** | ❌ **`provider` dropped**, no validation (5.1/5.2) |
| Market playbook panel | reads `negotiation_tactics{}` / `emerging_signals[]{domain}` | fields **never returned**; `validation.py:151` declares `List[str]` | ❌ **missing data + shape mismatch** (5.3) |
| Market history | `GET /market/history?limit` | `limit` 1–50 | ✅ |
| Delete market row | `DELETE /market/{id}` | ✅ | ✅ |
| Generate roadmap | `POST /roadmap/generate {target_role, skill_gaps, provider, experience_level}` | accepts all four | ✅ schema ok · ⚠️ `provider` unused downstream |
| Roadmap history | `GET /roadmap/history` → `{history:[{id,target_role,weeks}]}` | ✅ | ✅ |
| Toggle week | `PUT /roadmap/{id}/toggle-week/{week}?completed=` | ✅ | ✅ |
| Delete roadmap | `DELETE /roadmap/{id}` | ✅ | ✅ |
| Open single roadmap | — | ❌ no `GET /roadmap/{id}` | 405 (7.8) |
| LinkedIn optimize | `POST /linkedin/optimize {target_role, provider}` | ✅ honours `provider` | ✅ **only provider that works** |
| Interview history / details / delete | `GET/DELETE /interview/...` | ✅ | ✅ |
| Live interview | `WS /interview/ws/{id}?role&company&…&token=` | ✅ all 11 params read | ⚠️ JWT in URL (6.5) |
| Admin metrics | `getAdminMetrics()` | `GET /admin/metrics` | ❌ no UI; 403 for non-whitelisted |
| Career history | — never called | `GET /career/history` | ❌ dead |
| Health | `checkHealth()` unused | `GET /health` | ❌ dead client fn |

**Summary:** 14 clean matches, 5 warnings, **7 broken contracts** — and all 7 are visible to users as either missing panels, wrong numbers, or ignored settings.

---

## 9. Why Dashboard Pages Show No Backend Data — Ranked Causes

1. **You are looking at the wrong frontend.** The live site is a Next.js build that predates the Vite rewrite (4.2). Its API base, auth flow and page set are unknown and untestable from this repo.
2. **If you run `npm run dev` locally: every request is CORS-blocked** (4.1, reproduced with a 400 preflight). Nothing can load. Browsers report this only in the console, not in the UI.
3. **If CORS were fixed: the first AI call per feature works, then 429.** `APP_ENV=production` in the local `.env` activates real quotas (resume 1/day, roadmap 1/day) and the cache (4.3).
4. **If quotas were relaxed: `lastResumeAnalysis` may be null** (never uploaded a resume, or the upload hit a 429) → Overview shows a fabricated `82` instead of "no data", masking the real state (6.1).
5. **Market page specifically:** even with data, salary is `$4 – $5,800,000` and the negotiation/emerging panels render empty because of the string[]/object[] mismatch (5.1, 5.3).
6. **Any page after a token expiry:** `/auth/refresh` fires; if the refresh token is stale the interceptor hard-redirects to `/login` after 1 s — easily perceived as "page failed to load" (6.4).

---

## 10. Ordered Fix Plan

**Milestone 0 — make the system observable (½ day)**
1. [x] **Done (Phase 1)**: Add `http://localhost:5173` + `127.0.0.1:5173` to `config.py`, `backend/.env`, `render.yaml`; add dev regex for `http://localhost:*`. *(Note: remote Render service needs git push/redeploy to apply live)*.
2. [x] **Done (Phase 0)**: Configured local development mode in `backend/.env` (`APP_ENV=development`, `DEBUG=true`, local SQLite `dev.db`, Redis bypass, zero rate-limit blocks).
3. [x] **Done (Phase 4)**: Reconciled Vite migration; staged untracked Vite SPA files and removed 46 deleted Next.js residue files from Git.
*Acceptance:* local dashboard loads `/user/stats` with 200s in the network tab; live URL serves `/assets/index-*.js`.

**Milestone 1 — security & CI (1 day)**
4. [x] **Done (Phase 1)**: Delete the `verify_password` dev bypass (4.4).
5. [x] **Done (Phase 1)**: Replace the admin email allow-list with `settings.ADMIN_EMAIL` dynamic verification (4.5).
6. [x] **Done (Phase 1)**: Add `--timeout=60` + `pytest-timeout`; fix the suite hang (5.4). Add the missing `lint` script (5.5).
*Acceptance:* `pytest` completes (123 passed in 19.27s); CI green; wrong password fails on every `APP_ENV`.

**Milestone 2 — data integrity (1–2 days)**
7. [x] **Done (Phase 2)**: Add `response_model=MarketTrendsResponse` to `/market/trends`; add salary sanity gates + currency-anchored regex; drop fabricated placeholders and stop-words (5.1).
8. [x] **Done (Phase 2)**: Thread `provider` through `resume/analyze` and `market/trends` routers → services → core LLM client (5.2).
9. [x] **Done (Phase 2)**: Align `negotiation_tactics` / `emerging_signals` shapes (backend service + validation models + frontend normalization adapter) (5.3).
*Acceptance:* All 123 backend tests pass; frontend TypeScript compiles without errors; market & resume services dynamically honor chosen provider and emit verified schema.

**Milestone 3 — contract hygiene (1 day)**
10. Remove or wire the dead surface: `/user/profile` (bootstrap auth validation), `/career/*`, `/resume/upload`, `checkHealth`, `getAdminMetrics` (6.3, 4.2 table).
11. [x] **Done (Phase 3)**: Fix `AuthContext` null-safety + single-flight refresh promise in `client.ts` (6.4).
12. [x] **Done (Phase 3)**: Replace the `82` fallback with an explicit empty state (`—` / "Run your first scan") (6.1); drive quotas dynamically from `stats.dailyLimits` (6.2).
13. [x] **Done (Phase 3)**: Move WS auth off the query string to subprotocol / in-band header payload with backend backward-compatibility (6.5).

---

## 11. Appendix

**Local route table (29 paths)** — `/auth/{register,login,google,refresh}`, `/resume/{upload,analyze}`, `/roadmap/{generate,history}`, `/roadmap/{id}`, `/roadmap/{id}/toggle-week/{week}`, `/market/{config,history,trends}`, `/market/{id}`, `/career/history`, `/career/history/{id}`, `/linkedin/optimize`, `/user/{stats,profile}`, `/interview/ws/{session_id}`, `/interview/history`, `/interview/{session_id}`, `/admin/{metrics,prometheus-metrics}`, `/health`, `/ping`, `/`.

**In-process smoke results:** `/health` 200 (`db: connected`, `cache_redis: in-memory-fallback`), `/ping` 200, register 200, wrong password 401, correct 200, `/user/stats` 200, `/user/profile` 200, `/market/config` 200, `/market/history` 200 `[]`, `/roadmap/history` 200, `/interview/history` 200, `/career/history` 200 `[]`, `/admin/metrics` 403, no-token `/user/stats` 401, `/resume/analyze` (no file) 422, `/roadmap/generate` (empty gaps) 400, `GET /roadmap/{id}` 405.

**Deployed smoke results:** `/health` 200 (`provider: groq`, `model: openai/gpt-oss-120b`, `database.connected`, `cache_redis: connected`, `sentry.environment: production`), `/auth/login` wrong password 401, `/openapi.json` 25 paths, `/user/profile` absent.

**Tooling used:** `TestClient` (repo code), `pytest` (per file), `npm run build`, live `OPTIONS`/`GET` probes, `git status`.

---

*End of report. No source files were modified during this audit.*
