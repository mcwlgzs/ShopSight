from __future__ import annotations

from typing import Any

from app.ports.graph_store import GraphStorePort


class NullGraphStoreAdapter(GraphStorePort):
    """图谱后端不可用时的兜底实现（不报错、返回不可用）。"""

    def upsert_task(self, *, task_id: str, query: str) -> None:
        return None

    def add_chunks(self, *, task_id: str, query: str, chunks: list[dict[str, Any]]) -> None:
        return None

    def write_entities(self, *, task_id: str, triples: list[dict[str, Any]]) -> None:
        return None

    def get_entity_context(self, *, labels: list[str], limit: int = 30) -> list[dict[str, Any]]:
        return []

    def health(self) -> dict[str, Any]:
        return {"available": False, "backend": "null"}

