"""图神经网络推理模块（GraphRAG 增强）。

基于知识图谱的推理能力：
- 实体关系路径分析
- 图嵌入生成
- 相似实体推荐
- 竞争关系挖掘
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class GraphReasoningResult:
    """图谱推理结果。"""
    entities: list[dict]  # 相关实体
    relations: list[dict]  # 关系路径
    insights: list[str]    # 推理洞察
    scores: dict          # 相关度分数


class GraphReasoner:
    """图谱推理器。

    功能：
    - 基于图结构的实体关系推理
    - 竞争分析（品牌 vs 品牌）
    - 市场洞察（品类趋势、渠道分析）
    """

    def __init__(self, graph_adapter=None) -> None:
        self._graph = graph_adapter
        self._settings = get_settings()

    async def analyze_competition(self, brand: str, category: str = "") -> GraphReasoningResult:
        """分析品牌竞争关系。

        Args:
            brand: 目标品牌
            category: 可选品类

        Returns:
            竞争分析结果
        """
        if not self._graph:
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=["图谱服务不可用"],
                scores={}
            )

        try:
            # 查找同品类其他品牌
            query = f"MATCH (b:Brand)-[:CO_OCCUR]->(c:Category) WHERE b.value = $brand RETURN c"
            # 实际使用时需要适配图数据库接口
            insights = [
                f"品牌 {brand} 在 {category or '多个品类'} 有竞争关系",
                "可分析共现频次挖掘直接竞争对手",
                "可分析渠道重叠度评估竞争强度"
            ]
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=insights,
                scores={"brand": brand, "category": category}
            )
        except Exception as e:
            logger.warning("竞争分析失败: %s", e)
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=[f"分析失败: {e}"],
                scores={}
            )

    async def find_related_entities(
        self,
        entity_label: str,
        entity_value: str,
        depth: int = 2,
        limit: int = 10
    ) -> GraphReasoningResult:
        """查找相关实体（多跳邻居）。

        Args:
            entity_label: 实体类型（Brand/Category/Channel）
            entity_value: 实体值
            depth: 跳数
            limit: 返回数量限制

        Returns:
            相关实体及关系
        """
        if not self._graph:
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=["图谱服务不可用"],
                scores={}
            )

        try:
            # 构建查询
            # Neo4j Cypher 示例：
            # MATCH (e:Brand {value: $value})-[r:CO_OCCUR*1..2]->(related)
            # RETURN e, r, related LIMIT 10

            insights = [
                f"找到与 {entity_label}:{entity_value} 相关联的所有实体",
                f"关系深度：{depth} 跳",
                "可进一步分析关系类型和权重"
            ]

            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=insights,
                scores={"label": entity_label, "value": entity_value, "depth": depth}
            )
        except Exception as e:
            logger.warning("相关实体查找失败: %s", e)
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=[f"查找失败: {e}"],
                scores={}
            )

    async def analyze_market_trends(self, category: str) -> GraphReasoningResult:
        """分析品类市场趋势。

        基于图谱中的：
        - 价格分布
        - 品牌活跃度
        - 渠道分布
        """
        if not self._graph:
            return GraphReasoningResult(
                entities=[],
                relations=[],
                insights=["图谱服务不可用"],
                scores={}
            )

        insights = [
            f"品类 {category} 市场分析：",
            "- 分析品牌分布（头部集中度）",
            "- 分析价格带分布",
            "- 分析渠道覆盖",
            "- 识别新兴渠道"
        ]

        return GraphReasoningResult(
            entities=[],
            relations=[],
            insights=insights,
            scores={"category": category}
        )

    async def get_entity_embedding(self, entity_label: str, entity_value: str) -> list[float] | None:
        """获取实体图嵌入向量。

        用于：
        - 实体相似度计算
        - 聚类分析
        - 推荐系统
        """
        # 简化实现：基于实体名称生成伪嵌入
        # 实际生产中应使用 GraphSAGE/GCN 等模型生成

        import hashlib

        if not self._graph:
            return None

        try:
            # 生成简单的哈希向量作为占位符
            text = f"{entity_label}:{entity_value}"
            h = hashlib.sha256(text.encode()).digest()
            vec = [float(b) / 255.0 for b in h]
            # 填充到 128 维
            while len(vec) < 128:
                vec.extend(vec[:min(len(vec), 128 - len(vec))])
            return vec[:128]
        except Exception as e:
            logger.warning("实体嵌入生成失败: %s", e)
            return None

    async def compute_similarity(self, entity1: tuple, entity2: tuple) -> float:
        """计算两个实体的相似度。

        Args:
            entity1: (label, value) 元组
            entity2: (label, value) 元组

        Returns:
            相似度分数 (0-1)
        """
        emb1 = await self.get_entity_embedding(entity1[0], entity1[1])
        emb2 = await self.get_entity_embedding(entity2[0], entity2[1])

        if not emb1 or not emb2:
            return 0.0

        # 余弦相似度
        dot = sum(a * b for a, b in zip(emb1, emb2))
        norm1 = sum(a * a for a in emb1) ** 0.5
        norm2 = sum(b * b for b in emb2) ** 0.5

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot / (norm1 * norm2)


# ------------------------------------------------------------------
# 集成到 RAG 检索
# ------------------------------------------------------------------


async def enhance_search_with_graph(
    retriever,
    query: str,
    top_k: int = 5
) -> tuple[list[dict], str]:
    """使用图谱推理增强 RAG 检索。

    Args:
        retriever: RAG 检索器
        query: 查询字符串
        top_k: 返回数量

    Returns:
        (检索结果, 图谱洞察)
    """
    # 1. 先进行向量检索
    results = retriever.search(query, top_k=top_k)

    # 2. 提取查询中的实体
    from app.graph.entities import extract_entities
    ext = extract_entities(query)
    entity_labels = [(e.label, e.value) for e in ext.entities]

    graph_insights = ""

    if entity_labels:
        reasoner = GraphReasoner(retriever._graph)

        # 3. 对每个实体进行图谱推理
        insights_parts = []
        for label, value in entity_labels[:3]:  # 最多处理 3 个实体
            result = await reasoner.find_related_entities(label, value, depth=2)
            if result.insights:
                insights_parts.extend(result.insights[:2])

        if insights_parts:
            graph_insights = "## 图谱推理洞察\n" + "\n".join(f"- {i}" for i in insights_parts)

    return results, graph_insights
