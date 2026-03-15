"""ShopSight 用户评论洞察分析智能体模块。

本模块实现 ReviewAgent，负责分析用户评论的情感分布、好评/差评关键词、
用户痛点与未满足需求。使用 WebSearchTool 获取评论数据，结合 RAG 知识库
进行多轮深度分析，输出基于真实评论数据的用户洞察。
"""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.rag.retriever import Retriever
from app.state.models import AgentRole
from app.tools.web_search import WebSearchTool

# 评论分析的系统提示词，定义智能体角色与输出要求
SYSTEM_PROMPT = """\
你是一位资深电商用户洞察分析师。你的职责是：
1. 分析用户评论的整体情感分布（正面/中性/负面比例）
2. 提取高频好评关键词，识别产品核心卖点
3. 提取高频差评关键词，发现用户痛点和改进方向
4. 总结用户真实需求与期望，找出市场未满足的需求

请基于真实评论数据分析，引用具体数据比例。\
"""


class ReviewAgent(BaseAgent):
    """用户评论洞察分析智能体。

    专注于情感分布、好评/差评关键词、用户痛点与未满足需求的识别，
    使用评论类网络搜索工具获取数据。
    """

    name = "ReviewAgent"
    role = AgentRole.REVIEW
    system_prompt = SYSTEM_PROMPT

    def __init__(self, llm_client, retriever: Retriever | None = None) -> None:
        """初始化评论智能体，绑定评论类 WebSearchTool。"""
        tools = [WebSearchTool(search_type="review")]
        super().__init__(llm_client, tools, retriever=retriever)

    async def search(self, query: str) -> str:
        """初始评论搜索：联网获取用户评论与评价分析数据，并摄入 RAG。"""
        web_data = await self._call_tool("web_search", query=f"{query} 用户评论 好评差评 评价分析")
        self._ingest(web_data, source="web/review")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"请分析以下商品/品类的用户评论：{query}\n\n"
                    f"联网搜索评论数据：\n{web_data}\n\n"
                    f"请从情感分布、好评要素、差评痛点、未满足需求四个维度进行分析。"
                ),
            },
        ]
        return await self._llm.chat(messages)

    async def deep_research(self, query: str, guidance: str) -> str:
        """深度评论研究：结合主持人引导、RAG 检索与网络补充数据。"""
        web_data = await self._call_tool("web_search", query=f"{query} 评论痛点 用户需求 NPS")
        rag_context = self._rag_retrieve(f"{query} 用户评论 情感分析 痛点")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"针对「{query}」的深入评论分析。\n\n"
                    f"主持人引导方向：\n{guidance}\n\n"
                    f"联网搜索补充数据：\n{web_data}\n\n"
                    f"知识库已有分析（RAG检索）：\n{rag_context}\n\n"
                    f"请根据主持人引导和已有知识，深入分析之前可能遗漏的用户洞察，避免重复已有内容。"
                ),
            },
        ]
        return await self._llm.chat(messages)
