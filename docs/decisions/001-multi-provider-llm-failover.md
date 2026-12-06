# ADR-001: Multi-Provider LLM Routing with Groq Pool, Gemini Failover & Deterministic Fallbacks

## Status
Accepted

## Date
2026-12-06

## Context
AI Career Mentor runs on free-tier inference quotas while serving interactive features (mock interviews, resume analysis, market summaries, 8-week roadmaps, and LinkedIn strategy). Relying on a single LLM provider or single model creates three production risks:
* **Per-minute TPM ceilings:** Free-tier Groq text models (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) enforce `8,000` TPM and `200,000` TPD per model, so concurrent users can hit `HTTP 429` even when daily quota remains.
* **Model deprecations / SDK drift:** Hosted models and SDK HTTP clients evolve quickly (e.g., `openai` SDK transitioning between `httpx` and `httpx2` timeout types).
* **Service availability:** Upstream LLM latency spikes or quota exhaustion should degrade gracefully rather than breaking user workflows with HTTP `500`.

## Decision
Standardize inference around a central per-agent configuration manager ([`backend/app/core/llm_config.py`](../../backend/app/core/llm_config.py)) and two complementary execution paths:
1. **REST Agents (`backend/app/agents/registry.py` + `core/llm_client.py`):** Shared persistent `httpx.Client` (`max_keepalive_connections=20`, `max_connections=50`), ordered per-provider candidate model pools (`GROQ_MODEL` → `GOOGLE_MODEL`), and per-provider circuit breakers (`_CB_FAIL_THRESHOLD = 4`, exponential backoff `20s`–`60s`, and `3600s` disable on permanent `401`/`402`/`403` errors).
2. **Async Streaming Interview (`backend/app/core/interview/llm.py`):** Pooled `AsyncOpenAI` clients using `getattr(openai, "Timeout", None)` (compatible with both `httpx` and `httpx2`), `reasoning_effort: "low"` on Groq GPT-OSS models, and per-provider rate-limit cooldowns (`_apply_provider_cooldown`).
3. **Final Safety Net:** Every core AI module provides a deterministic/programmatic fallback (ATS heuristic, fallback roadmap, verified search metrics, template LinkedIn strategy, rule-based interview scoring).

## Alternatives Considered

### Single Provider + Single Hardcoded Model
* **Pros:** Simpler config, predictable outputs.
* **Cons:** Any `429` rate limit or model deprecation takes down every AI route immediately.
* **Rejected:** Cannot absorb concurrent user spikes under free-tier 8K TPM limits.

### Commercial AI Proxy / Multi-Vendor Gateway (OpenRouter / Managed Routers)
* **Pros:** Unified billing across dozens of models.
* **Cons:** Extra network hop, latency overhead during real-time interview streaming, and paid credit dependency. Direct Groq + Google Gemini failover was cleaner and faster.
* **Rejected:** Repository standardized specifically on Groq + Google Gemini (`llm_config.py`).

## Consequences
* **Positive:** Model-level `429`/`404` rotation spreads load across 3 Groq models (`~600K TPD` combined) before failing over to Google Gemini (`gemini-2.5-flash`, `gemini-2.5-flash-lite`), and per-agent overrides (`AGENT_<NAME>_PROVIDER` / `_MODEL`) work without code changes.
* **Negative / Trade-offs:** Output JSON formatting can vary slightly across fallback models, requiring tolerant JSON extraction (`parse_json`, `parse_agent_json`, `parse_feedback_report`) and Pydantic schema normalization.
