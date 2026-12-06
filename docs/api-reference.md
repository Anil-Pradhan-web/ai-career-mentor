# API & WebSocket Reference

| Environment | Base URL | Interactive Swagger |
| :--- | :--- | :--- |
| **Local Dev** | `http://localhost:8000` | `http://localhost:8000/docs` |
| **Production** | `https://ai-career-mentor-anil.onrender.com` | `https://ai-career-mentor-anil.onrender.com/docs` |

---

## 1. Authentication & Error Contract

### Bearer JWT Authentication
All protected routes require:
```http
Authorization: Bearer <access_token>
```
* **Signing:** `HS256` (`backend/app/core/security.py`).
* **Lifetimes:** `access_token` expires in `60` minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`); `refresh_token` expires in `30` days (`REFRESH_TOKEN_EXPIRE_DAYS`). Refresh tokens carry `"type": "refresh"` and are rejected by `get_current_user` on normal API/WebSocket routes.

### Standard Error Payloads
FastAPI exception handlers in `backend/app/main.py` return normalized JSON:
```json
{
  "detail": "Human-readable error or rate-limit message"
}
```
| HTTP Status | Condition |
| :--- | :--- |
| `400` | Business validation failure (e.g., duplicate registration email, non-PDF file, file `> 5 MB`, invalid PDF magic bytes, empty `target_role`) |
| `401` | Invalid email/password, expired/malformed JWT, or Google token verification error |
| `404` | Owned record (`session_id`, `roadmap_id`, `analysis_id`, `career_analysis.id`) does not exist for the authenticated user |
| `422` | Pydantic request validation failure (`detail` contains FastAPI error list), or uploaded PDF has no extractable text |
| `429` | SlowAPI IP limit exceeded (`15/min` on auth, `1000/hr` global) **or** per-user `DAILY_LIMIT_*` / `GAP_BLOCK_DAYS_*` active |
| `500` | Unexpected server exception (sanitized message; no stack trace leaked to client) |
| `503` | `GET /health` when PostgreSQL/SQLite connectivity fails (`SELECT 1`) |

---

## 2. Health & Diagnostics

### `GET /` · `GET /ping` · `GET /health`
No authentication required.

```bash
curl -s https://ai-career-mentor-anil.onrender.com/ping
# {"pong":true}

curl -s https://ai-career-mentor-anil.onrender.com/health
```

**`GET /health` Response (`200 OK` or `503 Service Unavailable`):**
```json
{
  "status": "ok",
  "service": "AI Career Mentor API",
  "version": "1.0.0",
  "provider": "groq",
  "model": "openai/gpt-oss-120b",
  "database": { "status": "connected", "latency_ms": 4.12 },
  "cache_redis": { "status": "connected" },
  "llm_service": {
    "configured": true,
    "primary_provider": "groq",
    "active_model": "openai/gpt-oss-120b"
  },
  "timestamp": "2026-12-06T10:00:00.000000+00:00"
}
```
(`cache_redis.status` reports `"connected"`, `"degraded"`, or `"in-memory-fallback"` when `REDIS_URL` is unset/disabled.)

---

## 3. Authentication (`/auth`)

`/auth/register` and `/auth/login` enforce SlowAPI IP throttling at `15/minute` (`AUTH_RATE_LIMIT`).

| Method | Path | Request Body | Response (`200`) |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | `{ "name": "Anil", "email": "a@example.com", "password": "..." }` | `TokenResponse` |
| `POST` | `/auth/login` | `{ "email": "a@example.com", "password": "..." }` | `TokenResponse` |
| `POST` | `/auth/google` | `{ "credential": "<Google ID JWT or ya29.* access token>" }` | `TokenResponse` |
| `POST` | `/auth/refresh` | `{ "refresh_token": "<refresh_jwt>" }` | `TokenResponse` |

**`TokenResponse`:**
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<refresh_jwt>",
  "token_type": "bearer",
  "name": "Anil",
  "email": "a@example.com"
}
```
`/auth/google` auto-detects access tokens (`ya29.` or `< 2` dots) and verifies them via Google's `userinfo` endpoint; otherwise validates an OIDC ID token against `GOOGLE_CLIENT_ID` (`clock_skew_in_seconds=10`).

---

## 4. Resume Analyzer (`/resume` · JWT Required)

### `POST /resume/upload`
Extracts PDF text only (`multipart/form-data` with `file`, max `5 MB`, `.pdf` + `%PDF-` header required). Does not charge daily quota.
* **Response (`200`):** `{ "filename": "cv.pdf", "char_count": 3100, "preview": "...", "full_text": "..." }`

### `POST /resume/analyze`
Runs deterministic ATS scoring + RAG benchmark evaluation + LLM analysis (`150s` timeout, 7-day Redis cache, deterministic fallback).
* **Form Data:** `file` (PDF, max `5 MB`), `target_role` (optional `string`)
* **Query Params:** `provider` (`"groq"` | `"google"`, optional)
* **Quota:** `DAILY_LIMIT_RESUME=1`, `GAP_BLOCK_DAYS_RESUME=5` (skipped if deterministic fallback ran)

**Example Response (`200 OK`):**
```json
{
  "filename": "resume.pdf",
  "char_count": 3140,
  "cached": false,
  "analysis": {
    "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "soft_skills": ["Problem Solving", "Technical Communication"],
    "years_of_experience": 0.0,
    "experience_breakdown": [],
    "top_strengths": ["Built multi-agent FastAPI backend with 193 automated tests"],
    "skill_gaps": ["Kubernetes", "Redis Caching"],
    "ats_score": 76,
    "ats_score_breakdown": {
      "keywords": 27,
      "achievements": 21,
      "action_verbs": 16,
      "formatting_and_length": 12
    },
    "prioritized_gaps": {
      "critical": ["Kubernetes"],
      "differentiators": ["Redis Caching"],
      "bonus": ["Prometheus"]
    },
    "rag_benchmarks": { "...": "..." },
    "recruiter_pitch": "I am a backend-focused software engineer experienced in Python, FastAPI, and PostgreSQL..."
  }
}
```

---

## 5. Career Roadmap (`/roadmap` · JWT Required)

| Method | Path | Purpose | Quota |
| :--- | :--- | :--- | :--- |
| `POST` | `/roadmap/generate` | Generate 8-week gap-verified curriculum with enriched resources | `1/day` + `5-day` gap block |
| `GET` | `/roadmap/history` | List user's saved roadmaps (newest first) | None |
| `PUT` | `/roadmap/{roadmap_id}/toggle-week/{week_number}?completed=true` | Mark/toggle completion state of week `week_number` | None |
| `DELETE` | `/roadmap/{roadmap_id}` | Delete a saved roadmap | None |

**`POST /roadmap/generate` Request (`RoadmapRequest`):**
```json
{
  "target_role": "Backend Developer",
  "skill_gaps": ["Kubernetes", "Redis"],
  "provider": "groq",
  "experience_level": "intermediate",
  "learning_style": "balanced"
}
```

**Response (`200 OK` — `RoadmapResponse`):**
```json
{
  "id": "uuid",
  "target_role": "Backend Developer",
  "weeks": [
    {
      "week": 1,
      "topic": "Containerizing FastAPI Services with Multi-Stage Docker Builds",
      "skill_gap_addressed": "Kubernetes",
      "estimated_hours": 12,
      "mini_project": "Build and run a multi-stage FastAPI + Postgres Compose stack",
      "prerequisites": ["Basic Linux CLI"],
      "success_criteria": "Container builds under 200MB and passes /health check",
      "why_it_matters": "Production Kubernetes workloads start with reproducible minimal images.",
      "youtube_resources": ["https://..."],
      "article_resources": ["https://..."],
      "github_resources": ["https://..."],
      "official_docs": ["https://..."],
      "practice_resources": ["https://..."],
      "explore_more_questions": ["..."],
      "completed": false
    }
  ]
}
```

---

## 6. Market Intelligence (`/market` · JWT Required)

* **`GET /market/config`** — Returns wizard options: `33` `roles`, `100` `companies`, `21` `locations`, and `seniorities` (`Intern`, `Junior`, `Middle`, `Senior`).
* **`GET /market/history?limit=10`** — Returns saved `MarketAnalysis` items (`limit` `1..50`).
* **`DELETE /market/{analysis_id}`** — Deletes a saved market analysis.
* **`GET /market/trends`** — Required query params: `role`, `location`; optional: `seniority`, `provider`. Quota: `DAILY_LIMIT_MARKET=1` (only charged when `is_live` is `true`).

**`GET /market/trends?role=Software+Engineer&location=Bangalore,+India` Response (`200 OK`):**
```json
{
  "role": "Software Engineer",
  "location": "Bangalore, India",
  "seniority": "mid",
  "market_trend": "Growing demand for cloud-native backend engineers",
  "salary_range": {
    "min": 1200000.0,
    "max": 2800000.0,
    "currency": "INR",
    "formatted": "₹12.0L – ₹28.0L per annum"
  },
  "hiring_volume": "Active hiring across product & SaaS firms",
  "top_skills_freq": [{ "skill": "Python", "frequency": 80 }],
  "hiring_companies": [{ "name": "Flipkart", "hiring_status": "Verified in sources" }],
  "summary": "Live market summary strictly grounded in retrieved Tavily sources.",
  "sources": ["https://..."],
  "provider": "groq",
  "is_live": true,
  "negotiation_tactics": { "base_salary_leverage": "...", "equity_and_bonuses": "...", "counter_offer_playbook": "..." },
  "emerging_signals": [{ "domain": "AI Infra", "growth_factor": null, "recommended_focus": "..." }]
}
```

---

## 7. LinkedIn Optimizer (`/linkedin` · JWT Required)

### `POST /linkedin/optimize`
Uses the user's latest saved `Resume` and `MarketAnalysis` (cached 7 days by content hash). Quota: `DAILY_LIMIT_LINKEDIN=1`, `GAP_BLOCK_DAYS_LINKEDIN=0`.
* **Body:** `{ "target_role": "Software Engineer", "provider": "groq" }`
* **Response (`200`):** `{ "strategy": { "headlines": ["..."], "about_section": "...", "demanding_skills": ["..."], "ats_keywords_to_inject": ["..."], "recruiter_search_trends": ["..."], "profile_density_advice": "...", "certifications": ["..."], "outreach_templates": [{ "target": "Technical Recruiter", "subject": "...", "message": "..." }], "featured_post_draft": "..." }, "cached": false }`

---

## 8. Career History & User Stats (`/career`, `/user` · JWT Required)

| Method | Path | Query / Param | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/career/history` | — | Lists persisted `CareerAnalysis` snapshots |
| `DELETE` | `/career/history/{id}` | `id` | Deletes a `CareerAnalysis` record |
| `GET` | `/user/profile` | — | `{ id, name, email, created_at }` |
| `GET` | `/user/stats` | `tz_offset` (`-840..840`) | Timezone-adjusted streak, weekly/monthly activity, `lastResume`, `usageToday`, `dailyLimits`, `gapBlocks`, `activityLog` |

---

## 9. Mock Interview (`/interview` · REST & WebSocket)

### REST Session Management (JWT Required)
* **`GET /interview/history`** → `{ "history": [{ id, target_role, company_name, mode, role_level, created_at, score, status }] }`
* **`GET /interview/{session_id}`** → `{ id, target_role, role, company_name, mode, role_level, score, status, created_at, chat_history, scorecard }`
* **`DELETE /interview/{session_id}`** → `{ "message": "Interview deleted successfully" }`

### WebSocket Arena: `WS /interview/ws/{session_id}`

#### Connection & Auth
* **Query Parameters:** `role` (default `"Software Engineer"`), `company`, `company_style`, `company_tier` (default `"other"`), `token` (optional), `provider` (default `"groq"`), `tts_enabled` (default `true`).
* **JWT Extraction Order:**
  1. `?token=<access_jwt>` query param
  2. `Sec-WebSocket-Protocol` (`access_token, <jwt>` or `bearer, <jwt>` or `<jwt>`)
  3. `Authorization: Bearer <jwt>` header
  4. Initial client JSON frame `{"type": "auth", "token": "<jwt>"}` within `4.0s` (closes `1008` if invalid/missing)
* **Quota Gate:** Checked on connect (`1/day` + `5-day` gap block → sends `type: "rate_limit"` and closes `1013`). Usage is charged **only once `>= 2` candidate turns have been evaluated**.

#### Client → Server Frames
* **Heartbeat:** `"__ping__"` or `{"type": "ping"}` → server replies `"__pong__"`
* **Toggle Audio:** `{"type": "tts_preference", "enabled": false}` (increments `tts_generation`, drops queued audio)
* **Early Wrap-Up:** `{"action": "conclude_early"}` / `{"action": "wrap_up"}` or `"__conclude__"` / `"wrap_up_early"`
* **Answer / Code:** Plain text string or `{"content": "..."}` / `{"text": "..."}` (truncated at `MAX_CANDIDATE_MESSAGE_CHARS = 12000`)

#### Server → Client Frames
* **`session_resume`:** Restores saved `messages`, `question_number`, `total_questions`, `phase_title`, `requires_code`, `problem_card`, `completed`, `score`, `feedback`, and `scorecard` (closes `1000` immediately if already completed).
* **`interviewer_stream`:** Real-time 8-word streaming tokens `{ "role": "interviewer_stream", "content": "...", "fragment": "..." }`.
* **`audio`:** Base64 audio fragment `{ "role": "interviewer", "audio": "<b64>", "format": "mp3" | "wav", "fragment": true }`.
* **`question`:** Committed turn frame containing optional `problem_card` (`{ title, statement, example, constraints, starter_code, starter_language }`), `is_follow_up`, `is_clarification`, `requires_code`.
* **`concluding` & `feedback`:** Final wrap-up message followed by structured `scorecard` (`overall_score`, `hiring_verdict`, `executive_summary`, `category_scores`, `strengths`, `improvements`, `advice`, `question_reviews`), `"Interview Completed."`, and close `1000`.
