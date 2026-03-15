"""关键词优化器模块。

使用 LLM 将 Agent 生成的搜索词优化为更适合舆情数据库查询的关键词。
参考 BettaFish 实现。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class KeywordOptimizationResponse:
    """关键词优化响应。"""
    original_query: str
    optimized_keywords: list[str]
    reasoning: str
    success: bool
    error_message: str = ""


class KeywordOptimizer:
    """关键词优化器。

    使用 LLM 将搜索查询优化为更贴近真实舆情的关键词。
    """

    SYSTEM_PROMPT = """你是一位专业的舆情数据挖掘专家。你的任务是将用户提供的搜索查询优化为更适合在社交媒体舆情数据库中查找的关键词。

**核心原则**：
1. **贴近网民语言**：使用普通网友在社交媒体上会使用的词汇
2. **避免专业术语**：不使用"舆情"、"传播"、"倾向"、"展望"等官方词汇
3. **简洁具体**：每个关键词要非常简洁明了，便于数据库匹配
4. **情感丰富**：包含网民常用的情感表达词汇
5. **数量控制**：最少提供 5 个关键词，最多提供 15 个关键词
6. **避免重复**：不要脱离初始查询的主题

**重要提醒**：每个关键词都必须是一个不可分割的独立词条，严禁在词条内部包含空格。

**输出格式**：
请以JSON格式返回结果：
{
    "keywords": ["关键词1", "关键词2", "关键词3"],
    "reasoning": "选择这些关键词的理由"
}"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        max_keywords: int = 10,
    ) -> None:
        self._llm = llm_client
        self._max_keywords = max_keywords

    def optimize(self, query: str, context: str = "") -> KeywordOptimizationResponse:
        """优化搜索关键词。

        Args:
            query: 原始搜索查询
            context: 额外上下文信息

        Returns:
            优化后的关键词
        """
        logger.info(f"[KeywordOptimizer] 优化查询: {query}")

        user_prompt = f"""原始查询：{query}
{"额外上下文：" + context if context else ""}

请优化为更适合舆情分析的关键词，直接返回 JSON。"""

        try:
            response = self._llm.chat([
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ])

            # 解析 JSON
            parsed = json.loads(response.strip())

            keywords = parsed.get("keywords", [])[:self._max_keywords]
            reasoning = parsed.get("reasoning", "")

            # 验证关键词
            keywords = self._validate_keywords(keywords, query)

            return KeywordOptimizationResponse(
                original_query=query,
                optimized_keywords=keywords,
                reasoning=reasoning,
                success=True,
            )

        except Exception as e:
            logger.warning(f"[KeywordOptimizer] 优化失败: {e}")
            # 备用方案
            fallback = self._fallback_extraction(query)
            return KeywordOptimizationResponse(
                original_query=query,
                optimized_keywords=fallback,
                reasoning="API 调用失败，使用备用提取",
                success=True,
                error_message=str(e),
            )

    def _validate_keywords(self, keywords: list[str], original: str) -> list[str]:
        """验证和清理关键词。"""
        valid = []
        seen = set()

        for kw in keywords:
            # 跳过空关键词
            if not kw or not kw.strip():
                continue
            # 跳过太短的
            if len(kw) < 2:
                continue
            # 跳过重复
            lower_kw = kw.lower()
            if lower_kw in seen:
                continue
            seen.add(lower_kw)
            valid.append(kw)

        # 如果验证后为空，使用备用方案
        if not valid:
            return self._fallback_extraction(original)

        return valid

    def _fallback_extraction(self, query: str) -> list[str]:
        """备用关键词提取。"""
        # 简单分词 + 原查询
        words = query.replace(" ", "").split()
        keywords = [w for w in words if len(w) >= 2]

        # 确保至少返回原查询
        if not keywords:
            keywords = [query]

        return keywords[:self._max_keywords]


# ================== 便捷函数 ==================


def create_optimizer(
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> KeywordOptimizer:
    """创建关键词优化器。

    Args:
        api_key: API 密钥
        base_url: API 地址
        model: 模型名称

    Returns:
        KeywordOptimizer 实例
    """
    llm = LLMClient(api_key=api_key, base_url=base_url, model=model)
    return KeywordOptimizer(llm_client=llm)
