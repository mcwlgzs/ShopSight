"""Agent 工厂模块。

根据任务类型创建合适的 Agent 实例，支持：
- 多模型配置（不同 Agent 使用不同 LLM）
- 动态工具链选择
- Agent 生命周期管理
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.agents.base import BaseAgent
from app.agents.competitor_agent import CompetitorAgent
from app.agents.review_agent import ReviewAgent
from app.agents.trend_agent import TrendAgent
from app.config import get_settings
from app.llm.client import LLMClient
from app.rag.retriever import Retriever
from app.state.models import AgentRole

logger = logging.getLogger(__name__)


@dataclass
class AgentConfig:
    """Agent 配置。"""
    role: AgentRole
    name: str
    system_prompt: str
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    tools: list[Any] | None = None


class AgentFactory:
    """Agent 工厂类。

    负责创建和管理 Agent 实例，支持多模型配置。
    """

    def __init__(self, retriever: Retriever | None = None) -> None:
        self._retriever = retriever
        self._settings = get_settings()

    def create_agent(
        self,
        role: AgentRole,
        llm_client: LLMClient | None = None,
    ) -> BaseAgent:
        """根据角色创建 Agent。

        Args:
            role: Agent 角色
            llm_client: LLM 客户端（可选）

        Returns:
            Agent 实例
        """
        # 使用提供的 LLM 或创建默认
        if llm_client is None:
            llm_client = LLMClient(
                api_key=self._settings.llm_api_key,
                base_url=self._settings.llm_base_url,
                model=self._settings.llm_model,
            )

        # 根据角色创建不同 Agent
        if role == AgentRole.TREND:
            return TrendAgent(
                llm_client=llm_client,
                retriever=self._retriever,
            )
        elif role == AgentRole.REVIEW:
            return ReviewAgent(
                llm_client=llm_client,
                retriever=self._retriever,
            )
        elif role == AgentRole.COMPETITOR:
            return CompetitorAgent(
                llm_client=llm_client,
                retriever=self._retriever,
            )
        else:
            raise ValueError(f"Unknown agent role: {role}")

    def create_all_agents(
        self,
        llm_clients: dict[str, LLMClient] | None = None,
    ) -> list[BaseAgent]:
        """创建所有类型的 Agent。

        Args:
            llm_clients: 可选的 LLM 客户端字典

        Returns:
            Agent 列表
        """
        agents = []

        # Trend Agent
        trend_llm = llm_clients.get("trend") if llm_clients else None
        agents.append(self.create_agent(AgentRole.TREND, trend_llm))

        # Review Agent
        review_llm = llm_clients.get("review") if llm_clients else None
        agents.append(self.create_agent(AgentRole.REVIEW, review_llm))

        # Competitor Agent
        comp_llm = llm_clients.get("competitor") if llm_clients else None
        agents.append(self.create_agent(AgentRole.COMPETITOR, comp_llm))

        return agents

    def create_agent_with_config(self, config: AgentConfig) -> BaseAgent:
        """使用自定义配置创建 Agent。

        Args:
            config: Agent 配置

        Returns:
            Agent 实例
        """
        # 创建 LLM 客户端
        llm_client = LLMClient(
            api_key=config.llm_api_key or self._settings.llm_api_key,
            base_url=config.llm_base_url or self._settings.llm_base_url,
            model=config.llm_model or self._settings.llm_model,
        )

        # 创建 Agent
        agent = self.create_agent(config.role, llm_client)
        agent.name = config.name
        agent.system_prompt = config.system_prompt

        # 设置工具
        if config.tools:
            agent._tools = config.tools

        return agent


# ------------------------------------------------------------------
# 便捷函数
# ------------------------------------------------------------------

def get_agent_factory(retriever: Retriever | None = None) -> AgentFactory:
    """获取 Agent 工厂实例。

    Args:
        retriever: RAG 检索器

    Returns:
        AgentFactory 实例
    """
    return AgentFactory(retriever)
