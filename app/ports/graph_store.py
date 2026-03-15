from __future__ import annotations

from typing import Any, Protocol


class GraphStorePort(Protocol):
    """图谱存储端口：屏蔽 Neo4j / 其它图数据库实现差异。"""

    def upsert_task(self, *, task_id: str, query: str) -> None: ...

    def add_chunks(self, *, task_id: str, query: str, chunks: list[dict[str, Any]]) -> None: ...

    def write_entities(self, *, task_id: str, triples: list[dict[str, Any]]) -> None: ...

    def get_entity_context(self, *, labels: list[str], limit: int = 30) -> list[dict[str, Any]]: ...

    def health(self) -> dict[str, Any]: ...

