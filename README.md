<div align="center">

# AI Career Mentor

### End-to-End AI Career Operating System — Grounded ATS Auditing, Live Market Intelligence, Voice Mock Interviews & Coding Evaluation

**Built for developers, graduates, and engineering cohorts who need calibrated hiring readiness—not generic LLM guesswork.**

[![CI](https://img.shields.io/github/actions/workflow/status/Anil-Pradhan-web/ai-career-mentor/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/Pytest-201_Passing-10B981?style=for-the-badge&logo=pytest&logoColor=white)](./backend/tests)
[![Live App](https://img.shields.io/badge/Live_App-Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://ai-career-mentor-anil.vercel.app)
[![API](https://img.shields.io/badge/OpenAPI-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://ai-career-mentor-anil.onrender.com/docs)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](./backend/requirements.txt)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](./frontend/package.json)
[![PostgreSQL](https://img.shields.io/badge/Neon-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](./backend/alembic)
[![Redis](https://img.shields.io/badge/Upstash-Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)](./backend/app/core/rate_limit.py)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge)](./LICENSE)

<p>
  <a href="https://ai-career-mentor-anil.vercel.app"><strong>Launch Live SaaS</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="#product-demo-76s-walkthrough"><strong>76s Product Demo</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://ai-career-mentor-anil.onrender.com/docs"><strong>Swagger API Docs</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/README.md"><strong>Documentation Hub</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/architecture.md"><strong>System Architecture</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="./docs/decisions/001-multi-provider-llm-failover.md"><strong>ADRs</strong></a>
</p>

</div>

---

## Executive Summary

Most AI career assistants are thin wrappers over a single LLM prompt—inventing arbitrary resume scores, hallucinating regional salary ranges, losing context across interview turns, and failing completely under provider rate limits.

**AI Career Mentor** delivers a complete, production-engineered SaaS workflow from one verified baseline: upload your resume once, benchmark exact skill gaps against live hiring demand, follow an interactive 8-week learning roadmap, polish recruiter-ready LinkedIn positioning, and practice adaptive **voice + Monaco live-coding** mock interviews scored turn-by-turn.

| Platform Capability | Production Guarantee |
| :--- | :--- |
| **Inference Resilience** | 3-model **Groq LPU** pool (`openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`) + automatic **Google Gemini** (`gemini-2.5-flash` → `gemini-2.5-flash-lite`) failover |
| **Deterministic Grounding** | Python `100`-point ATS rubric validation (`35/30/20/15`), canonical skill aliases, live web regex checks & evidence-reconciled scorecards |
| **Hands-Free Voice Arena** | Real-time voice-to-text via **Groq Whisper (`whisper-large-v3-turbo`)** + Gemini STT failover (`180s` recording cap, early stop, editable draft) & non-blocking TTS audio |
| **Global Market Coverage** | `33` curated tech roles · `100` company hiring profiles · `21` locations · `8` currency regions (`INR`, `USD`, `GBP`, `EUR`, `AED`, `CAD`, `SGD`, `AUD`) |
| **Unit Economics & Protection** | `Upstash Redis` `7`-day SHA-256 response cache, proxy-aware `SlowAPI` IP rate limiting, daily user quotas & automated cooldown gates |
| **Release Quality** | `201` passing Pytest tests across unit, accuracy, voice STT & E2E suites + strict TypeScript + CI PostgreSQL migrations |

---

## Product Demo (76s Walkthrough)

<!-- GitHub Free README video embedding (10 MB upload cap):
  1. Edit this README directly on GitHub.com (pencil icon) or open any repo Issue comment box, drag & drop `demo-github-readme.mp4` (5.88 MB), copy the generated `https://github.com/user-attachments/assets/...` URL, and paste it on its own line below.
  2. Use `demo-1080p-master.mp4` (29.51 MB) for Portfolio, LinkedIn, YouTube, or GitHub Releases (supports files up to 2 GB).
-->

> **Try Live Production App:** [ai-career-mentor-anil.vercel.app](https://ai-career-mentor-anil.vercel.app) &nbsp;&middot;&nbsp; **API Swagger:** [ai-career-mentor-anil.onrender.com/docs](https://ai-career-mentor-anil.onrender.com/docs)

| Timestamp | Showcase Chapter | What You See |
| :--- | :--- | :--- |
| `0:00 – 0:10` | **Product Overview** | Hybrid deterministic grounding pitch & full production landing experience |
| `0:10 – 0:24` | **Calibrated ATS Audit** | `100`-point rubric breakdown (`keywords`, `impact`, `verbs`, `format`), role benchmarks & gap priorities |
| `0:24 – 0:36` | **Market Intel & 8-Week Roadmap** | Live compensation bands, top hiring demand & milestone curriculum with verified links |
| `0:36 – 0:46` | **LinkedIn & Command Center** | Recruiter headlines, About bio, outreach DM templates, streaks & quota meters |
| `0:46 – 0:56` | **Hands-Free Voice Arena** | Real-time mic dictation via Groq Whisper Turbo (`max 3m`, editable transcript before submit) |
| `0:56 – 1:05` | **Monaco IDE & Scorecard** | Live Python coding challenge inside Monaco Editor alongside `360°` hiring scorecard |
| `1:05 – 1:16` | **Production Stack CTA** | Groq LPU → Gemini failover, `201` Pytest verification & live launch link |

---

## Business Problem vs. Platform Solution

| Candidate / SaaS Pain Point | Traditional AI Wrapper Failure | AI Career Mentor Architecture Solution |
| :--- | :--- | :--- |
| **Unpredictable ATS Scoring** | Generates random `70–85%` scores with generic platitudes | Deterministic Python scoring (`35` Keywords + `30` Impact + `20` Verbs + `15` Formatting = validated `0..100`), canonical skill aliases & `%PDF-` magic validation |
| **Stale Salary & Hiring Advice** | Hallucinates outdated compensation or dead course links | Live **Tavily + DuckDuckGo** web grounding with deep-scrape URL extraction and verified documentation/YouTube/GitHub resources |
| **Tedious Typing in Voice Prep** | Forces candidates to type long architectural explanations manually | Dual-engine **Voice Dictation (`POST /interview/transcribe` + Web Speech API fallback)** with clickable early-stop (`180s` cap) and inline editing before sending |
| **Generic Account Greetings** | Greets anyone testing on a shared account by the account owner's name | **Resume-Grounded Identity Resolution** extracts the candidate's real name from uploaded resume metadata/text before greeting |
| **Passive Chatbot Mock Interviews** | Ignores poor answers and jumps randomly without rubrics | **6-Phase Stateful WebSocket FSM** pairing real-time 8-word streaming with a private per-turn LLM evaluator (`evaluate_answer`), hints & evidence reconciliation |
| **Quota Drain & API Downtime** | Fails completely during `429` bursts and burns repeat LLM spend | Per-provider circuit breakers + **Groq → Gemini** failover, `7-day` SHA-256 caching, proxy-aware `SlowAPI` limits & Upstash Redis quota gates |

---

## Core SaaS Product Suite

| Product Module | Primary Business Outcome | Key Endpoints | Engineering Guarantees |
| :--- | :--- | :--- | :--- |
| **1. Resume Analyzer & ATS** | Surfaces exact missing skills & resume rewrites before applying | `POST /resume/upload`<br>`POST /resume/analyze` | `pdfplumber` parsing (`<= 5 MB`, `%PDF-` header check), calibrated `100`-pt rubric, `critical`/`differentiators`/`bonus` gap tiers, `7-day` Redis cache |
| **2. 8-Week Career Roadmap** | Converts skill gaps into a week-by-week verifiable execution plan | `POST /roadmap/generate`<br>`PUT /roadmap/{id}/toggle-week/{n}` | Tailored by experience level & learning style across verified YouTube, official docs, articles, GitHub & practice tasks with milestone persistence |
| **3. Live Market Intelligence** | Benchmarks compensation expectations & target company stacks | `GET /market/trends`<br>`GET /market/config` | Tavily web search + deep scrape across `33` roles, `100` companies, `21` cities & `8` currencies (`INR`, `USD`, `GBP`, `EUR`, `AED`, `CAD`, `SGD`, `AUD`) |
| **4. LinkedIn Conversion Kit** | Turns resume & market signal into recruiter-discoverable copy | `POST /linkedin/optimize` | Synthesizes saved Resume + Market + Role into `3` headlines, a 4-part Markdown About bio, SEO keywords, `3` cold DM scripts & a showcase post |
| **5. Voice & Code Interview Arena** | Simulates real FAANG/SaaS technical + coding loops interactively | `WS /interview/ws/{session_id}`<br>`POST /interview/transcribe`<br>`GET /interview/history` | 6 calibrated rounds (`Intro` → `Core CS` → `LeetCode + Monaco` → `Project Deep-Dive` → `LLD` → `Company Fit`), session resume, `tts_generation` barge-in, **Whisper STT** & `360°` scorecard |
| **6. Command Center Analytics** | Keeps learners accountable across weekly momentum & quotas | `GET /user/stats`<br>`GET /career/history` | Timezone-aware (`tz_offset`) daily streaks, weekly/monthly activity charts, live quota countdowns & saved analysis history |

---

## SaaS Operating Model: Fair-Use Quotas, Cost Control & Security

AI Career Mentor is built with explicit unit-economics and multi-layer abuse defense out of the box (`backend/app/core/limiter.py`, `backend/app/core/rate_limit.py`, `backend/app/core/config.py`, `backend/app/core/voice/stt_engine.py`):

<details>
<summary><strong>Inspect Production Quotas, STT Cost Caps & Security Guardrails</strong></summary>

1. **Layer 1 — Edge / IP Rate Limiting (`SlowAPI` + Reverse-Proxy Header Resolution):**
   * Extracts real client IP safely across Cloudflare/Vercel/Render proxies (`cf-connecting-ip` → `x-forwarded-for` → `x-real-ip` → peer host).
   * Global defaults (`prod`): `10,000/day` and `1,000/hour` per IP; `/auth/register` & `/auth/login` locked at `15/minute`; AI endpoints preset at `30/minute`; `/interview/transcribe` at `20/minute`.
2. **Layer 2 — Per-User Fair-Use & Cooldown Locks (`Upstash Redis` with In-Memory Dev Fallback):**
   * Core AI workflows (`resume`, `roadmap`, `market`, `linkedin`, `interview`): `1/day` per user by default, plus `5-day` gap blocks (`GAP_BLOCK_DAYS_* = 5`) on `interview`, `roadmap`, and `resume`.
   * **Fair Metering:** Mock interviews charge daily quota only after at least `>= 2` candidate turns have been evaluated—abandoned connects never waste user credits.
   * **Voice STT Protection:** `DAILY_STT_CLIP_LIMIT = 60` clips/day (`only metered when non-empty speech returns`), `MAX_STT_AUDIO_BYTES = 10 MB`, frontend `180s` recording ceiling (`warning at 150s`), `asyncio.Semaphore(4)` concurrency cap, disguised-file rejection (`%PDF-`, `<!doctype`, `MZ`, JSON), and Whisper silence-hallucination suppression (`clean_transcript_text`).
3. **Layer 3 — Spend Reduction & Auth Isolation:**
   * `7-day` deterministic SHA-256 caching avoids re-paying LLM tokens for identical Resume/Market/LinkedIn payloads.
   * `HS256` JWT access/refresh tokens + Google OAuth verification + strict non-wildcard `CORS_ORIGINS` validation in production (`APP_ENV=production` rejects default secrets and SQLite).

</details>

---

## Production System Architecture

```mermaid
flowchart LR
    Client["Browser Client\nReact 18 · Monaco · MediaRecorder · Web Speech"]
    Vercel["Vercel Edge CDN\nStatic SPA + Strict Headers"]
    Render["Render Web Service\nFastAPI · Uvicorn · WebSockets"]
    Groq["Groq LPU & Whisper\ngpt-oss-120b → 20b → qwen3.8-27b\nwhisper-large-v3-turbo (STT)"]
    Gemini["Google Gemini Failover\ngemini-2.5-flash → flash-lite\nAudio STT + gemini-embedding-001"]
    Neon["Neon PostgreSQL\nSQLAlchemy 2.0 + 6 Alembic Migrations"]
    Upstash["Upstash Redis\nSlowAPI + Fair-Use Quotas + 7d SHA-256 Cache"]
    Tavily["Tavily + DuckDuckGo\nLive Search & Resource Grounding"]
    TTS["Microsoft Edge-TTS\nGroq Orpheus WAV Fallback"]

    Client -->|"HTTPS"| Vercel
    Client -->|"REST (JWT) / WSS / Multipart Audio"| Render
    Render -->|"Primary LLM & STT"| Groq
    Render -->|"429 / Error Failover"| Gemini
    Render -->|"Relational State"| Neon
    Render -->|"Quotas, Cooldowns & Cache"| Upstash
    Render -->|"Web Grounding"| Tavily
    Render -->|"Sentence Voice Stream"| TTS
```

| Layer | Production Stack | Architecture Role |
| :--- | :--- | :--- |
| **Frontend** | React `18`, TypeScript `5`, Vite `5.4`, Tailwind CSS `3.4`, React Router `7.18` | Deployed on Vercel ([`vercel.json`](./frontend/vercel.json)) with SPA history rewrites, Monaco IDE, and dual cloud/browser voice dictation |
| **Backend** | Python `3.13`, FastAPI, Uvicorn, Pydantic v2, `httpx`, `pdfplumber` | Vertical-slice modular monolith (`auth`, `resume`, `roadmap`, `market`, `linkedin`, `interview`, `career`, `user`) deployed on Render |
| **Database** | Neon PostgreSQL + SQLAlchemy `2.0` + Alembic (`6` migrations) | Stores users, resumes, roadmaps, market runs, interview transcripts/scorecards, activity logs, and analytics |
| **Cache & Quotas** | Upstash Redis + `SlowAPI` | Distributed IP limits, per-user cooldown locks, daily STT counters, and `7-day` SHA-256 deduplication |
| **CI/CD & Ops** | GitHub Actions ([`ci.yml`](./.github/workflows/ci.yml)) + Dependabot + `cron-job.org` | Parallel CI (`201` Pytest suite, live `postgres:16` `alembic upgrade head`, Vite prod build & `npm audit`) + `/ping` keep-alive |

---

## Local Development Quick Start

### Prerequisites
* **Python `3.13+`** and **Node.js `22+`** (LTS)
* At least one LLM API key (`GROQ_API_KEY` or `GOOGLE_API_KEY`; non-CI API startup checks keys unless `CI=true`, `TESTING=true`, or `BYPASS_KEY_CHECK=true`).

### 1. Start the Backend API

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

### 2. Start the Frontend SPA

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

* **App UI:** `http://localhost:3000` &nbsp;|&nbsp; **Swagger UI:** `http://localhost:8000/docs`
* **Windows One-Click Launcher:** Run [`start.bat`](./start.bat) to start FastAPI (`8000`) and Vite (`3000`) together.

### 3. Verify Health & Run Test Suite

```bash
curl -s http://localhost:8000/health
cd backend && pytest -q
```

---

## Command Reference

| Scope | Command | Purpose |
| :--- | :--- | :--- |
| **Backend** | `uvicorn app.main:app --reload --port 8000` | Launch FastAPI API & WebSocket server (`backend/`) |
| **Backend** | `alembic upgrade head` | Apply PostgreSQL / SQLite schema migrations (`backend/`) |
| **Backend** | `pytest -q` | Run all `201` backend unit, accuracy, voice STT & Tier 1–4 E2E tests (`backend/`) |
| **Frontend** | `npm run dev` | Start Vite dev server on `localhost:3000` (`frontend/`) |
| **Frontend** | `npm run lint` | Run strict TypeScript check (`tsc --noEmit` in `frontend/`) |
| **Frontend** | `npm run build` | Build production assets into `frontend/dist/` (`frontend/`) |
| **Frontend** | `npm audit --omit=dev --audit-level=high` | Check production dependencies for High/Critical vulnerabilities (`frontend/`) |

---

## Documentation Portal

| Document | Audience | What You'll Find |
| :--- | :--- | :--- |
| **[Documentation Hub](./docs/README.md)** | All Roles | Role-based onboarding paths & full documentation directory |
| **[Architecture Overview](./docs/architecture.md)** | Engineers | Vertical-slice map, circuit breaker state machine, WebSocket FSM sequence & DB ER diagram |
| **[API & WebSocket Reference](./docs/api-reference.md)** | Frontend / API | Complete REST & `WS /interview/ws/{session_id}` contracts, auth, schemas & `429` responses |
| **[Deployment & CI/CD](./docs/deployment-and-ci.md)** | DevOps / Release | Vercel, Render, Neon, Upstash setup, env var matrix, Alembic guide & GitHub Actions |
| **[Production Runbook](./docs/production-runbook.md)** | SRE / On-Call | Smoke checks, rollback procedures & live incident triage (`503`, `429` bursts, TTS/STT failover) |
| **[Security & Quota Model](./docs/security-and-quotas.md)** | Security / Capacity | Trust boundaries, input sanitization, JWT/CORS guards, rate-limiting layers & token capacity math |
| **[Architecture Decisions (ADRs)](./docs/decisions/001-multi-provider-llm-failover.md)** | Reviewers | `ADR-001` through `ADR-004` capturing technical decisions, alternatives & consequences |

---

<div align="center">
  <sub>Built &amp; maintained by <a href="https://github.com/Anil-Pradhan-web">Anil Pradhan</a> &middot; <a href="./LICENSE">MIT License</a></sub>
</div>
