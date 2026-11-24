import asyncio
import hashlib
import math
import re
from typing import Optional, List
import httpx
from loguru import logger

from app.core.config import settings


class CallableModelName(str):
    """String subclass that is callable, satisfying ChromaDB EmbeddingFunction protocol."""
    def __call__(self) -> str:
        return str(self)


class RemoteEmbeddingsClient:
    """
    Client for OpenRouter remote embeddings (openai/text-embedding-3-small).
    Features a persistent async HTTP client, ChromaDB protocol compliance,
    and deterministic term-overlap offline fallback.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 30.0,
        dim: int = 1536,
    ):
        self.api_key = api_key if api_key is not None else settings.OPENROUTER_API_KEY
        self.base_url = (base_url or settings.OPENROUTER_BASE_URL or "https://openrouter.ai/api/v1").rstrip("/")
        self.model = model or settings.OPENROUTER_EMBEDDING_MODEL or "openai/text-embedding-3-small"
        self.name = CallableModelName(self.model)
        self.timeout = timeout
        self.dim = dim
        self._client: Optional[httpx.AsyncClient] = None

    def _get_http_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout, connect=10.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _token_vector(self, token: str) -> List[float]:
        """Generate pseudo-random vector from single token hash via 64-bit LCG."""
        h = hashlib.sha256(token.encode("utf-8")).digest()
        seed = int.from_bytes(h[:8], "big")
        vec: List[float] = []
        cur = seed
        for _ in range(self.dim):
            cur = (cur * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
            val = ((cur >> 32) & 0xFFFFFFFF) / 0xFFFFFFFF - 0.5
            vec.append(val)
        return vec

    def _deterministic_embedding(self, text: str) -> List[float]:
        """
        Generate a normalized 1536-dimensional unit vector deterministically from text.
        Uses term-overlap / word-bag pseudo-embeddings so substring queries
        have high cosine similarity with matching documents.
        """
        tokens = [w.lower() for w in re.findall(r"\w+", text)]
        if not tokens:
            tokens = [text.strip().lower() or "empty"]

        sum_v = [0.0] * self.dim
        for t in tokens:
            wv = self._token_vector(t)
            for i in range(self.dim):
                sum_v[i] += wv[i]

        # Add whole-phrase component for overall phrase uniqueness
        full_v = self._token_vector(text.strip().lower() or "empty")
        for i in range(self.dim):
            sum_v[i] += 0.25 * full_v[i]

        norm = math.sqrt(sum(x * x for x in sum_v)) or 1.0
        return [round(x / norm, 7) for x in sum_v]

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Retrieve embeddings for a list of texts via OpenRouter, falling back to
        deterministic local vectors if offline, unconfigured, or failing.
        """
        if not texts:
            return []

        # Offline / unconfigured fast-path
        if not self.api_key or not self.api_key.strip() or self.api_key.startswith("test"):
            return [self._deterministic_embedding(t) for t in texts]

        try:
            client = self._get_http_client()
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://ai-career-mentor.vercel.app",
                    "X-Title": "AI Career Mentor",
                },
                json={
                    "model": self.model,
                    "input": texts,
                },
            )
            if response.status_code == 200:
                data = response.json()
                items = data.get("data", [])
                if items:
                    return [item["embedding"] for item in items]
            
            logger.warning(
                f"[embeddings] OpenRouter returned HTTP {response.status_code}. "
                "Falling back to deterministic embeddings."
            )
            return [self._deterministic_embedding(t) for t in texts]
        except Exception as exc:
            logger.warning(
                f"[embeddings] Exception during remote embeddings: {exc}. "
                "Falling back to deterministic embeddings."
            )
            return [self._deterministic_embedding(t) for t in texts]

    async def get_embedding(self, text: str) -> List[float]:
        """Convenience method for a single text embedding."""
        vectors = await self.get_embeddings([text])
        return vectors[0] if vectors else self._deterministic_embedding(text)

    def __call__(self, input: List[str]) -> List[List[float]]:
        """Synchronous callable interface for ChromaDB embedding function protocol."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Running inside existing loop; use deterministic fallback for sync protocol
                return [self._deterministic_embedding(t) for t in input]
            return loop.run_until_complete(self.get_embeddings(input))
        except Exception:
            return [self._deterministic_embedding(t) for t in input]


# PROJECT.md § Interface Contracts compliance alias
EmbeddingsClient = RemoteEmbeddingsClient

__all__ = ["RemoteEmbeddingsClient", "EmbeddingsClient", "CallableModelName"]

