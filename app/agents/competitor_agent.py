"""ShopSight 竞品分析智能体模块。

本模块实现 CompetitorAgent，负责分析目标品类的竞争格局、头部玩家、
定价策略、渠道布局及差异化机会。使用 WebSearchTool 获取竞品数据，
结合 RAG 知识库进行多轮深度分析，输出结构化的竞品对比与市场洞察。
"""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.rag.retriever import Retriever
from app.state.models import AgentRole
from app.tools.web_search import WebSearchTool

# 竞品分析的系统提示词，定义智能体角色与输出要求
SYSTEM_PROMPT = """\
你是一位资深电商竞品分析师。你的职责是：
1. 梳理目标品类的竞争格局（市场集中度、头部玩家）
2. 分析主要竞品的定价策略、核心卖点、渠道布局
3. 识别竞品的优劣势，找出市场空白和差异化机会
4. 评估新品牌进入该市场的可行性和建议切入策略

请用表格或结构化格式呈现竞品对比信息。\
"""


class CompetitorAgent(BaseAgent):
    """竞品分析智能体。

    专注于竞争格局、头部玩家、定价策略、渠道布局及差异化机会的识别，
    使用竞品类网络搜索工具获取数据。
    """

    name = "CompetitorAgent"
    role = AgentRole.COMPETITOR
    system_prompt = SYSTEM_PROMPT

    def __init__(self, llm_client, retriever: Retriever | None = None) -> None:
        """初始化竞品智能体，绑定竞品类 WebSearchTool。"""
        tools = [WebSearchTool(search_type="competitor")]
        super().__init__(llm_client, tools, retriever=retriever)

    async def search(self, query: str) -> str:
        """初始竞品搜索：联网获取竞品分析、品牌排名与市场份额数据，并摄入 RAG。"""
        web_data = await self._call_tool("web_search", query=f"{query} 竞品分析 品牌排名 市场份额")
        self._ingest(web_data, source="web/competitor")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"请分析以下商品/品类的竞争格局：{query}\n\n"
                    f"联网搜索竞品数据：\n{web_data}\n\n"
                    f"请从市场集中度、头部玩家、定价策略、渠道分布四个维度进行竞品分析。"
                ),
            },
        ]
        return await self._llm.chat(messages)

    async def deep_research(self, query: str, guidance: str) -> str:
        """深度竞品研究：结合主持人引导、RAG 检索与网络补充数据。"""
        web_data = await self._call_tool("web_search", query=f"{query} 竞争对手 差异化 市场空白")
        rag_context = self._rag_retrieve(f"{query} 竞品格局 品牌 定价 渠道")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"针对「{query}」的深入竞品分析。\n\n"
                    f"主持人引导方向：\n{guidance}\n\n"
                    f"联网搜索补充数据：\n{web_data}\n\n"
                    f"知识库已有分析（RAG检索）：\n{rag_context}\n\n"
                    f"请根据主持人引导和已有知识，补充之前遗漏的竞品信息，避免重复已有内容。"
                ),
            },
        ]
        return await self._llm.chat(messages)
