"""
Unified Resilient AI Subsystem.

Provides:
- CircuitBreaker: 3-state failure tracking with fast-rejection and probe recovery.
- UnifiedLLMClient: Persistent async client with Groq LPU primary and Google Gemini failover.
- RemoteEmbeddingsClient: Google Gemini embeddings with deterministic offline fallback.
- VectorStore: ChromaDB collection wrapper with in-memory mock fallback.
- get_ai_client: Singleton accessor for the unified client.
"""

from app.ai.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerError,
    CircuitBreakerOpenError,
    CircuitState,
)
from app.ai.embeddings import RemoteEmbeddingsClient, EmbeddingsClient
from app.ai.vector_store import VectorStore
from app.ai.client import UnifiedLLMClient, get_ai_client

__all__ = [
    "CircuitBreaker",
    "CircuitBreakerError",
    "CircuitBreakerOpenError",
    "CircuitState",
    "RemoteEmbeddingsClient",
    "EmbeddingsClient",
    "VectorStore",
    "UnifiedLLMClient",
    "get_ai_client",
]
