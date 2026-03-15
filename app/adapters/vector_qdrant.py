from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.ports.embedding import EmbeddingPort
from app.ports.vector_search import VectorSearchPort


@dataclass(frozen=True)
class QdrantConfig:
    url: str
    collection_name: str


class QdrantVectorSearchAdapter(VectorSearchPort):
    """Qdrant 向量检索适配器。

    内部使用同步 QdrantClient，通过 Semaphore 限流。
    对外暴露同步接口（与 VectorSearchPort 一致），
    调用方可在需要时用 run_in_executor 将整个操作推到线程池。
    """

    def __init__(self, *, cfg: QdrantConfig, embedder: EmbeddingPort, limiter=None) -> None:
        self._cfg = cfg
        self._embedder = embedder
        self._limiter = limiter
        from qdrant_client import QdrantClient
        from qdrant_client.http import models as qmodels

        self._qmodels = qmodels
        self._client = QdrantClient(url=cfg.url, timeout=10)
        self._ensure_collection()

    @property
    def backend(self) -> str:
        return "qdrant"

    def _ensure_collection(self) -> None:
        try:
            self._client.get_collection(self._cfg.collection_name)
        except Exception:
            self._client.create_collection(
                collection_name=self._cfg.collection_name,
                vectors_config=self._qmodels.VectorParams(
                    size=self._embedder.dim(),
                    distance=self._qmodels.Distance.COSINE,
                ),
            )

    def _with_limit(self, fn):
        """Semaphore 限流包装。"""
        if self._limiter is None:
            return fn()
        self._limiter.acquire()
        try:
            return fn()
        finally:
            self._limiter.release()

    def upsert(self, *, ids: list[str], texts: list[str], metadatas: list[dict]) -> int:
        vectors = self._embedder.embed_texts(texts)
        points = [
            self._qmodels.PointStruct(
                id=ids[i],
                vector=vectors[i],
                payload={"text": texts[i], **(metadatas[i] or {})},
            )
            for i in range(len(texts))
        ]
        self._with_limit(
            lambda: self._client.upsert(collection_name=self._cfg.collection_name, points=points)
        )
        return len(texts)

    def search(self, *, query: str, top_k: int) -> list[dict]:
        qv = self._embedder.embed_texts([query])[0]
        res = self._with_limit(
            lambda: self._client.search(
                collection_name=self._cfg.collection_name,
                query_vector=qv,
                limit=top_k,
                with_payload=True,
            )
        )
        docs: list[dict[str, Any]] = []
        for p in res:
            payload = p.payload or {}
            docs.append({
                "text": payload.get("text", ""),
                "metadata": {k: v for k, v in payload.items() if k != "text"},
                "score": float(getattr(p, "score", 0.0)),
            })
        return docs

    def count(self) -> int:
        info = self._client.get_collection(self._cfg.collection_name)
        return int(info.points_count or 0)

    def clear(self) -> None:
        try:
            self._client.delete_collection(self._cfg.collection_name)
        except Exception:
            pass
        self._ensure_collection()
