from __future__ import annotations

from typing import Any

from app.graph.neo4j_store import add_chunks as _add_chunks
from app.graph.neo4j_store import get_entity_neighbours as _get_neighbours
from app.graph.neo4j_store import healthcheck as _healthcheck
from app.graph.neo4j_store import upsert_task as _upsert_task
from app.graph.neo4j_store import write_entity_triples as _write_triples
from app.ports.graph_store import GraphStorePort


class Neo4jGraphStoreAdapter(GraphStorePort):
    def __init__(self, limiter=None) -> None:
        self._limiter = limiter

    def upsert_task(self, *, task_id: str, query: str) -> None:
        if self._limiter is None:
            _upsert_task(task_id, query)
            return
        self._limiter.acquire()
        try:
            _upsert_task(task_id, query)
        finally:
            self._limiter.release()

    def add_chunks(self, *, task_id: str, query: str, chunks: list[dict[str, Any]]) -> None:
        # neo4j_store.add_chunks 接受 ChunkNode，这里复用其逻辑：将 dict 映射为需要字段
        from app.graph.neo4j_store import ChunkNode

        nodes = [
            ChunkNode(
                id=str(c.get("id", "")),
                task_id=str(c.get("task_id", task_id)),
                source=str(c.get("source", "")),
                text=str(c.get("text", "")),
            )
            for c in chunks
            if c.get("text")
        ]
        if self._limiter is None:
            _add_chunks(task_id=task_id, query=query, chunks=nodes)
            return
        self._limiter.acquire()
        try:
            _add_chunks(task_id=task_id, query=query, chunks=nodes)
        finally:
            self._limiter.release()

    def write_entities(self, *, task_id: str, triples: list[dict[str, Any]]) -> None:
        if self._limiter is None:
            _write_triples(task_id, triples)
            return
        self._limiter.acquire()
        try:
            _write_triples(task_id, triples)
        finally:
            self._limiter.release()

    def get_entity_context(self, *, labels: list[str], limit: int = 30) -> list[dict[str, Any]]:
        if self._limiter is None:
            return _get_neighbours(labels, limit)
        self._limiter.acquire()
        try:
            return _get_neighbours(labels, limit)
        finally:
            self._limiter.release()

    def health(self) -> dict[str, Any]:
        return _healthcheck()

