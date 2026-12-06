# ADR-002: Hybrid Deterministic Grounding Over Pure-LLM Generation

| Field | Value |
| :--- | :--- |
| **Status** | Accepted |
| **Date** | 2026-12-06 |
| **Primary Files** | [`ats_engine.py`](../../backend/app/core/resume/ats_engine.py), [`core/market/service.py`](../../backend/app/core/market/service.py), [`evaluator.py`](../../backend/app/core/interview/evaluator.py), [`feedback.py`](../../backend/app/core/interview/feedback.py) |

## Context
Pure prompt-based career tools suffer from severe factual drift that erodes user confidence:
* **Resume Analysis:** LLMs invent fake metrics (e.g., `"99.9% uptime"`), count university degree years as work experience, and flag already-known skills or IDEs (`VS Code`) as missing gaps.
* **Market Intelligence:** LLMs hallucinate regional salary ranges and invent company names not supported by hiring listings.
* **Interview Scoring:** Unconstrained end-of-session prompts give inflated scores even when answers were blank, off-topic, or unreached due to early exit.

## Decision
Combine **deterministic computation and evidence verification** with constrained structured LLM generation across all factual pipelines:
1. **Resume (`ats_engine.py` & `modules/resume/service.py`):** Compute deterministic baseline scores (`keywords 0–35`, `achievements 0–30`, `action_verbs 0–20`, `formatting_and_length 0–15`), normalize skills via `SKILL_ALIASES`, evaluate role coverage (`resume_rag_pipeline.json`), inject deterministic ground truth into the prompt, and post-filter false gaps (`_filter_false_gaps`, `TRIVIAL_IDE_TOOLS`).
2. **Market (`core/market/service.py`):** Retrieve live Tavily results (+ deep-scrape up to `3` short URLs), run deterministic regex extraction (`extract_metrics_deterministic`), verify skills/employers against retrieved document text (`_ground_skills_in_sources`, `_verify_hiring_companies`), and restrict LLM usage to a single structured extraction pass (`_llm_summary`).
3. **Mock Interview (`evaluator.py`, `feedback.py`):** Score each answer incrementally against a strict `0–100` rubric, pass explicit `answered_phases` vs `unreached_phases` lists into scorecard generation, and enforce deterministic reconciliation (`reconcile_scorecard_with_evidence`, `combine_final_score`).

## Alternatives Considered

| Alternative | Pros | Cons | Outcome |
| :--- | :--- | :--- | :--- |
| **Pure End-to-End Prompting** | Fast initial implementation | High hallucination rate; non-deterministic ATS scoring | **Rejected** |
| **Pure Rule-Based Heuristics** | Zero LLM tokens, `<50ms` latency | Cannot generate personalized recruiter pitches or adaptive technical follow-ups | **Rejected** (kept as fallbacks) |

## Consequences
* **Positive:** Verifiably prevents fabricated numbers and unassessed category inflation; makes regression testing deterministic via `tests/test_*_accuracy.py`.
* **Negative / Trade-offs:** Keyword catalogs (`SKILL_ALIASES`, `_DOMAIN_SKILL_CATALOG`, `CITY_TO_COUNTRY`) require periodic updates as stacks evolve.
