# Production Operations & Incident Runbook

Practical verification checklists, rollback steps, and incident triage playbooks for operating **AI Career Mentor** in production (Vercel + Render + Neon PostgreSQL + Upstash Redis + Groq/Gemini).

---

## 1. Pre-Deploy & Post-Deploy Checklist

### Before Merging / Pushing to `main`
- [ ] All 3 GitHub Actions CI checks pass (`Backend Quality & Tests`, `PostgreSQL Migrations & Startup Smoke`, `Frontend Typecheck, Build & Audit`).
- [ ] Any ORM model changes in `backend/app/models/` or `app/modules/*/models.py` have an idempotent Alembic migration under `backend/alembic/versions/` verified by `alembic upgrade head`.
- [ ] Zero secrets or `.env*` files staged (`git status` clean of `.env`, `.env.production`, `dev.db`).
- [ ] Frontend production dependency audit passes cleanly (`npm --prefix frontend audit --omit=dev --audit-level=high`).

### Post-Deploy Smoke Checks (Within 5 Minutes of Deploy)

```bash
# 1. Verify keep-alive endpoint
curl -fsS https://ai-career-mentor-anil.onrender.com/ping

# 2. Verify PostgreSQL, Upstash Redis, and LLM config state
curl -fsS https://ai-career-mentor-anil.onrender.com/health
```

Verify in `/health` output:
1. `"status": "ok"` (HTTP `200`, not `503`)
2. `"database.status": "connected"`
3. `"cache_redis.status": "connected"` (note: `"in-memory-fallback"` indicates `REDIS_URL` is unset or unreachable!)
4. `"llm_service.configured": true`
5. Load `https://ai-career-mentor-anil.vercel.app` in a browser, sign in (email or Google OAuth), confirm `/user/stats` returns `200`, and verify a quick Mock Interview WebSocket turn connects without closing prematurely.

---

## 2. Rollback Procedures

| Failure Layer | Action | Expected Recovery |
| :--- | :--- | :--- |
| **Application Code Regression** | Run `git revert <bad-commit-sha> && git push origin main` (or trigger **Manual Deploy → Previous Commit** in Render / **Instant Rollback** in Vercel Deployments). | ~2–3 min on Render; <1 min on Vercel |
| **Bad Frontend Release Only** | Use **Vercel Dashboard → Deployments → Instant Rollback** on the previous healthy build. | < 1 min |
| **Database Migration Issue** | Inspect current head with `alembic current`, then roll back one revision if safe (`alembic downgrade -1`) before redeploying previous backend code. | 5–15 min |

---

## 3. Incident Triage Playbooks

### Incident A: `/health` Returns `503 Service Unavailable` (`database.status: "disconnected"`)
* **Symptoms:** Protected API requests fail with `500` or `/health` returns `503`.
* **Likely Causes:** Neon PostgreSQL compute paused/unreachable, expired credentials in `DATABASE_URL`, or missing `?sslmode=require`.
* **Triage Steps:**
  1. Check Render Environment → confirm `DATABASE_URL` begins with `postgresql://` (or `postgres://`) and includes `sslmode=require`.
  2. Check Neon Console for active compute status / connection limits.
  3. Confirm `APP_ENV=production` is not accidentally pointing at SQLite (startup fails immediately with `ValueError` in `config.py`).

### Incident B: `cache_redis.status` Shows `"degraded"` or `"in-memory-fallback"`
* **Symptoms:** Rate-limit quotas (`DAILY_LIMIT_*`, `GAP_BLOCK_DAYS_*`) reset on Render deploy/restart, or SlowAPI logs Redis connection fallback.
* **Root Cause:** `REDIS_URL` is empty, missing `rediss://` TLS prefix, or Upstash Redis quota/auth failed (`3s` connect/read timeout in `rate_limit.py` and `2s` check in `limiter.py`).
* **Resolution:** Verify `REDIS_URL=rediss://default:<token>@<host>.upstash.io:6379` in Render Environment and check Upstash Console command usage.

### Incident C: LLM `429 Too Many Requests` / Circuit Breaker Open / Slow Interview Turns
* **Symptoms:** Logs show `Rate-limited [groq]`, `Circuit breaker TRIPPED for [groq]`, or `Evaluator used rule-based fallback`.
* **Behavior in Code:**
  * `openai/gpt-oss-120b` Free Tier caps at **8,000 TPM / 200,000 TPD**. Two or more concurrent Mock Interviews (`~18K–25K` tokens per 6-Q session) in the same minute trigger TPM throttling.
  * `registry.py` rotates across `GROQ_MODEL` (`gpt-oss-120b` → `gpt-oss-20b` → `qwen/qwen3.8-27b`) before tripping Groq's circuit breaker (`20s`–`60s` cooldown) and failing over to `GOOGLE_MODEL` (`gemini-2.5-flash` → `gemini-2.5-flash-lite`).
  * `interview/llm.py` applies a `15s`–`30s` cooldown (`_apply_provider_cooldown`) on `429` and switches to Gemini.
* **Action:**
  1. Verify both `GROQ_API_KEY` **and** `GOOGLE_API_KEY` are valid in Render secrets so failover works.
  2. Check live Groq consumption at `https://console.groq.com/settings/limits`.
  3. If `401` / `402` / `403` occurs, note `registry.py` disables that provider for **`3600s` (1 hour)** (`_CB_PERMANENT_DISABLE_SECS`) — rotate the invalid API key and restart the Render service.

### Incident D: Missing Voice Audio in Mock Interviews (TTS Silent or Switching Voices)
* **Symptoms:** Text streams over WebSocket normally, but spoken voice stops or switches tone (`wav` instead of `mp3`).
* **Root Cause:** Microsoft Edge-TTS (`en-US-AvaNeural` / `en-US-AriaNeural`) temporarily rate-limited or returned HTTP `403`/`Timeout` (`TTS_TIMEOUT = 10s`), activating Groq Orpheus (`canopylabs/orpheus-v1-english`, voice `diana`) fallback with a `300s` (`_TTS_403_COOLDOWN_SECONDS`) cooldown.
* **Resolution:** Verify `GROQ_API_KEY` is active (used by Orpheus fallback) and inspect Render logs for `Edge-TTS` or `Groq Orpheus TTS fallback` debug messages. Note text-based interviews continue uninterrupted because TTS runs asynchronously in `persistent_tts_queue`.

### Incident E: Startup Failure After Deploying New Table/Column
* **Symptoms:** Endpoint fails with SQLAlchemy `UndefinedTable` or `UndefinedColumn` on Neon PostgreSQL.
* **Root Cause:** Render start/build command deployed new code without running `alembic upgrade head` against the production Neon `DATABASE_URL`.
* **Resolution:** Run `alembic upgrade head` against production `DATABASE_URL` (or include it in Render's Pre-Deploy Command / Build Command) and re-check `alembic current`. Note migrations `4f8e9a1b2c3d` and `5a9c3e2d1f0a` inspect existing tables/columns so re-running `upgrade head` is idempotent.
