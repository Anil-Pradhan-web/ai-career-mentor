# AI Career Mentor — Documentation Hub

Welcome to the engineering, API, and production operations documentation for **AI Career Mentor**. Every document in this directory is derived directly from the repository source code, Alembic migrations, and GitHub Actions workflows.

---

## Reading Paths by Role

| Role | Recommended Reading Order |
| :--- | :--- |
| **New Engineer Onboarding** | [Root README](../README.md) → [Architecture Overview](./architecture.md) → [ADR-001](./decisions/001-multi-provider-llm-failover.md) & [ADR-002](./decisions/002-deterministic-grounding.md) |
| **Frontend & API Integrators** | [API & WebSocket Reference](./api-reference.md) → [Security & Quota Model](./security-and-quotas.md) |
| **DevOps / Release Management** | [Deployment & CI/CD](./deployment-and-ci.md) → [Production Runbook](./production-runbook.md) → [ADR-003](./decisions/003-postgres-and-upstash-redis.md) |
| **System Design & Code Reviewers** | [Architecture Overview](./architecture.md) → [ADR-001](./decisions/001-multi-provider-llm-failover.md) · [ADR-002](./decisions/002-deterministic-grounding.md) · [ADR-003](./decisions/003-postgres-and-upstash-redis.md) · [ADR-004](./decisions/004-realtime-interview-and-voice.md) |

---

## Complete Documentation Index

### Core Guides
* **[Architecture Overview](./architecture.md)** — Vertical-slice backend (`app/modules/*`), shared core engines (`app/core/*`), LLM failover & circuit breaker state machine, 6-phase interview WebSocket flow, SQLAlchemy ER diagram, and caching/rate-limit middleware order.
* **[API & WebSocket Reference](./api-reference.md)** — Authentication (`HS256` JWT & Google OAuth), error formats, all REST endpoints (`/auth`, `/resume`, `/roadmap`, `/market`, `/linkedin`, `/career`, `/user`, `/interview`, `/health`, `/ping`), and full `WS /interview/ws/{session_id}` frame specs.
* **[Deployment & CI/CD](./deployment-and-ci.md)** — Production stack setup (Vercel, Render, Neon PostgreSQL, Upstash Redis, cron-job.org), environment variables matrix, Alembic migration ledger, and GitHub Actions CI + Dependabot configuration.
* **[Production Runbook](./production-runbook.md)** — Pre-release gates, post-deploy verification, rollback runbooks (Vercel / Render / `git revert` / Alembic), and incident triage playbooks for live production alerts.
* **[Security & Quota Model](./security-and-quotas.md)** — Trust boundaries, PDF/prompt/spoken guardrails, CORS LIFO ordering, SlowAPI IP & Redis per-user quotas, and Groq Free Tier TPM/TPD capacity calculations.

### Architecture Decision Records (`docs/decisions/`)
* **[ADR-001: Multi-Provider LLM Routing & Fallbacks](./decisions/001-multi-provider-llm-failover.md)**
* **[ADR-002: Hybrid Deterministic Grounding Over Pure-LLM Generation](./decisions/002-deterministic-grounding.md)**
* **[ADR-003: Neon PostgreSQL & Upstash Redis with Local Fallbacks](./decisions/003-postgres-and-upstash-redis.md)**
* **[ADR-004: WebSocket Interview Streaming, Private Evaluator & Edge-TTS Pipeline](./decisions/004-realtime-interview-and-voice.md)**
