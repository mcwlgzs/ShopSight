"""
图谱检索增强工具服务。

基于 Neo4j 图谱提供 4 大专业检索工具：

1. InsightForge 深度洞察检索
   - 自动分解子问题 → 多维度检索事实 → 关系链追踪 → 深度分析

2. PanoramaSearch 广角全景搜索
   - 全量图谱遍历 → 分类整理 → 结构化市场全景

3. QuickSearch 快速检索
   - 针对性检索 → 提取具体节点和关系

4. EntitySummary 实体摘要
   - 获取实体详情 → 相关关系 → 历史记录

参考 MiroFish 的 ZepToolsService 设计。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from app.graph.neo4j_store import (
    get_task_entities,
    get_task_relations,
    get_entity_relations,
    search_entities,
    get_graph_statistics,
)

logger = logging.getLogger(__name__)


# ================================================================
# 工具结果数据类
# ================================================================


@dataclass
class InsightForgeResult:
    """InsightForge 深度洞察检索结果"""
    query: str
    sub_queries: list[str] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    related_entities: list[dict] = field(default_factory=list)
    causal_chains: list[str] = field(default_factory=list)
    key_insights: list[str] = field(default_factory=list)

    def to_text(self) -> str:
        parts = [f"=== InsightForge 深度洞察检索 ===", f"查询: {self.query}"]
        if self.sub_queries:
            parts.append(f"\n子问题分解: {', '.join(self.sub_queries)}")
        if self.facts:
            parts.append("\n检索到的事实:")
            for i, f in enumerate(self.facts, 1):
                parts.append(f"  [{i}] {f}")
        if self.related_entities:
            parts.append("\n相关实体:")
            for e in self.related_entities[:5]:
                parts.append(f"  - {e.get('name', 'Unknown')} ({', '.join(e.get('labels', []))})")
        if self.causal_chains:
            parts.append("\n因果关联链:")
            for c in self.causal_chains:
                parts.append(f"  → {c}")
        if self.key_insights:
            parts.append("\n关键洞察:")
            for ins in self.key_insights:
                parts.append(f"  ★ {ins}")
        return "\n".join(parts)


@dataclass
class PanoramaResult:
    """PanoramaSearch 广角全景搜索结果"""
    query: str
    all_nodes: list[dict] = field(default_factory=list)
    all_edges: list[dict] = field(default_factory=list)
    entity_types: dict = field(default_factory=dict)
    relation_types: list[str] = field(default_factory=list)
    timeline: list[dict] = field(default_factory=list)

    def to_text(self) -> str:
        parts = [f"=== PanoramaSearch 广角全景搜索 ===", f"查询: {self.query}"]
        if self.entity_types:
            parts.append("\n实体类型分布:")
            for etype, count in self.entity_types.items():
                parts.append(f"  - {etype}: {count} 个")
        if self.relation_types:
            parts.append(f"\n关系类型: {', '.join(self.relation_types)}")
        if self.all_nodes:
            parts.append(f"\n全部实体 ({len(self.all_nodes)} 个):")
            for n in self.all_nodes[:10]:
                parts.append(f"  - {n.get('name', 'Unknown')}")
            if len(self.all_nodes) > 10:
                parts.append(f"  ... 还有 {len(self.all_nodes) - 10} 个")
        if self.all_edges:
            parts.append(f"\n全部关系 ({len(self.all_edges)} 条):")
            for e in self.all_edges[:5]:
                parts.append(f"  - {e.get('source', '?')} --[{e.get('name', 'RELATED')}]--> {e.get('target', '?')}")
        if self.timeline:
            parts.append("\n时间线:")
            for t in self.timeline[:5]:
                parts.append(f"  - {t.get('date', '')}: {t.get('event', '')}")
        return "\n".join(parts)


@dataclass
class QuickSearchResult:
    """QuickSearch 快速检索结果"""
    query: str
    nodes: list[dict] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)
    total_count: int = 0

    def to_text(self) -> str:
        parts = [f"=== QuickSearch 快速检索 ===", f"查询: {self.query}"]
        if self.nodes:
            parts.append(f"\n找到 {len(self.nodes)} 个实体:")
            for n in self.nodes:
                parts.append(f"  - {n.get('name', 'Unknown')} ({', '.join(n.get('labels', []))})")
        if self.edges:
            parts.append(f"\n找到 {len(self.edges)} 条关系:")
            for e in self.edges:
                parts.append(f"  - {e.get('source', '?')} --[{e.get('name', 'RELATED')}]--> {e.get('target', '?')}")
        parts.append(f"\n共 {self.total_count} 条结果")
        return "\n".join(parts)


@dataclass
class EntitySummaryResult:
    """EntitySummary 实体摘要结果"""
    entity_name: str
    entity_type: str = ""
    summary: str = ""
    attributes: dict = field(default_factory=dict)
    related_entities: list[dict] = field(default_factory=list)
    incoming_relations: list[str] = field(default_factory=list)
    outgoing_relations: list[str] = field(default_factory=list)

    def to_text(self) -> str:
        parts = [f"=== EntitySummary 实体摘要 ===", f"实体: {self.entity_name}"]
        if self.entity_type:
            parts.append(f"类型: {self.entity_type}")
        if self.summary:
            parts.append(f"\n摘要: {self.summary}")
        if self.attributes:
            parts.append("\n属性:")
            for k, v in self.attributes.items():
                if v:
                    parts.append(f"  - {k}: {v}")
        if self.related_entities:
            parts.append(f"\n相关实体 ({len(self.related_entities)} 个):")
            for e in self.related_entities[:5]:
                parts.append(f"  - {e.get('name', 'Unknown')}")
        if self.outgoing_relations:
            parts.append("\n出关系:")
            for r in self.outgoing_relations[:5]:
                parts.append(f"  → {r}")
        if self.incoming_relations:
            parts.append("\n入关系:")
            for r in self.incoming_relations[:5]:
                parts.append(f"  ← {r}")
        return "\n".join(parts)


# ================================================================
# 图谱工具服务类
# ================================================================


class GraphToolsService:
    """
    图谱检索增强工具服务。

    基于 Neo4j 图谱提供 4 大专业工具，
    供 ReportAgent 的 ReACT 循环调用。
    """

    # 工具定义（供 ReACT 系统提示词使用）
    TOOL_DEFINITIONS = {
        "insight_forge": {
            "name": "insight_forge",
            "description": "InsightForge 深度洞察检索 - 自动分解子问题，多维度检索事实，构建因果关联链，提供深度归因分析",
            "parameters": {
                "task_id": "任务ID",
                "query": "分析查询",
                "report_context": "当前报告上下文（可选）",
            },
        },
        "panorama_search": {
            "name": "panorama_search",
            "description": "PanoramaSearch 广角全景搜索 - 全量遍历图谱，分类整理实体、关系、类型分布",
            "parameters": {
                "task_id": "任务ID",
                "query": "扫描主题",
            },
        },
        "quick_search": {
            "name": "quick_search",
            "description": "QuickSearch 快速检索 - 针对性检索图谱中的实体和关系",
            "parameters": {
                "task_id": "任务ID",
                "query": "搜索关键词",
                "limit": "返回数量（默认10）",
            },
        },
        "entity_summary": {
            "name": "entity_summary",
            "description": "EntitySummary 实体摘要 - 获取指定实体的详细信息、属性、相关关系",
            "parameters": {
                "task_id": "任务ID",
                "entity_name": "实体名称",
            },
        },
        "get_graph_statistics": {
            "name": "get_graph_statistics",
            "description": "获取图谱统计信息 - 节点数量、关系数量、类型分布等",
            "parameters": {
                "task_id": "任务ID",
            },
        },
    }

    def __init__(self, llm_client=None) -> None:
        """
        初始化图谱工具服务。

        Args:
            llm_client: LLM 客户端（用于子问题生成等）
        """
        self._llm = llm_client

    async def execute_tool(self, tool_name: str, **kwargs) -> str:
        """
        统一工具执行入口 - 分派到具体工具方法。

        Args:
            tool_name: 工具名称
            **kwargs: 工具参数

        Returns:
            str: 工具结果文本（供 LLM 读取）
        """
        dispatch = {
            "insight_forge": self._insight_forge,
            "panorama_search": self._panorama_search,
            "quick_search": self._quick_search,
            "entity_summary": self._entity_summary,
            "get_graph_statistics": self._get_graph_statistics,
        }
        handler = dispatch.get(tool_name)
        if not handler:
            return f"未知工具: {tool_name}"

        try:
            result = await handler(**kwargs)
            if hasattr(result, 'to_text'):
                return result.to_text()
            return str(result)
        except Exception as e:
            logger.error("工具 %s 执行失败: %s", tool_name, e, exc_info=True)
            return f"工具 {tool_name} 执行出错: {e}"

    # ============================================================
    # 工具1: InsightForge 深度洞察检索
    # ============================================================
    async def _insight_forge(
        self,
        task_id: str,
        query: str = "",
        report_context: str = "",
        **kw
    ) -> InsightForgeResult:
        """
        深度洞察检索。

        流程：
        1. LLM 拆解主查询为子问题
        2. 对每个子问题在图谱中检索
        3. 构建因果关联链
        4. 生成关键洞察
        """
        # 1. 子问题拆解
        sub_queries = [query]
        if self._llm and query:
            try:
                sub_prompt = (
                    f"请将以下分析问题拆解为3-5个具体的子问题：\n"
                    f"主问题: {query}\n"
                    f"请直接列出子问题，每行一个。"
                )
                sub_resp = await self._llm.chat([
                    {"role": "system", "content": "你是数据分析专家，擅长将复杂问题拆解为可检索的子问题。"},
                    {"role": "user", "content": sub_prompt},
                ])
                sub_queries = [line.strip() for line in sub_resp.strip().split("\n") if line.strip() and len(line.strip()) > 5][:5]
                if not sub_queries:
                    sub_queries = [query]
            except Exception as e:
                logger.warning(f"子问题拆解失败: {e}")

        # 2. 多维检索
        all_entities = []
        all_edges = []
        seen_entities = set()
        seen_edges = set()

        for sq in sub_queries:
            try:
                entities = search_entities(task_id, sq, limit=10)
                for e in entities:
                    key = e.get("id", e.get("name", ""))
                    if key and key not in seen_entities:
                        seen_entities.add(key)
                        all_entities.append(e)

                relations = get_task_relations(task_id)
                for r in relations:
                    edge_key = f"{r.get('source_id', '')}-{r.get('type', '')}-{r.get('target_id', '')}"
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        # 过滤相关关系
                        if sq.lower() in str(r.get("fact", "")).lower() or sq in str(r.get("source", "")) or sq in str(r.get("target", "")):
                            all_edges.append(r)
            except Exception as e:
                logger.warning(f"检索子问题 '{sq}' 失败: {e}")

        # 3. 因果链生成
        causal_chains = []
        if self._llm and all_edges:
            try:
                edge_strs = [f"- {e.get('source', '?')} --[{e.get('type', 'RELATED')}]--> {e.get('target', '?')}: {e.get('fact', '')}" for e in all_edges[:8]]
                chain_prompt = (
                    f"基于以下图谱关系，构建2-3条因果关联链：\n\n"
                    + "\n".join(edge_strs)
                    + f"\n\n主题: {query}\n请用 '→' 连接因果关系，每行一条链。"
                )
                chain_resp = await self._llm.chat([
                    {"role": "system", "content": "你是关系分析专家，擅长发现数据间的因果关系。"},
                    {"role": "user", "content": chain_prompt},
                ])
                causal_chains = [line.strip() for line in chain_resp.strip().split("\n") if "→" in line and len(line.strip()) > 10][:5]
            except Exception as e:
                logger.warning(f"因果链生成失败: {e}")

        # 4. 关键洞察
        key_insights = []
        if self._llm and all_entities:
            try:
                entity_strs = [f"- {e.get('name', 'Unknown')}: {e.get('summary', '')}" for e in all_entities[:8]]
                insight_prompt = (
                    f"基于以下图谱实体，提炼2-3条最关键的分析洞察：\n\n"
                    + "\n".join(entity_strs)
                    + f"\n\n主题: {query}"
                )
                insight_resp = await self._llm.chat([
                    {"role": "system", "content": "你是策略分析师，擅长从数据中提炼洞察。"},
                    {"role": "user", "content": insight_prompt},
                ])
                key_insights = [line.strip() for line in insight_resp.strip().split("\n") if line.strip() and not line.startswith("#")][:5]
            except Exception as e:
                logger.warning(f"洞察生成失败: {e}")

        # 构建事实列表
        facts = []
        for e in all_entities[:5]:
            fact = f"{e.get('name', 'Unknown')}: {e.get('summary', '')}"
            if fact and fact != ": ":
                facts.append(fact)

        logger.info("InsightForge: %d entities, %d edges, %d chains", len(all_entities), len(all_edges), len(causal_chains))

        return InsightForgeResult(
            query=query,
            sub_queries=sub_queries,
            facts=facts,
            related_entities=all_entities[:10],
            causal_chains=causal_chains,
            key_insights=key_insights,
        )

    # ============================================================
    # 工具2: PanoramaSearch 广角全景搜索
    # ============================================================
    async def _panorama_search(
        self,
        task_id: str,
        query: str = "",
        **kw
    ) -> PanoramaResult:
        """
        广角全景搜索。

        流程：
        1. 从图谱获取全部实体和关系
        2. 统计类型分布
        3. 返回结构化全景
        """
        try:
            all_nodes = get_task_entities(task_id)
            all_edges = get_task_relations(task_id)

            # 统计实体类型
            entity_types: dict[str, int] = {}
            for n in all_nodes:
                labels = n.get("labels", [])
                for label in labels:
                    entity_types[label] = entity_types.get(label, 0) + 1

            # 统计关系类型
            relation_types = list(set(e.get("type", "RELATED") for e in all_edges))

            # 按时间排序（如果有时间字段）
            timeline = []
            for e in all_edges:
                created = e.get("created_at", "")
                if created:
                    timeline.append({
                        "date": created[:10] if len(created) > 10 else created,
                        "event": e.get("fact", e.get("type", "")),
                    })
            timeline.sort(key=lambda x: x.get("date", ""))
            timeline = timeline[:10]

            return PanoramaResult(
                query=query,
                all_nodes=all_nodes[:50],
                all_edges=all_edges[:50],
                entity_types=entity_types,
                relation_types=relation_types,
                timeline=timeline,
            )
        except Exception as e:
            logger.error(f"PanoramaSearch 失败: {e}")
            return PanoramaResult(query=query)

    # ============================================================
    # 工具3: QuickSearch 快速检索
    # ============================================================
    async def _quick_search(
        self,
        task_id: str,
        query: str = "",
        limit: int = 10,
        **kw
    ) -> QuickSearchResult:
        """
        快速检索 - 直接从图谱中搜索实体和关系。
        """
        try:
            safe_limit = max(1, min(50, int(limit)))
            entities = search_entities(task_id, query, limit=safe_limit)
            relations = get_task_relations(task_id)

            # 过滤相关关系
            related_edges = []
            for r in relations:
                source = str(r.get("source", "")).lower()
                target = str(r.get("target", "")).lower()
                fact = str(r.get("fact", "")).lower()
                q = query.lower()
                if q in source or q in target or q in fact:
                    related_edges.append(r)

            total_count = len(entities) + len(related_edges)

            return QuickSearchResult(
                query=query,
                nodes=entities[:safe_limit],
                edges=related_edges[:safe_limit],
                total_count=total_count,
            )
        except Exception as e:
            logger.error(f"QuickSearch 失败: {e}")
            return QuickSearchResult(query=query)

    # ============================================================
    # 工具4: EntitySummary 实体摘要
    # ============================================================
    async def _entity_summary(
        self,
        task_id: str,
        entity_name: str = "",
        **kw
    ) -> EntitySummaryResult:
        """
        实体摘要 - 获取实体的详细信息和关系。
        """
        try:
            # 搜索实体
            entities = search_entities(task_id, entity_name, limit=1)
            if not entities:
                return EntitySummaryResult(
                    entity_name=entity_name,
                    summary=f"未找到实体: {entity_name}"
                )

            entity = entities[0]
            entity_type = ", ".join(entity.get("labels", []))
            summary = entity.get("summary", "")
            attributes = entity.get("properties", {})

            # 获取相关关系
            entity_id = entity.get("id", "")
            relations = get_entity_relations(entity_id) if entity_id else []

            incoming = []
            outgoing = []
            related = []

            for r in relations:
                if r.get("source_id") == entity_id:
                    outgoing.append(f"{r.get('type', 'RELATED')} → {r.get('target', '?')}")
                    related.append({"name": r.get("target", "?"), "type": "target"})
                else:
                    incoming.append(f"← {r.get('type', 'RELATED')} {r.get('source', '?')}")
                    related.append({"name": r.get("source", "?"), "type": "source"})

            return EntitySummaryResult(
                entity_name=entity_name,
                entity_type=entity_type,
                summary=summary,
                attributes=attributes,
                related_entities=related[:10],
                incoming_relations=incoming[:10],
                outgoing_relations=outgoing[:10],
            )
        except Exception as e:
            logger.error(f"EntitySummary 失败: {e}")
            return EntitySummaryResult(
                entity_name=entity_name,
                summary=f"获取实体摘要失败: {e}"
            )

    # ============================================================
    # 工具5: GraphStatistics 图谱统计
    # ============================================================
    async def _get_graph_statistics(
        self,
        task_id: str,
        **kw
    ) -> dict:
        """
        获取图谱统计信息。
        """
        try:
            stats = get_graph_statistics(task_id)
            return stats
        except Exception as e:
            logger.error(f"get_graph_statistics 失败: {e}")
            return {"error": str(e)}


# ================================================================
# 便捷函数
# ================================================================


async def get_graph_tools(llm_client=None) -> GraphToolsService:
    """获取图谱工具服务实例"""
    return GraphToolsService(llm_client)
