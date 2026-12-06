# Security Controls, Rate Limiting & Free-Tier Capacity Model

---

## 1. Trust Boundaries & Input Hardening

| Boundary | Enforcement Implemented in Repo | Location |
| :--- | :--- | :--- |
| **PDF Upload** | Enforces `.pdf` suffix, `ALLOWED_PDF_MIME_TYPES`, `%PDF-` magic-byte header, and `MAX_RESUME_BYTES = 5 MB`. | [`modules/resume/service.py`](../backend/app/modules/resume/service.py) |
| **Prompt Injection Defense (Resume)** | `sanitize_resume_text` strips `{`, `}`, triple backticks, normalizes whitespace, caps LLM prompt text at `MAX_RESUME_CHARS = 6000`, and isolates text inside an `UNTRUSTED USER INPUT` block. | [`modules/resume/service.py`](../backend/app/modules/resume/service.py) |
| **Prompt Injection Defense (Interview)** | `sanitize_prompt_input` strips `\r\n\t` and control characters from `role`, `company`, `company_style`, and `company_tier` query params (`80`/`240`/`32` char caps). Incoming candidate messages cap at `MAX_CANDIDATE_MESSAGE_CHARS = 12000`. | [`core/interview/prompts.py`](../backend/app/core/interview/prompts.py), [`websocket_manager.py`](../backend/app/core/interview/websocket_manager.py) |
| **Spoken Output Guardrails** | `guardrails.py` strips Markdown markers, meta-prefixes (`Interviewer:`, `Question 1:`), emojis, and role-play phrases, and caps turn word length (`max_words = 220`). | [`core/interview/guardrails.py`](../backend/app/core/interview/guardrails.py) |
| **JWT Token Isolation** | Access tokens carry `"type": "access"` (`60 min`); refresh tokens carry `"type": "refresh"` (`30 days`) and are rejected on API/WebSocket routes. Post-connect `{"type": "auth"}` frames are dropped before chat history so JWTs never leak to LLM prompts or DB records. | [`core/security.py`](../backend/app/core/security.py), [`websocket_manager.py`](../backend/app/core/interview/websocket_manager.py) |
| **Production Config Guards** | When `APP_ENV=production`, `Settings` blocks SQLite URLs and rejects the default placeholder `SECRET_KEY`. | [`core/config.py`](../backend/app/core/config.py) |
| **HTTP Security Headers & CORS** | Vercel attaches `X-Content-Type-Options: nosniff` and `Referrer-Policy: strict-origin-when-cross-origin`. Backend `CORSMiddleware` wraps outermost (LIFO) and strips wildcard `*` origins. | [`frontend/vercel.json`](../frontend/vercel.json), [`app/main.py`](../backend/app/main.py) |

---

## 2. Two-Tier Rate Limiting & Caching Controls

### Tier 1: Reverse-Proxy-Aware IP Limits (`core/limiter.py`)
* `get_real_client_ip` extracts client IP from `cf-connecting-ip` → first hop of `x-forwarded-for` → `x-real-ip` → socket address (preventing all users behind Render/Vercel proxies from colliding on one IP).
* **Global Production Caps:** `10000/day`, `1000/hour` (backed by Upstash Redis; falls back to `memory://` in dev/test or Redis outage).
* **Auth Endpoint Cap:** `15/minute` (`AUTH_RATE_LIMIT`) on `POST /auth/register` and `POST /auth/login`.

### Tier 2: Per-User Feature Quotas & Cooldowns (`core/rate_limit.py`)
Enforced via Redis keys `usage:{user_id}:{feature}:{YYYY-MM-DD}` and `usage_block:{user_id}:{feature}` (bypassed locally when `DEBUG=True`):

| Feature | Daily Limit | Gap Block After Use | Quota Charge Condition |
| :--- | :---: | :---: | :--- |
| `interview` | `1` / day | `5 days` | Charged only once `>= 2` answers are evaluated |
| `resume` | `1` / day | `5 days` | Skipped if deterministic fallback ran (`_is_fallback`) |
| `roadmap` | `1` / day | `5 days` | Skipped if programmatic fallback ran (`used_fallback`) |
| `linkedin` | `1` / day | `0 days` | Skipped if programmatic fallback ran (`_is_fallback`) |
| `market` | `1` / day | `—` | Charged only when `is_live` is `true` |

---

## 3. Groq Free-Tier Capacity & Token Budget Model

### Groq Free Plan Baseline Limits
Default `GROQ_MODEL` rotates across 3 models (`openai/gpt-oss-120b, openai/gpt-oss-20b, qwen/qwen3.8-27b`). On Groq's Free Plan, limits are enforced per-organization and per-model:
* **Per-Model Ceilings:** `30 RPM`, `1,000 RPD`, **`8,000 TPM`**, **`200,000 TPD`** *(confirm live workspace quotas at `console.groq.com/settings/limits`)*.
* **Combined 3-Model Pool:** Up to **`~600,000 TPD`** (`3 × 200K`) + `3,000 RPD` before failing over to Google Gemini (`gemini-2.5-flash` / `gemini-2.5-flash-lite`).

### Estimated Token Footprint per Feature Run (Code-Grounded)

| Feature | LLM Calls / Run | Estimated Tokens / Run | Token Conservation Mechanisms in Code |
| :--- | :---: | :---: | :--- |
| **Resume Analyze** | `1` | `~2,500 – 3,500` | `MAX_RESUME_CHARS=6000`; deterministic ATS in Python (`0` LLM tokens); 7-day Redis cache hit (`0` tokens) |
| **Market Trends** | `1` | `~3,000 – 4,000` | `_compact_llm_context(..., max_chars=7500)` keeps prompt inside `8K TPM`; `run_market_agent` skips second LLM call when live sources exist |
| **Career Roadmap** | `1` *(normally)* | `~3,500 – 5,000` | `max_tokens=4500`; single structure pass normally covers details; 7-day Redis cache hit (`0` tokens) |
| **LinkedIn Optimize** | `1` | `~2,000 – 3,000` | Single structured JSON pass; 7-day Redis cache hit (`0` tokens) |
| **Mock Interview (6 Qs)** | `~14 – 16` | `~18,000 – 25,000` | `reasoning_effort: "low"` on GPT-OSS; evaluator capped at `max_tokens=900`; interview stream capped at `800`; Edge-TTS primary + browser STT (`0` Groq audio tokens unless Orpheus fallback triggers) |

### Operational Capacity Takeaway
* **Primary constraint is `8,000 TPM` (per minute), not `TPD`:** Running `2–3` concurrent Mock Interviews in the exact same minute saturates `openai/gpt-oss-120b`'s `8K TPM` window, immediately triggering automatic model rotation (`gpt-oss-20b` → `qwen3.8-27b`) and Gemini failover.
* **Daily throughput across the 3-model Groq pool (`~600K TPD`) alone:** roughly `24–30` full 6-question Mock Interviews/day or `15–18` complete 5-feature user journeys/day (plus additional headroom from Google Gemini failover and 7-day Redis cache hits).
