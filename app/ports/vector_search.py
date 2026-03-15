from __future__ import annotations

from typing import Protocol


class VectorSearchPort(Protocol):
    """向量检索端口：屏蔽具体向量库实现（Qdrant/Milvus/PGVector...）。"""

    @property
    def backend(self) -> str: ...

    def upsert(self, *, ids: list[str], texts: list[str], metadatas: list[dict]) -> int: ...

    def search(self, *, query: str, top_k: int) -> list[dict]: ...

    def count(self) -> int: ...

    def clear(self) -> None: ...

