"""自动报告摘要模块。

根据完整报告内容，一句话生成摘要。
功能：
- 提取关键信息
- 生成一句话概括
- 支持多种摘要风格
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import Enum

from app.config import get_settings

logger = logging.getLogger(__name__)


class SummaryStyle(Enum):
    """摘要风格。"""
    CONCISE = "concise"      # 简洁版
    DETAILED = "detailed"   # 详细版
    PROFESSIONAL = "professional"  # 专业版


@dataclass
class SummaryResult:
    """摘要结果。"""
    summary: str
    keywords: list[str]
    insights: list[str]
    style: SummaryStyle


class ReportSummarizer:
    """自动报告摘要生成器。

    工作流程：
    1. 解析报告内容
    2. 提取关键数据点
    3. 生成一句话摘要
    4. 提取关键词和洞察
    """

    def __init__(self) -> None:
        self._settings = get_settings()

    async def summarize(
        self,
        report_html: str,
        query: str = "",
        style: SummaryStyle = SummaryStyle.CONCISE,
    ) -> SummaryResult:
        """生成报告摘要。

        Args:
            report_html: HTML 格式的报告
            query: 原始查询
            style: 摘要风格

        Returns:
            摘要结果
        """
        # 提取纯文本
        text = self._extract_text(report_html)

        # 提取关键信息
        keywords = self._extract_keywords(text, query)
        insights = self._extract_insights(text)

        # 生成一句话摘要
        summary = await self._generate_summary(text, query, style)

        return SummaryResult(
            summary=summary,
            keywords=keywords,
            insights=insights,
            style=style,
        )

    def _extract_text(self, html: str) -> str:
        """从 HTML 提取纯文本。"""
        # 移除 HTML 标签
        text = re.sub(r'<[^>]+>', ' ', html)
        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _extract_keywords(self, text: str, query: str) -> list[str]:
        """提取关键词。"""
        # 从查询中提取
        query_keywords = query.split()[:3]

        # 从文本中提取高频词（简化版）
        # 实际生产中应使用 TF-IDF 或 TextRank

        # 常见品类词
        categories = [
            "手机", "电脑", "耳机", "平板", "电视", "冰箱", "空调",
            "扫地机器人", "空气净化器", "智能手表", "蓝牙耳机"
        ]

        found = []
        for cat in categories:
            if cat in text:
                found.append(cat)

        # 合并并去重
        all_keywords = list(set(query_keywords + found))[:5]
        return all_keywords

    def _extract_insights(self, text: str) -> list[str]:
        """提取关键洞察。"""
        insights = []

        # 提取数据（简化版）
        # 增长率
        growth_matches = re.findall(r'(\d+(?:\.\d+)?%)\s*(?:增长|上升|同比|YoY)', text)
        if growth_matches:
            insights.append(f"增长率数据: {', '.join(growth_matches[:3])}")

        # 市场份额
        share_matches = re.findall(r'(\d+(?:\.\d+)?%)\s*(?:份额|占比)', text)
        if share_matches:
            insights.append(f"市场份额: {', '.join(share_matches[:3])}")

        # 排名
        rank_matches = re.findall(r'排名\s*第\s*(\d+)', text)
        if rank_matches:
            insights.append(f"排名信息: {'/'.join(rank_matches[:3])}")

        return insights[:5]

    async def _generate_summary(
        self,
        text: str,
        query: str,
        style: SummaryStyle,
    ) -> str:
        """生成一句话摘要。"""
        # 方法1: 使用 LLM 生成（如配置了 LLM）
        if not self._settings.demo_mode and self._settings.llm_api_key:
            return await self._generate_with_llm(text, query, style)

        # 方法2: 基于规则生成
        return self._generate_rule_based(text, query, style)

    async def _generate_with_llm(
        self,
        text: str,
        query: str,
        style: SummaryStyle,
    ) -> str:
        """使用 LLM 生成摘要。"""
        from app.llm.client import LLMClient

        style_prompts = {
            SummaryStyle.CONCISE: "用一句话简洁概括报告核心发现",
            SummaryStyle.DETAILED: "用2-3句话详细说明报告主要结论",
            SummaryStyle.PROFESSIONAL: "用专业语言概括报告关键洞察和数据",
        }

        prompt = f"""根据以下电商分析报告内容，{style_prompts[style]}

报告主题：{query}
报告内容摘要：{text[:2000]}

请直接输出摘要，不要其他内容："""

        try:
            llm = LLMClient(
                self._settings.llm_api_key,
                self._settings.llm_base_url,
                self._settings.llm_model,
            )
            result = await llm.chat([
                {"role": "system", "content": "你是一个专业的电商数据分析师，擅长用简洁准确的语言概括报告要点。"},
                {"role": "user", "content": prompt}
            ])
            return result.strip()
        except Exception as e:
            logger.warning("LLM 摘要生成失败: %s", e)
            return self._generate_rule_based(text, query, style)

    def _generate_rule_based(
        self,
        text: str,
        query: str,
        style: SummaryStyle,
    ) -> str:
        """基于规则生成摘要。"""
        # 提取关键信息片段
        segments = []

        # 品类信息
        categories = ["手机", "电脑", "耳机", "电视", "冰箱", "空调", "扫地机器人"]
        for cat in categories:
            if cat in text:
                segments.append(cat)
                break

        # 趋势信息
        if any(kw in text for kw in ["增长", "上升", "上涨", "同比增长"]):
            segments.append("呈增长趋势")
        elif any(kw in text for kw in ["下降", "下跌", "下滑"]):
            segments.append("呈下降趋势")

        # 平台信息
        platforms = ["天猫", "京东", "拼多多", "抖音"]
        for p in platforms:
            if p in text:
                segments.append(f"{p}表现突出")
                break

        # 生成摘要
        if not segments:
            return f"关于{query or '该品类'}的分析报告"

        if style == SummaryStyle.CONCISE:
            return f"{'、'.join(segments[:2])}"
        elif style == SummaryStyle.DETAILED:
            return f"{'，'.join(segments[:2])}，整体市场{'机遇与挑战并存' if '下降' not in ''.join(segments) else '面临一定压力'}。"
        else:
            return f"基于电商数据分析，{segments[0]}{'，'.join(segments[1:])}。"


# ------------------------------------------------------------------
# API 端点支持
# ------------------------------------------------------------------


async def generate_summary(
    report_html: str,
    query: str = "",
    style: str = "concise",
) -> dict:
    """生成报告摘要（API 友好格式）。"""
    style_enum = SummaryStyle(style) if style in [s.value for s in SummaryStyle] else SummaryStyle.CONCISE

    summarizer = ReportSummarizer()
    result = await summarizer.summarize(report_html, query, style_enum)

    return {
        "summary": result.summary,
        "keywords": result.keywords,
        "insights": result.insights,
        "style": result.style.value,
    }
