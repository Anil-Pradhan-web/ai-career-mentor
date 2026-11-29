# AI Career Mentor — Bug & Issue Audit Report

**Status:** Active Issue Tracker  
**Last Audit Remediation:** Phases 0 – 4 Fully Resolved & Verified (Git Commit: `e9214ca`)  
**Scope:** `backend/` (FastAPI), `frontend/` (Vite + React 18), Full-Stack Integrations  

---

## 1. Resolved History

- **Phases 0 – 4 (`e9214ca`):** Local SQLite/Redis dev parity configured, security & admin checks hardened, pytest hang resolved (123 tests), multi-LLM routing & market schemas fixed, frontend contracts & WebSocket auth repaired, legacy Next.js files purged.
- **BUG-001 (2026-11-25):** Fixed SQLite invalid-stub recovery (`ensure_sqlite_db_ready`) and moved `CORSMiddleware` outermost in `backend/app/main.py` so 500/error responses include CORS headers (`126/126` pytest pass).
- **UI Fixes (2026-11-25):** Fixed Register/Login autofill white-on-white input text (`AuthInput.tsx`), removed Overview quick-launch clutter (`OverviewPage.tsx`), and fixed Windows dark-mode `<select>` dropdown visibility (`index.css`).
- **Interview Redesign & 100 Companies (2026-11-25):** Curated `COMPANY_PROFILES` to 100 famous companies with `domain` tags, removed `quick_drill` to focus on `full_mock` (6 rounds) & `topic_drill` (5 escalating rounds) across wizard/interface/backend, and wired per-turn evaluation, candidate memory, adaptive probing, TTS guardrails, and incomplete/stub score protection.
- **LLM Model & Fallback Resilience (2026-11-25):** Replaced retired `llama-3.3-70b-versatile` and `:free` nemotron models with active Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) and OpenRouter free models (`google/gemma-4-31b-it:free`, `baidu/ernie-5.5-flash-preview:free`, `google/gemma-4-26b-a4b-it:free`), added sequential model rotation + fast `404` skip across callers, honored explicit provider overrides in `llm_client.py`, and skipped cache writes and rate-limit charges on deterministic fallbacks.
- **Google Gemini Migration & OpenRouter Removal (2026-11-26):** Completely removed OpenRouter across config, `registry.py`, `ai/` client & embeddings, `interview/`, `rag_service.py`, telemetry/admin, UI copy, and tests; standardized failover inference (`gemini-2.5-flash`, `gemini-2.5-flash-lite`) and embeddings (`gemini-embedding-001`) on `GOOGLE_API_KEY`.
- **Resume Accuracy & Report Redesign (2026-11-26):** Added boundary-safe skill extraction and canonical synonym deduplication, calibrated RAG role alignment without trivial IDE gaps, blocked hallucinated XYZ metrics and false skill gaps in `service.py` (`resume_v5`), and redesigned `ResumePage.tsx` / `ResumeAnalysisPanel.tsx` into a clean 4-band scorecard.
- **Roadmap & ChromaDB RAG Remediation (2026-11-26):** Added metadata/model drift detection and thread-safe runtime re-indexing for `1536` vs `3072` ChromaDB embeddings (`rag_service.py`), raised `run_roadmap_structure` token budget (`4500`) with GenAI alias matching and non-duplicate 8-week gap completion (`helpers.py`/`roadmap/service.py`, `roadmap_v5`), and preserved parenthetical skill gaps in `RoadmapPage.tsx`.
- **Embedding Batching & Role-Aware Curated Topics (2026-11-27):** Replaced 8 parallel topic queries with single-batch `query_similarity_batch` prefetching + query cache and `429` cooldown fallback (`rag_service.py`/`search_engine.py`), and added role-aware curated topic matching (`agents.py`/`helpers.py`) plus all 33 target roles in `ROLE_DEFAULT_SKILLS` (`RoadmapPage.tsx`).
- **Button Component Styling Fix (2026-11-27):** Defined missing `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-ghost`, `.btn-sm`, `.btn-lg`, and `.btn-icon` classes under `@layer components` in `frontend/src/index.css` so `"Start Interview Simulation"` and shared UI buttons render with proper cobalt contrast and padding.
- **Overview Command Center Redesign (2026-11-27):** Fixed unreadable Recharts dark tooltip text with `CustomVelocityTooltip`, added cobalt gradient bars + `7D`/`4W` toggle + live `activityLog` strip, replaced static roadmap/privacy placeholder cards with live `roadmapHistory`, `interviewHistory`, `gapBlocks` cooldowns, contextual next-step CTA, and loading skeletons in `OverviewPage.tsx`.
- **Market Intelligence Live Search Grounding (2026-11-27):** Combined parallel Tavily + Serper live queries with seniority calibration across both searches & LLM extraction (`core/market/service.py`), added skill-bearing source mention coverage, employer subset deduplication, and seniority salary outlier trimming, removed the contextless second LLM pass and canned YoY boilerplate (`modules/market/service.py`), hardened `MarketIntelligenceModel` coercion + `7.5k`-char prompt compaction under Groq 8K TPM limits, and fixed dropped fields, header spacing, and invalid `<45%` skill bar gradient CSS in `MarketPage.tsx` / `MarketAnalysisPanel.tsx`.
- **LinkedIn Optimizer Rendering & Skill Enrichment (2026-11-27):** Fixed blank `Viral Project Showcase Post Draft` string-vs-object handling in `LinkedInPanel.tsx`/`types/index.ts`, added `.markdown-content` styling rules in `index.css` plus headline/bio copy actions and ATS/density visibility, passed `provider` and resume `technical_skills` in `linkedin/service.py` (`linkedin_opt_v5`) with deduplicated skill merging across LLM/market/resume lists, and allowed structured/string post drafts in `LinkedInStrategyModel`.

---

## 2. Active / Open Issues

*No open issues currently logged. Resolved issues are removed from this section and summarized in 1–2 lines under Resolved History.*

| # | Issue Title | Severity | Component | Status | Logged Date |
|---|-------------|----------|-----------|--------|-------------|
| — | *(No active bugs)* | — | — | — | — |

---

## 3. New Issue Template

When logging a new bug, copy and fill out this format below Section 2:

```markdown
### [BUG-00X] Short Title of the Issue

- **Severity:** 🔴 Critical / 🟠 High / 🟡 Medium / 🟢 Low
- **Component:** Frontend / Backend / Database / AI Agent / WebSocket
- **URL / Route:** e.g., `GET /market/trends` or `/dashboard/interview`
- **Observed Behavior:**
  [What actually happened or error message from console/terminal]
- **Console / Stack Trace:**
  ```text
  [Paste error stack trace here]
  ```
- **Expected Behavior:**
  [What should have happened]
- **Steps to Reproduce:**
  1. Go to '...'
  2. Click on '....'
  3. See error
- **Status:** ⏳ Open / 🔄 In Progress
```
