<div align="center">

<img src="frontend/public/icon.svg" alt="AI Career Mentor logo" width="112" height="112" />

# AI Career Mentor

**An AI-powered career coach for developers: resume scoring, job-market insights, a learning roadmap, and voice mock interviews.**

*Rule-based code produces the numbers. The AI writes the explanations.*

[![CI](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Anil-Pradhan-web/ai-career-mentor/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?style=flat-square&logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square)](CONTRIBUTING.md)
[![GitHub stars](https://img.shields.io/github/stars/Anil-Pradhan-web/ai-career-mentor?style=flat-square&logo=github)](https://github.com/Anil-Pradhan-web/ai-career-mentor/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/Anil-Pradhan-web/ai-career-mentor?style=flat-square&logo=github)](https://github.com/Anil-Pradhan-web/ai-career-mentor/forks)
[![Open issues](https://img.shields.io/github/issues/Anil-Pradhan-web/ai-career-mentor?style=flat-square&logo=github)](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues)

[Live Demo](https://ai-career-mentor-anil.vercel.app) · [API Docs](https://ai-career-mentor-anil.onrender.com/docs) · [Demo Video](#demo) · [Contributing](CONTRIBUTING.md) · [Architecture](docs/ARCHITECTURE.md) · [Known Limitations](#known-limitations)

</div>

---

<table>
<tr>
<td width="25%" valign="top">

**🚀 Try it**
- [Live demo](https://ai-career-mentor-anil.vercel.app)
- [Swagger API docs](https://ai-career-mentor-anil.onrender.com/docs)

</td>
<td width="25%" valign="top">

**🧑‍💻 Contribute**
- [Contributing guide](CONTRIBUTING.md)
- [Good first issues](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue)
- [Discussions](https://github.com/Anil-Pradhan-web/ai-career-mentor/discussions)

</td>
<td width="25%" valign="top">

**🏗 Understand**
- [Architecture notes](docs/ARCHITECTURE.md)
- [How it works](#how-it-works)
- [Project structure](#project-structure)

</td>
<td width="25%" valign="top">

**🐛 Report**
- [Issue templates](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/new/choose)
- [Open issues](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues)
- [Security policy](SECURITY.md)

</td>
</tr>
</table>

---

## Table of Contents

| | |
|---|---|
| [✨ What is this?](#what-is-this) | [🧪 Running tests](#running-tests) |
| [🎬 Demo](#demo) | [🛡 Security and reliability](#security-and-reliability) |
| [🧩 Features](#features) | [⚠️ Known limitations](#known-limitations) |
| [💡 Why this is not just an API wrapper](#why-this-is-not-just-an-api-wrapper) | [🗺 Roadmap](#roadmap) |
| [⚙️ How it works](#how-it-works) | [🤝 Contributing](#contributing) |
| [🛠 Tech stack](#tech-stack) | [📄 Author and license](#author-and-license) |
| [📁 Project structure](#project-structure) | [⚡ Getting started](#getting-started) |
| [🔧 Configuration](#configuration) | |

---

## What is this?

Early-career developers often don't know **what is missing from their resume**, **what the job market actually wants**, or **how they perform in an interview**.

AI Career Mentor helps with all four in one app:

| Step | You do | You get |
|---|---|---|
| 1. Resume | Upload a PDF | An ATS score out of 100, skills found, skills missing, and a recruiter pitch |
| 2. Roadmap | Pick a target role | An 8-week learning plan built around your skill gaps |
| 3. Market | Choose a role and location | Salary range, top skills, and hiring companies from live web data |
| 4. Interview | Start a mock interview | A spoken, 6-round interview with a final scorecard |

It also has a LinkedIn helper (headlines, About section) and a dashboard with streaks and usage.

---

## Demo

<div align="center">

[![AI Career Mentor landing page](assets/screenshots/demo-landing.png)](https://ai-career-mentor-anil.vercel.app)

https://github.com/user-attachments/assets/76b07d1a-7580-46df-9bae-e712099e7832

**Try it live:** [ai-career-mentor-anil.vercel.app](https://ai-career-mentor-anil.vercel.app)

</div>

---

## Features

### Resume analyzer

> 🧾 **Upload a PDF → ATS score out of 100, missing skills, and a recruiter pitch.**

- Upload a PDF (up to 5 MB).
- Scoring is done by **code, not by the AI**: keywords, achievements, action verbs, and formatting add up to 100 points.
- The AI then explains the result, but it has to stay consistent with the computed score.
- Results are cached for 7 days, so the same resume gives the same answer.

### 8-week roadmap

- Turns your skill gaps into a week-by-week plan with mini-projects.
- Each week links to learning resources, and the links are checked to see whether they still work.

### Market intelligence

- Searches the web for the role you choose (via Tavily).
- Salaries, companies, and skills are **extracted by code** from the pages found.
- If no reliable live data is found, the app says so instead of inventing numbers.

### Voice mock interview

- Six rounds: introduction, CS fundamentals, coding challenge, resume project discussion, design question, company fit.
- Speak your answers (speech-to-text) and hear the interviewer (text-to-speech).
- Every answer is scored privately, and the interviewer adapts with hints and follow-ups.
- You get a final scorecard at the end.

### LinkedIn helper

- Headline options and an About section based on your resume and target role.

### Dashboard

- Streaks, weekly activity, and your daily usage limits.

---

## Why this is not just an API wrapper

Many AI apps send your input to a model and print the answer. This project tries to avoid the usual problems of that approach:

| Problem with the simple approach | What this project does instead |
|---|---|
| The model invents salaries and scores | Numbers come from code (regex extraction, a scoring formula). The model only writes the explanation |
| The same resume scores differently each run | The score is a fixed formula over the text, so it is repeatable |
| One provider failure kills the interview | Two providers (Groq and Gemini) with automatic failover, circuit breakers, and a rule-based fallback judge |
| The model's reply is unsafe to speak aloud | Each interviewer turn is checked (no markdown, emojis, or multiple questions) before it is shown or turned into audio |
| Users spam the expensive endpoints | Atomic daily quotas in Redis, plus IP rate limits |
| Uploaded files are untrusted | File type checks, size limits, PII redaction, and SSRF protection on fetched URLs |

> [!NOTE]
> **The honest summary: the AI is a replaceable part.** With no model available, the app still returns a calibrated resume score and degrades gracefully elsewhere. A fully offline mode is not built yet (see [Known limitations](#known-limitations)).

---

## How it works

### The big picture

```mermaid
flowchart LR
    User["User (browser)"] --> Frontend["React app (Vercel)"]
    Frontend -->|"REST and WebSocket"| Backend["FastAPI backend (Render)"]
    Backend --> DB[("PostgreSQL (Neon)")]
    Backend --> Redis[("Redis (Upstash): quotas, cache, tokens")]
    Backend --> Groq["Groq: chat, speech-to-text"]
    Backend --> Gemini["Gemini: failover"]
    Backend --> Tavily["Tavily: web search"]
    Backend --> TTS["Edge-TTS: text-to-speech"]

    classDef client fill:#0ea5e9,stroke:#0369a1,color:#fff
    classDef server fill:#6366f1,stroke:#4338ca,color:#fff
    classDef data fill:#10b981,stroke:#047857,color:#fff
    classDef ai fill:#f59e0b,stroke:#b45309,color:#fff
    class User,Frontend client
    class Backend server
    class DB,Redis data
    class Groq,Gemini,Tavily,TTS ai
```

### Resume analysis flow

```mermaid
flowchart LR
    A["Upload PDF"] --> B["Validate size and type"]
    B --> C["Extract text"]
    C --> D["Remove personal info"]
    D --> E{"Already analyzed?"}
    E -->|Yes| F["Return cached result"]
    E -->|No| G["Score with code (ATS engine)"]
    G --> H["AI explains the result"]
    H --> I["Save and cache"]

    classDef step fill:#1e293b,stroke:#475569,color:#e2e8f0
    classDef decision fill:#7c3aed,stroke:#5b21b6,color:#fff
    classDef done fill:#059669,stroke:#047857,color:#fff
    class A,B,C,D,G,H step
    class E decision
    class F,I done
```

### Interview flow

```mermaid
flowchart LR
    Q1["1. Intro"] --> Q2["2. CS basics"] --> Q3["3. Coding"] --> Q4["4. Your project"] --> Q5["5. Design"] --> Q6["6. Company fit"] --> FB["Scorecard"]

    classDef round fill:#1e293b,stroke:#38bdf8,color:#e2e8f0
    classDef final fill:#f59e0b,stroke:#b45309,color:#fff
    class Q1,Q2,Q3,Q4,Q5,Q6 round
    class FB final
```

For each answer: the backend scores it privately, picks the next step (hint, follow-up, or move on), generates the next question, checks it is safe to say out loud, and streams it back as text and audio.

### Provider failover

If the primary AI provider fails or is rate-limited, the backend:

1. Tries the next model from the same provider.
2. Switches to the second provider (Groq to Gemini).
3. Falls back to a rule-based answer if everything fails.

> [!TIP]
> Providers that keep failing are skipped for a cooling-off period (a "circuit breaker").

---

## Tech stack

| 🧩 Area | Technology |
|---|---|
| **Backend** | Python 3.13, FastAPI, Uvicorn, Pydantic v2 |
| **Database** | PostgreSQL 16 (Neon), SQLAlchemy 2.0, Alembic migrations (SQLite for local dev) |
| **Cache and quotas** | Redis (Upstash) with in-memory fallback |
| **AI providers** | Groq (chat, Whisper speech-to-text, Orpheus voice), Google Gemini |
| **Search** | Tavily (market data), DuckDuckGo (learning resources) |
| **Voice** | Edge-TTS, Groq Whisper |
| **Auth** | JWT access and refresh tokens, Google OAuth, bcrypt |
| **Frontend** | React 18, TypeScript (strict), Vite, Tailwind CSS, Monaco editor |
| **Hosting** | Vercel (frontend), Render (backend), Neon (database), Upstash (Redis) |
| **CI** | GitHub Actions: tests, Postgres migration check, frontend build |

---

## Project structure

```text
ai-career-mentor/
├── backend/
│   ├── app/
│   │   ├── main.py            # App setup, middleware, error handling
│   │   ├── modules/           # One folder per feature (router, service, schemas)
│   │   │   ├── auth/
│   │   │   ├── resume/
│   │   │   ├── roadmap/
│   │   │   ├── market/
│   │   │   ├── linkedin/
│   │   │   ├── interview/
│   │   │   └── user/
│   │   ├── core/              # Shared engines
│   │   │   ├── resume/        # ATS scoring engine
│   │   │   ├── market/        # Search and data extraction
│   │   │   ├── interview/     # Orchestrator, evaluator, guardrails
│   │   │   ├── voice/         # Speech-to-text and text-to-speech
│   │   │   ├── rate_limit.py  # Atomic quotas (Redis)
│   │   │   └── provider_health.py  # Circuit breakers
│   │   ├── agents/registry.py # AI provider calls and failover
│   │   └── models/            # Database models
│   ├── alembic/               # Database migrations
│   ├── scripts/
│   │   └── bench_redis_concurrency.py  # Atomic quota concurrency benchmark
│   ├── tests/                 # Unit, accuracy, and end-to-end tests
│   └── Dockerfile             # Backend container (Python 3.13, non-root, single worker)
├── frontend/
│   ├── src/                   # Pages, components, API services
│   ├── Dockerfile             # Multi-stage Vite build → Nginx
│   └── nginx.conf             # SPA fallback and security headers
├── docs/ARCHITECTURE.md       # Contributor-oriented architecture notes
├── .github/workflows/ci.yml   # CI pipeline
├── CONTRIBUTING.md            # Setup, guidelines, and PR process
├── SECURITY.md                # Vulnerability reporting policy
├── docker-compose.yml         # Local stack: Postgres 16, Redis 7, backend, frontend
└── README.md
```

> [!TIP]
> New to the codebase? Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — it maps every major folder and explains the invariants to preserve.

---

## Getting started

### Prerequisites

> [!IMPORTANT]
> - Python 3.13+
> - Node.js 22+
> - At least one AI key: `GROQ_API_KEY` or `GOOGLE_API_KEY`
> - PostgreSQL and Redis are **optional** locally (SQLite and in-memory fallbacks work)

### 1. Clone

```bash
git clone https://github.com/Anil-Pradhan-web/ai-career-mentor.git
cd ai-career-mentor
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then add your keys (see Configuration)
uvicorn app.main:app --reload --port 8000
```

> [!NOTE]
> On Windows, set `PYTHONPATH=.` first if you get import errors.

### 3. Frontend

```bash
cd frontend
npm ci
```

Create `frontend/.env.local` (or copy `frontend/.env.example`):

```bash
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
VITE_GOOGLE_CLIENT_ID=your_google_client_id
```

```bash
npm run dev
```

### 4. Open the app

| What | URL |
|---|---|
| App | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

On Windows, `start.bat` launches both servers.

### Using PostgreSQL locally (optional)

```bash
export DATABASE_URL="postgresql://user:pass@localhost:5432/ai_career_mentor"
cd backend && alembic upgrade head
```

### Run with Docker Compose (optional)

Runs PostgreSQL 16 and Redis 7 (internal-only), the FastAPI backend (`APP_ENV=production`, applies Alembic migrations on startup, single worker), and the React/Nginx frontend.

1. Ensure `backend/.env` exists with a non-default `SECRET_KEY` and at least one AI key (`GROQ_API_KEY` or `GOOGLE_API_KEY`).
2. Start the stack from the repo root:

```bash
docker compose up --build -d
```

3. Verify the services:

```bash
docker compose ps
curl http://localhost:8000/health
```

App: http://localhost:3000 · API docs: http://localhost:8000/docs · Stop: `docker compose down` (`docker compose down -v` also removes DB/Redis volumes).

> [!NOTE]
> Pass `VITE_GOOGLE_CLIENT_ID` via the shell or a root `.env` file before building if you need Google sign-in in Docker.

---

## Configuration

Set these in `backend/.env`:

| Variable | Needed? | Purpose |
|---|---|---|
| `APP_ENV` | Yes | `development`, `test`, or `production` |
| `SECRET_KEY` | Production | JWT signing key. Must not be the default in production |
| `DATABASE_URL` | No | Defaults to local SQLite |
| `GROQ_API_KEY` | One AI key required | Main AI provider, plus speech-to-text and voice |
| `GOOGLE_API_KEY` | Recommended | Failover AI provider (Gemini) |
| `GOOGLE_CLIENT_ID` | For Google sign-in | Must match the frontend setting |
| `TAVILY_API_KEY` | For market data | Without it, market results return `is_live: false` |
| `REDIS_URL` | Recommended | Without it, quotas and cache are per-process only |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |

> [!TIP]
> With `APP_ENV=development`, daily quotas are bypassed to make testing easier. Use `APP_ENV=test` to try the quota logic locally.

> [!CAUTION]
> **Never commit `.env` files or real keys.** If a key was ever committed or logged, rotate it.

---

## Running tests

```bash
cd backend
pytest -q                       # all tests (no API keys or network needed)
pytest tests/e2e -q             # end-to-end tests only
pytest tests/test_llm_resilience.py -q   # failover tests
```

```bash
cd frontend
npm run lint                    # TypeScript type check
npm run build
```

**Current status:** 170 test functions (196 test cases with parameters), all passing at the time of writing. Update this number whenever it changes.

**What CI runs** (3 jobs):

| Job | What it checks |
|---|---|
| 🐍 **Backend** | dependency check, syntax lint, full pytest suite |
| 🐘 **Postgres migrations** | applies all Alembic migrations on a real Postgres 16 database, then boots the app and checks `/ping` and `/health` |
| ⚛️ **Frontend** | type check, production build, `npm audit` for high-severity issues |

<details>
<summary><b>🔬 Concurrency test (atomic quota) — commands, recorded runs, and honest findings</b></summary>

### Concurrency test (atomic quota)

Run synchronized multi-threaded bursts against real Redis (using `REDIS_URL` from `backend/.env`) or the offline in-memory fallback:

```bash
cd backend
python scripts/bench_redis_concurrency.py --mode memory   # offline fallback
python scripts/bench_redis_concurrency.py                 # real Redis (uses APP_ENV=staging)
python scripts/bench_redis_concurrency.py --use-certifi   # Windows with stale OS root CAs
```

The script uses run-scoped temporary keys (`bench-<run_id>-*`), deletes only its own keys in `finally`, never runs `FLUSHDB`/`FLUSHALL`, and never prints `REDIS_URL`.

**Recorded runs (Dec 28, 2026):**

| Mode | Scenario | Result | Total / Median Call |
|---|---|---|---|
| **In-memory fallback** (`--mode memory`) | `same_user n=25 / 50 / 100, limit=1` | `1` allowed, `24 / 49 / 99` blocked (`429`), **`0` overruns** | `5.0 / 7.3 / 14.9 ms` total |
| **In-memory fallback** | `same_user n=25, limit=5` · `commit n=25, limit=1` · `multi_user n=20` | `5` allowed · `1` committed · `20` allowed, **`0` overruns** | `3.5 / 53.6 / 5.1 ms` total |
| **Real Upstash Redis** (TLSv1.3, `PING 130.2 ms`) | `same_user n=50, limit=1` | **`1` allowed, `49` blocked (`429`), `redis_zcard=1`, `0` overruns** | `6,338.3 ms` cold burst |
| **Real Upstash Redis** (warm pool) | `same_user n=25, limit=5` | **`5` allowed, `20` blocked (`429`), `redis_zcard=5`, `0` overruns** | `155.7 ms` (`131.0 ms` med) |
| **Real Upstash Redis** (warm pool) | `same_user_commit n=25, limit=1` | **`1` committed (`final_used=1`), `24` blocked, `0` overruns** | `470.1 ms` |
| **Real Upstash Redis** (warm pool) | `multi_user n=20, limit=1` | **`20` allowed, `0` blocked, `0` errors** | `153.4 ms` (`143.0 ms` med) |
| **Real Upstash Redis** (cold-burst partial timeout) | `same_user n=25, limit=1` | `allowed=2, blocked=23` (**`overrun=1`** — 1 thread hit Redis, 24 timed out to in-memory) | `12,079.7 ms` |

**Honest findings from this test:**

- When Redis is healthy, `_ATOMIC_RESERVE_LUA` prevents concurrent overruns (confirmed on `n=50, limit=1` and `n=25, limit=5`, plus an earlier clean `n=25, limit=1` run at `3,344.1 ms`).
- During a **partial Redis timeout** (e.g., cold TLS handshake saturation), failing over from Redis to per-process memory can split-brain and allow **+1 extra request** (`overrun=1`) — an availability-over-strict-consistency trade-off unless quotas fail closed (`503`).
- `commit_daily_quota()` currently runs `release_daily_quota()` (`ZREM`) and `increment_usage()` (`INCR`) as two separate Redis calls rather than one combined Lua script.

> The tests check structure and behavior. They do **not** measure the quality of AI answers (see limitations).

</details>

---

## Security and reliability

### Security

- Passwords hashed with bcrypt; JWT access and refresh tokens with separate lifetimes.
- Refresh tokens are single-use and can be revoked (logout invalidates them).
- Every history query is filtered by the logged-in user's ID.
- Rate limits on login and register (15/min per IP) and on AI endpoints.
- Upload checks: PDF size limit (5 MB), audio size limit (10 MB), file content checked, not just the extension.
- Resume text is marked as untrusted input for the AI, and personal info is redacted before it leaves the server.
- Market page fetching blocks private and internal IP addresses (SSRF protection).
- Production refuses to start with a default secret or SQLite.

### Reliability

- Timeouts on every external call.
- Provider failover and circuit breakers.
- Quota is reserved atomically in Redis, then committed on success or released on failure. Concurrent requests cannot exceed the limit.
- Fallback responses do not use up the user's daily quota.

> [!IMPORTANT]
> Found a vulnerability? Please report it privately — see [SECURITY.md](SECURITY.md). Do not open a public issue.

---

## Known limitations

An honest list of what is **not** built yet:

| Limitation | Effect | Status |
|---|---|---|
| Interview state is kept in server memory | A redeploy or a second worker loses an in-progress interview | ⏳ [#35](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/35) |
| No stored token, cost, or latency data | Cost per request cannot be measured yet | ⏳ [#34](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/34) |
| No AI quality evaluation | There is no labeled dataset, so claims like "accurate" are untested | ⏳ [#37](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/37) |
| Two separate AI gateways (sync and async) | Retry rules can drift between them | ⏳ [#38](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/38) |
| Long tasks run inside the web request | Resume and roadmap generation can take a while, with no job queue | ⏳ [#39](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/39) |
| No deployment IaC or Docker CI check | Local Dockerfiles and `docker-compose.yml` are included, but Render config and CI image builds are not automated yet | ⏳ [#40](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/40) |
| No role-based access control | Users are either logged in or not | ⏳ [#41](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/41) |
| Tokens are stored in browser `localStorage` | Readable by scripts on the page if XSS ever occurs | ⏳ [#42](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/42) |
| No frontend tests | Only a type check and a build | ⏳ [#36](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/36) |
| Needs cloud AI | No local or offline model option yet | ⏳ [#43](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/43) |

> [!TIP]
> **Looking for a first contribution?** Issues labelled [`good first issue`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue) and [`help wanted`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/help%20wanted) are a great place to start — or pick an open item from the [Roadmap](#roadmap).

---

## Roadmap

- [ ] **Measurement:** save provider, tokens, cost, and latency for every AI call; add a metrics endpoint. (tracked in [#34](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/34))
- [ ] **Evaluation:** build labeled test sets for resume scoring and interview grading, and publish the results here. (tracked in [#37](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/37))
- [ ] **Scale:** background jobs for long tasks; move interview state to Redis. (tracked in [#35](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/35) and [#39](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/39))
- [ ] **One AI gateway:** merge the two provider clients into one async client. (tracked in [#38](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/38))
- [ ] **Security hardening:** exact CORS allowlist, cookie-based refresh tokens, role support. (tracked in [#42](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/42) and [#41](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/41))
- [ ] **Deployment:** `render.yaml` / deployment config, Docker build check and `pip-audit` in CI. (tracked in [#40](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/40))
- [ ] **Local model option:** optional small open model so the app works without cloud keys. (tracked in [#43](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/43))

---

## Contributing

Contributions are welcome — bug fixes, features, tests, docs, and UI polish.

| 1. Pick an issue | 2. Fork & branch | 3. Run checks | 4. Open a PR |
|---|---|---|---|
| Browse [`good first issue`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue) or [`help wanted`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/help%20wanted) | Branch from `main` using `feat/`, `fix/`, or `docs/` | `pytest -q` and `npm run lint && npm run build` | Fill the PR template and link your issue |

- Read the [Contributing guide](CONTRIBUTING.md) for setup, checks, and PR rules.
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md).
- Look for [`good first issue`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue) or [`help wanted`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/help%20wanted) issues, or pick something from the [Roadmap](#roadmap) / [Known limitations](#known-limitations).
- Report bugs and request features with the [issue templates](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/new/choose).
- Report security issues privately as described in [SECURITY.md](SECURITY.md) — please do not open a public issue.
- New to the codebase? Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).

---

<div align="center">

## Author and license

Built by **[Anil Pradhan](https://github.com/Anil-Pradhan-web)**, B.Tech CSE student at ITER, SOA University, Bhubaneswar.

License: [MIT](LICENSE) © 2026 Anil Pradhan. You are free to use, modify, and distribute this project, including commercially, with attribution.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)

</div>
