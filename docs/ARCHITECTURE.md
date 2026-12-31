# Architecture Notes

This is a contributor-oriented map of the codebase. The README has the
user-facing overview, diagrams, and setup instructions; this document explains
how the pieces fit together and where to make changes.

## System topology

```text
React SPA (frontend/) ──REST + WebSocket──▶ FastAPI app (backend/app)
                                               │
                                               ├─▶ PostgreSQL / SQLite (SQLAlchemy 2.0, Alembic)
                                               ├─▶ Redis / in-memory fallback (quotas, cache, tokens)
                                               ├─▶ Groq ──▶ Gemini (failover, circuit breakers)
                                               ├─▶ Tavily / DuckDuckGo (search)
                                               └─▶ Edge-TTS / Groq Whisper (voice)
```

Core design rule: **deterministic code computes numbers; the LLM writes
explanations.** Resume scores, salary extraction, quotas, and guardrails live in
Python, not in prompts.

## Backend layout

```text
backend/app/
├── main.py                 # App setup, middleware, routers, error handlers
├── deps.py                 # Shared FastAPI dependencies (auth, DB session)
├── core/
│   ├── config.py           # Environment/settings loading
│   ├── database.py         # Engine/session management
│   ├── security.py         # JWT, password hashing, token handling
│   ├── rate_limit.py       # Atomic Redis quotas + in-memory fallback
│   ├── cache.py            # Response cache
│   ├── provider_health.py  # Circuit breakers per provider
│   ├── llm_client.py       # Sync/async AI clients and failover
│   ├── search_engine.py    # Search providers
│   ├── resume/ats_engine.py      # Deterministic ATS scoring
│   ├── market/service.py         # Market data extraction
│   ├── roadmap/                  # Roadmap generation helpers/prompts
│   ├── interview/                # Orchestrator, evaluator, guardrails, state
│   └── voice/                    # STT and TTS engines
├── modules/                # One folder per feature
│   ├── auth/               # router, service, schemas, models
│   ├── resume/
│   ├── roadmap/
│   ├── market/
│   ├── interview/
│   ├── linkedin/
│   └── user/
├── agents/registry.py      # Provider/model registry and call wrappers
├── models/                 # Shared SQLAlchemy models and Pydantic validation
└── data/                   # Static data used by scoring/extraction
```

### Layering

- **Router** (`modules/<feature>/router.py`): validates requests, checks auth
  and quotas, calls the service, maps errors to HTTP status codes. Keep thin.
- **Service** (`modules/<feature>/service.py`): orchestrates domain logic,
  persistence, caching, AI calls, and fallbacks.
- **Schemas** (`schemas.py`, `models/validation.py`): Pydantic request/response
  and LLM-output validation.
- **Core engines** (`app/core/*`): pure or mostly pure logic that can be tested
  without HTTP or a database.

### API conventions

| Concern | Convention |
|---|---|
| Base paths | `/auth`, `/resume`, `/roadmap`, `/market`, `/linkedin`, `/user`, `/interview` |
| Health | `GET /health` (checks config, DB, Redis), `GET /ping` (liveness) |
| Auth | Bearer JWT access token; refresh tokens are single-use and revocable |
| Quotas | Per-user daily limits reserved atomically in Redis before expensive work; committed on success, released on failure |
| Rate limits | Per-IP limits on auth and AI endpoints |
| Errors | FastAPI `HTTPException` with `detail`; `429` for rate/ quota exhaustion, `503` for degraded upstream services |
| LLM output | Every model response is validated with a Pydantic schema before use; invalid output falls back to rule-based logic |
| WebSocket | Interview streaming at `/interview/...`; handle disconnects and session cleanup explicitly |

### Data model

SQLAlchemy models live in `backend/app/models/models.py` plus per-module
`models.py` files. Migrations are managed with Alembic in
`backend/alembic/versions/`. Tables cover:

- **users** — accounts, auth providers, activity/usage tracking.
- **resumes** — uploaded file metadata, extracted text, AI analysis JSON.
- **career_roadmaps** — target role and weekly plan steps.
- **market_analyses** — role/location and extracted market JSON.
- **interview_sessions** — target role, chat history, score, status.
- **activity_logs / daily_analytics** — streaks and usage dashboards.
- **user_history / career analyses** — cross-feature history views.

All history queries must filter by the logged-in user's ID. Never trust a
client-supplied user ID.

## Frontend layout

```text
frontend/src/
├── pages/          # Route-level screens (resume, roadmap, market, interview, dashboard, auth)
├── components/     # Shared UI components
├── services/       # API/WebSocket clients and typed requests
└── ...
```

- React 18 + Vite + TypeScript strict + Tailwind.
- API/WS base URLs come from `VITE_API_URL`, `VITE_WS_URL`, and
  `VITE_GOOGLE_CLIENT_ID`.
- All backend calls go through the services layer rather than ad-hoc `fetch`
  inside components.

## Cross-cutting invariants

When changing code, preserve these behaviours:

1. **Determinism** — scores and extracted figures come from code, not LLM
   guesses. LLM explanations must remain consistent with computed values.
2. **Failover** — provider calls retry within a provider, fail over to the
   second provider, then fall back to rule-based behaviour. Keep timeouts on
   every external call.
3. **Quota integrity** — reserve before work, commit on success, release on
   failure; fallback responses do not consume quota.
4. **Untrusted input** — uploaded files, resume text, fetched URLs, and LLM
   output are all validated. Resume text is redacted of PII and marked as
   untrusted in prompts. URL fetching blocks private/internal IPs.
5. **Guardrails** — interviewer turns are checked before TTS/display (no
   markdown, emojis, or multi-question turns).

## Where to start for common changes

| Task | Start here |
|---|---|
| Add or change a resume scoring rule | `backend/app/core/resume/ats_engine.py` + tests |
| Change an AI prompt or validation | `backend/app/core/interview/` or `core/roadmap/`, plus `models/validation.py` |
| Add a backend endpoint | `backend/app/modules/<feature>/router.py` → `service.py` → `schemas.py` |
| Change DB schema | model in `models/` or module `models.py`, then a new Alembic migration |
| Change quotas/caching | `backend/app/core/rate_limit.py`, `core/cache.py` |
| Add a frontend page or flow | `frontend/src/pages/` + `services/` |
| CI, Docker, deploy config | `.github/workflows/ci.yml`, `docker-compose.yml`, Dockerfiles |

## Known architectural gaps

See [Known limitations](../README.md#known-limitations) and
[Roadmap](../README.md#roadmap) in the README. The biggest contributor-friendly
gaps are frontend tests, a single async AI gateway, moving interview state to
Redis, background jobs for long tasks, and an optional local model mode.
