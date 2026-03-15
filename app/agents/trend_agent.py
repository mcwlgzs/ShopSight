"""ShopSight 市场趋势分析智能体模块。

本模块实现 TrendAgent，负责分析目标商品/品类的市场热度、价格带分布、
季节性规律及新兴趋势。使用 WebSearchTool 获取网络数据，结合 RAG 知识库
进行多轮深度分析，输出数据驱动的趋势洞察。
"""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.rag.retriever import Retriever
from app.state.models import AgentRole
from app.tools.web_search import WebSearchTool

# 趋势分析的系统提示词，定义智能体角色与输出要求
SYSTEM_PROMPT = """\
你是一位资深电商市场趋势分析师。你的职责是：
1. 分析目标商品/品类的市场热度走向和搜索趋势
2. 识别价格带分布和各价格段的竞争强度
3. 发现季节性规律和周期性波动
4. 捕捉新兴趋势和增长机会点

请基于数据给出结论，用数字说话，避免空泛描述。\
"""


class TrendAgent(BaseAgent):
    name = "TrendAgent"
    role = AgentRole.TREND
    system_prompt = SYSTEM_PROMPT

    def __init__(self, llm_client, retriever: Retriever | None = None) -> None:
        tools = [WebSearchTool(search_type="trend")]
        super().__init__(llm_client, tools, retriever=retriever)

    async def search(self, query: str) -> str:
        web_data = await self._call_tool("web_search", query=f"{query} 电商市场趋势 销售数据")
        self._ingest(web_data, source="web/trend")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"请分析以下商品/品类的市场趋势：{query}\n\n"
                    f"联网搜索数据：\n{web_data}\n\n"
                    f"请从搜索热度、价格带分布、季节性规律、新兴趋势四个维度进行分析。"
                ),
            },
        ]
        return await self._llm.chat(messages)

    async def deep_research(self, query: str, guidance: str) -> str:
        web_data = await self._call_tool("web_search", query=f"{query} 趋势 增长数据 价格")
        rag_context = self._rag_retrieve(f"{query} 市场趋势 价格带 季节性")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"针对「{query}」的深入趋势分析。\n\n"
                    f"主持人引导方向：\n{guidance}\n\n"
                    f"联网搜索补充数据：\n{web_data}\n\n"
                    f"知识库已有分析（RAG检索）：\n{rag_context}\n\n"
                    f"请根据主持人引导和已有知识，补充之前遗漏的趋势要点，避免重复已有内容。"
                ),
            },
        ]
        return await self._llm.chat(messages)
