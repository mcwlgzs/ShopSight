"""多模型配置扩展。

支持为不同 Agent 配置不同的 LLM 提供商：
- Insight Engine: 推荐 Kimi
- Media Engine: 推荐 Gemini
- Query Engine: 推荐 DeepSeek
- Report Engine: 推荐 Gemini
- Forum Host: 推荐 Qwen
"""

from __future__ import annotations

from typing import Optional

from pydantic import Field

from app.config import Settings


class MultiModelSettings(Settings):
    """多模型配置扩展。

    为不同 Agent 配置专用的 LLM，以获得最佳效果。
    """

    # ================== Insight Engine ==================
    insight_api_key: Optional[str] = Field(
        None,
        description="Insight Engine API Key (推荐 Kimi)",
    )
    insight_base_url: str = Field(
        "https://api.moonshot.cn/v1",
        description="Insight Engine Base URL",
    )
    insight_model: str = Field(
        "kimi-k2-0711-preview",
        description="Insight Engine 模型名称",
    )

    # ================== Media Engine ==================
    media_api_key: Optional[str] = Field(
        None,
        description="Media Engine API Key (推荐 Gemini)",
    )
    media_base_url: str = Field(
        "https://generativelanguage.googleapis.com/v1beta",
        description="Media Engine Base URL",
    )
    media_model: str = Field(
        "gemini-2.0-flash-exp",
        description="Media Engine 模型名称",
    )

    # ================== Query Engine ==================
    query_api_key: Optional[str] = Field(
        None,
        description="Query Engine API Key (推荐 DeepSeek)",
    )
    query_base_url: str = Field(
        "https://api.deepseek.com",
        description="Query Engine Base URL",
    )
    query_model: str = Field(
        "deepseek-chat",
        description="Query Engine 模型名称",
    )

    # ================== Report Engine ==================
    report_api_key: Optional[str] = Field(
        None,
        description="Report Engine API Key (推荐 Gemini)",
    )
    report_base_url: str = Field(
        "https://generativelanguage.googleapis.com/v1beta",
        description="Report Engine Base URL",
    )
    report_model: str = Field(
        "gemini-2.0-flash-exp",
        description="Report Engine 模型名称",
    )

    # ================== Forum Host ==================
    forum_api_key: Optional[str] = Field(
        None,
        description="Forum Host API Key (推荐 Qwen)",
    )
    forum_base_url: str = Field(
        "https://api.qwen.com",
        description="Forum Host Base URL",
    )
    forum_model: str = Field(
        "qwen-plus",
        description="Forum Host 模型名称",
    )

    # ================== Keyword Optimizer ==================
    keyword_api_key: Optional[str] = Field(
        None,
        description="Keyword Optimizer API Key (推荐 Qwen)",
    )
    keyword_base_url: str = Field(
        "https://api.qwen.com",
        description="Keyword Optimizer Base URL",
    )
    keyword_model: str = Field(
        "qwen-plus",
        description="Keyword Optimizer 模型名称",
    )
