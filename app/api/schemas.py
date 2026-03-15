"""API 请求与响应模式定义模块。

本模块使用 Pydantic 定义 ShopSight 各 API 端点的请求/响应数据结构。
设计意图：统一校验、序列化及 OpenAPI 文档生成，确保接口契约清晰。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """分析请求体。

    用户发起电商市场分析任务时提交的查询参数。
    """

    query: str = Field(..., min_length=1, max_length=200, examples=["筋膜枪"])


class AnalyzeResponse(BaseModel):
    """分析任务响应体。

    返回任务 ID、状态、查询词，以及完成后的报告 HTML 或错误信息。
    """

    task_id: str
    status: str
    query: str
    report_html: str | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    """健康检查响应体。

    用于 /health 等端点，返回服务状态、是否演示模式及版本号。
    """

    status: str = "ok"
    demo_mode: bool
    llm_available: bool = True
    version: str = "0.2.0"


class RAGStatusResponse(BaseModel):
    """RAG 知识库状态响应体。

    返回知识库是否可用、后端类型、任务总数及任务列表。
    """

    available: bool
    backend: str
    graph: dict | None = None
    total_tasks: int
    tasks: list[dict]
