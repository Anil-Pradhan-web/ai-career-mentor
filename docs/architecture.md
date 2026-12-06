# Architecture Overview

AI Career Mentor is organized as a modular monorepo combining a **vertical-slice FastAPI backend** (`backend/`) and a **type-safe React 18 SPA** (`frontend/`). Every user-facing AI module separates deterministic validation/scoring from LLM inference so outputs remain grounded, testable, and resilient under free-tier provider limits.

---

## 1. Repository Map

```text
ai-career-mentor/
├── .github/
│   ├── workflows/ci.yml                 # 3 parallel CI jobs (Backend pytest, Postgres Alembic smoke, Vite build + prod audit)
│   └── dependabot.yml                   # Weekly grouped minor/patch updates across npm, pip & github-actions
├── docs/                                # Engineering, API, SRE runbook, security & ADR documentation
├── backend/
│   ├── alembic/versions/                # 6 sequential PostgreSQL/SQLite migrations
│   ├── data/resume_rag_pipeline.json    # Benchmark role skills & ecosystem tooling for resume alignment
│   ├── app/
│   │   ├── main.py                      # Application factory, lifespan hooks, LIFO middleware, /health & /ping
│   │   ├── deps.py                      # Auth dependency exports (get_current_user)
│   │   ├── agents/registry.py           # Persistent HTTP pool, model rotation, circuit breakers, JSON repair
│   │   ├── api/                         # Compatibility shims + /career history router
│   │   ├── ai/                          # Standalone AI primitives (UnifiedLLMClient, Embeddings, VectorStore, CircuitBreaker)
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic BaseSettings + production SQLite/SECRET_KEY validation
│   │   │   ├── database.py              # SQLAlchemy engine & SessionLocal
│   │   │   ├── security.py              # bcrypt hashing & HS256 access/refresh JWT utilities
│   │   │   ├── cache.py                 # 7-day SHA-256 Redis cache + in-memory fallback
│   │   │   ├── limiter.py               # SlowAPI proxy-aware IP limiter (Cloudflare / X-Forwarded-For / X-Real-IP)
│   │   │   ├── rate_limit.py            # Per-user DAILY_LIMIT_* counters & GAP_BLOCK_DAYS_* cooldowns
│   │   │   ├── llm_config.py            # AGENT_PROFILES, env overrides & fallback chains
│   │   │   ├── llm_client.py            # Typed entrypoints per AI domain
│   │   │   ├── search_engine.py         # DuckDuckGo + domain-weighted HTTP verification for roadmap links
│   │   │   ├── interview/               # WebSocket orchestrator, evaluator, feedback, prompts, guardrails, memory, constants
│   │   │   ├── market/service.py        # Tavily search, page scraping & deterministic regex extraction
│   │   │   ├── resume/ats_engine.py     # Deterministic ATS scoring, alias canonicalization & RAG alignment
│   │   │   ├── roadmap/                 # Structure/details agents, normalization & skill-gap repair
│   │   │   └── voice/voice_engine.py    # Edge-TTS primary + Groq Orpheus WAV fallback + 50MB LRU cache
│   │   ├── models/                      # Shared ORM models (models.py) & Pydantic schemas/validators
│   │   └── modules/                     # Vertical slices: auth, resume, roadmap, market, linkedin, interview, user
│   └── tests/                           # 193 tests (unit, accuracy, production readiness & E2E tiers 1–4)
└── frontend/
    ├── src/
    │   ├── App.tsx                      # GoogleOAuthProvider + AuthProvider + BrowserRouter + Toaster
    │   ├── routes.tsx                   # Public routes + ProtectedRoute dashboard shell + lazy InterviewPage
    │   ├── context/AuthContext.tsx      # Token storage, refresh & session bootstrap
    │   ├── services/                    # Axios clients per domain module
    │   ├── pages/                       # Landing, Auth & 6 Dashboard pages
    │   └── components/                  # Panels, charts, forms, Monaco interview arena & scorecard UI
    ├── tsconfig.json                    # Scoped typeRoots (./node_modules/@types)
    └── vercel.json                      # SPA rewrites + X-Content-Type-Options / Referrer-Policy headers
```

> **Runtime vs. Subsystem Modules Note:** All live HTTP and WebSocket routes invoke `app/core/llm_client.py` → `app/agents/registry.py` (REST) or `app/core/interview/llm.py` (async streaming). `backend/app/ai/` provides standalone AI subsystem classes (`UnifiedLLMClient`, `RemoteEmbeddingsClient`, `VectorStore`, `CircuitBreaker`) exercised by `tests/test_ai_subsystem.py`. Likewise, `langgraph` is declared in `backend/requirements.txt`, while active request flows execute directly within `app/modules/*` and `app/core/*`.

---

## 2. Multi-Provider LLM Routing & Failover

`LLMConfigManager` (`backend/app/core/llm_config.py`) resolves inference settings in priority order:

1. Runtime `provider` parameter (`"groq"` or `"google"`)
2. Per-agent environment overrides (`AGENT_<NAME>_PROVIDER`, `AGENT_<NAME>_MODEL`, `AGENT_<NAME>_TEMPERATURE`)
3. Static `AGENT_PROFILES` defaults + model pools (`GROQ_MODEL`, `GOOGLE_MODEL`)

```mermaid
stateDiagram-v2
    [*] --> GroqPrimary : "openai/gpt-oss-120b"
    GroqPrimary --> GroqFallback1 : "429 Rate Limit / 404"
    GroqFallback1 --> GroqFallback2 : "429 / Error (openai/gpt-oss-20b)"
    GroqFallback2 --> ProviderBreaker : "All Groq candidates exhausted (qwen/qwen3.8-27b)"

    ProviderBreaker --> GeminiFlash : "Trip Groq Circuit Breaker (20s-60s; 3600s on 401/403)"
    GeminiFlash --> GeminiLite : "429 / Error (gemini-2.5-flash)"
    GeminiLite --> DeterministicFallback : "All LLM providers unavailable (gemini-2.5-flash-lite)"

    GroqPrimary --> [*] : "Success (Reset Breaker)"
    GroqFallback1 --> [*] : "Success"
    GroqFallback2 --> [*] : "Success"
    GeminiFlash --> [*] : "Success"
    GeminiLite --> [*] : "Success"
    DeterministicFallback --> [*] : "Degraded Deterministic Output"
```

### Per-Module Deterministic Fallbacks
When all LLM providers are exhausted or offline, requests degrade cleanly without crashing:
* **Resume (`/resume/analyze`):** `analyze_resume_deterministically` + `evaluate_rag_alignment` (`_is_fallback=True`, quota not charged).
* **Roadmap (`/roadmap/generate`):** `_generate_fallback_roadmap` constructs an 8-week plan from supplied `skill_gaps` + verified resource enrichment.
* **Market (`/market/trends`):** `extract_metrics_deterministic` parses salary bands, hiring companies, and trend signals from live Tavily search results (returns `is_live=False` if Tavily returns no context, skipping quota charge).
* **LinkedIn (`/linkedin/optimize`):** `_get_fallback_linkedin_strategy` synthesizes role-specific headlines, bio, DM templates, and post draft (`_is_fallback=True`).
* **Interview (`/interview/ws/{id}`):** `_rule_based_evaluation` (`evaluator.py`) scores answers deterministically and `build_fallback_feedback_report` (`feedback.py`) computes evidence-grounded scorecards.

---

## 3. Core Pipeline Internals

### A. Hybrid Resume Analysis Pipeline
1. **PDF Ingestion & Sanitization:** Validates `.pdf` extension, MIME allowlist, `%PDF-` header signature, and `5 MB` cap (`MAX_RESUME_BYTES`). Extracts text via `pdfplumber`, sanitizes injection characters (`{`, `}`, triple backticks), and caps LLM input at `MAX_RESUME_CHARS = 6000`.
2. **Deterministic Baseline (`ats_engine.py`):** Scans up to `15,000` chars (`MAX_TEXT_LENGTH`) to compute ground-truth canonical skills (`SKILL_ALIASES`), internship/work experience duration (excluding education dates), and baseline ATS category scores (`keywords 0–35`, `achievements 0–30`, `action_verbs 0–20`, `formatting_and_length 0–15`).
3. **LLM + Post-Processing (`modules/resume/service.py`):** Injects the deterministic baseline + `resume_rag_pipeline.json` benchmarks into `_RESUME_SYSTEM_PROMPT`. `ResumeAnalysisModel` caps and reconciles `ats_score` to the exact sum of the 4 breakdown categories; `_filter_false_gaps` strips trivial IDE tools (`VS Code`, `IntelliJ`) and gaps already covered by candidate aliases.

### B. 6-Phase Adaptive Mock Interview Loop
Calibrated specifically for **fresher engineering interviews** (`100` `COMPANY_PROFILES`, `33` `TARGET_ROLES` across `7` role categories, avoiding repeat Q2 CS questions and Q3 coding problems from recent sessions):

```mermaid
sequenceDiagram
    participant Client as Browser (React + Monaco + SpeechRecognition)
    participant WS as websocket_manager.py
    participant Eval as evaluator.py (Private LLM Judge)
    participant Stream as llm.py (Groq / Gemini Stream)
    participant TTS as voice_engine.py (Edge-TTS / Orpheus)
    participant DB as PostgreSQL

    Client->>WS: Connect WS /interview/ws/{session_id}
    WS->>DB: Authenticate JWT & load Resume summary + past session hints
    WS->>Stream: Generate Q1 Warm Introduction (streamed in 8-word fragments)
    Stream-->>Client: interviewer_stream fragments
    Stream->>TTS: Batch sentences (4 sentences or >= 240 chars) via asyncio.Queue
    TTS-->>Client: Base64 audio chunks (mp3 or Orpheus wav)
    WS-->>Client: Final Q1 JSON frame

    loop Q1 through Q6 (plus max 1 follow-up/hint per phase, 3 total probes)
        Client->>WS: Candidate answer / code submission (<= 12,000 chars)
        WS->>WS: tts_generation += 1 (cancels pending stale audio)
        alt Coding clarification before implementation
            WS->>Stream: Confirm constraints & invite Code Editor submission
        else Answer evaluation
            WS->>Eval: evaluate_answer(phase, question, answer)
            Eval-->>WS: Private AnswerEvaluation (score 0-100, verdict, next_action)
            WS->>DB: Charge daily/5-day quota once evaluated_turns >= 2
            WS->>Stream: Stream adaptive hint, follow-up probe, next question, or wrap-up
        end
    end

    WS->>Stream: Generate 360-degree JSON scorecard (answered vs unreached phases)
    WS->>WS: reconcile_scorecard_with_evidence() + combine_final_score()
    WS-->>Client: feedback frame + completed notification (close 1000)
```

---

## 4. Database Schema

Defined in `backend/app/models/models.py`, `backend/app/modules/auth/models.py`, and `backend/app/modules/user/models.py` (with `daily_analytics` managed via Alembic migrations `37afd80d5cd7` and `4f8e9a1b2c3d`):

```mermaid
erDiagram
    USERS ||--o{ RESUMES : "owns"
    USERS ||--o{ CAREER_ROADMAPS : "owns"
    USERS ||--o{ MARKET_ANALYSES : "owns"
    USERS ||--o{ INTERVIEW_SESSIONS : "owns"
    USERS ||--o{ ACTIVITY_LOGS : "records"
    USERS ||--o{ CAREER_ANALYSES : "owns"

    USERS {
        string id PK
        string email UK
        string name
        string hashed_pw "Nullable for Google OAuth users"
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
        json chat_history "Envelope session_meta + conversation frames"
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

## 5. Middleware Stack, Caching & Quotas

* **LIFO Middleware Order (`app/main.py`):** Registered as Logging Middleware → `SlowAPIMiddleware` → `CORSMiddleware`, making CORS the outermost wrapper so `429` rate-limit and `500` error responses always preserve CORS headers.
* **7-Day Response Cache (`app/core/cache.py`):** Resume (`resume_v6`), Roadmap (`roadmap_v7`), and LinkedIn (`linkedin_opt_v5`) cache deterministic JSON payloads in Upstash Redis under `ai_cache:{prefix}:{sha256}` for `604,800s` (bypassed when `settings.DEBUG=True`, degrades to in-memory dictionary if Redis is offline).
* **Two-Layer Rate Limiting:**
  1. **IP Layer (`core/limiter.py`):** SlowAPI resolves client IP across reverse-proxy headers (`cf-connecting-ip` → `x-forwarded-for` → `x-real-ip` → peer host) with production limits of `10000/day, 1000/hour` and `15/minute` on `/auth/register` & `/auth/login`.
  2. **User Feature Quotas (`core/rate_limit.py`):** Enforced in Redis per UTC date (`usage:{uid}:{feature}:{YYYY-MM-DD}`) plus multi-day gap lockouts (`usage_block:{uid}:{feature}`), configurable via environment variables.
