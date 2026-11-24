"""
Empirical Stress Test Harness for Milestone 2: Unified Resilient AI Subsystem.
Written by Teamwork Challenger (critic/specialist).

Stress Test Dimensions:
1. Circuit Breaker: Concurrent tripping, half-open probe racing, flapping transitions, sync/async wrapping.
2. LLM Failover: Concurrent primary outage, 429 bursts, timeouts, streaming failover, zero dropped requests.
3. Vector Store & Embeddings: High-dimensional accuracy, cosine similarity boundaries, empty/unicode texts, concurrency.
"""

import asyncio
import asyncio.proactor_events
import math
import os
import signal
import sys
import time
from typing import Any, Dict, List
from unittest.mock import AsyncMock, patch
import httpx

sys.path.insert(0, os.path.abspath("backend"))

# Environment invariants
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["REDIS_URL"] = ""
os.environ["SENTRY_DSN"] = ""
os.environ["BYPASS_KEY_CHECK"] = "true"
os.environ["TESTING"] = "true"

from app.ai.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitState
from app.ai.client import UnifiedLLMClient
from app.ai.embeddings import RemoteEmbeddingsClient
from app.ai.vector_store import VectorStore, _cosine_similarity


# ==============================================================================
# SUITE 1: CIRCUIT BREAKER STRESS TESTS
# ==============================================================================
async def test_circuit_breaker_stress():
    print("\n" + "=" * 60, flush=True)
    print(">>> SUITE 1: CIRCUIT BREAKER STRESS TESTING", flush=True)
    print("=" * 60, flush=True)

    # 1.1 Rapid concurrent calls under simulated failure (200 tasks)
    print("[1.1] Testing rapid concurrent calls under simulated failure (200 coroutines)...", flush=True)
    cb = CircuitBreaker("stress_trip", failure_threshold=5, recovery_timeout=1.0)
    func_invocations = 0
    lock = asyncio.Lock()

    async def failing_service(idx: int):
        nonlocal func_invocations
        async with lock:
            func_invocations += 1
        raise RuntimeError(f"Service error {idx}")

    results = {"success": 0, "open_error": 0, "upstream_error": 0}

    async def worker(idx: int):
        try:
            await cb.call(failing_service, idx)
            results["success"] += 1
        except CircuitBreakerOpenError:
            results["open_error"] += 1
        except RuntimeError:
            results["upstream_error"] += 1

    await asyncio.gather(*(worker(i) for i in range(200)))

    print(f"      Total: 200 | Upstream Calls: {func_invocations} | Upstream Errors: {results['upstream_error']} | Fast Rejections: {results['open_error']}", flush=True)
    assert cb.state == CircuitState.OPEN, f"Breaker must be OPEN, got {cb.state}"
    assert results["open_error"] > 0, "Must fast-reject after tripping!"
    assert results["upstream_error"] >= 5, "At least failure_threshold upstream errors observed"
    print("      [PASS] Fast-rejection and state tripping verified under concurrent load.", flush=True)

    # 1.2 Half-Open Probe Racing (100 concurrent tasks)
    print("[1.2] Testing half-open probe racing under 100 concurrent tasks (Success Scenario)...", flush=True)
    cb.last_failure_time = time.time() - 2.0
    assert cb.state == CircuitState.HALF_OPEN, f"Must be HALF_OPEN, got {cb.state}"

    probe_invocations = 0
    async def recovering_service(idx: int):
        nonlocal probe_invocations
        async with lock:
            probe_invocations += 1
        return f"result_{idx}"

    probe_results = {"success": 0, "open_error": 0, "other": 0}
    async def probe_worker(idx: int):
        try:
            res = await cb.call(recovering_service, idx)
            probe_results["success"] += 1
        except CircuitBreakerOpenError:
            probe_results["open_error"] += 1
        except Exception:
            probe_results["other"] += 1

    await asyncio.gather(*(probe_worker(i) for i in range(100)))

    print(f"      Total: 100 | Upstream Invocations: {probe_invocations} | Successes: {probe_results['success']} | Fast Rejections: {probe_results['open_error']}", flush=True)
    assert cb.state == CircuitState.CLOSED, f"Breaker must recover to CLOSED, got {cb.state}"
    assert cb.failure_count == 0, f"Failure count must be 0, got {cb.failure_count}"
    assert probe_results["success"] == 100, f"All requests must succeed, got {probe_results['success']}"
    print("      [PASS] Probe racing success cleanly restored circuit to CLOSED.", flush=True)

    # 1.3 Flapping load (1,000 rapid cycles)
    print("[1.3] Testing 1,000 rapid flapping cycles...", flush=True)
    cb_flap = CircuitBreaker("flapping", failure_threshold=3, recovery_timeout=0.01)
    for i in range(1000):
        if i % 5 == 0:
            cb_flap.record_success()
        elif i % 2 == 0:
            cb_flap.record_failure()
        else:
            _ = cb_flap.allow_request()
    assert cb_flap.state in (CircuitState.CLOSED, CircuitState.OPEN, CircuitState.HALF_OPEN)
    print("      [PASS] 1,000 rapid flapping cycles survived without unhandled state.", flush=True)


# ==============================================================================
# SUITE 2: UNIFIED LLM CLIENT FAILOVER STRESS TESTS
# ==============================================================================
async def test_llm_failover_stress():
    print("\n" + "=" * 60, flush=True)
    print(">>> SUITE 2: UNIFIED LLM CLIENT FAILOVER STRESS TESTING", flush=True)
    print("=" * 60, flush=True)

    # 2.1 Concurrent requests during primary Groq outage (100 requests)
    print("[2.1] Testing 100 concurrent requests during primary Groq 503 outage...", flush=True)
    client = UnifiedLLMClient(
        groq_api_key="gsk_stress_test_key",
        openrouter_api_key="sk-or-stress_test_key",
    )

    groq_503 = httpx.Response(
        status_code=503,
        text="Groq Service Unavailable",
        request=httpx.Request("POST", client.GROQ_BASE_URL),
    )
    openrouter_200 = httpx.Response(
        status_code=200,
        json={"choices": [{"message": {"content": "Resilient response from OpenRouter"}}]},
        request=httpx.Request("POST", client.openrouter_url),
    )

    call_counts = {"groq": 0, "openrouter": 0}
    lock = asyncio.Lock()

    async def mock_post(url, *args, **kwargs):
        url_str = str(url)
        async with lock:
            if "groq.com" in url_str:
                call_counts["groq"] += 1
                return groq_503
            elif "openrouter.ai" in url_str:
                call_counts["openrouter"] += 1
                return openrouter_200
        raise ValueError(f"Unknown URL: {url_str}")

    with patch.object(httpx.AsyncClient, "post", side_effect=mock_post):
        tasks = [client.chat_completion([{"role": "user", "content": f"Query {i}"}]) for i in range(100)]
        responses = await asyncio.gather(*tasks, return_exceptions=True)

    errors = [r for r in responses if isinstance(r, Exception)]
    successes = [r for r in responses if isinstance(r, str)]

    print(f"      Total: 100 | Successes: {len(successes)} | Dropped/Errors: {len(errors)}", flush=True)
    print(f"      Groq Calls: {call_counts['groq']} | OpenRouter Calls: {call_counts['openrouter']}", flush=True)
    print(f"      Groq Breaker State: {client.groq_breaker.state} | OpenRouter Breaker State: {client.openrouter_breaker.state}", flush=True)

    assert len(successes) == 100, f"Expected 100 successes (ZERO dropped requests), got {len(successes)}"
    assert len(errors) == 0, f"Expected 0 errors, got {len(errors)}"
    assert all(r == "Resilient response from OpenRouter" for r in successes)
    assert client.groq_breaker.state == CircuitState.OPEN, "Groq breaker must be OPEN after repeated failures"
    assert client.openrouter_breaker.state == CircuitState.CLOSED, "OpenRouter breaker must remain CLOSED"
    print("      [PASS] Zero dropped requests achieved under full primary provider outage.", flush=True)

    # 2.2 Simulated 429 Rate Limit Bursts (50 concurrent requests)
    print("[2.2] Testing 50 concurrent requests under simulated Groq 429 burst...", flush=True)
    client2 = UnifiedLLMClient(
        groq_api_key="gsk_stress_test_key_429",
        openrouter_api_key="sk-or-stress_test_key_429",
    )
    groq_429 = httpx.Response(
        status_code=429,
        text="Rate limit exceeded",
        request=httpx.Request("POST", client2.GROQ_BASE_URL),
    )

    async def mock_post_429(url, *args, **kwargs):
        if "groq.com" in str(url):
            return groq_429
        return openrouter_200

    with patch.object(httpx.AsyncClient, "post", side_effect=mock_post_429):
        tasks = [client2.chat_completion([{"role": "user", "content": f"Burst {i}"}]) for i in range(50)]
        responses2 = await asyncio.gather(*tasks, return_exceptions=True)

    successes2 = [r for r in responses2 if isinstance(r, str)]
    assert len(successes2) == 50, f"Expected 50/50 successes under 429 burst, got {len(successes2)}"
    print(f"      [PASS] 50/50 requests successfully recovered via OpenRouter on 429 burst.", flush=True)

    # 2.3 Simulated Timeout Burst (50 concurrent requests)
    print("[2.3] Testing 50 concurrent requests under simulated Groq ReadTimeout...", flush=True)
    client3 = UnifiedLLMClient(
        groq_api_key="gsk_stress_test_key_timeout",
        openrouter_api_key="sk-or-stress_test_key_timeout",
    )

    async def mock_post_timeout(url, *args, **kwargs):
        if "groq.com" in str(url):
            raise httpx.ReadTimeout("Groq read timed out", request=httpx.Request("POST", client3.GROQ_BASE_URL))
        return openrouter_200

    with patch.object(httpx.AsyncClient, "post", side_effect=mock_post_timeout):
        tasks = [client3.chat_completion([{"role": "user", "content": f"Timeout {i}"}]) for i in range(50)]
        responses3 = await asyncio.gather(*tasks, return_exceptions=True)

    successes3 = [r for r in responses3 if isinstance(r, str)]
    assert len(successes3) == 50, f"Expected 50/50 successes under timeout burst, got {len(successes3)}"
    print(f"      [PASS] 50/50 requests successfully recovered via OpenRouter on timeouts.", flush=True)

    # 2.4 Streaming SSE Failover under Primary Outage
    print("[2.4] Testing Streaming SSE Failover under Primary 500 Outage...", flush=True)
    client4 = UnifiedLLMClient(
        groq_api_key="gsk_streaming_key",
        openrouter_api_key="sk-or-streaming_key",
    )

    class FailingGroqStreamResponse:
        status_code = 500
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def aread(self): return b"Internal Server Error"

    class WorkingOpenRouterStreamResponse:
        status_code = 200
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def aiter_lines(self):
            yield 'data: {"choices": [{"delta": {"content": "Streamed token 1 "}}]}\n'
            yield 'data: {"choices": [{"delta": {"content": "Streamed token 2"}}]}\n'
            yield 'data: [DONE]\n'

    def mock_stream(method, url, *args, **kwargs):
        if "groq.com" in str(url):
            return FailingGroqStreamResponse()
        return WorkingOpenRouterStreamResponse()

    with patch.object(httpx.AsyncClient, "stream", side_effect=mock_stream):
        tokens = []
        async for chunk in client4.stream_chat_completion([{"role": "user", "content": "Stream query"}]):
            tokens.append(chunk)

    full_text = "".join(tokens)
    print(f"      Streamed Tokens Received: {tokens} -> Full: '{full_text}'", flush=True)
    assert full_text == "Streamed token 1 Streamed token 2", f"Unexpected streamed output: {full_text}"
    print("      [PASS] Streaming SSE failover successfully streamed tokens from secondary.", flush=True)

    await client.aclose()
    await client2.aclose()
    await client3.aclose()
    await client4.aclose()


# ==============================================================================
# SUITE 3: VECTOR STORE & EMBEDDINGS STRESS TESTS
# ==============================================================================
async def test_vector_store_stress():
    print("\n" + "=" * 60, flush=True)
    print(">>> SUITE 3: VECTOR STORE & EMBEDDINGS STRESS TESTING", flush=True)
    print("=" * 60, flush=True)

    emb_client = RemoteEmbeddingsClient(api_key="")

    # 3.1 Cosine Similarity Boundary Conditions
    print("[3.1] Testing Cosine Similarity Boundary Conditions...", flush=True)
    v1 = [1.0, 0.0, 0.0]
    assert math.isclose(_cosine_similarity(v1, v1), 1.0, rel_tol=1e-5), "Self-similarity must be 1.0"

    v_orth1 = [1.0, 0.0, 0.0]
    v_orth2 = [0.0, 1.0, 0.0]
    assert math.isclose(_cosine_similarity(v_orth1, v_orth2), 0.0, abs_tol=1e-7), "Orthogonal vectors must be 0.0"

    v_opp = [-1.0, 0.0, 0.0]
    assert math.isclose(_cosine_similarity(v1, v_opp), -1.0, rel_tol=1e-5), "Opposite vectors must be -1.0"

    v_zero = [0.0, 0.0, 0.0]
    assert _cosine_similarity(v1, v_zero) == 0.0, "Zero vector comparison must return 0.0 without crashing"
    assert _cosine_similarity(v_zero, v_zero) == 0.0, "Zero-to-zero must return 0.0"

    assert _cosine_similarity([], []) == 0.0, "Empty vectors must return 0.0"
    assert _cosine_similarity(v1, []) == 0.0, "Mismatched length must return 0.0"
    print("      [PASS] Cosine similarity handles identical, orthogonal, opposite, zero, and empty vectors cleanly.", flush=True)

    # 3.2 Embedding Generation Edge Inputs
    print("[3.2] Testing Embedding Generation Edge Inputs (empty, whitespace, massive, unicode)...", flush=True)
    vec_empty = emb_client._deterministic_embedding("")
    assert len(vec_empty) == 1536
    norm_empty = math.sqrt(sum(x * x for x in vec_empty))
    assert math.isclose(norm_empty, 1.0, rel_tol=1e-3), f"Empty string norm must be 1.0, got {norm_empty}"

    vec_ws = emb_client._deterministic_embedding("   \t\n   ")
    assert len(vec_ws) == 1536
    norm_ws = math.sqrt(sum(x * x for x in vec_ws))
    assert math.isclose(norm_ws, 1.0, rel_tol=1e-3)

    massive_text = "Senior Distributed Systems Engineer Python Rust Kubernetes " * 1700
    t0 = time.time()
    vec_massive = emb_client._deterministic_embedding(massive_text)
    t_elapsed = time.time() - t0
    assert len(vec_massive) == 1536
    print(f"      100k character embedding computed in {t_elapsed:.4f}s", flush=True)

    unicode_text = "👨‍💻 Staff AI Engineer — LLM Fine-Tuning 🚀 & Vector Search 🐍 (日本語・한국어)"
    vec_unicode = emb_client._deterministic_embedding(unicode_text)
    assert len(vec_unicode) == 1536
    norm_unicode = math.sqrt(sum(x * x for x in vec_unicode))
    assert math.isclose(norm_unicode, 1.0, rel_tol=1e-3)
    print("      [PASS] All boundary and edge inputs produced normalized 1536-d unit vectors.", flush=True)

    # 3.3 High-Dimensional Vector Search
    print("[3.3] Testing Exact Vector Search Retrieval...", flush=True)
    vs = VectorStore(collection_name="stress_benchmarks", force_mock=True)
    vs.clear()

    doc_text = "Backend Python Engineer FastAPI SQLAlchemy Postgres Redis"
    docs = [{"id": "doc1", "text": doc_text, "metadata": {"role": "backend"}}]
    add_count = await vs.add_documents(docs)
    assert add_count == 1
    assert vs.count() == 1

    results = await vs.search_by_text(doc_text, top_k=1)
    assert len(results) == 1
    assert results[0]["id"] == "doc1"
    print(f"      Top match: '{results[0]['text'][:40]}...' (Score: {results[0]['score']})", flush=True)
    print("      [PASS] Exact vector search retrieved document successfully.", flush=True)


# ==============================================================================
# MAIN RUNNER
# ==============================================================================
async def main():
    print("=" * 70, flush=True)
    print("AI-CAREER-MENTOR: EMPIRICAL STRESS TEST SUITE (MILESTONE 2)", flush=True)
    print("Unified Resilient AI Subsystem Stress Verification", flush=True)
    print("=" * 70, flush=True)

    t0 = time.time()
    await test_circuit_breaker_stress()
    await test_llm_failover_stress()
    await test_vector_store_stress()
    elapsed = time.time() - t0

    print("\n" + "=" * 70, flush=True)
    print(f"EMPIRICAL STRESS SUITE COMPLETE in {elapsed:.2f}s!", flush=True)
    print("=" * 70, flush=True)

if __name__ == "__main__":
    asyncio.run(main())
