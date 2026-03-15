"""
Prometheus 指标监控模块。

提供系统运行指标导出，包括：
- 请求计数器
- 响应时间直方图
- 任务状态 gauge
- 自定义业务指标
"""

from __future__ import annotations

import time
from functools import wraps
from typing import Callable

from fastapi import FastAPI, Request
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

# ============ 核心指标定义 ============

# 请求计数器
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

# 请求耗时直方图
http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

# 任务状态 gauge
task_status = Gauge(
    'shopsight_task_status',
    'Current task status (0=pending, 1=running, 2=completed, 3=failed)',
    ['task_type']
)

# Agent 执行计数
agent_executions_total = Counter(
    'shopsight_agent_executions_total',
    'Total agent executions',
    ['agent_name', 'status']
)

# RAG 文档计数
rag_documents_count = Gauge(
    'shopsight_rag_documents_total',
    'Total RAG documents in knowledge base'
)

# 分析耗时
analysis_duration_seconds = Histogram(
    'shopsight_analysis_duration_seconds',
    'Analysis duration in seconds',
    buckets=[5, 10, 30, 60, 120, 300, 600]
)


def setup_metrics(app: FastAPI) -> None:
    """将 Prometheus 指标端点注册到 FastAPI 应用。"""

    @app.get("/metrics")
    async def metrics():
        """Prometheus 指标端点"""
        return generate_latest()

    @app.middleware("http")
    async def prometheus_middleware(request: Request, call_next: Callable):
        """自动记录请求指标"""
        start_time = time.time()

        response = await call_next(request)

        duration = time.time() - start_time
        method = request.method
        endpoint = request.url.path
        status = str(response.status_code)

        # 记录计数器
        http_requests_total.labels(
            method=method,
            endpoint=endpoint,
            status=status
        ).inc()

        # 记录耗时
        http_request_duration_seconds.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)

        return response


def track_task_status(task_type: str, status: int) -> None:
    """更新任务状态指标"""
    task_status.labels(task_type=str(task_type)).set(status)


def track_agent_execution(agent_name: str, status: str) -> None:
    """记录 Agent 执行计数"""
    agent_executions_total.labels(
        agent_name=agent_name,
        status=status
    ).inc()


def set_rag_documents(count: int) -> None:
    """设置 RAG 文档数量"""
    rag_documents_count.set(count)


def track_analysis_duration(duration: float) -> None:
    """记录分析耗时"""
    analysis_duration_seconds.observe(duration)
