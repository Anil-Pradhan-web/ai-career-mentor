# Architecture Overview

AI Career Mentor is structured as a two-package monorepo (`backend/` + `frontend/`) where the **FastAPI backend** follows a vertical-slice domain module layout (`app/modules/*`) backed by shared core engines (`app/core/*`) and a unified LLM routing layer (`app/agents/registry.py` and `app/core/llm_client.py`).

---

## 1. Repository Layout

```text
ai-career-mentor/
├── .github/
│   ├── workflows/ci.yml                 # 3-job parallel CI (Backend tests, Postgres migrations, Frontend build/audit)
│   └── dependabot.yml                   # Weekly grouped minor/patch dependency updates
├── backend/
│   ├── alembic/versions/                # 6 sequential SQLAlchemy schema migrations
│   ├── app/
│   │   ├── main.py                      # FastAPI factory, lifespan, middleware stack, /health & /ping
│   │   ├── deps.py                      # Auth dependency re-exports (get_current_user)
│   │   ├── agents/registry.py           # Shared HTTP client pool, circuit breakers, model rotation, JSON parser
│   │   ├── api/                         # Thin router exports + /career history endpoints
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic BaseSettings + production SQLite/SECRET_KEY guards
│   │   │   ├── database.py              # SQLAlchemy engine & SessionLocal
│   │   │   ├── security.py              # bcrypt hashing & HS256 JWT access/refresh tokens
│   │   │   ├── cache.py                 # 7-day Redis AI response cache + in-memory fallback
│   │   │   ├── limiter.py               # SlowAPI proxy-aware IP limiter (CF / X-Forwarded-For / X-Real-IP)
│   │   │   ├── rate_limit.py            # Per-user DAILY_LIMIT_* & GAP_BLOCK_DAYS_* enforcement
│   │   │   ├── llm_config.py            # Per-agent model/temperature/fallback profiles
│   │   │   ├── llm_client.py            # Typed LLM invocation wrappers per agent
│   │   │   ├── search_engine.py         # Roadmap link verification & resource search (DDGS + HTTP checks)
│   │   │   ├── interview/               # WebSocket orchestrator, prompts, evaluator, feedback, guardrails, constants
│   │   │   ├── market/service.py        # Tavily search, page scraping & deterministic regex extraction
│   │   │   ├── resume/ats_engine.py     # Deterministic ATS scoring, alias canonicalization & RAG alignment
│   │   │   ├── roadmap/                 # Structure/batch agents, JSON repair & skill-gap coverage validator
│   │   │   └── voice/voice_engine.py    # Edge-TTS primary + Groq Orpheus WAV fallback + LRU audio cache
│   │   ├── ai/                          # Standalone AI client/embedding/vector primitives (covered in subsystem tests)
│   │   ├── models/                      # ORM models (models.py) & Pydantic schemas (schemas.py, validation.py)
│   │   └── modules/                     # Vertical slices: auth, resume, roadmap, market, linkedin, interview, user
│   ├── data/resume_rag_pipeline.json    # Benchmark role skills & toolchains for resume alignment
│   ├── requirements.txt
│   └── tests/                           # 193 tests (unit, accuracy, production readiness, and E2E tiers 1–4)
└── frontend/
    ├── src/
    │   ├── App.tsx                      # GoogleOAuthProvider + AuthProvider + BrowserRouter + Toaster
    │   ├── routes.tsx                   # Public routes & ProtectedRoute dashboard layout + lazy InterviewPage
    │   ├── context/AuthContext.tsx      # JWT & Google login state
    │   ├── components/                  # Feature panels, landing sections, dashboard layout, interview UI
    │   ├── pages/                       # Landing, Login, Register, Overview, Resume, Roadmap, Market, LinkedIn, Interview
    │   └── services/                    # Axios API clients per module
    ├── package.json
    ├── tsconfig.json
    └── vercel.json                      # SPA history fallback rewrite + security headers
```

> **Note on `backend/app/ai/` and `langgraph`:** Live HTTP/WebSocket handlers route through `app/core/llm_client.py` + `app/agents/registry.py` (for REST endpoints) and `app/core/interview/llm.py` (for async interview streaming). `backend/app/ai/` (`UnifiedLLMClient`, `RemoteEmbeddingsClient`, `VectorStore`) is currently tested as an isolated subsystem (`tests/test_ai_subsystem.py`), and `langgraph` is declared in `requirements.txt` while production pipelines currently execute directly across `app/modules/*` and `app/core/*`.

---

## 2. LLM Routing & Failover Architecture

Every AI call passes through `LLMConfigManager` (`backend/app/core/llm_config.py`), which resolves provider/model overrides in priority order (`runtime provider arg` → `AGENT_<NAME>_* env vars` → `AGENT_PROFILES` → `GROQ_MODEL`/`GOOGLE_MODEL` pools).

### Default Failover Chain
1. **Groq Primary Pool (`GROQ_MODEL`):** `openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`
2. **Google Gemini Failover (`GOOGLE_MODEL`):** `gemini-2.5-flash` → `gemini-2.5-flash-lite`
3. **Deterministic / Programmatic Fallbacks:**
   * **Resume:** `analyze_resume_deterministically` + `evaluate_rag_alignment`
   * **Roadmap:** `_generate_fallback_roadmap` (rule-based 8-week curriculum covering supplied skill gaps)
   * **Market:** `extract_metrics_deterministic` from retrieved Tavily documents (`is_live=False` if no live sources exist)
   * **LinkedIn:** `_get_fallback_linkedin_strategy`
   * **Interview Evaluator:** `_rule_based_evaluation` (`evaluator.py`) and `build_fallback_feedback_report` (`feedback.py`)

In `backend/app/agents/registry.py`, transient `429` rate-limit or `404` model errors rotate across candidate models first before tripping a per-provider circuit breaker (`_CB_FAIL_THRESHOLD = 4`, cooldown `20s`–`60s`; `3600s` on `401`/`402`/`403` permanent auth/billing errors) and failing over to the next configured provider.

---

## 3. Adaptive Mock Interview Flow

The mock interview subsystem (`backend/app/core/interview/`) runs a **6-phase fresher interview** over a persistent WebSocket (`WS /interview/ws/{session_id}`):

1. **Q1 · Warm Introduction**
2. **Q2 · Core CS Fundamentals** (selected dynamically from `CORE_CS_QUESTION_TOPICS`, avoiding recent user interview questions)
3. **Q3 · LeetCode Coding Challenge** (renders a `ProblemCard` + lazy-loaded Monaco Editor in `InterviewInterface.tsx`, `requires_code=True`)
4. **Q4 · Resume Project Discussion** (grounded in compressed latest parsed `Resume`)
5. **Q5 · Role Domain & Simple Design** (calibrated to role category: `swe`, `data_ai`, `infra_cloud`, `security`, `product_design`, `gaming`, `specialized`)
6. **Q6 · Company Domain & Culture Fit** (calibrated to `100` `COMPANY_PROFILES`)

```mermaid
sequenceDiagram
    participant C as Candidate Browser
    participant WS as FastAPI WebSocket Manager
    participant E as Private Evaluator (LLM Judge)
    participant I as Interviewer Stream (Groq/Gemini)
    participant TTS as Edge-TTS / Orpheus Queue
    participant DB as PostgreSQL

    C->>WS: Connect WS /interview/ws/{session_id} (JWT via subprotocol)
    WS->>DB: Load user, resume summary, history & topic exclusions
    WS->>I: Stream Q1 turn (8-word fragments + TTS sentence batching)
    I-->>C: interviewer_stream fragments
    I->>TTS: Enqueue clean sentences (non-blocking asyncio.Queue)
    TTS-->>C: Base64 mp3/wav audio chunks
    WS-->>C: Final question JSON frame (persisted to DB)

    loop Each Candidate Turn (up to Q6 + max 1 probe/phase)
        C->>WS: Candidate text / code / conclude_early action
        WS->>WS: Increment tts_generation (cancel stale audio)
        WS->>E: evaluate_answer(phase, question, answer)
        E-->>WS: Private AnswerEvaluation (score, verdict, next_action)
        alt Verdict weak (hint) or strong follow-up probe
            WS->>I: Stream follow-up / hint (stays on current phase)
        else Advance or session complete
            WS->>I: Stream next phase question OR concluding remark
        end
        opt After Q6 or early conclude
            WS->>I: Generate structured 360-degree JSON scorecard
            WS->>WS: reconcile_scorecard_with_evidence() + combine_final_score()
            WS-->>C: feedback frame + completed event
        end
    end
```

---

## 4. Database Schema

All ORM models are defined in `backend/app/models/models.py`, `backend/app/modules/auth/models.py`, and `backend/app/modules/user/models.py` (with `daily_analytics` created via Alembic migration `37afd80d5cd7` and extended in `4f8e9a1b2c3d`):

```mermaid
erDiagram
    USERS ||--o{ RESUMES : uploads
    USERS ||--o{ CAREER_ROADMAPS : generates
    USERS ||--o{ MARKET_ANALYSES : queries
    USERS ||--o{ INTERVIEW_SESSIONS : practices
    USERS ||--o{ ACTIVITY_LOGS : records
    USERS ||--o{ CAREER_ANALYSES : stores

    USERS {
        string id PK
        string email UK
        string name
        string hashed_pw "nullable for Google OAuth"
        datetime created_at
    }
    RESUMES {
        string id PK
        string user_id FK
        string filename
        json parsed_content
        text raw_text
        datetime uploaded_at
    }
    CAREER_ROADMAPS {
        string id PK
        string user_id FK
        string target_role
        json steps
        datetime created_at
    }
    MARKET_ANALYSES {
        string id PK
        string user_id FK
        string target_role
        string location
        json analysis
        datetime created_at
    }
    INTERVIEW_SESSIONS {
        string id PK
        string user_id FK
        string target_role
        json chat_history "includes session_meta envelope"
        float score
        string status "in_progress | completed"
        datetime created_at
        datetime completed_at
    }
    ACTIVITY_LOGS {
        string id PK
        string user_id FK
        string action
        string feature
        datetime created_at
    }
    CAREER_ANALYSES {
        string id PK
        string user_id FK
        string target_role
        string location
        json resume_analysis
        json market_analysis
        json roadmap
        json linkedin_strategy
        json executive_summary
        datetime created_at
    }
```

---

## 5. Middleware, Caching & Rate Limiting

### Middleware Execution Order (`backend/app/main.py`)
Because Starlette applies middleware LIFO (last added wraps outermost), `app/main.py` registers:
1. Logging middleware (`→ METHOD /path | Origin` and latency logging)
2. `SlowAPIMiddleware`
3. `CORSMiddleware` (outermost, ensuring `429` and `500` error responses still return valid CORS headers for configured origins and `https://*.vercel.app` / localhost ports)

### Caching & Abuse Protection
* **AI Response Cache (`backend/app/core/cache.py`):** Caches SHA-256 keyed responses (`ai_cache:{prefix}:{hash}`) for **7 days** (`604,800s`) in Upstash Redis (falling back to in-memory dictionary if Redis is offline; bypassed when `settings.DEBUG` is `True`). Cache hits on Resume, Roadmap, and LinkedIn return saved analysis immediately with zero LLM token usage (daily user quota still increments unless using deterministic fallback).
* **IP Rate Limiting (`backend/app/core/limiter.py`):** SlowAPI extracts client IP via `cf-connecting-ip` → `x-forwarded-for` (first hop) → `x-real-ip` → remote address. Production defaults to `10000/day, 1000/hour` globally and `15/minute` (`AUTH_RATE_LIMIT`) on `/auth/register` and `/auth/login`.
* **Per-User Feature Quotas & Gap Blocks (`backend/app/core/rate_limit.py`):** Tracked in Upstash Redis (`usage:{uid}:{feature}:{YYYY-MM-DD}` and `usage_block:{uid}:{feature}`), bypassed only when `settings.DEBUG` is `True`:
  * `interview`: `1/day` + `5-day` gap block after completion
  * `roadmap`: `1/day` + `5-day` gap block
  * `resume`: `1/day` + `5-day` gap block
  * `linkedin`: `1/day` (`0-day` gap block)
  * `market`: `1/day` (no gap block)
