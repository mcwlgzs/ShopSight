"""Agent 自动工具选择器。

根据任务类型和查询内容，动态选择最合适的工具链。
支持：
- 任务类型分类（趋势分析/竞品分析/评论分析）
- 工具能力匹配
- 动态工具组合
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


class TaskType(Enum):
    """任务类型枚举。"""
    TREND = "trend"           # 市场趋势分析
    COMPETITOR = "competitor" # 竞品分析
    REVIEW = "review"         # 评论分析
    GENERAL = "general"       # 通用查询
    FORUM = "forum"           # 论坛讨论


@dataclass
class ToolSelection:
    """工具选择结果。"""
    task_type: TaskType
    selected_tools: list[str]
    reasoning: str
    priority_boost: dict[str, float] = field(default_factory=dict)


class ToolSelector:
    """Agent 工具自动选择器。

    工作流程：
    1. 分析查询内容，识别任务类型
    2. 根据任务类型匹配工具能力
    3. 返回最优工具组合
    """

    # 任务类型关键词映射
    TASK_KEYWORDS = {
        TaskType.TREND: [
            "趋势", "增长", "市场", "行业", "预测", "未来",
            "growth", "trend", "market", "forecast", "增长", "增速"
        ],
        TaskType.COMPETITOR: [
            "竞品", "竞争", "对比", "差异", "优势", "劣势",
            "competitor", "compare", "vs", "versus", "对标", "替代"
        ],
        TaskType.REVIEW: [
            "评论", "口碑", "评价", "用户反馈", "体验",
            "review", "feedback", "rating", " sentiment", "差评", "好评"
        ],
        TaskType.FORUM: [
            "讨论", "论坛", "问答", "观点", "热议",
            "forum", "discussion", "debate", "opinion"
        ],
    }

    # 任务类型对应的工具优先级
    TOOL_PRIORITY = {
        TaskType.TREND: {
            "web_search": 1.0,
            "rag_search": 0.8,
            "market_search": 0.9,
        },
        TaskType.COMPETITOR: {
            "web_search": 1.0,
            "rag_search": 0.9,
            "market_search": 0.7,
            "forum_reader": 0.6,
        },
        TaskType.REVIEW: {
            "review_search": 1.0,
            "web_search": 0.7,
            "rag_search": 0.8,
        },
        TaskType.FORUM: {
            "forum_reader": 1.0,
            "web_search": 0.5,
        },
        TaskType.GENERAL: {
            "web_search": 1.0,
            "rag_search": 0.6,
        },
    }

    def __init__(self, available_tools: dict[str, BaseTool]) -> None:
        self._tools = available_tools

    def classify_task(self, query: str) -> TaskType:
        """根据查询内容分类任务类型。

        Args:
            query: 用户查询

        Returns:
            任务类型
        """
        query_lower = query.lower()

        # 匹配关键词
        scores = {}
        for task_type, keywords in self.TASK_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw.lower() in query_lower)
            if score > 0:
                scores[task_type] = score

        if not scores:
            return TaskType.GENERAL

        # 返回最高分类型
        return max(scores, key=scores.get)

    def select_tools(
        self,
        query: str,
        task_type: TaskType | None = None,
        max_tools: int = 3,
    ) -> ToolSelection:
        """选择最优工具组合。

        Args:
            query: 用户查询
            task_type: 指定任务类型（可选，自动检测）
            max_tools: 最大工具数量

        Returns:
            工具选择结果
        """
        # 自动检测任务类型
        if task_type is None:
            task_type = self.classify_task(query)

        # 获取该任务类型的工具优先级
        priorities = self.TOOL_PRIORITY.get(task_type, self.TOOL_PRIORITY[TaskType.GENERAL])

        # 过滤可用工具
        available_priorities = {
            tool: prio for tool, prio in priorities.items()
            if tool in self._tools
        }

        if not available_priorities:
            # 没有匹配的工具，返回所有可用工具
            selected = list(self._tools.keys())[:max_tools]
            return ToolSelection(
                task_type=task_type,
                selected_tools=selected,
                reasoning="无可用专用工具，使用通用工具",
            )

        # 按优先级排序
        sorted_tools = sorted(
            available_priorities.items(),
            key=lambda x: x[1],
            reverse=True
        )

        selected = [tool for tool, _ in sorted_tools[:max_tools]]

        # 生成推理说明
        reasoning = self._build_reasoning(task_type, selected, query)

        return ToolSelection(
            task_type=task_type,
            selected_tools=selected,
            reasoning=reasoning,
            priority_boost=dict(sorted_tools),
        )

    def _build_reasoning(self, task_type: TaskType, tools: list[str], query: str) -> str:
        """构建工具选择推理。"""
        tool_names = {
            "web_search": "网络搜索",
            "rag_search": "知识库检索",
            "market_search": "市场数据搜索",
            "review_search": "评论搜索",
            "forum_reader": "论坛讨论",
        }

        selected_names = [tool_names.get(t, t) for t in tools]
        return f"任务类型【{task_type.value}】，选择工具：{', '.join(selected_names)}"

    def get_tool_chain(
        self,
        query: str,
        context: dict[str, Any] | None = None,
    ) -> list[BaseTool]:
        """获取完整工具链（按执行顺序）。

        Args:
            query: 用户查询
            context: 额外上下文信息

        Returns:
            按顺序排列的工具列表
        """
        # 选择工具
        selection = self.select_tools(query)

        # 获取工具实例
        tools = []
        for tool_name in selection.selected_tools:
            tool = self._tools.get(tool_name)
            if tool:
                tools.append(tool)

        logger.info(f"[ToolSelector] {selection.reasoning}")

        return tools


# ------------------------------------------------------------------
# 集成到 Agent
# ------------------------------------------------------------------


def create_dynamic_tools(agent_name: str, all_tools: dict[str, BaseTool]) -> list[BaseTool]:
    """为指定 Agent 创建动态工具链。

    Args:
        agent_name: Agent 名称
        all_tools: 所有可用工具

    Returns:
        动态工具列表
    """
    selector = ToolSelector(all_tools)

    # Agent 特定的任务类型映射
    agent_task_map = {
        "TrendAgent": TaskType.TREND,
        "ReviewAgent": TaskType.REVIEW,
        "CompetitorAgent": TaskType.COMPETITOR,
        "ForumHost": TaskType.FORUM,
    }

    task_type = agent_task_map.get(agent_name, TaskType.GENERAL)

    # 选择工具（Agent 配置的优先级）
    selection = selector.select_tools(
        query="",  # 使用 Agent 名称作为默认
        task_type=task_type,
    )

    return [all_tools[t] for t in selection.selected_tools if t in all_tools]


# ============================================================
# 查询扩展功能
# ============================================================

async def expand_search_queries(
    query: str,
    max_variants: int = 5,
    demo_mode: bool = False,
) -> dict[str, list[str]]:
    """扩展搜索查询为多个相关变体。

    Args:
        query: 原始查询
        max_variants: 最大变体数量
        demo_mode: 是否使用模拟

    Returns:
        包含 variants 和 keywords 的字典
    """
    if demo_mode or not query:
        return {"variants": [query], "keywords": []}

    try:
        from app.llm.client import LLMClient
        from app.config import get_settings

        settings = get_settings()
        llm = LLMClient(settings.llm_api_key, settings.llm_base_url, settings.llm_model)

        prompt = f"""请为以下电商搜索查询生成 {max_variants} 个相关变体，以提升搜索召回率。

原始查询: {query}

要求：
1. 变体应覆盖不同的搜索意图和表达方式
2. 可以添加相关关键词、同义词、常见表达
3. 保持变体的多样性

请按以下格式输出：
VARIANTS: 变体1 | 变体2 | 变体3 | ...
KEYWORDS: 关键词1, 关键词2, ..."""

        result = await llm.chat(
            [{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=500,
        )

        variants = [query]
        keywords = []

        # 解析结果
        for line in result.split("\n"):
            if line.startswith("VARIANTS:"):
                parts = line.replace("VARIANTS:", "").strip()
                variants = [v.strip() for v in parts.split("|") if v.strip()][:max_variants]
            elif line.startswith("KEYWORDS:"):
                keywords = [k.strip() for k in line.replace("KEYWORDS:", "").split(",") if k.strip()]

        return {"variants": variants or [query], "keywords": keywords}

    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"查询扩展失败: {e}")
        return {"variants": [query], "keywords": []}
