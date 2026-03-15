"""
报告生成引擎模块。

本模块负责将多个 Agent 的分析输出和论坛讨论记录整合为结构化的 HTML 电商市场分析报告。

支持两种生成模式:
1. 模板模式（默认）: 快速填充模板生成报告
2. ReACT 模式: 使用 ReportAgent 的 ReACT 循环 + 4大工具深度生成

设计意图: 分章节 ReACT 架构，同时保持轻量级模板模式的向后兼容。
支持图表嵌入（ECharts）。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.report.renderer import markdown_to_html
from app.report.charts import generate_comprehensive_charts
from app.state.models import AgentOutput, AgentRole

logger = logging.getLogger(__name__)

# 报告模板所在目录
_TEMPLATE_DIR = Path(__file__).parent / "templates"


class ReportEngine:
    """
    报告生成引擎。

    提供两种生成模式:
    - generate(): 模板模式，快速生成
    - generate_react(): ReACT 模式，使用 ReportAgent 深度生成分章节报告
    """

    def __init__(self, llm_client) -> None:
        """初始化报告引擎"""
        self._llm = llm_client

    # ============================================================
    # 模板模式生成（快速）
    # ============================================================

    async def generate(
        self,
        query: str,
        agent_outputs: list[AgentOutput],
        forum_transcript: str,
        rag_context: str = "",
    ) -> str:
        """
        模板模式 - 快速生成 HTML 报告。

        流程: 提取章节 → LLM 生成摘要/建议 → 填充模板 → 渲染 HTML
        """
        logger.info("ReportEngine: 模板模式生成报告 '%s' (RAG: %d 字)", query, len(rag_context))

        sections = self._extract_sections(agent_outputs)
        summary, recommendations = await asyncio.gather(
            self._generate_summary(query, sections, forum_transcript, rag_context),
            self._generate_recommendations(query, sections, forum_transcript, rag_context),
        )

        template = self._load_template()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        md = template.format(
            title=f"「{query}」电商市场分析报告",
            generated_at=now,
            executive_summary=summary,
            trend_analysis=sections.get("trend", "（TrendAgent 未返回数据）"),
            review_analysis=sections.get("review", "（ReviewAgent 未返回数据）"),
            competitor_analysis=sections.get("competitor", "（CompetitorAgent 未返回数据）"),
            forum_insights=forum_transcript or "（无论坛讨论记录）",
            recommendations=recommendations,
        )

        # 生成图表数据
        charts_data = generate_comprehensive_charts(
            query=query,
            trend_data=sections.get("trend", ""),
            review_data=sections.get("review", ""),
            competitor_data=sections.get("competitor", ""),
        )

        return markdown_to_html(md, charts_data)

    # ============================================================
    # ReACT 模式生成（深度）
    # ============================================================

    async def generate_react(
        self,
        query: str,
        agent_outputs: list[AgentOutput],
        forum_transcript: str,
        retriever=None,
        rag_context: str = "",
    ) -> tuple[str, list[dict]]:
        """
        ReACT 模式 - 使用 ReportAgent + 4大工具深度生成报告。

        流程:
        1. 构建 ReportAgent 和工具服务
        2. 规划大纲（3-5 章节）
        3. 逐章 ReACT 循环生成（调用工具获取数据）
        4. 组装完整报告 → 渲染 HTML

        Returns:
            (html, agent_logs): HTML 报告和 Agent 操作日志
        """
        from app.report.agent import ReportAgent
        from app.report.tools import ReportToolsService

        logger.info("ReportEngine: ReACT 模式生成报告 '%s'", query)

        if retriever is None:
            logger.warning("ReACT 模式需要 retriever，回退到模板模式")
            html = await self.generate(query, agent_outputs, forum_transcript, rag_context=rag_context)
            return html, []

        # 构建工具服务和 ReportAgent
        tools_service = ReportToolsService(retriever=retriever, llm_client=self._llm)
        agent = ReportAgent(self._llm, tools_service)

        # Agent 摘要
        sections_data = self._extract_sections(agent_outputs)
        agent_summaries = "\n\n".join(f"【{k}】\n{v}" for k, v in sections_data.items())

        # 执行 ReACT 生成
        outline, sections = await agent.generate(
            query=query,
            rag_context=rag_context,
            agent_summaries=agent_summaries,
        )

        # 组装 Markdown
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        md_parts = [
            f"# {outline.title}",
            f"*生成时间: {now} | 引擎: ShopSight ReACT ReportAgent*",
            f"*分析工具: TrendForge · MarketPanorama · QuickLookup · ConsumerVoice*",
            "",
        ]

        for sec in sections:
            md_parts.append(f"## {sec.title}")
            md_parts.append(sec.content)
            if sec.tool_calls:
                tools_used = ", ".join(tc["name"] for tc in sec.tool_calls)
                md_parts.append(f"\n*数据来源: {tools_used}*")
            md_parts.append("")

        # 添加论坛辩论摘要
        if forum_transcript:
            md_parts.append("## Agent 论坛辩论记录")
            md_parts.append(forum_transcript[:2000])
            md_parts.append("")

        # 添加页脚
        md_parts.append("---")
        md_parts.append(f"*本报告由 ShopSight 多Agent电商智能分析平台自动生成*")
        md_parts.append(f"*RAG 知识库检索 + {sum(len(s.tool_calls) for s in sections)} 次专业工具调用*")

        full_md = "\n\n".join(md_parts)

        # 生成图表数据
        sections_data = self._extract_sections(agent_outputs)
        charts_data = generate_comprehensive_charts(
            query=query,
            trend_data=sections_data.get("trend", ""),
            review_data=sections_data.get("review", ""),
            competitor_data=sections_data.get("competitor", ""),
        )

        html = markdown_to_html(full_md, charts_data)

        return html, agent.agent_logs

    # ============================================================
    # 内部方法
    # ============================================================

    async def _generate_summary(
        self, query: str, sections: dict[str, str], transcript: str, rag_context: str = ""
    ) -> str:
        """生成执行摘要（200字以内）"""
        combined = "\n\n".join(f"【{k}】\n{v}" for k, v in sections.items())
        rag_block = f"\n\nRAG知识库补充材料：\n{rag_context}" if rag_context else ""
        messages = [
            {
                "role": "system",
                "content": "你是一位电商分析报告撰写专家。请基于多个Agent的分析结果和RAG知识库材料，撰写200字以内的执行摘要。",
            },
            {
                "role": "user",
                "content": f"分析主题：{query}\n\n各Agent分析结果：\n{combined}\n\n论坛讨论要点：\n{transcript}{rag_block}",
            },
        ]
        return await self._llm.chat(messages)

    async def _generate_recommendations(
        self, query: str, sections: dict[str, str], transcript: str, rag_context: str = ""
    ) -> str:
        """生成策略建议（3-5条）"""
        combined = "\n\n".join(f"【{k}】\n{v}" for k, v in sections.items())
        rag_block = f"\n\nRAG知识库补充材料：\n{rag_context}" if rag_context else ""
        messages = [
            {
                "role": "system",
                "content": "你是一位电商策略顾问。请给出3-5条可执行的策略建议，每条包含具体行动项。",
            },
            {
                "role": "user",
                "content": f"分析主题：{query}\n\n分析结果：\n{combined}\n\n讨论要点：\n{transcript}{rag_block}",
            },
        ]
        return await self._llm.chat(messages)

    @staticmethod
    def _extract_sections(outputs: list[AgentOutput]) -> dict[str, str]:
        """从 Agent 输出中提取各维度分析内容"""
        role_map = {
            AgentRole.TREND: "trend",
            AgentRole.REVIEW: "review",
            AgentRole.COMPETITOR: "competitor",
        }
        sections: dict[str, str] = {}
        for out in outputs:
            if out.succeeded:
                key = role_map.get(out.role, out.agent_name)
                sections[key] = out.summary
        return sections

    @staticmethod
    def _load_template() -> str:
        """加载报告 Markdown 模板"""
        path = _TEMPLATE_DIR / "product_analysis.md"
        return path.read_text(encoding="utf-8")
