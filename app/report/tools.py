"""
ShopSight 报告生成专业工具集。

基于 RAG 知识库 + Web 搜索提供 4 大专业工具，适配电商分析场景：

1. TrendForge 深度趋势归因
   - 拆解子问题 → 多维检索 → 关联链构建 → 深度归因分析
   
2. MarketPanorama 全景市场扫描
   - 全量知识遍历 → 分类整理 → 结构化市场全景
   
3. QuickLookup 快速数据检索
   - 针对性检索 → 提取具体数据点和离散事实
   
4. ConsumerVoice 虚拟消费者访谈
   - 基于评论数据模拟 → 多角色消费者访谈 → 洞察采集

每个工具返回结构化结果并提供 to_text() 方法供 LLM 读取。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


# ================================================================
# 工具结果数据类
# ================================================================

@dataclass
class TrendForgeResult:
    """TrendForge 深度趋势归因结果"""
    query: str
    sub_queries: list[str] = field(default_factory=list)
    trend_facts: list[str] = field(default_factory=list)
    causal_chains: list[str] = field(default_factory=list)
    key_insights: list[str] = field(default_factory=list)

    def to_text(self) -> str:
        parts = [f"=== TrendForge 深度趋势归因 ===", f"主查询: {self.query}"]
        if self.sub_queries:
            parts.append(f"\n子问题分解: {', '.join(self.sub_queries)}")
        if self.trend_facts:
            parts.append("\n趋势事实:")
            for i, f in enumerate(self.trend_facts, 1):
                parts.append(f"  [{i}] {f}")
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
class MarketPanoramaResult:
    """MarketPanorama 全景市场扫描结果"""
    query: str
    market_overview: list[str] = field(default_factory=list)
    segment_data: list[str] = field(default_factory=list)
    competitive_landscape: list[str] = field(default_factory=list)
    total_facts: int = 0

    def to_text(self) -> str:
        parts = [f"=== MarketPanorama 全景市场扫描 ===", f"扫描主题: {self.query}"]
        if self.market_overview:
            parts.append("\n市场概览:")
            for m in self.market_overview:
                parts.append(f"  • {m}")
        if self.segment_data:
            parts.append("\n细分数据:")
            for s in self.segment_data:
                parts.append(f"  • {s}")
        if self.competitive_landscape:
            parts.append("\n竞争格局:")
            for c in self.competitive_landscape:
                parts.append(f"  • {c}")
        parts.append(f"\n共检索到 {self.total_facts} 条事实")
        return "\n".join(parts)


@dataclass
class QuickLookupResult:
    """QuickLookup 快速数据检索结果"""
    query: str
    facts: list[str] = field(default_factory=list)
    total_count: int = 0

    def to_text(self) -> str:
        parts = [f"=== QuickLookup 快速检索 ===", f"查询: {self.query}"]
        if self.facts:
            for i, f in enumerate(self.facts, 1):
                parts.append(f"  [{i}] {f}")
        parts.append(f"\n共 {self.total_count} 条结果")
        return "\n".join(parts)


@dataclass
class ConsumerVoiceResult:
    """ConsumerVoice 虚拟消费者访谈结果"""
    topic: str
    interviews: list[dict] = field(default_factory=list)
    summary: str = ""
    total_interviewed: int = 0

    def to_text(self) -> str:
        parts = [f"=== ConsumerVoice 虚拟消费者访谈 ===", f"访谈主题: {self.topic}"]
        for iv in self.interviews:
            parts.append(f"\n  【{iv.get('persona', '消费者')}】")
            parts.append(f"  背景: {iv.get('background', '-')}")
            parts.append(f"  观点: {iv.get('opinion', '-')}")
            if iv.get('quotes'):
                for q in iv['quotes']:
                    parts.append(f'  > "{q}"')
        if self.summary:
            parts.append(f"\n访谈总结: {self.summary}")
        parts.append(f"\n共访谈 {self.total_interviewed} 位消费者")
        return "\n".join(parts)


# ================================================================
# 工具服务类
# ================================================================

class ReportToolsService:
    """
    ShopSight 报告专业工具服务。

    基于 RAG Retriever + LLM 实现 4 大专业工具，
    供 ReportAgent 的 ReACT 循环调用。
    """

    # 工具定义（供 ReACT 系统提示词使用）
    TOOL_DEFINITIONS = {
        "trend_forge": {
            "name": "trend_forge",
            "description": "TrendForge 深度趋势归因 - 拆解子问题进行多维检索，构建因果关联链，提供深度趋势归因分析",
            "parameters": {
                "query": "分析查询（如'筋膜枪市场趋势归因'）",
                "report_context": "当前报告上下文（可选）",
            },
        },
        "market_panorama": {
            "name": "market_panorama",
            "description": "MarketPanorama 全景市场扫描 - 全量遍历知识库，分类整理市场概览、细分数据、竞争格局",
            "parameters": {
                "query": "扫描主题（如'蓝牙耳机市场全景'）",
            },
        },
        "quick_lookup": {
            "name": "quick_lookup",
            "description": "QuickLookup 快速数据检索 - 针对性提取具体数据点和离散事实",
            "parameters": {
                "query": "具体查询（如'筋膜枪平均售价'）",
                "limit": "返回条数（默认5）",
            },
        },
        "consumer_voice": {
            "name": "consumer_voice",
            "description": "ConsumerVoice 虚拟消费者访谈 - 基于评论数据模拟多角色消费者，采集观点和心理",
            "parameters": {
                "topic": "访谈话题（如'为什么选择品牌A而非品牌B'）",
                "max_consumers": "访谈人数（默认3）",
            },
        },
    }

    def __init__(self, retriever, llm_client) -> None:
        """
        初始化工具服务。

        Args:
            retriever: RAG Retriever 实例（知识库检索）
            llm_client: LLM 客户端（用于子问题生成、消费者模拟等）
        """
        self._retriever = retriever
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
            "trend_forge": self._trend_forge,
            "market_panorama": self._market_panorama,
            "quick_lookup": self._quick_lookup,
            "consumer_voice": self._consumer_voice,
        }
        handler = dispatch.get(tool_name)
        if not handler:
            return f"未知工具: {tool_name}"

        try:
            result = await handler(**kwargs)
            return result.to_text()
        except Exception as e:
            logger.error("工具 %s 执行失败: %s", tool_name, e, exc_info=True)
            return f"工具 {tool_name} 执行出错: {e}"

    # ============================================================
    # 工具1: TrendForge 深度趋势归因
    # ============================================================
    async def _trend_forge(self, query: str = "", report_context: str = "", **kw) -> TrendForgeResult:
        """
        深度趋势归因分析。

        流程：
        1. LLM 拆解主查询为 3-5 个子问题
        2. 对每个子问题在 RAG 知识库中检索
        3. 构建因果关联链
        4. 生成关键洞察
        """
        # 1. 子问题拆解
        sub_prompt = (
            f"请将以下电商分析问题拆解为3-5个具体的子问题：\n"
            f"主问题: {query}\n"
            f"{'报告上下文: ' + report_context[:500] if report_context else ''}\n"
            f"请直接列出子问题，每行一个，不要编号。"
        )
        sub_resp = await self._llm.chat([
            {"role": "system", "content": "你是电商数据分析专家，擅长将复杂问题拆解为可检索的子问题。"},
            {"role": "user", "content": sub_prompt},
        ])
        sub_queries = [line.strip() for line in sub_resp.strip().split("\n") if line.strip()][:5]

        # 2. 并行多维检索
        loop = asyncio.get_running_loop()

        def _search_one(q: str) -> list[str]:
            return [r.get("text", "") for r in self._retriever.search(q, top_k=3) if r.get("text")]

        search_tasks = [loop.run_in_executor(None, _search_one, sq) for sq in [query] + sub_queries]
        batch = await asyncio.gather(*search_tasks, return_exceptions=True)
        seen: set[str] = set()
        all_facts: list[str] = []
        for result in batch:
            if isinstance(result, Exception):
                continue
            for fact in result:
                fp = fact[:120]
                if fp not in seen:
                    seen.add(fp)
                    all_facts.append(fact)

        # 3+4. 因果链 + 洞察并行生成
        chain_prompt = (
            f"基于以下检索到的电商市场事实，构建2-3条因果关联链：\n\n"
            + "\n".join(f"- {f}" for f in all_facts[:10])
            + f"\n\n主题: {query}\n请用 '→' 连接因果关系，每行一条链。"
        )
        insight_prompt = (
            f"基于以下电商市场事实，提炼2-3条最关键的可执行市场洞察：\n\n"
            f"事实: {'; '.join(all_facts[:8])}\n"
            f"主题: {query}"
        )
        chain_task = self._llm.chat([
            {"role": "system", "content": "你是电商趋势分析师，擅长发现数据间的因果关系。"},
            {"role": "user", "content": chain_prompt},
        ])
        insight_task = self._llm.chat([
            {"role": "system", "content": "你是电商策略顾问，擅长从数据中提炼可执行的洞察。"},
            {"role": "user", "content": insight_prompt},
        ])
        chain_resp, insight_resp = await asyncio.gather(chain_task, insight_task)
        causal_chains = [line.strip() for line in chain_resp.strip().split("\n") if "→" in line][:5]
        key_insights = [line.strip() for line in insight_resp.strip().split("\n") if line.strip()][:3]

        logger.info("TrendForge: %d facts, %d chains, %d insights", len(all_facts), len(causal_chains), len(key_insights))

        return TrendForgeResult(
            query=query,
            sub_queries=sub_queries,
            trend_facts=all_facts[:10],
            causal_chains=causal_chains,
            key_insights=key_insights,
        )

    # ============================================================
    # 工具2: MarketPanorama 全景市场扫描
    # ============================================================
    async def _market_panorama(self, query: str = "", **kw) -> MarketPanoramaResult:
        """
        全景市场扫描。

        流程：
        1. 从 RAG 知识库全量检索相关内容
        2. 按维度分类：市场概览 / 细分数据 / 竞争格局
        3. 返回结构化全景
        """
        queries = [
            f"{query} 市场规模 增长率 整体趋势",
            f"{query} 细分市场 价格带 用户画像",
            f"{query} 竞品 品牌排名 市场份额 渠道",
        ]
        loop = asyncio.get_running_loop()
        search_tasks = [
            loop.run_in_executor(None, lambda q=q: [r.get("text", "") for r in self._retriever.search(q, top_k=5) if r.get("text")])
            for q in queries
        ]
        batch = await asyncio.gather(*search_tasks, return_exceptions=True)
        seen: set[str] = set()
        all_texts: list[str] = []
        for result in batch:
            if isinstance(result, Exception):
                continue
            for t in result:
                if t[:120] not in seen:
                    seen.add(t[:120])
                    all_texts.append(t)

        # LLM 分类整理
        classify_prompt = (
            f"请将以下电商市场信息分为三类（市场概览 / 细分数据 / 竞争格局），每类提取3-5条关键信息：\n\n"
            + "\n".join(f"- {t}" for t in all_texts[:15])
            + f"\n\n格式：\n[市场概览]\n...\n[细分数据]\n...\n[竞争格局]\n..."
        )
        resp = await self._llm.chat([
            {"role": "system", "content": "你是电商市场分析师，擅长整理和分类市场数据。"},
            {"role": "user", "content": classify_prompt},
        ])

        # 解析分类结果
        market_overview, segment_data, competitive = [], [], []
        current_section = None
        for line in resp.split("\n"):
            line = line.strip()
            if "[市场概览]" in line or "市场概览" in line:
                current_section = "overview"
                continue
            if "[细分数据]" in line or "细分数据" in line:
                current_section = "segment"
                continue
            if "[竞争格局]" in line or "竞争格局" in line:
                current_section = "competitive"
                continue
            if line and line.startswith(("-", "•", "·")):
                line = line.lstrip("-•· ")
            if not line:
                continue
            if current_section == "overview":
                market_overview.append(line)
            elif current_section == "segment":
                segment_data.append(line)
            elif current_section == "competitive":
                competitive.append(line)

        return MarketPanoramaResult(
            query=query,
            market_overview=market_overview[:5],
            segment_data=segment_data[:5],
            competitive_landscape=competitive[:5],
            total_facts=len(all_texts),
        )

    # ============================================================
    # 工具3: QuickLookup 快速数据检索
    # ============================================================
    async def _quick_lookup(self, query: str = "", limit: int = 5, **kw) -> QuickLookupResult:
        """
        快速数据检索 - 直接从 RAG 知识库提取事实。

        轻量级检索操作。
        """
        safe_limit = max(1, min(20, int(limit)))
        results = self._retriever.search(query, top_k=safe_limit)
        facts = [r.get("text", "") for r in results if r.get("text")]

        return QuickLookupResult(
            query=query,
            facts=facts,
            total_count=len(facts),
        )

    # ============================================================
    # 工具4: ConsumerVoice 虚拟消费者访谈
    # ============================================================
    async def _consumer_voice(self, topic: str = "", max_consumers: int = 3, **kw) -> ConsumerVoiceResult:
        """
        虚拟消费者访谈。

        流程：
        1. 基于 RAG 知识库中的评论数据创建消费者角色
        2. LLM 模拟多角色消费者回答问题
        3. 提取关键引言和观点
        """
        # 检索评论相关数据作为角色构建基础
        review_data = self._retriever.search_text(f"{topic} 用户评论 消费者 体验", top_k=5)

        # LLM 模拟消费者访谈
        interview_prompt = (
            f"你是一个电商消费者访谈模拟器。基于以下真实评论数据，模拟 {max_consumers} 位不同背景的消费者。\n\n"
            f"评论数据参考:\n{review_data}\n\n"
            f"访谈话题: {topic}\n\n"
            f"请为每位消费者生成：\n"
            f"1. 角色名称和背景（年龄、职业、消费习惯）\n"
            f"2. 对该话题的真实观点\n"
            f"3. 1-2句代表性引言\n\n"
            f"格式：\n"
            f"【消费者1: 角色名】\n背景: ...\n观点: ...\n引言: \"...\"\n\n"
            f"请模拟真实消费者的语气，不要太正式。"
        )
        resp = await self._llm.chat([
            {"role": "system", "content": "你是消费者行为研究专家，擅长模拟不同消费者群体的真实反馈。"},
            {"role": "user", "content": interview_prompt},
        ])

        # 解析访谈结果
        interviews = self._parse_interviews(resp, int(max_consumers))

        # 生成总结
        summary_prompt = (
            f"基于以下消费者访谈，总结2-3条核心发现：\n\n{resp[:2000]}\n\n"
            f"访谈话题: {topic}"
        )
        summary = await self._llm.chat([
            {"role": "system", "content": "你是消费者研究分析师。"},
            {"role": "user", "content": summary_prompt},
        ])

        return ConsumerVoiceResult(
            topic=topic,
            interviews=interviews,
            summary=summary.strip(),
            total_interviewed=len(interviews),
        )

    @staticmethod
    def _parse_interviews(text: str, expected_count: int) -> list[dict]:
        """解析 LLM 生成的访谈文本为结构化数据"""
        interviews = []
        current: dict[str, Any] = {}

        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            if line.startswith("【") and "】" in line:
                if current:
                    interviews.append(current)
                persona = line.split("】")[0].replace("【", "").strip()
                # 去掉前缀如 "消费者1: "
                if ":" in persona:
                    persona = persona.split(":", 1)[-1].strip()
                if "：" in persona:
                    persona = persona.split("：", 1)[-1].strip()
                current = {"persona": persona, "background": "", "opinion": "", "quotes": []}
            elif line.startswith("背景"):
                current["background"] = line.split(":", 1)[-1].split("：", 1)[-1].strip()
            elif line.startswith("观点"):
                current["opinion"] = line.split(":", 1)[-1].split("：", 1)[-1].strip()
            elif line.startswith("引言") or line.startswith('"') or line.startswith('"'):
                quote = line.split(":", 1)[-1].split("：", 1)[-1].strip().strip('"""""')
                if quote:
                    current.setdefault("quotes", []).append(quote)

        if current:
            interviews.append(current)

        return interviews[:expected_count]
