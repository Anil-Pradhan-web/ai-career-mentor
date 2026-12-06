<div align="center">

# AI Career Mentor

**Production-grade AI career coaching platform with deterministic ATS grounding, live market intelligence, personalized 8-week roadmaps, LinkedIn optimization, and real-time 6-phase voice & coding mock interviews.**

[![CI](https://img.shields.io/github/actions/workflow/status/Anil-Pradhan-web/ai-career-mentor/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml)
[![Live App](https://img.shields.io/badge/Live_App-Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://ai-career-mentor-anil.vercel.app)
[![API](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://ai-career-mentor-anil.onrender.com/docs)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](./backend/requirements.txt)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](./frontend/package.json)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](./frontend/tsconfig.json)
[![PostgreSQL](https://img.shields.io/badge/Neon-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](./backend/alembic)
[![Redis](https://img.shields.io/badge/Upstash-Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)](./backend/app/core/rate_limit.py)

<p>
  <a href="https://ai-career-mentor-anil.vercel.app"><strong>Launch App</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://ai-career-mentor-anil.onrender.com/docs"><strong>OpenAPI / Swagger</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/README.md"><strong>Documentation Hub</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/architecture.md"><strong>Architecture</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/production-runbook.md"><strong>Production Runbook</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/decisions/001-multi-provider-llm-failover.md"><strong>ADRs</strong></a>
</p>

</div>

---

## Why AI Career Mentor?

Most AI career tools wrap a single prompt around an LLM, leading to hallucinated resume metrics, invented job market salaries, uncalibrated interview feedback, and single-provider outages. **AI Career Mentor** solves these at the architecture level:

> **1. Hybrid Deterministic Grounding**
> Every AI score and claim is anchored in deterministic verification—Python ATS heuristics (`keywords`, `achievements`, `action_verbs`, `formatting_and_length`), live Tavily search regex extraction, verified learning URLs, and post-interview scorecard evidence reconciliation.
>
> **2. Multi-Provider LPU Failover & Circuit Breaking**
> Inference routes across a 3-model **Groq** pool (`openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`) with automatic **Google Gemini** (`gemini-2.5-flash` → `gemini-2.5-flash-lite`) failover, persistent connection pooling, per-provider circuit breakers, and programmatic fallbacks on every endpoint.
>
> **3. Real-Time Adaptive Mock Interview Arena**
> A persistent WebSocket loop streams 8-word interviewer chunks alongside a private per-turn LLM judge (`evaluate_answer`), dynamic hints/follow-ups, an integrated **Monaco** coding round, non-blocking **Edge-TTS** voice synthesis (with **Groq Orpheus** fallback), and a 360° performance scorecard.

---

## Platform Modules

| Module | Endpoint(s) | Core Engineering Highlights |
| :--- | :--- | :--- |
| **Resume Analyzer & ATS** | `POST /resume/upload`<br>`POST /resume/analyze` | `pdfplumber` PDF validation (`<= 5 MB`, `%PDF-` magic header check), 100-point calibrated ATS rubric (`35/30/20/15`), canonical skill aliases, RAG role benchmarks, deduplicated `critical`/`differentiators`/`bonus` gaps, 7-day Redis cache. |
| **8-Week Career Roadmap** | `POST /roadmap/generate`<br>`PUT /roadmap/{id}/toggle-week/{n}` | Experience & learning-style personalized 8-week curriculum covering every verified skill gap, enriched with verified YouTube, Article, GitHub, Official Docs & Practice links, plus interactive week tracking. |
| **Market Intelligence** | `GET /market/trends`<br>`GET /market/config` | Live Tavily search + deep-scrape (`<= 3` short URLs), deterministic salary/company/skill grounding across `33` curated roles, `100` company profiles, and `21` locations across 8 currency regions (`INR`, `USD`, `GBP`, `EUR`, `AED`, `CAD`, `SGD`, `AUD`). |
| **LinkedIn Optimizer** | `POST /linkedin/optimize` | Synthesizes saved Resume + Market Analysis + Target Role into `3` headlines, a 4-part Markdown About bio, ATS keywords, `3` cold outreach DM templates, and a project post draft (7-day hash-keyed cache). |
| **Mock Interview Arena** | `WS /interview/ws/{session_id}`<br>`GET /interview/history` | Fresher-calibrated 6-phase loop (`Intro` → `Core CS` → `LeetCode Coding` → `Resume Project` → `Domain Design` → `Company Fit`), session resume, `tts_generation` barge-in audio cancellation, and quota charging only after `>= 2` evaluated turns. |
| **Dashboard & Activity** | `GET /user/stats`<br>`GET /career/history` | Timezone-aware (`tz_offset`) daily streaks, weekly/monthly activity charts, live quota & 5-day gap-block countdowns, and saved analysis history. |

<details>
<summary><strong>Deep Dive: ATS Rubric, Interview Phases & Built-in Quotas</strong></summary>

1. **ATS Rubric (`ResumeAnalysisModel` in `backend/app/models/validation.py`):**
   * `keywords`: `0–35` · `achievements`: `0–30` · `action_verbs`: `0–20` · `formatting_and_length`: `0–15` (validator enforces exact sum `ats_score` in `0..100`).
2. **6-Phase Interview Sequence (`backend/app/core/interview/prompts.py`):**
   * **Q1:** Warm Introduction · **Q2:** Core CS Fundamentals (non-repeating history-aware topic) · **Q3:** LeetCode Easy/Easy-Medium Coding (`ProblemCard` + Monaco Editor) · **Q4:** Resume Project Deep-Dive · **Q5:** Role Domain & Lightweight LLD · **Q6:** Company Culture & Engineering Alignment.
3. **Production Abuse Protection (`backend/app/core/limiter.py` & `rate_limit.py`):**
   * SlowAPI proxy-aware IP caps (`10,000/day`, `1,000/hour`, `/auth/register` & `/auth/login` at `15/min`).
   * Per-user Redis quotas: `1/day` on all 5 AI features plus a `5-day` gap block on `interview`, `roadmap`, and `resume`.

</details>

---

## Production Architecture & Infrastructure

```mermaid
flowchart LR
    Client["Browser Client\nReact 18 · Monaco · Web Speech API"]
    Vercel["Vercel Edge CDN\nStatic SPA + Security Headers"]
    Render["Render Web Service\nFastAPI · Uvicorn · WebSockets"]
    Groq["Groq LPU Inference\ngpt-oss-120b → 20b → qwen3.8-27b"]
    Gemini["Google Gemini Failover\ngemini-2.5-flash → flash-lite"]
    Neon["Neon PostgreSQL\nSQLAlchemy 2.0 + Alembic"]
    Upstash["Upstash Redis\nSlowAPI + Feature Quotas + 7d Cache"]
    Tavily["Tavily + DuckDuckGo\nLive Search & Resource Checks"]
    TTS["Microsoft Edge-TTS\nGroq Orpheus WAV Fallback"]

    Client -->|"HTTPS"| Vercel
    Client -->|"REST (JWT) & WSS (Subprotocol)"| Render
    Render -->|"Primary LLM"| Groq
    Render -->|"429 / Error Failover"| Gemini
    Render -->|"ORM Queries"| Neon
    Render -->|"Rate Limits & Cache"| Upstash
    Render -->|"Search & Link Verification"| Tavily
    Render -->|"Sentence Audio Stream"| TTS
```

| Layer | Technology / Service | Production Role |
| :--- | :--- | :--- |
| **Frontend** | React 18, TypeScript 5, Vite 5.4, Tailwind CSS 3.4, React Router 7.18 | SPA hosted on Vercel ([`frontend/vercel.json`](./frontend/vercel.json)) with SPA history rewrites & strict headers |
| **Backend** | Python 3.13, FastAPI, Uvicorn, Pydantic v2 | Vertical-slice REST + async WebSocket API hosted on Render |
| **Database** | Neon PostgreSQL + SQLAlchemy 2.0 + Alembic | 6-migration relational store (`users`, `resumes`, `career_roadmaps`, `market_analyses`, `interview_sessions`, `activity_logs`, `career_analyses`, `daily_analytics`) |
| **Cache & Quotas** | Upstash Redis + SlowAPI | Distributed IP/user rate limits, 5-day cooldown locks, and 7-day SHA-256 response cache (in-memory fallback in dev/test) |
| **CI/CD & Keep-Alive** | GitHub Actions + Dependabot + cron-job.org | 3-job parallel CI (`pytest`, live `postgres:16` Alembic check, Vite build + prod `npm audit`) & 10-min `/ping` keep-alive |

---

## 5-Minute Quick Start

### Prerequisites
* **Python 3.13+** and **Node.js 22+** (LTS)
* At least one LLM API key (`GROQ_API_KEY` or `GOOGLE_API_KEY`) for non-CI server startup (`backend/app/main.py` allows no keys only when `CI=true`, `TESTING=true`, or `BYPASS_KEY_CHECK=true`).

### 1. Backend API

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add GROQ_API_KEY (and optionally GOOGLE_API_KEY, TAVILY_API_KEY, REDIS_URL)

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend SPA

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

* **Frontend:** `http://localhost:3000`
* **Backend Swagger UI:** `http://localhost:8000/docs`
* **Windows One-Click Launcher:** Run [`start.bat`](./start.bat) to start both FastAPI (`8000`) and Vite (`3000`).

### 3. Smoke Check & Test Suite

```bash
# Verify API health
curl -s http://localhost:8000/health

# Run complete backend test suite (193 tests across unit, accuracy & E2E)
cd backend && pytest -q
```

---

## Command Reference

| Scope | Command | Description |
| :--- | :--- | :--- |
| **Backend** | `uvicorn app.main:app --reload --port 8000` | Start FastAPI dev server (`backend/`) |
| **Backend** | `alembic upgrade head` | Apply database migrations (`backend/`) |
| **Backend** | `pytest -q` | Execute all `193` backend unit, accuracy & Tier 1–4 E2E tests |
| **Frontend** | `npm run dev` | Start Vite dev server on port `3000` (`frontend/`) |
| **Frontend** | `npm run lint` | Run strict TypeScript check (`tsc --noEmit`) |
| **Frontend** | `npm run build` | Compile TypeScript & bundle production assets into `frontend/dist/` |
| **Frontend** | `npm audit --omit=dev --audit-level=high` | Verify production dependencies have zero High/Critical advisories |

---

## Documentation Portal

| Document | Audience | What You'll Find |
| :--- | :--- | :--- |
| **[Documentation Hub](./docs/README.md)** | All Roles | Guided reading paths by role and complete documentation map |
| **[Architecture Overview](./docs/architecture.md)** | Engineers | Directory map, multi-provider circuit breaker state machine, interview sequence diagram, DB ER diagram |
| **[API & WebSocket Reference](./docs/api-reference.md)** | Frontend / API | Complete REST & `WS /interview/ws/{session_id}` contracts, auth, payloads, and `429` limits |
| **[Deployment & CI/CD](./docs/deployment-and-ci.md)** | DevOps / Release | Vercel, Render, Neon, Upstash provisioning, env var matrix, Alembic migrations, GitHub Actions & Rulesets |
| **[Production Runbook](./docs/production-runbook.md)** | SRE / On-Call | Health smoke checks, rollback steps, incident triage playbooks (`503`, `429` TPM bursts, TTS fallback, DB drift) |
| **[Security & Quota Model](./docs/security-and-quotas.md)** | Security / Capacity | Trust boundaries, input sanitization, JWT/CORS guards, rate-limiting layers, and Groq Free Tier token budgets |
| **[Architecture Decisions (ADRs)](./docs/decisions/001-multi-provider-llm-failover.md)** | Reviewers | `ADR-001` through `ADR-004` documenting trade-offs and rejected alternatives |

---

<div align="center">
  <sub>Built & maintained by <a href="https://github.com/Anil-Pradhan-web">Anil Pradhan</a> · <a href="./LICENSE">MIT License</a></sub>
</div>
