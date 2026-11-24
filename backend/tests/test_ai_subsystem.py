"""
Comprehensive test suite for Milestone 2: Unified Resilient AI Subsystem.

Validates:
1. CircuitBreaker: 3 states (CLOSED, OPEN, HALF_OPEN), failure threshold trip, recovery timeout, fast-rejection, probe recovery.
2. UnifiedLLMClient: Primary Groq LPU, automatic OpenRouter failover on 429/5xx/timeouts/connection errors, streaming SSE, and metrics.
3. RemoteEmbeddingsClient: OpenRouter embeddings API call and deterministic offline unit-vector fallback.
4. VectorStore: ChromaDB wrapper and clean in-memory cosine similarity fallback (sync & async).
5. Surgical hardening fixes: production SECRET_KEY whitespace enforcement, cache.pop, and rate_limit.pop.
"""

import math
import time
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest

from app.core.config import Settings
import app.core.cache as cache_module
import app.core.rate_limit as rate_limit_module
from app.ai.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitState
from app.ai.embeddings import RemoteEmbeddingsClient, EmbeddingsClient
from app.ai.vector_store import VectorStore
from app.ai.client import UnifiedLLMClient, get_ai_client


# ==============================================================================
# 1. Circuit Breaker Tests
# ==============================================================================
class TestCircuitBreaker:
    def test_initial_state_closed(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=5.0)
        assert cb.state == CircuitState.CLOSED
        assert cb.allow_request() is True
        assert cb.failure_count == 0

    def test_success_resets_failure_count(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=5.0)
        cb.record_failure()
        assert cb.failure_count == 1
        assert cb.state == CircuitState.CLOSED

        cb.record_success()
        assert cb.failure_count == 0
        assert cb.state == CircuitState.CLOSED

    def test_trips_to_open_after_threshold_failures(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=5.0)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert cb.allow_request() is False

    @pytest.mark.asyncio
    async def test_fast_rejects_when_open(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=10.0)
        for _ in range(3):
            cb.record_failure()

        mock_func = AsyncMock(return_value="ok")
        with pytest.raises(CircuitBreakerOpenError) as exc_info:
            await cb.call(mock_func)

        assert "is OPEN" in str(exc_info.value)
        assert mock_func.call_count == 0

    def test_half_open_transition_after_timeout(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=1.0)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Simulate time passage beyond recovery_timeout
        cb.last_failure_time = time.time() - 2.0
        assert cb.state == CircuitState.HALF_OPEN
        assert cb.allow_request() is True

    @pytest.mark.asyncio
    async def test_half_open_probe_success_recovers_to_closed(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=1.0)
        for _ in range(3):
            cb.record_failure()

        cb.last_failure_time = time.time() - 2.0
        assert cb.state == CircuitState.HALF_OPEN

        mock_probe = AsyncMock(return_value="recovered")
        result = await cb.call(mock_probe)

        assert result == "recovered"
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0

    @pytest.mark.asyncio
    async def test_half_open_probe_failure_trips_back_to_open(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=1.0)
        for _ in range(3):
            cb.record_failure()

        cb.last_failure_time = time.time() - 2.0
        assert cb.state == CircuitState.HALF_OPEN

        mock_probe = AsyncMock(side_effect=RuntimeError("probe failed"))
        with pytest.raises(RuntimeError, match="probe failed"):
            await cb.call(mock_probe)

        assert cb.state == CircuitState.OPEN
        assert cb.allow_request() is False

    def test_manual_reset(self):
        cb = CircuitBreaker("test_cb", failure_threshold=3, recovery_timeout=5.0)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == CircuitState.OPEN

        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
        assert cb.allow_request() is True


# ==============================================================================
# 2. Unified LLM Client Tests
# ==============================================================================
class TestUnifiedLLMClient:
    @pytest.mark.asyncio
    async def test_primary_groq_success(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        fake_response = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "Groq response text"}}]},
            request=httpx.Request("POST", client.GROQ_BASE_URL),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = fake_response
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "Groq response text"
            assert mock_post.call_count == 1
            assert client.groq_breaker.state == CircuitState.CLOSED

        await client.aclose()

    @pytest.mark.asyncio
    async def test_failover_on_groq_429(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        groq_429 = httpx.Response(
            status_code=429,
            text="Rate limit exceeded",
            request=httpx.Request("POST", client.GROQ_BASE_URL),
        )
        openrouter_200 = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "OpenRouter failover text"}}]},
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [groq_429, openrouter_200]
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "OpenRouter failover text"
            assert mock_post.call_count == 2
            assert client.groq_breaker.failure_count == 1
            assert client.openrouter_breaker.state == CircuitState.CLOSED

        await client.aclose()

    @pytest.mark.asyncio
    async def test_failover_on_groq_503(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        groq_503 = httpx.Response(
            status_code=503,
            text="Service Unavailable",
            request=httpx.Request("POST", client.GROQ_BASE_URL),
        )
        openrouter_200 = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "OpenRouter from 503"}}]},
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [groq_503, openrouter_200]
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "OpenRouter from 503"
            assert mock_post.call_count == 2

        await client.aclose()

    @pytest.mark.asyncio
    async def test_failover_on_groq_timeout(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        openrouter_200 = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "OpenRouter from timeout"}}]},
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [
                httpx.ReadTimeout("Groq timed out", request=httpx.Request("POST", client.GROQ_BASE_URL)),
                openrouter_200,
            ]
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "OpenRouter from timeout"
            assert mock_post.call_count == 2

        await client.aclose()

    @pytest.mark.asyncio
    async def test_failover_on_groq_connection_error(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        openrouter_200 = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "OpenRouter from connect error"}}]},
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [
                httpx.ConnectError("Groq unreachable", request=httpx.Request("POST", client.GROQ_BASE_URL)),
                openrouter_200,
            ]
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "OpenRouter from connect error"
            assert mock_post.call_count == 2

        await client.aclose()

    @pytest.mark.asyncio
    async def test_bypasses_groq_when_groq_breaker_open(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        for _ in range(3):
            client.groq_breaker.record_failure()
        assert client.groq_breaker.state == CircuitState.OPEN

        openrouter_200 = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "Direct to OpenRouter"}}]},
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = openrouter_200
            result = await client.chat_completion([{"role": "user", "content": "Hi"}])

            assert result == "Direct to OpenRouter"
            assert mock_post.call_count == 1
            call_url = str(mock_post.call_args[0][0])
            assert "openrouter" in call_url

        await client.aclose()

    @pytest.mark.asyncio
    async def test_raises_when_all_providers_fail(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )
        groq_500 = httpx.Response(
            status_code=500,
            text="Groq crash",
            request=httpx.Request("POST", client.GROQ_BASE_URL),
        )
        or_500 = httpx.Response(
            status_code=500,
            text="OpenRouter crash",
            request=httpx.Request("POST", client.openrouter_url),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [groq_500, or_500]
            with pytest.raises(RuntimeError, match="All LLM providers failed"):
                await client.chat_completion([{"role": "user", "content": "Hi"}])

        await client.aclose()

    @pytest.mark.asyncio
    async def test_streaming_success(self):
        client = UnifiedLLMClient(groq_api_key="gsk_valid_key")
        sse_lines = [
            'data: {"choices": [{"delta": {"content": "Hello"}}]}\n',
            'data: {"choices": [{"delta": {"content": " world!"}}]}\n',
            "data: [DONE]\n",
        ]

        class FakeStreamResponse:
            status_code = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aiter_lines(self):
                for line in sse_lines:
                    yield line

        with patch.object(httpx.AsyncClient, "stream", return_value=FakeStreamResponse()):
            chunks = []
            async for token in client.stream_chat_completion([{"role": "user", "content": "Hello"}]):
                chunks.append(token)

            assert chunks == ["Hello", " world!"]

        await client.aclose()

    @pytest.mark.asyncio
    async def test_streaming_failover_to_openrouter(self):
        client = UnifiedLLMClient(
            groq_api_key="gsk_valid_key",
            openrouter_api_key="sk-or-valid_key",
        )

        class FailingGroqStream:
            status_code = 503
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aread(self):
                return b"Groq overloaded"

        class WorkingOpenRouterStream:
            status_code = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aiter_lines(self):
                yield 'data: {"choices": [{"delta": {"content": "Fallback stream"斗}}\n'
                yield "data: [DONE]\n"

        # Correct chunk json
        class SafeWorkingOpenRouterStream:
            status_code = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aiter_lines(self):
                yield 'data: {"choices": [{"delta": {"content": "Fallback stream"}}]}\n'
                yield "data: [DONE]\n"

        with patch.object(
            httpx.AsyncClient,
            "stream",
            side_effect=[FailingGroqStream(), SafeWorkingOpenRouterStream()],
        ):
            chunks = []
            async for token in client.stream_chat_completion([{"role": "user", "content": "Hi"}]):
                chunks.append(token)

            assert chunks == ["Fallback stream"]

        await client.aclose()

    def test_singleton_get_ai_client(self):
        c1 = get_ai_client()
        c2 = get_ai_client()
        assert c1 is c2
        assert isinstance(c1, UnifiedLLMClient)


# ==============================================================================
# 3. Remote Embeddings Client Tests
# ==============================================================================
class TestRemoteEmbeddingsClient:
    def test_deterministic_embedding_unit_norm_and_dimension(self):
        client = RemoteEmbeddingsClient(api_key="")
        vec = client._deterministic_embedding("Senior Software Engineer Python")

        assert len(vec) == 1536
        norm = math.sqrt(sum(x * x for x in vec))
        assert math.isclose(norm, 1.0, rel_tol=1e-3)

    def test_deterministic_embedding_consistency(self):
        client = RemoteEmbeddingsClient(api_key="")
        vec1 = client._deterministic_embedding("FastAPI backend")
        vec2 = client._deterministic_embedding("FastAPI backend")
        vec3 = client._deterministic_embedding("Frontend React")

        assert vec1 == vec2
        assert vec1 != vec3

    @pytest.mark.asyncio
    async def test_offline_mode_returns_embeddings(self):
        client = RemoteEmbeddingsClient(api_key="")
        texts = ["Machine Learning Engineer", "DevOps Cloud Architect"]
        vectors = await client.get_embeddings(texts)

        assert len(vectors) == 2
        assert len(vectors[0]) == 1536
        assert len(vectors[1]) == 1536

    @pytest.mark.asyncio
    async def test_remote_embedding_success(self):
        client = RemoteEmbeddingsClient(api_key="sk-or-real-key")
        fake_vector = [0.123] * 1536
        fake_resp = httpx.Response(
            status_code=200,
            json={"data": [{"embedding": fake_vector}]},
            request=httpx.Request("POST", "https://openrouter.ai/api/v1/embeddings"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = fake_resp
            vectors = await client.get_embeddings(["Test input"])

            assert len(vectors) == 1
            assert vectors[0] == fake_vector

        await client.aclose()

    @pytest.mark.asyncio
    async def test_remote_embedding_fallback_on_api_error(self):
        client = RemoteEmbeddingsClient(api_key="sk-or-real-key")
        fake_resp = httpx.Response(
            status_code=500,
            text="Internal Error",
            request=httpx.Request("POST", "https://openrouter.ai/api/v1/embeddings"),
        )

        with patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = fake_resp
            vectors = await client.get_embeddings(["Test input"])

            # Successfully falls back to deterministic vector rather than raising
            assert len(vectors) == 1
            assert len(vectors[0]) == 1536

        await client.aclose()


# ==============================================================================
# 4. Vector Store Tests
# ==============================================================================
class TestVectorStore:
    def test_mock_fallback_vector_search(self):
        vs = VectorStore(collection_name="test_benchmarks", force_mock=True)
        vs.clear()

        docs = [
            {"id": "doc1", "text": "Python FastAPI backend developer", "metadata": {"role": "backend"}},
            {"id": "doc2", "text": "React TypeScript frontend developer", "metadata": {"role": "frontend"}},
            {"id": "doc3", "text": "Kubernetes Terraform DevOps engineer", "metadata": {"role": "devops"}},
        ]
        count = vs.add_documents(docs)
        assert count == 3
        assert vs.count() == 3

        # Search with vector close to doc1
        query_vec = vs.embeddings_client._deterministic_embedding("Python FastAPI backend developer")
        results = vs.search(query_vec, top_k=2)

        assert len(results) == 2
        assert results[0]["id"] == "doc1"
        assert results[0]["metadata"]["role"] == "backend"
        assert results[0]["score"] > 0.99  # Identical text gives ~1.0 cosine similarity

    @pytest.mark.asyncio
    async def test_async_await_vector_search(self):
        vs = VectorStore(collection_name="test_benchmarks_async", force_mock=True)
        vs.clear()

        docs = [
            {"id": "a1", "text": "Staff Data Engineer Snowflake Databricks"},
            {"id": "a2", "text": "Product Manager Agile Roadmap"},
        ]
        count = await vs.add_documents(docs)
        assert count == 2

        results = await vs.search_by_text("Staff Data Engineer", top_k=1)
        assert len(results) == 1
        assert results[0]["id"] == "a1"

    def test_metadata_normalization(self):
        vs = VectorStore(collection_name="test_meta", force_mock=True)
        meta = {"str_val": "test", "int_val": 42, "float_val": 3.14, "none_val": None, "obj_val": [1, 2]}
        clean = vs._normalize_metadata(meta)

        assert clean["str_val"] == "test"
        assert clean["int_val"] == 42
        assert clean["float_val"] == 3.14
        assert "none_val" not in clean
        assert clean["obj_val"] == "[1, 2]"


# ==============================================================================
# 5. Surgical Hardening Fixes Tests
# ==============================================================================
class TestSurgicalHardeningFixes:
    def test_production_secret_key_empty_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="",
            )

    def test_production_secret_key_whitespace_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="   \t\n  ",
            )

    def test_production_secret_key_placeholder_disallowed(self):
        with pytest.raises(ValueError, match="CRITICAL: SECRET_KEY must be a non-empty, non-default secret in production!"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql://user:pass@localhost:5432/dbname",
                SECRET_KEY="dev-secret-change-in-prod",
            )

    def test_cache_pop_safe_when_key_absent_or_expired(self):
        # Confirm _cache_fallback.pop doesn't raise KeyError
        cache_module._cache_fallback.clear()
        cache_key = cache_module._generate_key("expired_key")
        cache_module._cache_fallback[cache_key] = {
            "data": {"cached": True},
            "expires_at": time.time() - 100.0,
        }

        # Should safely clean up expired entry without KeyError
        res = cache_module.get_cached_response("expired_key")
        assert res is None
        assert cache_key not in cache_module._cache_fallback

    def test_rate_limit_pop_safe_when_gap_block_expired(self):
        # Confirm _usage_block_fallback pop doesn't raise KeyError on expired gap block
        rate_limit_module.reset_in_memory_fallbacks()
        rate_limit_module.reset_limits()
        from datetime import datetime, timezone, timedelta
        uid = "test_user_surgical"
        feature = "interview"

        rate_limit_module._usage_block_fallback[uid] = {
            feature: {"expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        }

        # Querying gap block when expired should safely pop without KeyError
        is_blocked = rate_limit_module.is_gap_blocked(uid, feature)
        assert is_blocked is False
        assert feature not in rate_limit_module._usage_block_fallback.get(uid, {})

    def test_circuit_breaker_half_open_single_flight_probe(self):
        cb = CircuitBreaker("canary_cb", failure_threshold=2, recovery_timeout=1.0)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

        # Force transition to HALF_OPEN
        cb.last_failure_time = time.time() - 2.0
        assert cb.state == CircuitState.HALF_OPEN

        # First probe request is allowed
        assert cb.allow_request() is True
        # Concurrent second probe request is fast-rejected while probe is in flight
        assert cb.allow_request() is False

        # On probe success, circuit closes and allows requests normally
        cb.record_success()
        assert cb.state == CircuitState.CLOSED
        assert cb.allow_request() is True

    def test_embeddings_client_alias_and_chroma_protocol_name(self):
        assert EmbeddingsClient is RemoteEmbeddingsClient
        client = EmbeddingsClient(api_key="")
        assert str(client.name) == "openai/text-embedding-3-small"
        assert client.name() == "openai/text-embedding-3-small"

    def test_vector_store_duplicate_id_update_in_place(self):
        vs = VectorStore(collection_name="test_dedup", force_mock=True)
        vs.clear()

        vs.add_documents([{"id": "doc_repeat", "text": "Version 1", "metadata": {"v": 1}}])
        assert vs.count() == 1

        vs.add_documents([{"id": "doc_repeat", "text": "Version 2 updated", "metadata": {"v": 2}}])
        assert vs.count() == 1
        results = vs.search_by_text("Version 2 updated", top_k=1)
        assert results[0]["id"] == "doc_repeat"
        assert results[0]["metadata"]["v"] == 2

    @pytest.mark.asyncio
    async def test_stream_sse_empty_and_metadata_chunks_handled_safely(self):
        client = UnifiedLLMClient(groq_api_key="gsk_test", openrouter_api_key="sk-or-test")

        class MockSSEStream:
            status_code = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aiter_lines(self):
                yield 'data: {"choices": []}\n'
                yield 'data: {"choices": null}\n'
                yield 'data: {"choices": [{"delta": null}]}\n'
                yield 'data: {"choices": [{"delta": {"content": "Token1"}}]}\n'
                yield 'data: {"usage": {"total_tokens": 5}}\n'
                yield 'data: {"choices": [{"delta": {"content": " Token2"}}]}\n'
                yield 'data: [DONE]\n'

        with patch.object(httpx.AsyncClient, "stream", return_value=MockSSEStream()):
            tokens = []
            async for token in client.stream_chat_completion([{"role": "user", "content": "hi"}]):
                tokens.append(token)

            assert "".join(tokens) == "Token1 Token2"
            assert client.groq_breaker.state == CircuitState.CLOSED

        await client.aclose()

    @pytest.mark.asyncio
    async def test_stream_mid_stream_failure_does_not_restart_failover(self):
        client = UnifiedLLMClient(groq_api_key="gsk_test", openrouter_api_key="sk-or-test")

        class MockFailingStream:
            status_code = 200
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def aiter_lines(self):
                yield 'data: {"choices": [{"delta": {"content": "EmittedBeforeDrop"}}]}\n'
                raise httpx.RemoteProtocolError("Connection dropped mid-stream")

        with patch.object(httpx.AsyncClient, "stream", return_value=MockFailingStream()):
            tokens = []
            with pytest.raises(httpx.RemoteProtocolError):
                async for token in client.stream_chat_completion([{"role": "user", "content": "hi"}]):
                    tokens.append(token)

            # Confirm token was received before drop and no secondary failover stream was appended
            assert tokens == ["EmittedBeforeDrop"]

        await client.aclose()

