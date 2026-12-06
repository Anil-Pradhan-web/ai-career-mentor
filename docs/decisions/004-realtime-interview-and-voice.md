# ADR-004: WebSocket Interview Streaming, Private Evaluator & Edge-TTS Pipeline

| Field | Value |
| :--- | :--- |
| **Status** | Accepted |
| **Date** | 2026-12-06 |
| **Primary Files** | [`websocket_manager.py`](../../backend/app/core/interview/websocket_manager.py), [`evaluator.py`](../../backend/app/core/interview/evaluator.py), [`voice_engine.py`](../../backend/app/core/voice/voice_engine.py) |

## Context
Mock interviews require conversational responsiveness, adaptive follow-up depth, spoken audio output, and accurate final grading without incurring paid realtime voice API costs or leaking numeric per-turn scores into the visible interviewer dialogue.

## Decision
Implement a decoupled real-time WebSocket interview architecture (`WS /interview/ws/{session_id}`):
1. **Chunked Token Streaming (`core/interview/llm.py`):** Stream interviewer completions in `8`-word `interviewer_stream` fragments with sentence buffering (`TTS_BATCH_SENTENCES = 4` or `TTS_BATCH_MIN_CHARS = 240`).
2. **Private Per-Turn Judge (`evaluator.py`):** Run a fast non-stream JSON evaluation (`evaluate_answer`, `max_tokens=900`, `temperature=0.2`, `timeout=12.0s`) after each candidate turn and feed qualitative-only guidance (`build_evaluation_guidance`) into the next turn to trigger hints or deep-dive probes (`<= 1` probe/phase, `<= 3` total probes).
3. **Non-Blocking TTS Worker (`voice_engine.py`):** Process clean spoken text asynchronously in `persistent_tts_queue` via Microsoft **Edge-TTS** (`en-US-AvaNeural` / `en-US-AriaNeural`, bounded by `Semaphore(2)` + `50 MB` LRU cache), automatically falling back to **Groq Orpheus** (`canopylabs/orpheus-v1-english` WAV, `300s` cooldown) on Edge-TTS blocking. A monotonic `tts_generation` counter discards stale audio on user barge-in or mute toggle. Browser speech-to-text uses client-side Web Speech API (`0` server STT tokens).

## Alternatives Considered

| Alternative | Pros | Cons | Outcome |
| :--- | :--- | :--- | :--- |
| **Blocking REST Turn Endpoints** | Simpler request/response cycle | Multi-second serial LLM + TTS latency; no barge-in audio cancellation | **Rejected** |
| **Paid Realtime Voice APIs** | Built-in low-latency audio | High per-minute cost incompatible with free-tier showcase deployment | **Rejected** |

## Consequences
* **Positive:** Near-instant first text chunks, concurrent non-blocking audio synthesis, evidence-backed 360° scorecards, and fair quota enforcement (charged only once `>= 2` answers are evaluated).
* **Negative / Trade-offs:** A full 6-question interview averages `~14–16` LLM calls (`~18K–25K` tokens), making Groq's `8,000 TPM` per-model cap the primary concurrency bottleneck during simultaneous interviews.
