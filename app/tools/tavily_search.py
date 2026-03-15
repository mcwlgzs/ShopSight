"""Tavily 搜索工具集。

专为 AI Agent 设计的舆情搜索工具集，参考 BettaFish 实现。
支持多种搜索场景：
- 基础新闻搜索
- 深度新闻分析
- 24小时内最新动态
- 一周内新闻回顾
- 按日期范围搜索
"""

from __future__ import annotations

import os
import logging
from dataclasses import dataclass, field
from typing import Any

from app.utils.retry import with_retry

logger = logging.getLogger(__name__)

try:
    from tavily import TavilyClient

    HAS_TAVILY = True
except ImportError:
    HAS_TAVILY = False
    logger.warning("Tavily 未安装，将使用 fallback 搜索")


@dataclass
class SearchResult:
    """搜索结果数据类。"""
    title: str
    url: str
    content: str
    score: float | None = None
    raw_content: str | None = None
    published_date: str | None = None


@dataclass
class TavilyResponse:
    """Tavily API 响应封装。"""
    query: str
    answer: str | None = None
    results: list[SearchResult] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)
    response_time: float | None = None


class TavilySearchAgency:
    """Tavily 搜索工具集。

    每个方法都是独立的 Agent 工具。
    """

    def __init__(self, api_key: str | None = None):
        """初始化搜索客户端。"""
        if not HAS_TAVILY:
            raise ImportError("Tavily 未安装，请运行: pip install tavily-python")

        if api_key is None:
            api_key = os.getenv("TAVILY_API_KEY")

        if not api_key:
            raise ValueError("Tavily API Key 未设置！请设置 TAVILY_API_KEY 环境变量")

        self._client = TavilyClient(api_key=api_key)

    def _search(self, **kwargs) -> TavilyResponse:
        """通用搜索执行器。"""
        kwargs.setdefault("topic", "general")

        try:
            response = self._client.search(**kwargs)

            results = [
                SearchResult(
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    content=item.get("content", ""),
                    score=item.get("score"),
                    raw_content=item.get("raw_content"),
                    published_date=item.get("published_date"),
                )
                for item in response.get("results", [])
            ]

            return TavilyResponse(
                query=response.get("query", ""),
                answer=response.get("answer"),
                results=results,
                images=response.get("images", []),
                response_time=response.get("response_time"),
            )
        except Exception as e:
            logger.error(f"Tavily 搜索失败: {e}")
            raise

    # ================== Agent 工具 ==================

    def basic_search(self, query: str, max_results: int = 7) -> TavilyResponse:
        """【工具】基础搜索 - 快速、标准搜索。

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果
        """
        logger.info(f"[Tavily] 基础搜索: {query}")
        return self._search(
            query=query,
            max_results=max_results,
            search_depth="basic",
            include_answer=False,
        )

    def deep_search(self, query: str) -> TavilyResponse:
        """【工具】深度搜索 - 最全面的搜索分析。

        返回 AI 生成的详细摘要和最多 20 条结果。

        Args:
            query: 搜索关键词

        Returns:
            搜索结果
        """
        logger.info(f"[Tavily] 深度搜索: {query}")
        return self._search(
            query=query,
            search_depth="advanced",
            max_results=20,
            include_answer="advanced",
        )

    def search_latest(self, query: str, max_results: int = 10) -> TavilyResponse:
        """【工具】最新动态 - 24小时内新闻。

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果
        """
        logger.info(f"[Tavily] 最新动态: {query}")
        return self._search(
            query=query,
            time_range="d",
            max_results=max_results,
        )

    def search_last_week(self, query: str, max_results: int = 10) -> TavilyResponse:
        """【工具】本周新闻 - 过去一周的主要报道。

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果
        """
        logger.info(f"[Tavily] 本周新闻: {query}")
        return self._search(
            query=query,
            time_range="w",
            max_results=max_results,
        )

    def search_by_date(
        self,
        query: str,
        start_date: str,
        end_date: str,
        max_results: int = 15,
    ) -> TavilyResponse:
        """【工具】按日期搜索 - 指定历史时间段。

        Args:
            query: 搜索关键词
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            max_results: 最大结果数

        Returns:
            搜索结果
        """
        logger.info(f"[Tavily] 日期范围: {query} ({start_date} ~ {end_date})")
        return self._search(
            query=query,
            start_date=start_date,
            end_date=end_date,
            max_results=max_results,
        )

    def search_with_images(self, query: str, max_results: int = 5) -> TavilyResponse:
        """【工具】图片搜索 - 查找相关图片。

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果（含图片）
        """
        logger.info(f"[Tavily] 图片搜索: {query}")
        return self._search(
            query=query,
            include_images=True,
            include_image_descriptions=True,
            max_results=max_results,
        )


# ================== 便捷函数 ==================


def get_search_client() -> TavilySearchAgency | None:
    """获取搜索客户端实例。"""
    try:
        return TavilySearchAgency()
    except Exception as e:
        logger.warning(f"无法创建 Tavily 客户端: {e}")
        return None


def format_search_results(response: TavilyResponse) -> str:
    """格式化搜索结果为文本。"""
    if not response.results:
        return "未找到相关结果"

    lines = [f"搜索: {response.query}"]

    if response.answer:
        lines.append(f"\nAI 摘要: {response.answer[:300]}...")

    lines.append(f"\n找到 {len(response.results)} 条结果:")
    for i, r in enumerate(response.results[:5], 1):
        lines.append(f"{i}. {r.title}")
        lines.append(f"   {r.url}")
        if r.published_date:
            lines.append(f"   发布于: {r.published_date}")
        lines.append(f"   {r.content[:150]}...")
        lines.append("")

    return "\n".join(lines)
