# API & WebSocket Reference

Base paths:
* **Local Backend:** `http://localhost:8000`
* **Production Backend:** `https://ai-career-mentor-anil.onrender.com`
* **Interactive Swagger UI:** `<base-url>/docs`

All protected routes require an `Authorization: Bearer <access_token>` header (`HS256` JWT issued by `/auth/*`).

---

## 1. Authentication, Errors & Rate Limiting

### JWT Authentication (`backend/app/core/security.py`)
* **Access token:** `HS256`, default TTL `60` minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`).
* **Refresh token:** `HS256`, default TTL `30` days (`REFRESH_TOKEN_EXPIRE_DAYS`). Refresh tokens are rejected on normal API/WebSocket routes (`type == "refresh"`).

### Common HTTP Error Codes
| Status | Meaning |
| :--- | :--- |
| `400` | Validation/business rule error (e.g., email already registered, non-PDF upload, >5 MB file, empty `target_role`) |
| `401` | Missing, expired, or invalid JWT / invalid login credentials |
| `404` | Requested resource (`session_id`, `roadmap_id`, `analysis_id`, `career_analysis.id`) not found for user |
| `422` | Pydantic request validation failed, or PDF contained no extractable text |
| `429` | SlowAPI IP rate limit exceeded **or** per-user `DAILY_LIMIT_*` / `GAP_BLOCK_DAYS_*` reached |
| `500` | Unhandled server error |
| `503` | Database unreachable on `GET /health` |

---

## 2. Health & Diagnostics (`app/main.py`)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | None | Welcome payload (`message`, `docs`, `health`). |
| `GET` | `/ping` | None | Lightweight keep-alive returning `{"pong": true}` (used by cron-job.org). |
| `GET` | `/health` | None | Executes `SELECT 1` on PostgreSQL/SQLite, pings Redis (or reports `in-memory-fallback`), and checks `settings.is_configured`. Returns `200` (`status: "ok"`) or `503` (`status: "unhealthy"`). |

---

## 3. Auth (`/auth`)

Rate limit: `/auth/register` and `/auth/login` enforce `15/minute` per client IP (`AUTH_RATE_LIMIT`).

### `POST /auth/register`
* **Body:** `{ "name": "string", "email": "user@example.com", "password": "string" }`
* **Response (`200`):** `TokenResponse` `{ access_token, refresh_token, token_type: "bearer", name, email }`

### `POST /auth/login`
* **Body:** `{ "email": "user@example.com", "password": "string" }`
* **Response (`200`):** `TokenResponse`

### `POST /auth/google`
* **Body:** `{ "credential": "<Google ID token or OAuth access token>" }`
* **Response (`200`):** `TokenResponse` (creates user with `hashed_pw=None` if new)

### `POST /auth/refresh`
* **Body:** `{ "refresh_token": "<refresh_jwt>" }`
* **Response (`200`):** Fresh `TokenResponse`

---

## 4. Resume (`/resume` — JWT Required)

### `POST /resume/upload`
Extract text from a PDF without running AI analysis or charging daily quota.
* **Multipart Form:** `file` (`.pdf`, max `5 MB`)
* **Response (`200`):** `{ filename, char_count, preview, full_text }`

### `POST /resume/analyze`
Runs deterministic ATS scoring + RAG role alignment + LLM extraction (with 7-day Redis cache and deterministic fallback).
* **Multipart Form:** `file` (`.pdf`, max `5 MB`), `target_role` (optional string)
* **Query Param:** `provider` (`"groq"` | `"google"`, optional)
* **Quota:** `DAILY_LIMIT_RESUME = 1`, `GAP_BLOCK_DAYS_RESUME = 5` (skipped if deterministic fallback ran)
* **Response (`200`):**
  ```json
  {
    "filename": "resume.pdf",
    "char_count": 3240,
    "cached": false,
    "analysis": {
      "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
      "soft_skills": ["Problem Solving"],
      "years_of_experience": 0.0,
      "experience_breakdown": [],
      "top_strengths": ["..."],
      "skill_gaps": ["Kubernetes"],
      "ats_score": 78,
      "ats_score_breakdown": {
        "keywords": 28,
        "achievements": 22,
        "action_verbs": 16,
        "formatting_and_length": 12
      },
      "prioritized_gaps": {
        "critical": ["..."],
        "differentiators": ["..."],
        "bonus": ["..."]
      },
      "rag_benchmarks": { "...": "..." },
      "recruiter_pitch": "I am..."
    }
  }
  ```

---

## 5. Career Roadmap (`/roadmap` — JWT Required)

### `POST /roadmap/generate`
Generates an 8-week roadmap tailored to latest saved resume + skill gaps, enriched with verified learning resources.
* **Body (`RoadmapRequest`):**
  ```json
  {
    "target_role": "Backend Developer",
    "skill_gaps": ["Kubernetes", "Redis"],
    "provider": "groq",
    "experience_level": "intermediate",
    "learning_style": "balanced"
  }
  ```
* **Quota:** `DAILY_LIMIT_ROADMAP = 1`, `GAP_BLOCK_DAYS_ROADMAP = 5` (skipped if programmatic fallback ran)
* **Response (`200`):** `RoadmapResponse` `{ id, target_role, weeks: RoadmapWeek[] }` where each `RoadmapWeek` contains `week`, `topic`, `skill_gap_addressed`, `estimated_hours`, `mini_project`, `prerequisites`, `success_criteria`, `why_it_matters`, `youtube_resources`, `article_resources`, `github_resources`, `official_docs`, `practice_resources`, `explore_more_questions`, `completed`.

### `GET /roadmap/history`
Returns saved `CareerRoadmap` records for the current user (newest first).

### `PUT /roadmap/{roadmap_id}/toggle-week/{week_number}`
* **Query Param:** `completed` (optional boolean; toggles current state if omitted)
* **Response (`200`):** Updated `steps` list for the roadmap.

### `DELETE /roadmap/{roadmap_id}`
Deletes a saved roadmap owned by the current user.

---

## 6. Market Intelligence (`/market` — JWT Required)

### `GET /market/config`
Returns wizard configuration lists from `app/core/interview/constants.py`: `33` `roles`, `100` `companies`, `21` `locations`, and `seniorities`.

### `GET /market/trends`
Queries live Tavily search + short-snippet page scraping, runs deterministic regex extraction, and enriches with a single search-grounded LLM summary.
* **Query Params:** `role` (required), `location` (required), `seniority` (optional), `provider` (`"groq"` | `"google"`, optional)
* **Quota:** `DAILY_LIMIT_MARKET = 1` (only charged if `is_live: true`)
* **Response (`200`):** `MarketTrendsResponse` `{ role, location, seniority, market_trend, salary_range, hiring_volume, top_skills_freq, hiring_companies, summary, sources, provider, is_live, negotiation_tactics, emerging_signals }`

### `GET /market/history?limit=10`
Fetches user's saved `MarketAnalysis` history (`limit` between `1` and `50`).

### `DELETE /market/{analysis_id}`
Deletes a specific saved `MarketAnalysis`.

---

## 7. LinkedIn Optimizer (`/linkedin` — JWT Required)

### `POST /linkedin/optimize`
Uses the user's latest saved `Resume` and `MarketAnalysis` (cached for 7 days by content hash + role + provider).
* **Body (`LinkedInOptimizeRequest`):** `{ "target_role": "Software Engineer", "provider": "groq" }`
* **Quota:** `DAILY_LIMIT_LINKEDIN = 1`, `GAP_BLOCK_DAYS_LINKEDIN = 0` (skipped on programmatic fallback)
* **Response (`200`):** `{ "strategy": { headlines, about_section, demanding_skills, ats_keywords_to_inject, recruiter_search_trends, profile_density_advice, certifications, outreach_templates, featured_post_draft }, "cached": false }`

---

## 8. Career Full Analysis & User Stats (`/career`, `/user` — JWT Required)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/career/history` | Lists persisted `CareerAnalysis` records for the current user. |
| `DELETE` | `/career/history/{id}` | Deletes a saved `CareerAnalysis` record. |
| `GET` | `/user/stats?tz_offset=0` | Returns aggregated dashboard stats (`user`, `lastResume`, `analysisHistory`, `roadmapHistory`, `interviewHistory`, `usageToday`, `dailyLimits`, `gapBlocks`, `todayActionCount`, `streak`, `weeklyActivity`, `monthlyActivity`, `activityLog`). |
| `GET` | `/user/profile` | Returns `{ id, name, email, created_at }`. |

---

## 9. Mock Interview (`/interview` — REST & WebSocket)

### REST Endpoints (JWT Required)
* `GET /interview/history` → `{ "history": [{ id, target_role, company_name, mode, role_level, created_at, score, status }] }`
* `GET /interview/{session_id}` → Full session detail including visible `chat_history` (with `session_meta` stripped) and `scorecard`.
* `DELETE /interview/{session_id}` → Deletes a session owned by the user.

### WebSocket Endpoint: `WS /interview/ws/{session_id}`
* **Query Params:** `role` (default `"Software Engineer"`), `company`, `company_style`, `company_tier` (default `"other"`), `token` (optional fallback), `provider` (default `"groq"`), `tts_enabled` (default `true`).
* **Authentication (checked in order):**
  1. `?token=<access_jwt>` query param
  2. `Sec-WebSocket-Protocol` (`access_token, <access_jwt>` or `<access_jwt>`)
  3. `Authorization: Bearer <access_jwt>` header
  4. Post-accept JSON frame `{"type": "auth", "token": "<access_jwt>"}` within `4s` (closes with code `1008` if missing/invalid)
* **Quota Charging:** Checked on connect (`DAILY_LIMIT_INTERVIEW = 1`, `GAP_BLOCK_DAYS_INTERVIEW = 5`; closes with code `1013` and `type: "rate_limit"` frame if blocked). Quota is **only charged once minimum engagement is met (`>= 2` evaluated answers)**.

#### Client → Server Frames
* Heartbeat: `"__ping__"` or `{"type": "ping"}` → server replies `"__pong__"`
* Toggle audio mid-session: `{"type": "tts_preference", "enabled": false}`
* Early conclusion: `{"action": "conclude_early"}` / `{"action": "wrap_up"}` or `"__conclude__"` / `"wrap_up_early"`
* Candidate answer / code: plain text string or `{"content": "..."}` / `{"text": "..."}` (capped at `MAX_CANDIDATE_MESSAGE_CHARS`)

#### Server → Client Frames
| Type / Shape | Payload Purpose |
| :--- | :--- |
| `{"role": "system", "content": "..."}` | Connection status / wrap-up notice |
| `{"role": "system", "type": "session_resume", ...}` | Restores existing `messages`, `question_number`, `phase_title`, `requires_code`, `problem_card`, and `scorecard` (if completed) |
| `{"role": "interviewer_stream", "content": "...", "fragment": "..."}` | Real-time 8-word streaming tokens |
| `{"role": "interviewer", "audio": "<b64>", "format": "mp3" \| "wav", "fragment": true}` | Base64 Edge-TTS (`mp3`) or Groq Orpheus (`wav`) sentence audio |
| `{"role": "interviewer", "type": "question", "question_number": 1..6, ...}` | Committed turn metadata (`is_follow_up`, `is_clarification`, `requires_code`, `problem_card`) |
| `{"role": "interviewer", "type": "concluding", ...}` | Final closing message before scorecard generation |
| `{"role": "interviewer", "type": "feedback", "content": "...", "scorecard": {...}, "score": 82.0}` | Final 360° scorecard (followed by `system` `"Interview Completed."` and WebSocket close `1000`) |
| `{"role": "system", "type": "rate_limit" \| "error", "content": "..."}` | Quota exceeded (`1013`) or error notice (`1011`/`1008`) |
