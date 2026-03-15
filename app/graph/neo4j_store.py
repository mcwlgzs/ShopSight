from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChunkNode:
    id: str
    task_id: str
    source: str
    text: str


@lru_cache(maxsize=1)
def _get_driver():
    settings = get_settings()
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_username, settings.neo4j_password),
    )
    return driver


def ensure_schema() -> None:
    """
    确保基本约束存在。
    - Task(id) 唯一
    - Chunk(id) 唯一（id = chunk 哈希）
    """
    driver = _get_driver()
    with driver.session() as session:
        session.run("CREATE CONSTRAINT task_id IF NOT EXISTS FOR (t:Task) REQUIRE t.id IS UNIQUE")
        session.run("CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.id IS UNIQUE")


def upsert_task(task_id: str, query: str) -> None:
    driver = _get_driver()
    with driver.session() as session:
        session.run(
            """
            MERGE (t:Task {id: $task_id})
            ON CREATE SET t.query = $query, t.created_at = datetime()
            ON MATCH SET  t.query = coalesce(t.query, $query)
            """,
            task_id=task_id,
            query=query,
        )


def add_chunks(task_id: str, query: str, chunks: list[ChunkNode]) -> None:
    """
    将 chunk 作为图谱节点写入，并建立 Task-Chunk 关系。

    设计选择（最小可用）：
    - 先不做复杂实体抽取，避免引入 LLM/规则带来的不确定性
    - 把 chunk 作为可追溯证据节点，后续再在此基础上做 Entity/Relation 拓展
    """
    if not chunks:
        return

    ensure_schema()
    upsert_task(task_id, query=query)

    driver = _get_driver()
    rows: list[dict[str, Any]] = [
        {"id": c.id, "task_id": c.task_id, "source": c.source, "text": c.text}
        for c in chunks
    ]

    with driver.session() as session:
        session.run(
            """
            MATCH (t:Task {id: $task_id})
            UNWIND $rows AS row
            MERGE (c:Chunk {id: row.id})
            ON CREATE SET c.task_id = row.task_id,
                          c.source = row.source,
                          c.text = row.text,
                          c.created_at = datetime()
            MERGE (t)-[:HAS_CHUNK]->(c)
            """,
            task_id=task_id,
            rows=rows,
        )


def write_entity_triples(task_id: str, triples: list[dict[str, Any]]) -> None:
    """将实体三元组写入 Neo4j（MENTIONED_IN / CO_OCCUR）。"""
    if not triples:
        return
    driver = _get_driver()
    mentioned = [t for t in triples if t["type"] == "MENTIONED_IN"]
    cooccur = [t for t in triples if t["type"] == "CO_OCCUR"]

    with driver.session() as session:
        if mentioned:
            session.run(
                """
                UNWIND $rows AS row
                MERGE (e:Entity {label: row.from_label, value: row.from_value})
                WITH e, row
                MATCH (c:Chunk {id: row.to_value})
                MERGE (e)-[:MENTIONED_IN]->(c)
                """,
                rows=mentioned,
            )
        if cooccur:
            session.run(
                """
                UNWIND $rows AS row
                MERGE (a:Entity {label: row.from_label, value: row.from_value})
                MERGE (b:Entity {label: row.to_label, value: row.to_value})
                MERGE (a)-[:CO_OCCUR]->(b)
                """,
                rows=cooccur,
            )


def upsert_entity(
    task_id: str,
    entity_id: str,
    name: str,
    labels: list[str],
    summary: str = "",
    attributes: dict[str, Any] | None = None,
) -> None:
    """写入或更新图谱实体节点。"""
    driver = _get_driver()
    with driver.session() as session:
        session.run(
            """
            MERGE (e:Entity {id: $entity_id})
            ON CREATE SET e.task_id = $task_id,
                          e.name = $name,
                          e.labels = $labels,
                          e.summary = $summary,
                          e.attributes = $attributes,
                          e.created_at = datetime()
            ON MATCH SET e.name = $name,
                         e.labels = $labels,
                         e.summary = COALESCE(e.summary, $summary),
                         e.attributes = $attributes
            """,
            task_id=task_id,
            entity_id=entity_id,
            name=name,
            labels=labels,
            summary=summary,
            attributes=attributes or {},
        )


def upsert_relation(
    source_id: str,
    target_id: str,
    relation_type: str,
    fact: str = "",
    weight: float = 1.0,
) -> None:
    """写入或更新图谱关系边。"""
    driver = _get_driver()
    with driver.session() as session:
        session.run(
            """
            MATCH (s:Entity {id: $source_id})
            MATCH (t:Entity {id: $target_id})
            MERGE (s)-[r:RELATION {type: $relation_type}]->(t)
            ON CREATE SET r.fact = $fact,
                          r.weight = $weight,
                          r.created_at = datetime()
            ON MATCH SET r.fact = COALESCE(r.fact, $fact),
                         r.weight = $weight
            """,
            source_id=source_id,
            target_id=target_id,
            relation_type=relation_type,
            fact=fact,
            weight=weight,
        )


def get_entity_neighbours(labels: list[str], limit: int = 30) -> list[dict[str, Any]]:
    """查询实体的邻居信息（共现实体 + 关联 chunk），用于补充 RAG 上下文。"""
    if not labels:
        return []
    driver = _get_driver()
    with driver.session() as session:
        result = session.run(
            """
            UNWIND $labels AS lbl
            MATCH (e:Entity)
            WHERE e.value IN $labels
            OPTIONAL MATCH (e)-[:CO_OCCUR]-(other:Entity)
            OPTIONAL MATCH (e)-[:MENTIONED_IN]->(c:Chunk)
            RETURN e.label AS entity_label, e.value AS entity_value,
                   collect(DISTINCT {label: other.label, value: other.value})[..10] AS co_entities,
                   collect(DISTINCT c.text)[..3] AS chunk_texts
            LIMIT $limit
            """,
            labels=labels,
            limit=limit,
        )
        return [dict(r) for r in result]


def get_task_graph_data(task_id: str) -> dict[str, Any]:
    """获取指定任务的图谱数据（节点+边），用于前端可视化。无数据时返回空列表。"""
    driver = _get_driver()
    with driver.session() as session:
        nodes_result = session.run(
            """
            MATCH (e:Entity)
            WHERE e.task_id = $task_id
            RETURN e.id AS id, e.name AS name, e.labels AS labels,
                   e.summary AS summary, e.attributes AS attributes
            """,
            task_id=task_id,
        )
        nodes = []
        node_ids = set()
        for r in nodes_result:
            rec = dict(r)
            nodes.append({
                "uuid": rec.get("id") or "",
                "name": rec.get("name") or "",
                "labels": rec.get("labels") or [],
                "summary": rec.get("summary") or "",
                "attributes": rec.get("attributes") or {},
            })
            if rec.get("id"):
                node_ids.add(rec["id"])

        edges_result = session.run(
            """
            MATCH (s:Entity {task_id: $task_id})-[r:RELATION]->(t:Entity {task_id: $task_id})
            RETURN s.id AS source_id, t.id AS target_id,
                   r.type AS relation_type, r.fact AS fact, r.weight AS weight
            """,
            task_id=task_id,
        )
        edges = []
        for r in edges_result:
            rec = dict(r)
            edges.append({
                "source_node_uuid": rec.get("source_id") or "",
                "target_node_uuid": rec.get("target_id") or "",
                "name": rec.get("relation_type") or "RELATES_TO",
                "fact": rec.get("fact") or "",
                "weight": float(rec.get("weight") or 1.0),
            })

        return {
            "graph_id": task_id,
            "nodes": nodes,
            "edges": edges,
            "node_count": len(nodes),
            "edge_count": len(edges),
        }


def healthcheck() -> dict[str, Any]:
    try:
        driver = _get_driver()
        with driver.session() as session:
            r = session.run("RETURN 1 AS ok").single()
            ok = bool(r and r.get("ok") == 1)
        return {"available": ok}
    except Exception as e:
        logger.warning("Neo4j healthcheck failed: %s", e)
        return {"available": False, "error": str(e)}


# ================================================================
# 图谱检索增强方法（供 GraphToolsService 使用）
# ================================================================

def search_entities(task_id: str, query: str, limit: int = 10) -> list[dict[str, Any]]:
    """
    根据关键词搜索实体。

    Args:
        task_id: 任务ID
        query: 搜索关键词
        limit: 返回数量限制

    Returns:
        实体列表
    """
    driver = _get_driver()
    with driver.session() as session:
        result = session.run(
            """
            MATCH (e:Entity)
            WHERE e.task_id = $task_id
              AND (e.name CONTAINS $query OR e.summary CONTAINS $query)
            RETURN e.id AS id, e.name AS name, e.labels AS labels,
                   e.summary AS summary, e.attributes AS properties
            LIMIT $limit
            """,
            task_id=task_id,
            query=query,
            limit=limit,
        )
        entities = []
        for r in result:
            rec = dict(r)
            entities.append({
                "id": rec.get("id") or "",
                "name": rec.get("name") or "",
                "labels": rec.get("labels") or [],
                "summary": rec.get("summary") or "",
                "properties": rec.get("properties") or {},
            })
        return entities


def get_task_entities(task_id: str) -> list[dict[str, Any]]:
    """
    获取指定任务的全部实体。

    Args:
        task_id: 任务ID

    Returns:
        实体列表
    """
    driver = _get_driver()
    with driver.session() as session:
        result = session.run(
            """
            MATCH (e:Entity)
            WHERE e.task_id = $task_id
            RETURN e.id AS id, e.name AS name, e.labels AS labels,
                   e.summary AS summary, e.attributes AS properties
            """,
            task_id=task_id,
        )
        entities = []
        for r in result:
            rec = dict(r)
            entities.append({
                "id": rec.get("id") or "",
                "name": rec.get("name") or "",
                "labels": rec.get("labels") or [],
                "summary": rec.get("summary") or "",
                "properties": rec.get("properties") or {},
            })
        return entities


def get_task_relations(task_id: str) -> list[dict[str, Any]]:
    """
    获取指定任务的全部关系。

    Args:
        task_id: 任务ID

    Returns:
        关系列表
    """
    driver = _get_driver()
    with driver.session() as session:
        result = session.run(
            """
            MATCH (s:Entity {task_id: $task_id})-[r:RELATION]->(t:Entity {task_id: $task_id})
            RETURN s.id AS source_id, s.name AS source,
                   t.id AS target_id, t.name AS target,
                   r.type AS type, r.fact AS fact,
                   r.weight AS weight, r.created_at AS created_at
            """,
            task_id=task_id,
        )
        relations = []
        for r in result:
            rec = dict(r)
            relations.append({
                "source_id": rec.get("source_id") or "",
                "source": rec.get("source") or "",
                "target_id": rec.get("target_id") or "",
                "target": rec.get("target") or "",
                "type": rec.get("type") or "RELATES_TO",
                "fact": rec.get("fact") or "",
                "weight": float(rec.get("weight") or 1.0),
                "created_at": str(rec.get("created_at") or ""),
            })
        return relations


def get_entity_relations(entity_id: str) -> list[dict[str, Any]]:
    """
    获取指定实体的所有关系（入向+出向）。

    Args:
        entity_id: 实体ID

    Returns:
        关系列表
    """
    driver = _get_driver()
    with driver.session() as session:
        # 出向关系
        result = session.run(
            """
            MATCH (s:Entity {id: $entity_id})-[r:RELATION]->(t:Entity)
            RETURN s.id AS source_id, s.name AS source,
                   t.id AS target_id, t.name AS target,
                   r.type AS type, r.fact AS fact
            """,
            entity_id=entity_id,
        )
        relations = []
        for r in result:
            rec = dict(r)
            relations.append({
                "source_id": rec.get("source_id") or "",
                "source": rec.get("source") or "",
                "target_id": rec.get("target_id") or "",
                "target": rec.get("target") or "",
                "type": rec.get("type") or "RELATES_TO",
                "fact": rec.get("fact") or "",
            })

        # 入向关系
        result = session.run(
            """
            MATCH (s:Entity)-[r:RELATION]->(t:Entity {id: $entity_id})
            RETURN s.id AS source_id, s.name AS source,
                   t.id AS target_id, t.name AS target,
                   r.type AS type, r.fact AS fact
            """,
            entity_id=entity_id,
        )
        for r in result:
            rec = dict(r)
            relations.append({
                "source_id": rec.get("source_id") or "",
                "source": rec.get("source") or "",
                "target_id": rec.get("target_id") or "",
                "target": rec.get("target") or "",
                "type": rec.get("type") or "RELATES_TO",
                "fact": rec.get("fact") or "",
            })

        return relations


def get_graph_statistics(task_id: str) -> dict[str, Any]:
    """
    获取图谱统计信息。

    Args:
        task_id: 任务ID

    Returns:
        统计信息字典
    """
    driver = _get_driver()
    with driver.session() as session:
        # 实体数量
        entity_count = session.run(
            """
            MATCH (e:Entity)
            WHERE e.task_id = $task_id
            RETURN count(e) AS count
            """,
            task_id=task_id,
        ).single()

        # 关系数量
        relation_count = session.run(
            """
            MATCH (s:Entity {task_id: $task_id})-[r:RELATION]->(t:Entity {task_id: $task_id})
            RETURN count(r) AS count
            """,
            task_id=task_id,
        ).single()

        # Chunk数量
        chunk_count = session.run(
            """
            MATCH (t:Task {id: $task_id})-[:HAS_CHUNK]->(c:Chunk)
            RETURN count(c) AS count
            """,
            task_id=task_id,
        ).single()

        # 实体类型分布
        type_result = session.run(
            """
            MATCH (e:Entity)
            WHERE e.task_id = $task_id
            UNWIND e.labels AS label
            RETURN label, count(*) AS count
            ORDER BY count DESC
            """,
            task_id=task_id,
        )
        entity_types = {rec["label"]: rec["count"] for rec in type_result}

        # 关系类型分布
        rel_type_result = session.run(
            """
            MATCH (s:Entity {task_id: $task_id})-[r:RELATION]->(t:Entity {task_id: $task_id})
            RETURN r.type AS type, count(*) AS count
            ORDER BY count DESC
            """,
            task_id=task_id,
        )
        relation_types = {rec["type"]: rec["count"] for rec in rel_type_result}

        return {
            "task_id": task_id,
            "total_entities": entity_count.get("count", 0) if entity_count else 0,
            "total_relations": relation_count.get("count", 0) if relation_count else 0,
            "total_chunks": chunk_count.get("count", 0) if chunk_count else 0,
            "entity_types": entity_types,
            "relation_types": relation_types,
        }

