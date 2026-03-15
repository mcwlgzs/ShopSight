"""Agent 反思机制增强模块。

参考 BettaFish 的反思机制，增强 Agent 的自我审视能力：
- 多轮反思迭代
- 搜索查询优化
- 反思状态追踪
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class ReflectionResult:
    """反思结果。"""
    content: str
    refined_query: str | None = None
    needs_more_search: bool = False
    search_query: str | None = None
    reasoning: str = ""
    iterations: int = 0


@dataclass
class ReflectionConfig:
    """反思配置。"""
    max_iterations: int = 3
    min_content_length: int = 100
    enable_query_refinement: bool = True
    enable_search: bool = False


class ReflectionEngine:
    """Agent 反思引擎。

    提供多轮反思能力，支持：
    - 内容质量审查
    - 搜索查询优化
    - 知识缺口识别
    """

    SYSTEM_PROMPT = """你是一位专业的舆情分析专家。你的任务是审查现有分析内容，识别遗漏和不足，并提出改进建议。

请从以下角度审查：
1. **数据完整性**：是否覆盖了关键数据点？是否有重要维度缺失？
2. **逻辑一致性**：论据是否支持结论？是否有逻辑矛盾？
3. **视角多样性**：是否考虑了不同立场？是否遗漏了重要视角？
4. **时效性**：数据是否最新？是否需要更新？

输出格式要求：
- 如果内容质量良好，直接返回原内容
- 如果需要改进，指出具体问题并给出修正后的内容
- 如果需要更多搜索，提出搜索建议"""

    def __init__(
        self,
        llm_client: LLMClient,
        config: ReflectionConfig | None = None,
    ) -> None:
        self._llm = llm_client
        self._config = config or ReflectionConfig()

    async def reflect(
        self,
        content: str,
        query: str = "",
        context: str = "",
    ) -> ReflectionResult:
        """执行多轮反思。

        Args:
            content: 待审查的内容
            query: 原始查询
            context: 额外上下文

        Returns:
            反思结果
        """
        if len(content) < self._config.min_content_length:
            return ReflectionResult(content=content, iterations=0)

        current_content = content
        iterations = 0

        for i in range(self._config.max_iterations):
            iterations = i + 1
            logger.info(f"[ReflectionEngine] 第 {iterations}/{self._config.max_iterations} 轮反思")

            # 构建 prompt
            prompt = self._build_prompt(current_content, query, context)

            # 调用 LLM
            try:
                response = await self._llm.chat([
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ])
            except Exception as e:
                logger.warning(f"[ReflectionEngine] LLM 调用失败: {e}")
                break

            # 解析响应
            parsed = self._parse_response(response, current_content)

            if not parsed["needs_improvement"]:
                # 内容质量良好，结束反思
                logger.info(f"[ReflectionEngine] 第 {iterations} 轮：内容质量良好")
                break

            # 应用改进
            current_content = parsed.get("improved_content", current_content)
            logger.info(f"[ReflectionEngine] 第 {iterations} 轮：已应用改进")

        return ReflectionResult(
            content=current_content,
            iterations=iterations,
        )

    def _build_prompt(
        self,
        content: str,
        query: str,
        context: str,
    ) -> str:
        """构建反思 prompt。"""
        prompt = f"""原始查询：{query}

当前分析内容：
---
{content[:3000]}
---

"""

        if context:
            prompt += f"""额外上下文：
{context}

"""

        prompt += """请审查以上内容并返回 JSON 格式结果：
{
    "needs_improvement": true/false,
    "issues": ["问题1", "问题2"],
    "improved_content": "改进后的内容（如果 needs_improvement 为 true）",
    "search_suggestion": "需要的搜索建议（可选）"
}"""

        return prompt

    def _parse_response(
        self,
        response: str,
        fallback: str,
    ) -> dict:
        """解析 LLM 响应。"""
        import json

        try:
            # 尝试提取 JSON
            import re
            match = re.search(r'\{[\s\S]*\}', response)
            if match:
                return json.loads(match.group())
        except Exception:
            pass

        # 简单解析
        needs_improvement = "需要改进" in response or "有问题" in response
        return {
            "needs_improvement": needs_improvement,
            "improved_content": response if needs_improvement else fallback,
        }


# ================== 简单版（保持原有接口兼容）=


async def simple_reflect(
    llm: LLMClient,
    content: str,
    system_prompt: str = "",
) -> str:
    """简单版反思（保持原有接口兼容）。

    Args:
        llm: LLM 客户端
        content: 待审查内容
        system_prompt: 系统提示

    Returns:
        反思后的内容
    """
    if len(content) < 100:
        return content

    prompt = f"""请审视以下分析内容，检查是否有逻辑漏洞、数据矛盾或遗漏的重要视角。

如有问题请修正并补充，如无问题请原样返回：

{content}"""

    try:
        return await llm.chat([
            {"role": "system", "content": system_prompt or "你是一位专业的舆情分析专家。"},
            {"role": "user", "content": prompt},
        ])
    except Exception as e:
        logger.warning(f"反思失败: {e}")
        return content
