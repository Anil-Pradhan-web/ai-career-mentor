import os
import math
import uuid
from typing import Any, Dict, List, Optional
from loguru import logger

from app.ai.embeddings import RemoteEmbeddingsClient

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")


class AwaitableList(list):
    """List that can be optionally awaited for dual sync/async compatibility."""
    def __await__(self):
        async def _coro():
            return list(self)
        return _coro().__await__()


class AwaitableInt(int):
    """Integer that can be optionally awaited for dual sync/async compatibility."""
    def __await__(self):
        async def _coro():
            return int(self)
        return _coro().__await__()


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two numeric vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(x * y for x, y in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(x * x for x in vec_a))
    norm_b = math.sqrt(sum(y * y for y in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorStore:
    """
    Unified Vector Store Abstraction.
    Wraps ChromaDB persistent/in-memory collections with an automatic in-memory mock fallback.
    Supports both synchronous and asynchronous call semantics transparently.
    """

    def __init__(
        self,
        collection_name: str = "career_benchmarks",
        persist_directory: Optional[str] = "./chroma_db",
        embeddings_client: Optional[RemoteEmbeddingsClient] = None,
        force_mock: bool = False,
    ):
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.embeddings_client = embeddings_client or RemoteEmbeddingsClient()
        self.force_mock = force_mock

        self._client = None
        self._collection = None
        self._mock_db: List[Dict[str, Any]] = []

        if not force_mock:
            self._init_chroma()
        else:
            logger.info(f"[vector_store:{collection_name}] Using clean in-memory mock fallback.")

    def _init_chroma(self) -> None:
        try:
            import os
            os.environ["ANONYMIZED_TELEMETRY"] = "False"
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            chroma_settings = ChromaSettings(anonymized_telemetry=False, allow_reset=True)
            if self.persist_directory:
                self._client = chromadb.PersistentClient(path=self.persist_directory, settings=chroma_settings)
            else:
                self._client = chromadb.EphemeralClient(settings=chroma_settings)

            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=self.embeddings_client,
            )
            logger.info(
                f"[vector_store:{self.collection_name}] ChromaDB collection initialized "
                f"(persist_dir={self.persist_directory})."
            )
        except Exception as exc:
            logger.warning(
                f"[vector_store:{self.collection_name}] Failed to initialize ChromaDB ({exc}). "
                "Falling back to in-memory mock database."
            )
            self._client = None
            self._collection = None

    def _normalize_metadata(self, meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Ensure metadata contains only ChromaDB-supported primitive types."""
        if not meta or not isinstance(meta, dict):
            return {}
        clean = {}
        for k, v in meta.items():
            if isinstance(v, (str, int, float, bool)):
                clean[str(k)] = v
            elif v is None:
                continue
            else:
                clean[str(k)] = str(v)
        return clean

    def _add_documents_sync(self, documents: List[Dict[str, Any]]) -> int:
        if not documents:
            return 0

        ids: List[str] = []
        texts: List[str] = []
        metadatas: List[Dict[str, Any]] = []
        vectors: List[List[float]] = []

        for doc in documents:
            doc_id = str(doc.get("id") or uuid.uuid4())
            text = str(doc.get("text") or doc.get("document") or doc.get("content") or "")
            meta = self._normalize_metadata(doc.get("metadata"))
            vec = doc.get("vector") or doc.get("embedding")

            if not vec and text:
                vec = self.embeddings_client._deterministic_embedding(text)

            current_vec = vec if vec else [0.0] * 1536
            ids.append(doc_id)
            texts.append(text)
            metadatas.append(meta)
            vectors.append(current_vec)

            # Store in mock db mirror: update/replace document by ID if already present
            record = {
                "id": doc_id,
                "text": text,
                "metadata": meta,
                "vector": current_vec,
            }
            existing_idx = next((i for i, item in enumerate(self._mock_db) if item["id"] == doc_id), None)
            if existing_idx is not None:
                self._mock_db[existing_idx] = record
            else:
                self._mock_db.append(record)

        if self._collection is not None:
            try:
                self._collection.upsert(
                    ids=ids,
                    documents=texts,
                    metadatas=metadatas,
                    embeddings=vectors,
                )
            except Exception:
                try:
                    self._collection.add(
                        ids=ids,
                        documents=texts,
                        metadatas=metadatas,
                        embeddings=vectors,
                    )
                except Exception as exc:
                    logger.warning(
                        f"[vector_store:{self.collection_name}] ChromaDB add/upsert failed ({exc}). "
                        "Documents retained in mock fallback."
                    )

        return len(documents)

    def add_documents(self, documents: List[Dict[str, Any]]) -> AwaitableInt:
        """Add documents to store (supports both sync and await)."""
        count = self._add_documents_sync(documents)
        return AwaitableInt(count)

    def _search_sync(self, query_vector: List[float], top_k: int = 3) -> List[Dict[str, Any]]:
        if not query_vector:
            return []

        # Try ChromaDB query if available
        if self._collection is not None:
            try:
                total_in_collection = self._collection.count()
                if total_in_collection > 0:
                    limit = min(top_k, total_in_collection)
                    res = self._collection.query(
                        query_embeddings=[query_vector],
                        n_results=limit,
                    )
                    results: List[Dict[str, Any]] = []
                    if res and res.get("ids") and res["ids"][0]:
                        ids = res["ids"][0]
                        docs = res.get("documents", [[]])[0]
                        metas = res.get("metadatas", [[]])[0]
                        distances = res.get("distances", [[]])[0] if "distances" in res else [0.0] * len(ids)

                        for i, doc_id in enumerate(ids):
                            results.append({
                                "id": doc_id,
                                "text": docs[i] if i < len(docs) else "",
                                "metadata": metas[i] if i < len(metas) else {},
                                "score": 1.0 - distances[i] if i < len(distances) else 1.0,
                            })
                        return results
            except Exception as exc:
                logger.warning(
                    f"[vector_store:{self.collection_name}] ChromaDB search failed ({exc}). "
                    "Falling back to in-memory cosine matching."
                )

        # In-memory cosine similarity fallback
        if not self._mock_db:
            return []

        scored = []
        for doc in self._mock_db:
            doc_vec = doc.get("vector")
            sim = _cosine_similarity(query_vector, doc_vec) if doc_vec else 0.0
            scored.append({
                "id": doc["id"],
                "text": doc["text"],
                "metadata": doc["metadata"],
                "score": round(sim, 5),
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def search(self, query_vector: List[float], top_k: int = 3) -> AwaitableList:
        """Search by query vector (supports both sync and await)."""
        res = self._search_sync(query_vector, top_k=top_k)
        return AwaitableList(res)

    def _search_by_text_sync(self, query_text: str, top_k: int = 3) -> List[Dict[str, Any]]:
        if not query_text or not query_text.strip():
            return []

        # If ChromaDB collection is live, query by texts directly
        if self._collection is not None:
            try:
                total_in_collection = self._collection.count()
                if total_in_collection > 0:
                    limit = min(top_k, total_in_collection)
                    res = self._collection.query(
                        query_texts=[query_text],
                        n_results=limit,
                    )
                    results: List[Dict[str, Any]] = []
                    if res and res.get("ids") and res["ids"][0]:
                        ids = res["ids"][0]
                        docs = res.get("documents", [[]])[0]
                        metas = res.get("metadatas", [[]])[0]
                        distances = res.get("distances", [[]])[0] if "distances" in res else [0.0] * len(ids)

                        for i, doc_id in enumerate(ids):
                            results.append({
                                "id": doc_id,
                                "text": docs[i] if i < len(docs) else "",
                                "metadata": metas[i] if i < len(metas) else {},
                                "score": 1.0 - distances[i] if i < len(distances) else 1.0,
                            })
                        return results
            except Exception as exc:
                logger.warning(f"[vector_store] ChromaDB text search failed: {exc}")

        # Compute query vector and perform cosine similarity search
        query_vec = self.embeddings_client._deterministic_embedding(query_text)
        return self._search_sync(query_vec, top_k=top_k)

    def search_by_text(self, query_text: str, top_k: int = 3) -> AwaitableList:
        """Search by text query (supports both sync and await)."""
        res = self._search_by_text_sync(query_text, top_k=top_k)
        return AwaitableList(res)

    def count(self) -> int:
        """Return total documents in store."""
        if self._collection is not None:
            try:
                return self._collection.count()
            except Exception:
                pass
        return len(self._mock_db)

    def clear(self) -> None:
        """Clear all stored documents."""
        self._mock_db.clear()
        if self._collection is not None:
            try:
                # Reset collection
                if self._client:
                    self._client.delete_collection(self.collection_name)
                    self._collection = self._client.create_collection(
                        name=self.collection_name,
                        embedding_function=self.embeddings_client,
                    )
            except Exception as exc:
                logger.warning(f"[vector_store:{self.collection_name}] Clear failed ({exc}).")
