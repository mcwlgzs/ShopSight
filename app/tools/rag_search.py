"""RAG 检索工具模块。

本模块提供基于向量库的语义检索能力，用于在 RAG 流程中检索已积累的分析数据和市场信息。
设计意图：将 Retriever 封装为 Agent 可调用的工具，支持按查询词检索 top_k 条相关文档，
用于增强报告生成时的上下文。
"""

from __future__ import annotations

import logging

from app.rag.retriever import Retriever
from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


class RAGSearchTool(BaseTool):
    """RAG 检索工具。

    在向量库中语义检索已积累的知识，作为 RAG 流程的检索步骤。
    依赖外部注入的 Retriever 实例执行实际检索。
    """

    name = "rag_search"
    description = "从知识库中语义检索已积累的分析数据和市场信息"

    def __init__(self, retriever: Retriever) -> None:
        """初始化 RAG 检索工具。

        Args:
            retriever: 向量检索器实例，负责执行语义搜索。
        """
        self._retriever = retriever

    async def execute(self, *, query: str = "", top_k: int = 5, **kwargs) -> str:
        """执行语义检索，返回与 query 最相关的 top_k 条文档拼接文本。"""
        logger.info("RAGSearchTool querying: %s (top_k=%d, docs=%d)", query, top_k, self._retriever.doc_count)
        return self._retriever.search_text(query, top_k=top_k)
