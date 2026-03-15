"""ShopSight 分析智能体基类模块。

本模块定义了所有电商分析智能体（趋势、评论、竞品等）的抽象基类 BaseAgent。
采用 RAG 增强的生命周期：先进行网络搜索，将结果摄入 RAG 知识库，再发布到论坛；
随后进行多轮深度研究（RAG 检索 + 网络搜索）、自我反思与论坛发布。
设计意图是统一各领域智能体的执行流程，支持工具调用与知识库检索的协同。
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from app.forum.engine import ForumEngine
from app.rag.retriever import Retriever
from app.state.models import AgentOutput, AgentRole
from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """所有分析智能体的抽象基类。

    实现 RAG 增强的生命周期：
      搜索（网络）→ 摄入 RAG → 发布到论坛 →
      [深度研究（RAG 检索 + 网络）+ 反思 + 发布] × N 轮
    """

    name: str
    role: AgentRole
    system_prompt: str

    def __init__(
        self,
        llm_client,
        tools: list[BaseTool] | None = None,
        retriever: Retriever | None = None,
    ) -> None:
        """初始化智能体。

        Args:
            llm_client: 大语言模型客户端，用于对话与反思
            tools: 可选工具列表（如网络搜索）
            retriever: 可选 RAG 检索器，用于知识库检索与摄入
        """
        self._llm = llm_client
        self._tools = tools or []
        self._retriever = retriever
        self._sections: list[str] = []

    def reset(self) -> None:
        """重置状态，避免跨任务数据污染。"""
        self._sections.clear()

    async def run(self, query: str, forum: ForumEngine, max_rounds: int = 2) -> AgentOutput:
        """执行完整的分析流程（向后兼容入口）。"""
        self.reset()
        try:
            logger.info("[%s] Starting initial search for: %s", self.name, query)
            initial = await self.search(query)
            self._ingest(initial, source=f"{self.name}/search")
            self._sections.append(initial)
            await forum.post(self.name, initial)

            for round_num in range(max_rounds):
                guidance = await forum.read_guidance()
                logger.info("[%s] Round %d deep research (RAG docs: %d)", self.name, round_num, self._rag_count())
                result = await self.deep_research(query, guidance)
                self._ingest(result, source=f"{self.name}/round{round_num}")
                result = await self.reflect(result)
                self._sections.append(result)
                await forum.post(self.name, result)

            return self._compile_output()

        except Exception as e:
            logger.error("[%s] Failed: %s", self.name, e, exc_info=True)
            return AgentOutput(
                agent_name=self.name,
                role=self.role,
                summary="",
                error=str(e),
            )

    # ------ 编排器可单独调用的子步骤 ------

    async def run_search(self, query: str, forum: ForumEngine) -> str:
        """仅执行初始搜索并发布到论坛，由编排器在第一阶段调用。"""
        self.reset()
        initial = await self.search(query)
        self._ingest(initial, source=f"{self.name}/search")
        self._sections.append(initial)
        await forum.post(self.name, initial)
        return initial

    async def run_deep_round(self, query: str, forum: ForumEngine, round_num: int) -> str:
        """执行一轮深度研究（读取主持人引导 → 检索 → 反思 → 发布）。"""
        guidance = await forum.read_guidance()
        logger.info("[%s] Round %d deep research (RAG docs: %d)", self.name, round_num, self._rag_count())
        result = await self.deep_research(query, guidance)
        self._ingest(result, source=f"{self.name}/round{round_num}")
        result = await self.reflect(result)
        self._sections.append(result)
        await forum.post(self.name, result)
        return result

    @abstractmethod
    async def search(self, query: str) -> str:
        """初始广度搜索。子类必须实现，用于获取第一轮分析数据。"""
        ...

    @abstractmethod
    async def deep_research(self, query: str, guidance: str) -> str:
        """基于论坛主持人引导的深度研究。子类必须实现，结合 RAG 与网络数据。"""
        ...

    async def reflect(self, content: str) -> str:
        """自我反思以提升质量。短内容直接跳过，避免无效 LLM 调用。"""
        if len(content) < 100:
            return content
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"请审视以下分析内容，检查是否有逻辑漏洞、数据矛盾或遗漏的重要视角。"
                    f"如有问题请修正并补充，如无问题请原样返回：\n\n{content}"
                ),
            },
        ]
        try:
            return await self._llm.chat(messages)
        except Exception as e:
            logger.warning("[%s] reflect failed: %s, using original", self.name, e)
            return content

    async def _call_tool(self, tool_name: str, **kwargs) -> str:
        for tool in self._tools:
            if tool.name == tool_name:
                return await tool.execute(**kwargs)
        return f"工具 {tool_name} 未找到"

    def _ingest(self, text: str, source: str = "") -> None:
        """Ingest text into the shared RAG retriever."""
        if self._retriever and text:
            n = self._retriever.ingest(text, source=source)
            logger.debug("[%s] Ingested %d chunks into RAG", self.name, n)

    def _rag_retrieve(self, query: str, top_k: int = 5) -> str:
        """Retrieve relevant context from RAG store."""
        if not self._retriever or self._retriever.doc_count == 0:
            return ""
        return self._retriever.search_text(query, top_k=top_k)

    def _rag_count(self) -> int:
        return self._retriever.doc_count if self._retriever else 0

    def _compile_output(self) -> AgentOutput:
        combined = "\n\n".join(self._sections)
        return AgentOutput(
            agent_name=self.name,
            role=self.role,
            summary=combined,
            raw_sections=list(self._sections),
        )
