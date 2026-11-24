# Project: ai-career-mentor Backend Redesign

## Architecture
Modular Vertical Slice Architecture for FastAPI backend.
The system transitions from a horizontally layered monolithic structure (`api/`, `core/`, `models/`) to isolated vertical feature slices under `backend/app/modules/`, supported by a clean foundational layer (`backend/app/core/`, `backend/app/deps.py`) and a unified resilient AI subsystem (`backend/app/ai/`).

### System Component Diagram
```
FastAPI Factory (app/main.py: create_app())
  ├── Core Infrastructure (app/core/ & app/deps.py)
  │     ├── Pydantic Settings (config.py)
  │     ├── SQLAlchemy 2.0 Engine & Connection Pool (database.py)
  │     ├── Distributed Redis Cache & In-Memory Fallback (cache.py)
  │     ├── Distributed Rate Limiting & Cooldown Gaps (rate_limit.py)
  │     └── Observability, Sentry PII & Prometheus (observability.py)
  │
  ├── Unified Resilient AI Subsystem (app/ai/)
  │     ├── Unified LLM Client (client.py: Groq LPU primary, OpenRouter failover)
  │     ├── Circuit Breaker (circuit_breaker.py)
  │     ├── Remote Embeddings (embeddings.py)
  │     └── Vector Store Abstraction (vector_store.py)
  │
  ├── Vertical Feature Slices (app/modules/)
  │     ├── auth/      (router, service, models, schemas)
  │     ├── user/      (router, service, models, schemas)
  │     ├── admin/     (router, service, models, schemas)
  │     ├── resume/    (router, service, models, schemas, ats_engine, rag_benchmarks)
  │     ├── roadmap/   (router, service, models, schemas, curated_resources)
  │     ├── market/    (router, service, models, schemas, ddg_scraper)
  │     ├── linkedin/  (router, service, models, schemas)
  │     └── interview/ (router, service, models, schemas, websocket, fsm, edge_tts)
  │
  └── Deployment & Migrations
        ├── Alembic Database Migrations (alembic/versions/)
        ├── Containerization (Dockerfile with dynamic $PORT)
        └── Render Cloud Deployment Blueprint (render.yaml)
```

---

## Feature Inventory

Every requirement and sub-feature discovered during survey is assigned to a specific milestone.

| # | Feature | Description | Milestone | Source |
|---|---|---|---|---|
| 1 | Pydantic Settings Configuration | Type-safe settings loading from `.env` with validation and defaults | M1 | Survey / R1 |
| 2 | SQLAlchemy 2.0 Connection Pooling | Postgres connection pool (`pool_pre_ping`, `pool_recycle`), zero raw DDL on import | M1 | Survey / R1 |
| 3 | Resilient Redis Caching | Distributed Redis cache with robust timestamp-based in-memory fallback | M1 | Survey / R1 |
| 4 | Distributed Rate Limiter & Cooldown Gaps | Redis/memory rate limiting with multi-day gap locks | M1 | Survey / R1 |
| 5 | Observability & Sentry PII Sanitization | Sentry exception tracking with PII stripping and Prometheus metric gauges/counters | M1 | Survey / R1 |
| 6 | Shared Dependencies Layer | Centralized `backend/app/deps.py` with backward-compatible re-exports | M1 | Survey / R1 |
| 7 | Alembic Schema Synchronization | Idempotent migration revision adding cost columns to `daily_analytics` & `career_analyses` | M1 | Survey / R5 |
| 8 | Test Harness Environment Isolation | Fix `conftest.py` with `APP_ENV=test`, in-memory SQLite URL format, and `pytest.ini` | M1 | Survey / AC |
| 9 | Unified Resilient LLM Client | Persistent `httpx.AsyncClient` calling primary Groq LPU (`llama-3.3-70b-versatile`) | M2 | Survey / R2 |
| 10 | Automated OpenRouter Failover | Failover to `nvidia/nemotron-3-super-120b-a12b:free` on 429/5xx errors | M2 | Survey / R2 |
| 11 | Centralized Circuit Breaker | 3-failure threshold, OPEN state fast-rejection, half-open probe recovery | M2 | Survey / R2 |
| 12 | Remote Embeddings Client | Async client for OpenRouter remote embeddings (`openai/text-embedding-3-small`) | M2 | Survey / R2 |
| 13 | Vector Store Abstraction | Vector store interface with ChromaDB persistence and in-memory mock fallback | M2 | Survey / R2 |
| 14 | Auth Vertical Slice | User registration, bcrypt email login, Google OAuth verification, refresh token rotation | M3 | Survey / R3 |
| 15 | User Vertical Slice | User dashboard stats, streak counter, daily limits status, multi-day cooldown gap locks | M3 | Survey / R3 |
| 16 | Admin Vertical Slice | Admin console stats, token cost/latency rollups, Prometheus metric exporter | M3 | Survey / R3 |
| 17 | Resume Vertical Slice | File text extraction, deterministic ATS engine (726 lines), XYZ bullets, RAG benchmarks | M4 | Survey / R3 |
| 18 | Roadmap Vertical Slice | 8-week dynamic curriculum generation enriched with `backend/app/data/curated_resources.json` | M4 | Survey / R3 |
| 19 | Market Vertical Slice | Real-time DuckDuckGo web scraping, localized salary modeling (USD/INR), negotiation tactics | M4 | Survey / R3 |
| 20 | LinkedIn Vertical Slice | 3-tier headline formulas (Creative, Role, Authority), STAR narrative About, cold outreach | M4 | Survey / R3 |
| 21 | Full-Duplex Interview WebSocket | `/ws/{session_id}` lifecycle (handshake, connection manager, text/audio turns, disconnect) | M5 | Survey / R3 |
| 22 | Curated Company Profiles & Sectors | 160+ curated company profiles across 12 distinct industry sectors | M5 | Survey / R3 |
| 23 | Interview FSM Progression | Dual-mode state machine supporting `full_mock` (6-10 questions) and `quick_drill` (4 questions) | M5 | Survey / R3 |
| 24 | Edge-TTS Voice Pipelining | Streaming in-memory voice synthesis with concurrency semaphore (`TTS_SEMAPHORE = asyncio.Semaphore(2)`) | M5 | Survey / R3 |
| 25 | 360° Scorecard Evaluation | Comprehensive interview performance scoring across communication, technical depth, problem-solving | M5 | Survey / R3 |
| 26 | FastAPI Application Factory | Clean `create_app() -> FastAPI` factory pattern exporting `app = create_app()` | M6 | Survey / R4 |
| 27 | Centralized Router Registration | Clean module router mounting for all vertical slices | M6 | Survey / R4 |
| 28 | Non-blocking Lifespan Management | Lifespan context manager with Sentry init, safe non-blocking vector warm, zero raw DDL | M6 | Survey / R4 |
| 29 | Standardized Error Handlers | Global exception handlers for 404, 422, 429, and 500 JSON envelopes | M6 | Survey / R4 |
| 30 | Production Dockerfile | Multi-stage Docker container with dynamic port binding (`--port ${PORT:-8000}`) and health check | M6 | Survey / R6 |
| 31 | Render Deployment Blueprint | Complete `render.yaml` specification with `/health` check and env configuration | M6 | Survey / R6 |
| 32 | Opaque-Box E2E Test Suite | Comprehensive 4-Tier test suite verifying all API contracts, edge cases, workflows, and smoke checks | M7 | Survey / Track |
| 33 | Tier 5 Adversarial Coverage Hardening | White-box stress-testing, mock failure injections, and coverage verification | M7 | Survey / Track |

---

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|---|---|---|---|
| M1 | Core Foundation & Migrations | R1, R5: Pydantic Settings, DB pooling, clean imports, Redis fallback, deps.py, test harness, Alembic migration | none | DONE |
| M2 | Unified Resilient AI Subsystem | R2: `app/ai/` (client.py with Groq primary & OpenRouter failover, circuit_breaker.py, embeddings.py, vector_store.py) | M1 | DONE |
| M3 | Core Vertical Slices: Auth, User & Admin | R3: `app/modules/auth/`, `app/modules/user/`, `app/modules/admin/` | M1 | DONE |
| M4 | Career Slices: Resume, Roadmap, Market & LinkedIn | R3: `app/modules/resume/`, `app/modules/roadmap/`, `app/modules/market/`, `app/modules/linkedin/` | M1, M2 | DONE |
| M5 | Interview Voice & WebSocket Slice | R3: `app/modules/interview/` (WebSocket `/ws/{session_id}`, FSM, Edge-TTS semaphore, 160+ companies, 360° scorecard) | M1, M2 | DONE |
| M6 | App Factory & Render Deployment | R4, R6: `app/main.py` application factory, clean lifespan, error handlers, Dockerfile `$PORT`, `render.yaml` | M1-M5 | DONE |
| M7 | Final Milestone: Full E2E Test Pass & Hardening | Phase 1: 100% E2E test pass (Tiers 1-4); Phase 2: Tier 5 adversarial coverage hardening | M1-M6, E2E Test Suite Ready | DONE |
| F1 | Frontend Scaffold & Tooling Migration | Vite 5 + React 18 SPA transition, Tailwind CSS, dark palette `#090D16`, `vercel.json` rewrite | none | DONE |
| F2 | Frontend Auth & Session Management | JWT refresh rotation, `AuthContext`, `ProtectedRoute`, `LoginPage`, `RegisterPage`, Google OAuth | F1 | DONE |
| F3 | Frontend Dashboard Shell & 5 Career Slices | `DashboardLayout`, `OverviewPage`, `ResumePage`, `RoadmapPage`, `MarketPage`, `LinkedInPage` | F1, F2 | DONE |
| F4 | Frontend Interview Voice & WebSocket Arena | WebSocket audio/text streaming, Monaco code editor, Wizard, Scorecard, Past history | F1-F3 | DONE |
| F5 | Final Milestone: Landing Page, Full SPA Verification & Vercel Readiness | Public high-converting landing page, React Router v6, 0-warning type check, Vercel SPA rewrites | F1-F4 | DONE |

---

## Interface Contracts

### 1. `backend/app/core/config.py` ↔ Consumers
```python
class Settings(BaseSettings):
    APP_ENV: str = "development"
    DATABASE_URL: str
    SECRET_KEY: str
    REDIS_URL: str = ""
    LLM_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-super-120b-a12b:free"
    OPENROUTER_EMBEDDING_MODEL: str = "openai/text-embedding-3-small"
    DAILY_LIMIT_INTERVIEW: int = 1
    DAILY_LIMIT_RESUME: int = 1
    DAILY_LIMIT_ROADMAP: int = 1
    DAILY_LIMIT_LINKEDIN: int = 2
    DAILY_LIMIT_MARKET: int = 2
    GAP_BLOCK_DAYS_INTERVIEW: int = 5
    GAP_BLOCK_DAYS_ROADMAP: int = 3
    GAP_BLOCK_DAYS_RESUME: int = 1
    GAP_BLOCK_DAYS_LINKEDIN: int = 1
    ...

def get_settings() -> Settings: ...
settings: Settings  # singleton proxy for backward compatibility
```

### 2. `backend/app/deps.py` ↔ Slices
```python
def get_db() -> Generator[Session, None, None]: ...
def get_settings() -> Settings: ...
async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User: ...
async def verify_admin_user(current_user: User = Depends(get_current_user)) -> User: ...
```

### 3. `backend/app/ai/` ↔ Domain Slices
```python
class UnifiedLLMClient:
    async def chat_completion(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[dict] = None,
    ) -> str: ...

    async def stream_chat_completion(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AsyncGenerator[str, None]: ...

class CircuitBreaker:
    async def call(self, func: Callable, *args, **kwargs) -> Any: ...

class EmbeddingsClient:
    async def get_embeddings(self, texts: list[str]) -> list[list[float]]: ...

class VectorStore:
    async def search(self, query_vector: list[float], top_k: int = 3) -> list[dict]: ...
```

### 4. Vertical Slice Structure Contract
Every module under `backend/app/modules/<name>/` must follow:
```
backend/app/modules/<name>/
├── __init__.py       # Exports router
├── router.py         # APIRouter with module endpoints
├── service.py        # Pure business logic and AI/DB orchestrations
├── models.py         # SQLAlchemy ORM models specific to slice
└── schemas.py        # Pydantic request/response schemas
```

---

## Code Layout

```
backend/
├── Dockerfile                      # Production Docker container
├── alembic/
│   ├── env.py                      # Alembic environment importing all slice models
│   └── versions/                   # Migration revision files
├── app/
│   ├── __init__.py
│   ├── deps.py                     # Canonical shared dependencies
│   ├── main.py                     # Application factory create_app()
│   ├── core/                       # Core foundational infrastructure
│   │   ├── config.py               # Pydantic Settings
│   │   ├── database.py             # SQLAlchemy 2.0 connection engine & Base
│   │   ├── cache.py                # Redis cache with memory fallback
│   │   ├── rate_limit.py           # Rate limits & multi-day cooldown gap locks
│   │   ├── limiter.py              # Slowapi IP limiter
│   │   ├── security.py             # Password hashing & JWT handling
│   │   └── observability.py        # Sentry PII filtering & Prometheus metrics
│   ├── ai/                         # Unified resilient AI subsystem
│   │   ├── __init__.py
│   │   ├── client.py               # Unified LLM client (Groq -> OpenRouter)
│   │   ├── circuit_breaker.py      # Circuit breaker protection
│   │   ├── embeddings.py           # Remote embeddings client
│   │   └── vector_store.py         # Vector store abstraction
│   ├── modules/                    # Isolated vertical feature slices
│   │   ├── auth/
│   │   ├── user/
│   │   ├── admin/
│   │   ├── resume/
│   │   ├── roadmap/
│   │   ├── market/
│   │   ├── linkedin/
│   │   └── interview/
│   └── data/                       # Authoritative curated data files
│       ├── curated_resources.json  # 102 validated technical learning resources
│       └── resume_rag_pipeline.json# Gold-standard skills and role benchmarks
├── tests/                          # Automated test suite
│   ├── conftest.py                 # Test harness with isolated in-memory db
│   ├── e2e/                        # Dual-track opaque-box E2E tests (Tiers 1-4)
│   └── ...                         # Unit & integration tests
└── scripts/
    └── validate_resources.py       # Resource integrity validation script
render.yaml                         # Production Render cloud blueprint
```
