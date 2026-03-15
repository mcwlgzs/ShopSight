"""
知识图谱构建服务 - GraphRAG 核心模块。

功能：
1. 实体提取（LLM + 规则混合）
2. 关系抽取（实体间关系）
3. 图谱存储（Neo4j）
4. GraphRAG 检索工具

参考 MiroFish 的图谱构建流程设计。
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

import logging

from app.graph.entities import Entity, ExtractResult, extract_entities
from app.graph.neo4j_store import (
    add_chunks,
    ChunkNode,
    upsert_task,
    upsert_entity,
    upsert_relation,
)

logger = logging.getLogger(__name__)

from app.llm.client import LLMClient


@dataclass
class GraphEntity:
    """图谱实体节点。"""
    id: str = ""
    name: str = ""
    labels: list[str] = field(default_factory=list)  # Entity types: Brand, Person, Event, etc.
    summary: str = ""  # LLM 生成的实体描述
    attributes: dict[str, Any] = field(default_factory=dict)  # 额外属性
    created_at: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class GraphRelation:
    """图谱关系边。"""
    id: str = ""
    source_id: str = ""  # 源实体 ID
    target_id: str = ""  # 目标实体 ID
    name: str = ""       # 关系名称: COMPETES_WITH, PART_OF, etc.
    fact: str = ""       # 事实描述
    weight: float = 1.0  # 置信度
    created_at: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


class GraphBuilder:
    """
    知识图谱构建器。

    工作流程：
    1. 从文本 chunk 中提取实体（规则 + LLM）
    2. 抽取实体间关系（LLM）
    3. 生成实体摘要（LLM）
    4. 写入 Neo4j 图谱
    """

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        """初始化图谱构建器。"""
        self._llm = llm_client

    @property
    def llm(self) -> LLMClient:
        """获取 LLM 客户端（延迟加载）。"""
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def build_from_chunks(
        self,
        task_id: str,
        query: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        从文本 chunks 构建知识图谱。

        Args:
            task_id: 任务 ID
            query: 分析查询
            chunks: 文本块列表 [{"id": ..., "text": ..., "source": ...}]

        Returns:
            构建结果统计
        """
        logger.info(f"GraphBuilder: 开始构建图谱 (task={task_id}, chunks={len(chunks)})")

        # 1. 写入 Task 和 Chunk 节点
        chunk_nodes = [
            ChunkNode(
                id=c.get("id", f"chunk_{i}"),
                task_id=task_id,
                source=c.get("source", "unknown"),
                text=c.get("text", "")[:2000],
            )
            for i, c in enumerate(chunks)
        ]
        upsert_task(task_id, query)
        add_chunks(task_id, query, chunk_nodes)

        # 2. 提取实体（规则 + LLM）
        entities = await self._extract_entities_from_chunks(chunks)
        logger.info(f"GraphBuilder: 提取到 {len(entities)} 个实体")

        # 3. 抽取关系（LLM）
        relations = await self._extract_relations(entities, chunks)
        logger.info(f"GraphBuilder: 抽取到 {len(relations)} 条关系")

        # 4. 生成实体摘要
        entities = await self._generate_entity_summaries(entities, chunks)

        # 5. 写入图谱
        self._write_to_graph(task_id, entities, relations)

        return {
            "task_id": task_id,
            "entity_count": len(entities),
            "relation_count": len(relations),
            "chunk_count": len(chunks),
        }

    async def _extract_entities_from_chunks(
        self,
        chunks: list[dict[str, Any]],
    ) -> list[GraphEntity]:
        """从 chunks 提取实体（规则 + LLM 增强）。"""
        all_entities: dict[str, GraphEntity] = {}

        # 阶段1: 规则抽取
        for chunk in chunks:
            text = chunk.get("text", "")
            chunk_id = chunk.get("id", "")

            # 使用已有的规则抽取
            result = extract_entities(text, chunk_id)

            for entity in result.entities:
                key = f"{entity.label}:{entity.value}"
                if key not in all_entities:
                    all_entities[key] = GraphEntity(
                        name=entity.value,
                        labels=[entity.label],
                        attributes={"chunk_ids": [], "sources": set()},
                    )
                all_entities[key].attributes["chunk_ids"].append(chunk_id)
                all_entities[key].attributes["sources"].add(chunk.get("source", "unknown"))

        # 转换为列表并转换 set 为 list
        entities = []
        for e in all_entities.values():
            e.attributes["sources"] = list(e.attributes["sources"])
            entities.append(e)

        # 阶段2: LLM 增强抽取（识别新实体）
        llm_entities = await self._llm_extract_entities(chunks)
        for le in llm_entities:
            key = f"{le.labels[0]}:{le.name}"
            if key not in all_entities:
                all_entities[key] = le

        return list(all_entities.values())

    async def _llm_extract_entities(self, chunks: list[dict[str, Any]]) -> list[GraphEntity]:
        """使用 LLM 从文本中抽取实体。"""
        if not chunks or not self.llm:
            return []

        # 取前 3 个 chunk 进行抽取
        sample_texts = [c.get("text", "")[:800] for c in chunks[:3]]
        combined_text = "\n\n".join(sample_texts)

        prompt = f"""从以下电商领域文本中抽取实体。

要求：
1. 实体类型包括：品牌(Brand)、产品(Product)、人物(Person)、组织(Organization)、事件(Event)、趋势(Trend)
2. 每个实体给出：名称、类型、简要描述
3. 只返回确实在文本中明确提到的实体，不要过度推断

文本：
{combined_text}

请以 JSON 数组格式返回，示例：
[
  {{"name": "华为", "type": "Brand", "description": "中国知名手机品牌"}},
  {{"name": "Mate 60", "type": "Product", "description": "华为旗舰手机"}}
]"""

        try:
            response = await self.llm.chat([
                {"role": "user", "content": prompt}
            ])
            content = response.content if hasattr(response, 'content') else str(response)

            # 解析 JSON
            import re
            json_match = re.search(r'\[[\s\S]*\]', content)
            if json_match:
                entities_data = json.loads(json_match.group())
                return [
                    GraphEntity(
                        name=e["name"],
                        labels=[e["type"]],
                        summary=e.get("description", ""),
                    )
                    for e in entities_data
                ]
        except Exception as e:
            logger.warning(f"LLM 实体抽取失败: {e}")

        return []

    async def _extract_relations(
        self,
        entities: list[GraphEntity],
        chunks: list[dict[str, Any]],
    ) -> list[GraphRelation]:
        """使用 LLM 抽取实体间关系。"""
        if not entities or not chunks or not self.llm:
            return []

        # 取实体名称列表
        entity_names = [e.name for e in entities[:15]]  # 限制数量

        # 取相关文本
        relevant_texts = []
        for chunk in chunks[:5]:
            text = chunk.get("text", "")
            # 只保留包含实体的文本
            for name in entity_names:
                if name in text:
                    relevant_texts.append(text[:1000])
                    break

        if not relevant_texts:
            return []

        combined_text = "\n\n".join(relevant_texts)

        prompt = f"""从以下文本中抽取实体之间的关系。

实体列表：{", ".join(entity_names)}

关系类型包括：
- COMPETES_WITH: 竞争关系
- PART_OF: 所属关系  
- SELLS: 销售关系
- SUPPORTS: 支持/合作关系
- OPPOSES: 对立关系
- FOLLOWS: 跟随关系

请返回 JSON 数组，每条关系包含：
- source: 源实体名称
- target: 目标实体名称  
- relation: 关系类型
- fact: 事实描述

文本：
{combined_text}

只返回确实存在的关系，不要过度推断。"""

        try:
            response = await self.llm.chat([
                {"role": "user", "content": prompt}
            ])
            content = response.content if hasattr(response, 'content') else str(response)

            import re
            json_match = re.search(r'\[[\s\S]*\]', content)
            if json_match:
                relations_data = json.loads(json_match.group())

                # 构建关系对象
                entity_map = {e.name: e.id for e in entities}
                relations = []

                for r in relations_data:
                    source_id = entity_map.get(r["source"])
                    target_id = entity_map.get(r["target"])
                    if source_id and target_id:
                        relations.append(GraphRelation(
                            source_id=source_id,
                            target_id=target_id,
                            name=r["relation"],
                            fact=r.get("fact", ""),
                        ))

                return relations

        except Exception as e:
            logger.warning(f"LLM 关系抽取失败: {e}")

        return []

    async def _generate_entity_summaries(
        self,
        entities: list[GraphEntity],
        chunks: list[dict[str, Any]],
    ) -> list[GraphEntity]:
        """使用 LLM 为实体生成摘要描述。"""
        if not entities or not chunks or not self.llm:
            return entities

        # 取相关文本构建上下文
        entity_texts: dict[str, list[str]] = {e.name: [] for e in entities}

        for chunk in chunks[:10]:
            text = chunk.get("text", "")
            for entity in entities:
                if entity.name in text:
                    entity_texts[entity.name].append(text[:500])

        # 为每个实体生成摘要
        for entity in entities:
            if entity.summary:  # 已有摘要则跳过
                continue

            texts = entity_texts.get(entity.name, [])
            if not texts:
                continue

            combined = "\n".join(texts[:3])
            prompt = f"""基于以下文本，为实体"{entity.name}"生成一句话摘要描述：

{combined}

要求：简洁准确，不超过 50 字。"""

            try:
                response = await self.llm.chat([
                    {"role": "user", "content": prompt}
                ])
                content = response.content if hasattr(response, 'content') else str(response)
                entity.summary = content.strip()[:100]
            except Exception:
                pass

        return entities

    def _write_to_graph(
        self,
        task_id: str,
        entities: list[GraphEntity],
        relations: list[GraphRelation],
    ) -> None:
        """将实体和关系写入 Neo4j 图谱。"""
        # 写入实体
        for entity in entities:
            try:
                upsert_entity(
                    task_id=task_id,
                    entity_id=entity.id,
                    name=entity.name,
                    labels=entity.labels,
                    summary=entity.summary,
                    attributes=entity.attributes,
                )
            except Exception as e:
                logger.warning(f"写入实体失败 {entity.name}: {e}")

        # 写入关系
        for relation in relations:
            try:
                upsert_relation(
                    source_id=relation.source_id,
                    target_id=relation.target_id,
                    relation_type=relation.name,
                    fact=relation.fact,
                    weight=relation.weight,
                )
            except Exception as e:
                logger.warning(f"写入关系失败: {e}")


async def build_graph(
    task_id: str,
    query: str,
    chunks: list[dict[str, Any]],
    llm_client: Optional[LLMClient] = None,
) -> dict[str, Any]:
    """
    便捷函数：构建知识图谱。

    Args:
        task_id: 任务 ID
        query: 分析查询
        chunks: 文本块列表
        llm_client: LLM 客户端（可选）

    Returns:
        构建结果统计
    """
    builder = GraphBuilder(llm_client)
    return await builder.build_from_chunks(task_id, query, chunks)
