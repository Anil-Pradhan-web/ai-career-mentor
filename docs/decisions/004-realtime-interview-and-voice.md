# ADR-004: WebSocket Interview Streaming, Private Evaluator & Edge-TTS Pipeline

## Status
Accepted

## Date
2026-12-06

## Context
A mock interview feels unnatural if the user waits 5–10 seconds for a full LLM completion plus full audio synthesis on every turn, or if an uncalibrated interviewer LLM lets a weak/off-topic answer pass unchallenged and leaks numeric scores in chat.

## Decision
Design the interview arena (`backend/app/core/interview/`) around three decoupled patterns:
1. **Persistent WebSocket Streaming (`websocket_manager.py`, `llm.py`):** Stream interviewer responses in `8`-word WebSocket fragments (`interviewer_stream`) so text renders immediately while tokens are still generating. Authenticate via `Sec-WebSocket-Protocol` (`access_token` / `bearer`), `Authorization` header, query param, or post-accept `auth` frame.
2. **Private Per-Turn Judge (`evaluator.py`):** After each candidate response (excluding coding clarifications), run a fast structured JSON call (`evaluate_answer`, `max_tokens=900`, `temperature=0.2`, `timeout=12.0s`) BEFORE the next interviewer turn. Inject qualitative-only internal guidance (`build_evaluation_guidance` — explicitly omitting raw scores) to decide between a hint/follow-up probe (capped at `1` probe per phase and `3` total probes) or advancing phases.
3. **Non-Blocking TTS Worker (`voice_engine.py` + `websocket_manager.py`):** Batch clean sentences (`TTS_BATCH_SENTENCES = 4`, `TTS_BATCH_MIN_CHARS = 240`) into an `asyncio.Queue` processed concurrently via Microsoft **Edge-TTS** (`en-US-AvaNeural` / `en-US-AriaNeural`, bounded by `TTS_SEMAPHORE = Semaphore(2)` and an in-memory `50 MB` LRU cache), failing over to **Groq Orpheus** (`canopylabs/orpheus-v1-english`, `300s` cooldown) if Edge-TTS blocks. A `tts_generation` counter discards stale audio whenever the candidate submits a new turn or toggles audio off. Client speech-to-text uses the browser Web Speech API (`0` backend audio tokens).

## Alternatives Considered

### Sequential REST Request/Response + Full Audio Wait
* **Pros:** Simpler HTTP handlers, no WebSocket session state.
* **Cons:** High perceived latency (LLM + TTS serial delay), cannot cancel in-flight audio on barge-in, harder to stream word fragments.
* **Rejected:** Degrades conversational realism.

### Paid Voice APIs (OpenAI Realtime / ElevenLabs / Whisper API)
* **Pros:** Ultra-low latency voice cloning.
* **Cons:** High per-minute cost unsuitable for a free-tier deployment.
* **Rejected:** Edge-TTS + Groq Orpheus fallback + browser `SpeechRecognition` keeps voice synthesis free without external TTS billing.

## Consequences
* **Positive:** Interviewer text streams immediately (`<1s` time-to-first-chunk on Groq), audio plays sentence-by-sentence without blocking phase transitions, and final 360° scorecards reflect evidence-grounded per-phase scores (`>= 2` evaluated turns required before charging interview quota).
* **Negative / Trade-offs:** Each full 6-question session executes roughly `14–16` LLM calls (`~18K–25K` tokens total), making per-minute TPM limits (`8K TPM` on Groq Free Plan) the primary concurrency constraint, mitigated via `reasoning_effort: "low"` and multi-model failover.
