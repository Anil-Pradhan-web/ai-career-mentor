# ADR-001: Multi-Provider LLM Routing with Groq Pool, Gemini Failover & Deterministic Fallbacks

| Field | Value |
| :--- | :--- |
| **Status** | Accepted |
| **Date** | 2026-12-06 |
| **Primary Files** | [`backend/app/core/llm_config.py`](../../backend/app/core/llm_config.py), [`backend/app/agents/registry.py`](../../backend/app/agents/registry.py), [`backend/app/core/interview/llm.py`](../../backend/app/core/interview/llm.py) |

## Context
Operating interactive AI workflows on free-tier inference quotas exposes the platform to three production failure modes:
1. **Tight Per-Minute Rate Limits:** Free-tier Groq text models cap at `8,000 TPM` and `200,000 TPD` per model, so concurrent users can trigger `HTTP 429` bursts even with daily tokens remaining.
2. **SDK & Model Evolution:** Rapid upstream SDK changes (such as `openai` migrating internal timeout types from `httpx.Timeout` to `httpx2.Timeout`) or model deprecations can break client construction.
3. **Zero-Downtime UX:** Provider slowdowns or quota saturation must degrade to working fallback paths rather than throwing `HTTP 500` errors.

## Decision
Standardize all inference around `LLMConfigManager` with a two-tier failover pipeline and deterministic final fallbacks:
1. **Centralized Profiles (`llm_config.py`):** Define `AGENT_PROFILES` per domain (`resume`, `market`, `market_intelligence`, `linkedin`, `roadmap_structure`, `roadmap_details`, `interview`, `interview_feedback`, `interview_evaluator`, `synthesis`) overridable via `AGENT_<NAME>_*` environment variables.
2. **REST Dispatch (`registry.py`):** Pool persistent `httpx.Client` connections (`max_keepalive_connections=20`, `max_connections=50`), rotate candidate models (`openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`) on `429`/`404`, and apply per-provider circuit breakers (`_CB_FAIL_THRESHOLD = 4`, `20s`–`60s` backoff, `3600s` lock on `401`/`402`/`403`) before failing over to Google Gemini (`gemini-2.5-flash` → `gemini-2.5-flash-lite`).
3. **Async Interview Streaming (`core/interview/llm.py`):** Maintain cached `AsyncOpenAI` clients using `getattr(openai, "Timeout", None)` (safe across `httpx` and `httpx2`), `reasoning_effort: "low"` on GPT-OSS models, and per-provider `429` cooldown windows (`15s`–`30s`).
4. **Deterministic Last-Resort Fallbacks:** Every module implements an offline deterministic/programmatic fallback so user journeys finish cleanly even when all external LLMs fail.

## Alternatives Considered

| Alternative | Pros | Cons | Outcome |
| :--- | :--- | :--- | :--- |
| **Single Model & Provider** | Minimal configuration | Any `429` burst or deprecation takes down every AI feature | **Rejected** |
| **Third-Party AI Router Proxy** | Unified API across dozens of vendors | Extra network hop hurts streaming latency; paid billing dependency | **Rejected** |

## Consequences
* **Positive:** Spreads daily load across 3 Groq models (`~600K TPD` combined) plus Gemini backup, and allows instant per-agent model swaps via `.env`.
* **Negative / Trade-offs:** Output JSON structure can vary slightly across fallback models, requiring tolerant JSON extraction (`parse_json`, `parse_agent_json`, `parse_feedback_report`) and Pydantic normalization.
