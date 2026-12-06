# ADR-002: Hybrid Deterministic Grounding Over Pure-LLM Generation

## Status
Accepted

## Date
2026-12-06

## Context
Unconstrained LLM outputs in career tools frequently introduce factual hallucinations that break user trust:
* **Resumes:** LLMs invent fake achievement metrics (e.g., `"99.9% uptime"`, `"10,000+ users"`), miscount college degree dates as paid work experience, or list skills already present on the resume (and IDEs like VS Code) as "missing gaps."
* **Job Market Research:** LLMs fabricate salary numbers, invent employer names not hiring for the location, or output arbitrary skill frequencies.
* **Mock Interviews:** Unconstrained final feedback can assign inflated high scores even when answers were skipped, name-only, or incomplete.

## Decision
Adopt a **hybrid deterministic + grounded LLM** design across all scoring and factual extraction modules:
1. **Resume (`backend/app/core/resume/ats_engine.py` & `modules/resume/service.py`):** Compute deterministic baseline scores (`0–35` keywords, `0–30` achievements, `0–20` action verbs, `0–15` structure), canonicalize skill aliases (`SKILL_ALIASES`), filter trivial IDE tools (`TRIVIAL_IDE_TOOLS`) and already-satisfied gaps (`_filter_false_gaps`), and inject the deterministic ground truth into `_RESUME_SYSTEM_PROMPT` with strict anti-fabrication rules.
2. **Market (`backend/app/core/market/service.py`):** Fetch live Tavily web results (+ deep-scrape up to 3 short URLs), compute deterministic baseline salary/hiring metrics (`extract_metrics_deterministic`), ground skills and companies directly in retrieved source documents (`_ground_skills_in_sources`, `_verify_hiring_companies`), and restrict the LLM to a single structured summary (`_llm_summary`, with `run_market_agent` explicitly skipping redundant second LLM calls when live sources already exist).
3. **Interview Scoring (`backend/app/core/interview/evaluator.py` & `feedback.py`):** Evaluate each answered round separately via a strict `0–100` rubric, pass only `answered_phases` vs `unreached_phases` into final scorecard generation, and enforce post-LLM reconciliation (`reconcile_scorecard_with_evidence`, `combine_final_score`).

## Alternatives Considered

### Pure End-to-End Prompting
* **Pros:** Faster to write initially; fewer parser/regex utilities to maintain.
* **Cons:** Prone to hallucinated salaries, false-positive skill gaps, non-deterministic ATS scores on re-upload, and inconsistent interview grading.
* **Rejected:** Violated accuracy requirements verified by `test_*_accuracy.py` suites.

### Pure Rule-Based Systems (No LLM)
* **Pros:** Zero token cost, sub-50ms execution.
* **Cons:** Rigid feedback, cannot personalize recruiter pitches, project interview questions, or nuanced answer critiques.
* **Rejected:** Used only as fallback paths when LLMs are unavailable.

## Consequences
* **Positive:** Drastically reduces fabricated numbers, duplicate gap labels, and phantom companies; enables offline accuracy regression testing (`test_resume_accuracy.py`, `test_market_accuracy.py`, `test_interview_accuracy.py`, `test_roadmap_accuracy.py`).
* **Negative / Trade-offs:** Deterministic regex/alias tables (`SKILL_ALIASES`, `_DOMAIN_SKILL_CATALOG`, `CITY_TO_COUNTRY`) require occasional maintenance as new frameworks and roles emerge.
