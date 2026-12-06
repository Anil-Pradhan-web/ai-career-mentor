# AI Career Mentor

[![CI](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml/badge.svg)](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml)

**AI Career Mentor** is a full-stack career coaching platform built with **FastAPI**, **React 18 (Vite + TypeScript)**, **PostgreSQL (Neon)**, and **Upstash Redis**. It combines deterministic heuristics (ATS scoring, regex-grounded job market extraction, resource link verification) with high-speed multi-provider LLM inference (**Groq LPU** with automatic **Google Gemini** failover) to help candidates analyze resumes, research live job markets, generate 8-week learning roadmaps, optimize LinkedIn profiles, and practice 6-round adaptive mock interviews with coding challenges and voice playback.

* **Live Frontend (Vercel):** https://ai-career-mentor-anil.vercel.app
* **Backend API (Render):** https://ai-career-mentor-anil.onrender.com (interactive OpenAPI docs at `/docs`, health status at `/health`)

---

## Key Capabilities

| Module | Endpoint(s) | What It Does |
| :--- | :--- | :--- |
| **Resume Analyzer & ATS** | `POST /resume/upload`, `POST /resume/analyze` | Extracts text from PDFs (`<= 5 MB` via `pdfplumber`), computes a calibrated 0–100 deterministic ATS baseline (keywords, achievements, action verbs, formatting), aligns against role benchmarks, and isolates deduplicated skill gaps (`critical`, `differentiators`, `bonus`). |
| **8-Week Career Roadmap** | `POST /roadmap/generate`, `PUT /roadmap/{id}/toggle-week/{week}` | Builds an experience- and learning-style-tailored 8-week curriculum covering every identified skill gap, enriched with verified learning resources (YouTube, articles, GitHub, official docs, practice links) and week progress tracking. |
| **Live Market Intelligence** | `GET /market/trends`, `GET /market/config` | Fetches live web search results via Tavily (+ short-snippet page scraping), runs deterministic salary/employer/skill extraction across `33` curated roles, `100` company profiles, and `21` locations, and grounds a single LLM summary in retrieved sources. |
| **LinkedIn Optimizer** | `POST /linkedin/optimize` | Synthesizes latest Resume + Market Intelligence + Target Role into 3 headline options, a 4-part Markdown About bio, recruiter keywords, 3 outreach DM templates, and a publish-ready project post draft. |
| **6-Phase Adaptive Mock Interview** | `WS /interview/ws/{session_id}` | Runs a fresher-calibrated 6-round interview (`Intro → Core CS → LeetCode Coding w/ Monaco Editor → Resume Project → Domain Design → Company Fit`), featuring word-chunk streaming, private per-answer LLM evaluation (`evaluate_answer`), adaptive follow-ups/hints, non-blocking Edge-TTS audio playback (with Groq Orpheus fallback), and a 360° performance scorecard. |

---

## System Architecture

```mermaid
flowchart LR
    User["User Browser\n(React 18 + Vite + Monaco + Web Speech STT)"]
    Vercel["Vercel\n(Static SPA + SPA Rewrites)"]
    Render["Render Web Service\n(FastAPI + Uvicorn + WebSockets)"]
    Groq["Groq LPU API\n(gpt-oss-120b -> 20b -> qwen3.8-27b)"]
    Gemini["Google Gemini API\n(gemini-2.5-flash -> flash-lite)"]
    Neon["Neon PostgreSQL\n(SQLAlchemy + Alembic)"]
    Redis["Upstash Redis\n(Rate Limits + 7d AI Cache)"]
    Search["Tavily Web Search\n+ DuckDuckGo / Docs Verification"]
    Voice["Microsoft Edge-TTS\n(Groq Orpheus Fallback)"]

    User -->|"HTTPS / WSS"| Vercel
    User -->|"REST JSON + JWT / WS Subprotocol"| Render
    Render -->|"Primary LLM"| Groq
    Render -->|"Automatic Failover"| Gemini
    Render -->|"ORM & Migrations"| Neon
    Render -->|"Quotas & Cache"| Redis
    Render -->|"Live Search & Resource Checks"| Search
    Render -->|"Base64 Audio Chunks"| Voice
```

For full module maps, sequence diagrams, and database schemas, see [docs/architecture.md](./docs/architecture.md).

---

## Quick Start (Local Development)

### Prerequisites
* **Python 3.13+**
* **Node.js 22+** (or Node 20+)
* API keys in `backend/.env`: at least one of `GROQ_API_KEY` or `GOOGLE_API_KEY` (required on startup unless `CI=true` or `TESTING=true`). Optional: `TAVILY_API_KEY`, `REDIS_URL`, `GOOGLE_CLIENT_ID`.

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and add your GROQ_API_KEY / GOOGLE_API_KEY

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

* Frontend runs on `http://localhost:3000`
* Backend API runs on `http://localhost:8000` (Swagger UI: `http://localhost:8000/docs`)
* On Windows, you can also start both servers together using [`start.bat`](./start.bat).

---

## Common Commands

| Scope | Command | Description |
| :--- | :--- | :--- |
| **Backend** | `uvicorn app.main:app --reload --port 8000` | Start FastAPI dev server (`backend/`) |
| **Backend** | `alembic upgrade head` | Apply all PostgreSQL/SQLite migrations (`backend/`) |
| **Backend** | `pytest -q` | Run full backend test suite (193 unit, accuracy & E2E tests in `backend/`) |
| **Frontend** | `npm run dev` | Start Vite dev server on port `3000` (`frontend/`) |
| **Frontend** | `npm run lint` | Run TypeScript typecheck (`tsc --noEmit` in `frontend/`) |
| **Frontend** | `npm run build` | Typecheck and build production bundle to `frontend/dist/` |

---

## Documentation

| Document | Contents |
| :--- | :--- |
| [Architecture Overview](./docs/architecture.md) | Repository layout, vertical-slice architecture, interview WebSocket sequence flow, database schema, caching & rate-limit layers |
| [API Reference](./docs/api-reference.md) | REST endpoints, request/response schemas, JWT auth, rate-limit headers, and Mock Interview WebSocket frames |
| [Deployment & CI/CD](./docs/deployment-and-ci.md) | Vercel + Render + Neon + Upstash configuration, environment variables, GitHub Actions CI, Dependabot & operational gotchas |
| [ADR-001: Multi-Provider LLM Failover](./docs/decisions/001-multi-provider-llm-failover.md) | Why Groq model pool + Google Gemini failover + circuit breakers instead of single-provider lock-in |
| [ADR-002: Deterministic Grounding](./docs/decisions/002-deterministic-grounding.md) | Hybrid deterministic ATS/Market/Scorecard verification alongside structured LLM generation |
| [ADR-003: Neon PostgreSQL & Upstash Redis](./docs/decisions/003-postgres-and-upstash-redis.md) | Persistence, Alembic migrations, distributed feature quotas, and 7-day response caching |
| [ADR-004: Real-Time Interview & Voice Pipeline](./docs/decisions/004-realtime-interview-and-voice.md) | WebSocket streaming, private per-turn evaluation judge, and non-blocking Edge-TTS audio pipeline |
