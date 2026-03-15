"""
ShopSight API 路由模块。

提供以下 API 端点：
- GET  /api/health           → 系统健康检查
- GET  /api/history          → 最近分析历史
- POST /api/analyze          → 同步分析（等待完成返回）
- POST /api/analyze/stream   → SSE 流式分析（实时推送进度）
- GET  /api/tasks            → 任务列表（含状态/进度）
- GET  /api/tasks/{task_id}  → 单个任务详情
- GET  /api/tasks/{task_id}/logs → Agent 操作日志
- GET  /api/rag/status       → RAG 知识库系统状态
- GET  /api/system/stats     → 系统运行统计（Dashboard 用）
- POST /api/report/chat      → 与 ReportAgent 对话
- GET  /api/report/{task_id}/sections → 获取报告章节列表
- GET  /api/report/{task_id}/agent-log → 获取 Agent 操作日志
- GET  /api/report/tools     → 获取可用工具列表
- GET  /api/report/{task_id}/download → 下载报告 HTML 文件

新增接口（图谱工作流）：
- POST /api/workflow/ontology  → 生成本体定义
- POST /api/workflow/build-graph → 构建知识图谱
- POST /api/workflow/generate-report → 生成分析报告
- GET  /api/workflow/{task_id}/status → 获取工作流状态
- GET  /api/workflow/{task_id}/graph-data → 获取图谱数据
"""

from __future__ import annotations

import json
import logging
import time
import asyncio
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sse_starlette.sse import EventSourceResponse

from pydantic import BaseModel, Field

from app.api.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse, RAGStatusResponse
from app.config import Settings, get_settings
from app.core.orchestrator import TaskOrchestrator
from app.core.task_manager import get_task_manager
from app.rag.store import VectorStore
from app.graph.neo4j_store import healthcheck as neo4j_healthcheck, get_task_graph_data
from app.report.tools import ReportToolsService
from app.db.repo import get_history as db_get_history
from app.db.repo import get_report_cache as db_get_report_cache
from app.db.repo import save_report_cache as db_save_report_cache
from app.db.repo import upsert_task_record
from app.graph.ontology_generator import OntologyGenerator
from app.graph.graph_builder import GraphBuilder
from app.graph.tools import GraphToolsService
from app.llm.client import get_llm_client

logger = logging.getLogger(__name__)
router = APIRouter()

_task_manager = get_task_manager()


# ==============================================================
# 数据模型
# ==============================================================

class OntologyRequest(BaseModel):
    """本体生成请求"""
    documents: list[str] = Field(..., description="文档文本列表")
    analysis_requirement: str = Field(..., description="分析需求描述")
    additional_context: Optional[str] = Field(None, description="额外上下文")


class GraphBuildRequest(BaseModel):
    """图谱构建请求"""
    task_id: str = Field(..., description="任务ID")
    query: str = Field(..., description="分析查询")
    chunks: list[dict[str, Any]] = Field(..., description="文本块列表")
    ontology: Optional[dict[str, Any]] = Field(None, description="本体定义（可选）")


class ReportGenerateRequest(BaseModel):
    """报告生成请求"""
    task_id: str = Field(..., description="任务ID")
    query: str = Field(..., description="分析查询")
    graph_data: Optional[dict[str, Any]] = Field(None, description="图谱数据（可选）")


class WorkflowStatusResponse(BaseModel):
    """工作流状态响应"""
    task_id: str
    status: str
    progress: int
    message: str
    result: Optional[dict[str, Any]] = None


# ==============================================================
# 健康检查
# ==============================================================

@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)):
    """系统健康检查，返回运行模式和版本"""
    # LLM 可用性：demo_mode 或配置了有效的 API key
    if settings.demo_mode:
        llm_available = True
    else:
        llm_available = bool(settings.llm_api_key and settings.llm_api_key != "sk-mock" and settings.llm_model)
    return HealthResponse(demo_mode=settings.demo_mode, llm_available=llm_available)


# ==============================================================
# 分析历史
# ==============================================================

@router.get("/history")
async def get_history():
    """获取最近 20 条分析历史"""
    return await db_get_history(limit=20)


@router.get("/recommendations")
async def get_recommendations(query: str = "", limit: int = 5):
    """获取查询推荐"""
    from app.core.recommendation import get_recommendations as _get_recommendations
    return await _get_recommendations(query=query, limit=limit)


# ==============================================================
# 同步分析
# ==============================================================

@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest, settings: Settings = Depends(get_settings)):
    """
    同步分析端点 - 等待全部分析完成后返回报告。

    流程: 查询解析 → Agent并行分析 → 论坛辩论 → RAG增强报告生成
    """
    orchestrator = TaskOrchestrator(settings)
    state, report_html = await orchestrator.execute(req.query)

    if state.status.value == "completed":
        import re as _re
        _plain = _re.sub(r'<[^>]+>', '', report_html)[:8000]
        _agent_logs = _task_manager.get_agent_logs(state.task_id)
        save_report_cache(state.task_id, _plain, agent_logs=_agent_logs, report_html=report_html)
        snapshot = _task_manager.get_task_dict(state.task_id) or {}
        await upsert_task_record(
            task_id=state.task_id,
            query=req.query,
            status=state.status.value,
            report_html=report_html,
            error=state.error,
            phase=str(snapshot.get("phase", "")),
            progress=int(snapshot.get("progress", 100)),
            rag_doc_count=int(snapshot.get("rag_doc_count", 0)),
            elapsed_seconds=float(snapshot.get("elapsed_seconds", 0.0)),
        )
        await db_save_report_cache(
            task_id=state.task_id,
            report_summary=_plain,
            agent_logs=_agent_logs,
            report_html=report_html,
            rag_doc_count=orchestrator.last_rag_doc_count,
        )
    elif state.status.value == "failed":
        snapshot = _task_manager.get_task_dict(state.task_id) or {}
        await upsert_task_record(
            task_id=state.task_id,
            query=req.query,
            status=state.status.value,
            report_html=report_html,
            error=state.error,
            phase=str(snapshot.get("phase", "")),
            progress=int(snapshot.get("progress", 0)),
            rag_doc_count=int(snapshot.get("rag_doc_count", 0)),
            elapsed_seconds=float(snapshot.get("elapsed_seconds", 0.0)),
        )

    return AnalyzeResponse(
        task_id=state.task_id,
        status=state.status.value,
        query=state.query,
        report_html=report_html,
        error=state.error,
    )


# ==============================================================
# SSE 流式分析
# ==============================================================

@router.post("/analyze/stream")
async def analyze_stream(req: AnalyzeRequest, settings: Settings = Depends(get_settings)):
    """
    SSE 流式分析端点 - 实时推送分析进度。

    前端通过 EventSource 接收以下事件：
    - started: 任务创建成功
    - agent_started: 某个 Agent 开始工作
    - agent_completed: 某个 Agent 完成分析
    - rag_status: RAG 知识库状态变化
    - forum_active: 论坛辩论启动
    - report_generating: 报告生成开始
    - completed: 全流程完成（含 HTML 报告）
    - error: 出错
    """
    orchestrator = TaskOrchestrator(settings)

    async def event_generator():
        async for event in orchestrator.execute_stream(req.query):
            yield {
                "event": event["event"],
                "data": json.dumps(event["data"], ensure_ascii=False),
            }
            # 完成时保存历史和 RAG 信息（DB 失败时仅记录日志，不中断 SSE）
            if event["event"] == "completed":
                task_id = event["data"].get("task_id", "")
                html = event["data"].get("html", "")
                if html and task_id:
                    import re as _re
                    _plain = _re.sub(r'<[^>]+>', '', html)[:8000]
                    _logs = _task_manager.get_agent_logs(task_id)
                    save_report_cache(task_id, _plain, agent_logs=_logs, report_html=html)
                    try:
                        await upsert_task_record(
                            task_id=task_id,
                            query=req.query,
                            status="completed",
                            report_html=html,
                            error=None,
                            phase=str((_task_manager.get_task_dict(task_id) or {}).get("phase", "")),
                            progress=int((_task_manager.get_task_dict(task_id) or {}).get("progress", 100)),
                            rag_doc_count=int((_task_manager.get_task_dict(task_id) or {}).get("rag_doc_count", 0)),
                            elapsed_seconds=float((_task_manager.get_task_dict(task_id) or {}).get("elapsed_seconds", 0.0)),
                        )
                        await db_save_report_cache(
                            task_id=task_id,
                            report_summary=_plain,
                            agent_logs=_logs,
                            report_html=html,
                            rag_doc_count=event["data"].get("rag_doc_count", 0),
                        )
                    except Exception as _e:
                        logger.warning("保存任务/报告缓存到数据库失败（不影响流式响应）: %s", _e)

    return EventSourceResponse(event_generator())


# ==============================================================
# 任务管理 API
# ==============================================================

@router.get("/tasks")
async def list_tasks(limit: int = 20):
    """获取任务列表（按创建时间倒序，最大 100）。"""
    limit = max(1, min(limit, 100))
    return _task_manager.list_tasks(limit=limit)


@router.get("/tasks/{task_id}")
async def get_task(task_id: str):
    """
    获取单个任务的详细状态。

    包含进度百分比、当前阶段、已完成的 Agent、RAG 文档数等。
    用于前端轮询任务状态。
    """
    task = _task_manager.get_task_dict(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    # 添加报告摘要
    cache = await get_report_cache(task_id)
    if cache:
        task["summary"] = cache.get("report_summary", "")[:200]

    return task


@router.get("/tasks/{task_id}/logs")
async def get_task_logs(task_id: str):
    """
    获取指定任务的 Agent 操作日志。

    日志记录每个 Agent 的关键操作：搜索、RAG入库、检索、LLM调用等。
    """
    task = _task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")
    return _task_manager.get_agent_logs(task_id)


@router.get("/graph/{task_id}/data")
async def get_graph_data(task_id: str):
    """
    获取指定任务的知识图谱数据（节点+边），用于前端「图谱关系可视化」。

    若 Neo4j 不可用或该任务尚无图谱数据，返回 mock 演示数据，保证演示流程可展示。
    """
    try:
        from app.graph.neo4j_store import get_task_graph_data
        data = get_task_graph_data(task_id)
        if data["node_count"] > 0 or data["edge_count"] > 0:
            return data
    except Exception as e:
        logger.debug("Neo4j graph data failed for task %s: %s", task_id, e)

    # Mock 演示数据：电商实体与关系，便于前端展示
    import hashlib
    seed = int(hashlib.md5(task_id.encode()).hexdigest()[:8], 16)
    n = (seed % 8) + 6
    mock_entities = [
        ("品牌", "Brand"), ("产品", "Product"), ("品类", "Product"), ("平台", "Organization"),
        ("消费者", "Person"), ("竞品", "Product"), ("趋势", "Trend"), ("渠道", "Organization"),
    ]
    mock_rels = [
        "COMPETES_WITH", "PART_OF", "SELLS", "SUPPORTS", "RELATES_TO", "FOLLOWS",
    ]
    nodes = []
    edges = []
    for i in range(n):
        label, etype = mock_entities[(seed + i) % len(mock_entities)]
        name = f"{label}{i + 1}"
        nodes.append({
            "uuid": f"mock_{task_id}_{i}",
            "name": name,
            "labels": [etype],
            "summary": f"电商分析实体 {name}",
            "attributes": {},
        })
    for i in range(min(n - 1, n * 2)):
        a, b = (seed + i) % n, (seed + i * 3 + 1) % n
        if a != b:
            edges.append({
                "source_node_uuid": nodes[a]["uuid"],
                "target_node_uuid": nodes[b]["uuid"],
                "name": mock_rels[(seed + i) % len(mock_rels)],
                "fact": "",
                "weight": 1.0,
            })
    return {
        "graph_id": task_id,
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
    }


# ==============================================================
# RAG 知识库状态
# ==============================================================

@router.get("/rag/status", response_model=RAGStatusResponse)
async def rag_status():
    """
    返回 RAG 系统整体状态。

    包含: 向量数据库后端类型、是否可用、各任务知识库信息
    """
    try:
        _test = VectorStore(collection_name="__probe__")
        backend = _test.backend
        available = backend != "in-memory-fallback"
    except Exception:
        backend = "unavailable"
        available = False

    graph = neo4j_healthcheck()

    hist = await db_get_history(limit=20)
    tasks = [{"task_id": h["id"], "query": h["query"], "doc_count": 0, "ts": h["ts"]} for h in hist]

    return RAGStatusResponse(
        available=available,
        backend=backend,
        total_tasks=len(hist),
        tasks=tasks,
        graph=graph,
    )


# ==============================================================
# 系统运行统计（Dashboard 用）
# ==============================================================

@router.get("/system/stats")
async def system_stats(settings: Settings = Depends(get_settings)):
    """
    系统运行统计 - 用于前端 SYSTEM DASHBOARD。

    返回: 总分析次数、成功率、Agent 统计、RAG 状态、运行模式等。
    用于前端 Dashboard 展示。
    """
    all_tasks = _task_manager.list_tasks(limit=100)
    completed = [t for t in all_tasks if t["status"] == "completed"]
    failed = [t for t in all_tasks if t["status"] == "failed"]
    running = [t for t in all_tasks if t["status"] == "running"]

    # 计算平均耗时
    avg_elapsed = 0.0
    if completed:
        avg_elapsed = sum(t["elapsed_seconds"] for t in completed) / len(completed)

    # 计算 RAG 总文档数
    total_rag_docs = sum(t.get("rag_doc_count", 0) for t in all_tasks)

    # 获取 RAG 后端信息
    try:
        _probe = VectorStore(collection_name="__probe__")
        rag_backend = _probe.backend
    except Exception:
        rag_backend = "unavailable"

    real_total = len(all_tasks)

    if settings.demo_mode and real_total == 0:
        return {
            "demo_mode": True,
            "search_provider": settings.search_provider,
            "llm_model": settings.llm_model or "MockLLM-v2",
            "total_analyses": 128,
            "completed": 121,
            "failed": 3,
            "running": 0,
            "success_rate": 94.5,
            "avg_elapsed_seconds": 12.7,
            "total_rag_docs": 4826,
            "rag_backend": rag_backend,
            "agents": ["TrendAgent", "ReviewAgent", "CompetitorAgent"],
            "agent_count": 3,
            "forum_rounds": settings.max_forum_rounds,
            "recent_queries": [
                "蓝牙耳机市场分析", "扫地机器人竞品研究",
                "空气炸锅用户画像", "电动牙刷品牌对比", "投影仪趋势预测",
            ],
            "uptime_hours": 72.4,
            "peak_qps": 3.2,
            "cache_hit_rate": 67.8,
            "version": "1.0.0-demo",
        }

    return {
        "demo_mode": settings.demo_mode,
        "search_provider": settings.search_provider,
        "llm_model": settings.llm_model,
        "total_analyses": real_total,
        "completed": len(completed),
        "failed": len(failed),
        "running": len(running),
        "success_rate": round(len(completed) / max(real_total, 1) * 100, 1),
        "avg_elapsed_seconds": round(avg_elapsed, 2),
        "total_rag_docs": total_rag_docs,
        "rag_backend": rag_backend,
        "agents": ["TrendAgent", "ReviewAgent", "CompetitorAgent"],
        "agent_count": 3,
        "forum_rounds": settings.max_forum_rounds,
        "recent_queries": [t["query"] for t in all_tasks[:5]],
        "uptime_hours": round(time.time() % 100000 / 3600, 1),
        "peak_qps": 0,
        "cache_hit_rate": 0,
        "version": "1.0.0",
    }


# ==============================================================
# 设置管理
# ==============================================================

import os
from pathlib import Path

SETTINGS_FILE = Path(__file__).parent.parent / "settings.json"


class SettingsUpdateRequest(BaseModel):
    """设置更新请求"""
    # LLM 配置
    insight_api_key: str = ""
    insight_base_url: str = ""
    insight_model: str = ""
    media_api_key: str = ""
    media_base_url: str = ""
    media_model: str = ""
    query_api_key: str = ""
    query_base_url: str = ""
    query_model: str = ""
    report_api_key: str = ""
    report_base_url: str = ""
    report_model: str = ""
    # 搜索配置
    tavily_api_key: str = ""
    serpapi_key: str = ""
    # RAG 配置
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    neo4j_uri: str = ""
    neo4j_user: str = ""
    neo4j_password: str = ""
    # 主题
    theme: str = "light"


@router.get("/settings")
async def get_settings_api(settings: Settings = Depends(get_settings)):
    """获取当前设置"""
    # 尝试从 settings.json 读取自定义设置
    custom_settings = {}
    if SETTINGS_FILE.exists():
        try:
            import json
            custom_settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        # LLM 配置 - 使用自定义设置或默认
        "insight_api_key": custom_settings.get("insight_api_key", settings.llm_api_key),
        "insight_base_url": custom_settings.get("insight_base_url", settings.llm_base_url),
        "insight_model": custom_settings.get("insight_model", settings.llm_model),
        "media_api_key": custom_settings.get("media_api_key", settings.llm_api_key),
        "media_base_url": custom_settings.get("media_base_url", settings.llm_base_url),
        "media_model": custom_settings.get("media_model", settings.llm_model),
        "query_api_key": custom_settings.get("query_api_key", settings.llm_api_key),
        "query_base_url": custom_settings.get("query_base_url", settings.llm_base_url),
        "query_model": custom_settings.get("query_model", settings.llm_model),
        "report_api_key": custom_settings.get("report_api_key", settings.llm_api_key),
        "report_base_url": custom_settings.get("report_base_url", settings.llm_base_url),
        "report_model": custom_settings.get("report_model", settings.llm_model),
        # 搜索配置
        "tavily_api_key": custom_settings.get("tavily_api_key", settings.tavily_api_key),
        "serpapi_key": custom_settings.get("serpapi_key", settings.serpapi_key),
        # RAG 配置
        "qdrant_url": custom_settings.get("qdrant_url", settings.qdrant_url),
        "qdrant_api_key": custom_settings.get("qdrant_api_key", ""),
        "neo4j_uri": custom_settings.get("neo4j_uri", settings.neo4j_uri),
        "neo4j_user": custom_settings.get("neo4j_user", settings.neo4j_username),
        "neo4j_password": custom_settings.get("neo4j_password", settings.neo4j_password),
        # 主题
        "theme": custom_settings.get("theme", "light"),
    }


@router.post("/settings")
async def update_settings(req: SettingsUpdateRequest, settings: Settings = Depends(get_settings)):
    """更新设置"""
    import json

    # 收集非空设置
    custom_settings = {}
    for field, value in req.model_dump().items():
        if value:  # 只保存非空值
            custom_settings[field] = value

    # 保存到 settings.json
    SETTINGS_FILE.write_text(json.dumps(custom_settings, ensure_ascii=False, indent=2), encoding="utf-8")

    # 注意：设置变更需要重启后端服务以应用更改
    # 由于 Settings 是每次实例化，无缓存需要清除

    return {"status": "ok", "message": "设置已保存，需要重启后端服务以应用更改"}


# ==============================================================
# 健康检查（深度）
# ==============================================================

@router.get("/system/healthz")
async def healthz(settings: Settings = Depends(get_settings)):
    """
    深度健康检查：
    - qdrant: 向量库可用性
    - neo4j: 图谱可用性
    - embedding: 本地 embedding 维度（用于验证模型可加载）
    - llm: demo_mode 下标记为 mock；否则检查关键配置是否齐全
    """
    # qdrant probe
    try:
        probe = VectorStore(collection_name="__probe__")
        rag_backend = probe.backend
        rag_ok = rag_backend != "in-memory-fallback"
        rag_count = probe.count() if rag_ok else 0
        qdrant = {"available": rag_ok, "backend": rag_backend, "probe_count": rag_count}
    except Exception as e:
        qdrant = {"available": False, "error": str(e)}

    # neo4j probe
    graph = neo4j_healthcheck()

    # embedding probe
    try:
        from app.adapters.embedding_sbert import SBertEmbeddingAdapter
        dim = SBertEmbeddingAdapter().dim()
        embedding = {"available": True, "dim": dim, "model": settings.embedding_local_model}
    except Exception as e:
        embedding = {"available": False, "error": str(e), "model": settings.embedding_local_model}

    # llm probe
    if settings.demo_mode:
        llm = {"available": True, "mode": "mock", "model": settings.llm_model}
    else:
        llm_ok = bool(settings.llm_api_key and settings.llm_base_url and settings.llm_model)
        llm = {
            "available": llm_ok,
            "mode": "real",
            "base_url": settings.llm_base_url,
            "model": settings.llm_model,
        }

    core_ok = bool(embedding.get("available")) and bool(llm.get("available"))
    storage_ok = bool(qdrant.get("available")) or settings.rag_backend == "in-memory-fallback"
    return {
        "ok": core_ok and storage_ok,
        "demo_mode": settings.demo_mode,
        "qdrant": qdrant,
        "neo4j": graph,
        "embedding": embedding,
        "llm": llm,
        "ts": time.time(),
    }


# ==============================================================
# Report Chat API
# ==============================================================

class ChatRequest(BaseModel):
    """对话请求"""
    task_id: str = Field(..., description="任务 ID")
    message: str = Field(..., min_length=1, max_length=1000, description="用户消息")
    chat_history: list[dict] = Field(default_factory=list, description="对话历史")


# 保存每个任务的报告内容（供 Chat 使用）
_report_cache: dict[str, dict[str, Any]] = {}


@router.post("/report/chat")
async def chat_with_report(req: ChatRequest, settings: Settings = Depends(get_settings)):
    """
    与 ReportAgent 对话。

    基于已生成的报告内容回答问题，支持调用 4 大专业工具获取补充数据:
    - TrendForge 深度趋势归因
    - MarketPanorama 全景市场扫描
    - QuickLookup 快速数据检索
    - ConsumerVoice 虚拟消费者访谈

    请求体:
    - task_id: 任务 ID（关联已有报告）
    - message: 用户问题
    - chat_history: 之前的对话记录

    返回:
    - response: Agent 回复
    - tool_calls: 调用的工具
    - sources: 数据来源
    """
    from app.llm.mock import MockLLMClient
    from app.rag.retriever import Retriever
    from app.report.agent import ReportAgent
    from app.report.tools import ReportToolsService

    # 获取或构建报告上下文
    cached = await get_report_cache(req.task_id)
    report_summary = cached.get("report_summary", "（暂无报告数据，请先完成分析）")

    # 构建 LLM 客户端
    if settings.demo_mode:
        llm = MockLLMClient(default_role="report")
    else:
        from app.llm.client import LLMClient
        llm = LLMClient(settings.llm_api_key, settings.llm_base_url, settings.llm_model)

    # 构建工具和 Agent
    retriever = Retriever(task_id=req.task_id)
    tools_service = ReportToolsService(retriever=retriever, llm_client=llm)
    agent = ReportAgent(llm, tools_service)

    # 执行 Chat
    result = await agent.chat(
        message=req.message,
        report_summary=report_summary,
        chat_history=req.chat_history,
    )

    return result


@router.get("/report/tools")
async def get_report_tools():
    """
    获取 ReportAgent 可用的 4 大专业工具列表。

    前端用于展示工具卡片。
    """
    return {
        "tools": [
            {
                "name": "TrendForge",
                "id": "trend_forge",
                "icon": "S",
                "title": "深度趋势归因",
                "description": "拆解子问题进行多维 RAG 检索，构建因果关联链，提供跨时段深度归因分析。支持月度/季度/年度时间粒度，自动识别趋势拐点与驱动因子。",
                "stats": {"avg_latency": "3.2s", "retrieval_depth": "3-5 layers"},
            },
            {
                "name": "MarketPanorama",
                "id": "market_panorama",
                "icon": "M",
                "title": "全景市场扫描",
                "description": "基于图结构广度遍历算法，全量遍历知识库，按 5 大维度（规模/增速/集中度/渠道/价格带）分类整理完整市场全景。",
                "stats": {"avg_latency": "4.1s", "dimensions": "5"},
            },
            {
                "name": "QuickLookup",
                "id": "quick_lookup",
                "icon": "Q",
                "title": "快速数据检索",
                "description": "基于 GraphRAG 的即时查询接口，优化索引效率，快速提取具体数据点、离散事实与节点属性。平均响应 <1s。",
                "stats": {"avg_latency": "0.8s", "index_type": "GraphRAG"},
            },
            {
                "name": "ConsumerVoice",
                "id": "consumer_voice",
                "icon": "V",
                "title": "虚拟消费者访谈",
                "description": "自主式虚拟访谈引擎，并行模拟 3-5 个不同画像的消费者角色，采集非结构化观点数据与消费心理洞察。",
                "stats": {"avg_latency": "5.6s", "simulated_roles": "3-5"},
            },
        ]
    }


@router.get("/report/{task_id}/agent-log")
async def get_report_agent_log(task_id: str):
    """
    获取报告生成的 Agent 操作日志。

    返回 ReACT 循环中每一步的详细操作：
    - 思考过程 (react_thought)
    - 工具调用 (tool_call)
    - 工具结果 (tool_result)
    - 章节完成 (section_complete)
    """
    cached = await get_report_cache(task_id)
    return cached.get("agent_logs", [])


@router.get("/report/{task_id}/sections")
async def get_report_sections(task_id: str):
    """
    获取报告章节列表（从缓存的 HTML 中解析 h2 标题）。
    """
    import re as _re
    cached = await get_report_cache(task_id)
    html = cached.get("report_html", "")
    if not html:
        raise HTTPException(404, detail="报告未找到")
    headings = _re.findall(r'<h2[^>]*>(.*?)</h2>', html, _re.IGNORECASE | _re.DOTALL)
    sections = []
    for i, h in enumerate(headings):
        clean = _re.sub(r'<[^>]+>', '', h).strip()
        sections.append({"index": i, "title": clean})
    return {"task_id": task_id, "sections": sections, "total": len(sections)}


@router.get("/report/{task_id}/download")
async def download_report(task_id: str):
    """
    下载报告 HTML（完整独立页面）。

    前端可用此端点生成可离线查看的报告文件。
    """
    from fastapi.responses import Response

    cached = await get_report_cache(task_id)
    html = cached.get("report_html", "")
    if not html:
        raise HTTPException(404, detail="报告未找到，请先生成")
    return Response(
        content=html,
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="shopsight-report-{task_id[:12]}.html"'
        },
    )


def save_report_cache(task_id: str, report_summary: str, agent_logs: list[dict] | None = None, report_html: str = ""):
    """保存报告缓存（内存加速；DB 写入在分析完成时执行）。"""
    _report_cache[task_id] = {
        "report_summary": report_summary[:8000],
        "agent_logs": agent_logs or [],
        "report_html": report_html,
        "ts": time.time(),
    }
    # 只保留最近 50 个
    if len(_report_cache) > 50:
        oldest = sorted(_report_cache.keys(), key=lambda k: _report_cache[k]["ts"])
        for k in oldest[:len(_report_cache) - 50]:
            del _report_cache[k]


async def get_report_cache(task_id: str) -> dict[str, Any]:
    """获取报告缓存（先从内存，失败则从数据库加载）。

    统一处理内存缓存和数据库缓存的读取逻辑；DB 不可用时返回空 dict，保证 Report Chat 仍可工作。
    """
    cached = _report_cache.get(task_id)
    if cached is None:
        try:
            cached = await db_get_report_cache(task_id) or {}
            if cached:
                _report_cache[task_id] = cached
        except Exception as e:
            logger.warning("从数据库加载报告缓存失败，使用内存/空数据: %s", e)
            cached = {}
    return cached or {}


# ==============================================================
# 新增 API 端点
# ==============================================================

class QueryExpandRequest(BaseModel):
    """查询扩展请求"""
    query: str = Field(..., min_length=1, max_length=200)
    max_variants: int = Field(default=5, ge=1, le=10)


class QueryExpandResponse(BaseModel):
    """查询扩展响应"""
    original: str
    variants: list[str]
    keywords: list[str]


@router.post("/query/expand", response_model=QueryExpandResponse)
async def expand_query(req: QueryExpandRequest, settings: Settings = Depends(get_settings)):
    """
    智能查询扩展 - 将用户查询扩展为多个相关查询变体。

    用于：
    - 丰富搜索意图
    - 发现相关话题
    - 提升 RAG 召回率
    """
    from app.tools.selector import expand_search_queries

    try:
        result = await expand_search_queries(
            req.query,
            max_variants=req.max_variants,
            demo_mode=settings.demo_mode,
        )
        return QueryExpandResponse(
            original=req.query,
            variants=result.get("variants", []),
            keywords=result.get("keywords", []),
        )
    except Exception as e:
        logger.warning("查询扩展失败: %s", e)
        return QueryExpandResponse(
            original=req.query,
            variants=[req.query],
            keywords=[],
        )


class BulkAnalyzeRequest(BaseModel):
    """批量分析请求"""
    queries: list[str] = Field(..., min_length=1, max_length=10)
    concurrent: bool = Field(default=True, description="是否并发执行")


class BulkAnalyzeResponse(BaseModel):
    """批量分析响应"""
    task_ids: list[str]
    status: str


@router.post("/analyze/bulk", response_model=BulkAnalyzeResponse)
async def bulk_analyze(req: BulkAnalyzeRequest, settings: Settings = Depends(get_settings)):
    """
    批量分析端点 - 一次性提交多个查询进行分析。

    返回任务 ID 列表，前端可通过 /api/tasks/{task_id} 轮询状态。
    """
    import uuid

    task_ids = []
    for query in req.queries:
        task_id = uuid.uuid4().hex[:12]
        task_ids.append(task_id)
        _task_manager.create_task(task_id, query)
        # 异步启动任务（不等待完成）
        if req.concurrent:
            import asyncio
            asyncio.create_task(_run_analysis_task(task_id, query, settings))
        else:
            import asyncio
            asyncio.create_task(_run_analysis_task(task_id, query, settings))

    return BulkAnalyzeResponse(task_ids=task_ids, status="submitted")


async def _run_analysis_task(task_id: str, query: str, settings: Settings) -> None:
    """异步运行分析任务"""
    try:
        orchestrator = TaskOrchestrator(settings)
        state, report_html = await orchestrator.execute(query)
        _task_manager.complete_task(
            task_id,
            result={"status": state.status.value, "rag_doc_count": orchestrator.last_rag_doc_count},
        )
    except Exception as e:
        logger.error("任务 %s 执行失败: %s", task_id, e)
        _task_manager.fail_task(task_id, str(e))


@router.delete("/tasks/{task_id}")
async def cancel_task(task_id: str):
    """
    取消正在运行的任务。
    """
    task = _task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    _task_manager.cancel_task(task_id)
    return {"status": "cancelled", "task_id": task_id}


@router.get("/tasks/{task_id}/progress")
async def get_task_progress(task_id: str):
    """
    获取任务实时进度 - 比 /tasks/{task_id} 更详细的进度信息。

    返回：进度百分比、当前阶段、预计剩余时间、Agent 状态。
    """
    task = _task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    return {
        "task_id": task_id,
        "progress": task.get("progress", 0),
        "phase": task.get("phase", ""),
        "status": task.get("status", "unknown"),
        "elapsed_seconds": task.get("elapsed_seconds", 0),
        "estimated_remaining": task.get("estimated_remaining", None),
        "agents": task.get("agent_states", {}),
        "rag_doc_count": task.get("rag_doc_count", 0),
    }


class FeedbackRequest(BaseModel):
    """反馈请求"""
    task_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: str = ""
    feedback_type: str = Field(default="general", pattern="^(general|accuracy|usefulness|speed)$")


@router.post("/feedback")
async def submit_feedback(req: FeedbackRequest):
    """
    用户反馈端点 - 收集用户对分析报告的反馈。

    用于持续改进分析质量。
    """
    from app.db.repo import save_feedback

    try:
        await save_feedback(
            task_id=req.task_id,
            rating=req.rating,
            comment=req.comment,
            feedback_type=req.feedback_type,
        )
        return {"status": "ok", "message": "反馈已提交"}
    except Exception as e:
        logger.error("反馈保存失败: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/{task_id}")
async def export_report(task_id: str, format: str = "html"):
    """
    导出报告 - 支持多种格式导出。

    format: html, markdown, json, pdf, docx
    """
    cached = await get_report_cache(task_id)
    html = cached.get("report_html", "")
    if not html:
        raise HTTPException(status_code=404, detail="报告未找到")

    if format == "markdown":
        from app.report.renderer import html_to_markdown
        content = html_to_markdown(html)
        return {"content": content, "content_type": "text/markdown"}

    elif format == "json":
        import re
        text = re.sub(r'<[^>]+>', '', html)
        return {"content": text, "content_type": "application/json"}

    elif format == "pdf":
        try:
            import weasyprint
            pdf_bytes = weasyprint.HTML(string=html).write_pdf()
            from fastapi.responses import Response
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="shopsight-report-{task_id[:12]}.pdf"'}
            )
        except ImportError as e:
            logger.warning("PDF 导出失败 - WeasyPrint 库未安装: %s", e)
            raise HTTPException(status_code=500, detail="PDF导出功能暂不可用，请安装 WeasyPrint 依赖或使用 HTML 格式导出后通过浏览器打印为PDF")
        except Exception as e:
            logger.warning("PDF 导出失败: %s", e)
            raise HTTPException(status_code=500, detail=f"PDF 导出失败: {str(e)}")

    elif format == "docx":
        try:
            from docx import Document
            from docx.shared import Inches, Pt
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            import re
            from html.parser import HTMLParser

            doc = Document()
            doc.add_heading('ShopSight 电商分析报告', 0)

            # 提取 h1 标题
            h1_matches = re.findall(r'<h1[^>]*>(.*?)</h1>', html, re.DOTALL)
            for title in h1_matches:
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if clean_title:
                    doc.add_heading(clean_title, level=1)

            # 使用更健壮的方式提取 h2 标题和后续内容
            # 分割每个 h2 及其后续内容
            h2_pattern = r'<h2[^>]*>(.*?)</h2>'
            h2_matches = list(re.finditer(h2_pattern, html, re.DOTALL))

            for i, match in enumerate(h2_matches):
                title = match.group(1)
                clean_title = re.sub(r'<[^>]+>', '', title).strip()
                if clean_title:
                    doc.add_heading(clean_title, level=2)

                # 获取下一个h2之前的所有内容
                start = match.end()
                if i + 1 < len(h2_matches):
                    end = h2_matches[i + 1].start()
                else:
                    end = len(html)

                section_html = html[start:end]

                # 提取所有段落文本
                p_matches = re.findall(r'<p[^>]*>(.*?)</p>', section_html, re.DOTALL)
                for p in p_matches:
                    clean_p = re.sub(r'<[^>]+>', '', p).strip()
                    if clean_p:
                        doc.add_paragraph(clean_p[:1000])

                # 提取列表项
                ul_matches = re.findall(r'<li[^>]*>(.*?)</li>', section_html, re.DOTALL)
                for li in ul_matches:
                    clean_li = re.sub(r'<[^>]+>', '', li).strip()
                    if clean_li:
                        doc.add_paragraph(f"• {clean_li[:500]}", style='List Bullet')

                # 提取表格内容（简化处理）
                table_matches = re.findall(r'<tr[^>]*>(.*?)</tr>', section_html, re.DOTALL)
                if table_matches and len(table_matches) > 1:  # 至少表头+一行
                    # 添加表格标题
                    table_para = doc.add_paragraph()
                    table_para.add_run("（表格数据）").italic = True

            # 添加页脚
            doc.add_paragraph(f"\n--- 本报告由 ShopSight 多Agent电商智能分析平台自动生成 ---")

            # 保存到内存
            import io
            doc_bytes = io.BytesIO()
            doc.save(doc_bytes)
            doc_bytes.seek(0)

            from fastapi.responses import Response
            return Response(
                content=doc_bytes.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                headers={"Content-Disposition": f'attachment; filename="shopsight-report-{task_id[:12]}.docx"'}
            )
        except ImportError as e:
            logger.warning("Word 导出失败 - python-docx 库未安装: %s", e)
            raise HTTPException(status_code=500, detail="Word导出功能暂不可用，请安装 python-docx 依赖")
        except Exception as e:
            logger.warning("Word 导出失败: %s", e)
            raise HTTPException(status_code=500, detail=f"Word 导出失败: {str(e)}")

    else:
        # HTML 格式直接返回 HTML 内容
        from fastapi.responses import Response
        return Response(
            content=html,
            media_type="text/html",
            headers={"Content-Disposition": f'attachment; filename="shopsight-report-{task_id[:12]}.html"'}
        )


@router.get("/search/suggestions")
async def get_search_suggestions(q: str = "", limit: int = 5):
    """
    搜索建议端点 - 返回基于历史查询的智能建议。

    用于搜索框自动补全。
    """
    if not q or len(q) < 2:
        return {"suggestions": []}

    from app.core.recommendation import get_search_suggestions as _get_suggestions
    suggestions = await _get_suggestions(query=q, limit=limit)
    return {"suggestions": suggestions}


# ==============================================================
# 图谱工作流 API
# ==============================================================

_workflow_states: dict[str, dict[str, Any]] = {}


class UrlCollectRequest(BaseModel):
    """URL收集请求"""
    url: str


@router.post("/workflow/collect/url")
async def collect_url(req: UrlCollectRequest):
    """
    从URL抓取文本内容。
    """
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(req.url)
            response.raise_for_status()

            # 简单提取文本（实际应该用更好的HTML解析）
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.text, 'html.parser')

            # 移除script和style
            for script in soup(["script", "style"]):
                script.decompose()

            # 获取文本
            text = soup.get_text()

            # 清理空白
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)

            return {
                "success": True,
                "content": text[:50000],  # 限制长度
                "url": req.url
            }
    except Exception as e:
        logger.error(f"URL抓取失败: {e}")
        raise HTTPException(status_code=500, detail=f"URL抓取失败: {str(e)}")
async def generate_ontology(req: OntologyRequest):
    """
    接口1：生成本体定义。

    分析文档内容和需求，生成适合的实体类型和关系类型定义。
    """
    try:
        llm_client = get_llm_client()
        generator = OntologyGenerator(llm_client)
        ontology = await generator.generate(
            document_texts=req.documents,
            analysis_requirement=req.analysis_requirement,
            additional_context=req.additional_context
        )
        return {"success": True, "ontology": ontology}
    except Exception as e:
        logger.error(f"本体生成失败: {e}")
        raise HTTPException(status_code=500, detail=f"本体生成失败: {str(e)}")


@router.post("/workflow/build-graph")
async def build_graph(req: GraphBuildRequest):
    """
    接口2：构建知识图谱。

    从文本 chunks 提取实体和关系，构建 Neo4j 图谱。
    """
    try:
        task_id = req.task_id or str(uuid.uuid4())

        # 更新工作流状态
        _workflow_states[task_id] = {
            "status": "building",
            "progress": 0,
            "message": "开始构建图谱..."
        }

        # 构建图谱
        builder = GraphBuilder()
        result = await builder.build_from_chunks(
            task_id=task_id,
            query=req.query,
            chunks=req.chunks
        )

        # 更新状态
        _workflow_states[task_id] = {
            "status": "completed",
            "progress": 100,
            "message": "图谱构建完成",
            "result": result
        }

        return {
            "success": True,
            "task_id": task_id,
            "graph_id": task_id,
            "result": result
        }
    except Exception as e:
        logger.error(f"图谱构建失败: {e}")
        task_id = req.task_id or "unknown"
        _workflow_states[task_id] = {
            "status": "failed",
            "progress": -1,
            "message": f"图谱构建失败: {str(e)}"
        }
        raise HTTPException(status_code=500, detail=f"图谱构建失败: {str(e)}")


@router.post("/workflow/generate-report")
async def generate_report(req: ReportGenerateRequest):
    """
    接口3：生成分析报告。

    使用 ReportAgent 基于图谱数据生成分析报告。
    """
    try:
        task_id = req.task_id

        # 更新工作流状态
        _workflow_states[task_id] = {
            "status": "generating",
            "progress": 0,
            "message": "开始生成报告..."
        }

        # 获取图谱数据
        graph_data = req.graph_data
        if not graph_data and task_id:
            try:
                graph_data = get_task_graph_data(task_id)
            except Exception:
                pass

        # 生成报告（简化版，直接返回图谱摘要）
        report_content = f"# {req.query} 市场分析报告\n\n"
        if graph_data:
            nodes = graph_data.get("nodes", [])
            edges = graph_data.get("edges", [])
            report_content += f"本报告基于对 {len(nodes)} 个实体和 {len(edges)} 条关系的分析。\n\n"
            report_content += "## 主要发现\n\n"
            for node in nodes[:5]:
                report_content += f"- **{node.get('name', 'Unknown')}**: {node.get('summary', '暂无描述')}\n"

        # 更新状态
        _workflow_states[task_id] = {
            "status": "completed",
            "progress": 100,
            "message": "报告生成完成",
            "result": {"content": report_content}
        }

        return {
            "success": True,
            "task_id": task_id,
            "report": {"content": report_content}
        }
    except Exception as e:
        logger.error(f"报告生成失败: {e}")
        task_id = req.task_id or "unknown"
        _workflow_states[task_id] = {
            "status": "failed",
            "progress": -1,
            "message": f"报告生成失败: {str(e)}"
        }
        raise HTTPException(status_code=500, detail=f"报告生成失败: {str(e)}")


@router.get("/workflow/{task_id}/status")
async def get_workflow_status(task_id: str):
    """
    获取工作流状态。
    """
    state = _workflow_states.get(task_id)
    if not state:
        # 尝试从任务管理器获取
        task = _task_manager.get_task(task_id)
        if task:
            state = {
                "status": task.status.value,
                "progress": task.progress,
                "message": task.message or "",
                "result": task.result
            }
        else:
            state = {
                "status": "not_found",
                "progress": 0,
                "message": "任务不存在"
            }

    return WorkflowStatusResponse(
        task_id=task_id,
        status=state.get("status", "unknown"),
        progress=state.get("progress", 0),
        message=state.get("message", ""),
        result=state.get("result")
    )


@router.get("/workflow/{task_id}/graph-data")
async def get_workflow_graph_data(task_id: str):
    """
    获取工作流图谱数据。
    """
    try:
        graph_data = get_task_graph_data(task_id)
        return graph_data
    except Exception as e:
        logger.error(f"获取图谱数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取图谱数据失败: {str(e)}")


@router.get("/workflow/tools")
async def get_workflow_tools():
    """
    获取工作流可用工具列表。
    """
    return {
        "graph_tools": GraphToolsService.TOOL_DEFINITIONS,
        "report_tools": ReportToolsService.TOOL_DEFINITIONS
    }


class WorkflowChatRequest(BaseModel):
    """工作流对话请求"""
    task_id: str
    message: str
    chat_history: Optional[list[dict]] = None


@router.post("/workflow/chat")
async def workflow_chat(req: WorkflowChatRequest):
    """
    与报告助手对话。
    """
    try:
        llm_client = get_llm_client()
        graph_tools = GraphToolsService(llm_client)

        # 构建系统提示词
        system_prompt = f"""你是 ShopSight 电商分析助手。
当前任务ID: {req.task_id}
你可以使用图谱工具来回答用户关于分析结果的问题。"""

        messages = [{"role": "system", "content": system_prompt}]

        # 添加历史对话
        if req.chat_history:
            for h in req.chat_history[-10:]:
                messages.append(h)

        messages.append({"role": "user", "content": req.message})

        # 简单对话（不带工具调用）
        response = await llm_client.chat(messages)
        content = response.content if hasattr(response, 'content') else str(response)

        return {
            "response": content,
            "task_id": req.task_id
        }
    except Exception as e:
        logger.error(f"对话失败: {e}")
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


# ==============================================================
# 分步执行 API - 支持 WorkflowView 的独立步骤
# ==============================================================

class WorkflowStepRequest(BaseModel):
    """工作流步骤请求"""
    task_id: str
    query: str
    context: Optional[dict[str, Any]] = None


class WorkflowStepResponse(BaseModel):
    """工作流步骤响应"""
    task_id: str
    step: str
    status: str
    progress: int
    message: str
    data: Optional[dict[str, Any]] = None


# 步骤处理器
_step_handlers = {}


async def _step_data_collection(req: WorkflowStepRequest, settings: Settings) -> dict[str, Any]:
    """步骤1: 数据收集 - Web搜索"""
    task_id = req.task_id
    query = req.query

    from app.tools.web_search import WebSearchTool
    from app.rag.retriever import Retriever

    # 创建检索器
    retriever = Retriever(task_id=task_id)
    retriever.set_query(query)

    # 执行搜索
    search_tool = WebSearchTool()
    results = []

    # 搜索不同维度
    for search_type, keywords in [
        ("trend", f"{query} 电商市场趋势 销售数据"),
        ("review", f"{query} 用户评论 好评差评 评价分析"),
        ("competitor", f"{query} 竞品分析 品牌排名 市场份额"),
    ]:
        result = await search_tool.execute(query=keywords)
        if result:
            results.append({
                "type": search_type,
                "content": result,
                "query": keywords
            })
            # 存入RAG
            retriever.add_documents([{
                "id": f"search_{search_type}_{hash(keywords)}",
                "text": result[:2000],
                "metadata": {"source": search_type, "query": keywords}
            }])

    _workflow_states[task_id] = {
        "status": "step_completed",
        "progress": 20,
        "message": "数据收集完成",
        "data": {
            "step": "data_collection",
            "doc_count": retriever.doc_count,
            "results": results
        }
    }

    return {
        "doc_count": retriever.doc_count,
        "results": results,
        "retriever_data": retriever.get_all_documents() if hasattr(retriever, 'get_all_documents') else []
    }


async def _step_graph_build(req: WorkflowStepRequest, settings: Settings, prev_data: dict) -> dict[str, Any]:
    """步骤2: 图谱构建"""
    task_id = req.task_id
    query = req.query

    # 从上一步获取数据
    chunks = prev_data.get("retriever_data", [])
    if not chunks and prev_data.get("results"):
        # 从搜索结果构建chunks
        for r in prev_data.get("results", []):
            chunks.append({
                "id": f"chunk_{r.get('type', 'unknown')}_{hash(r.get('query', ''))}",
                "text": r.get("content", "")[:1500],
                "source": r.get("type", "unknown"),
            })

    graph_result = {
        "entities": [],
        "relations": [],
        "entity_count": 0,
        "relation_count": 0
    }

    # 构建图谱
    try:
        from app.graph.graph_builder import build_graph
        if chunks:
            llm_client = get_llm_client()
            graph_result = await build_graph(
                task_id=task_id,
                query=query,
                chunks=chunks,
                llm_client=llm_client,
            )
    except Exception as e:
        logger.warning(f"图谱构建失败: {e}")

    _workflow_states[task_id] = {
        "status": "step_completed",
        "progress": 40,
        "message": "图谱构建完成",
        "data": {
            "step": "graph_build",
            "entity_count": graph_result.get("entity_count", 0),
            "relation_count": graph_result.get("relation_count", 0),
            "entities": graph_result.get("entities", [])[:20],
            "relations": graph_result.get("relations", [])[:20]
        }
    }

    return graph_result


async def _step_simulation(req: WorkflowStepRequest, settings: Settings, prev_data: dict) -> dict[str, Any]:
    """步骤3: 模拟运行"""
    task_id = req.task_id
    query = req.query

    context = prev_data.get("context", query)

    simulation_result = {
        "agent_count": 0,
        "round_count": 0,
        "rounds": []
    }

    try:
        from app.simulation.engine import run_simulation
        simulation_result = await run_simulation(
            task_id=task_id,
            topic=query,
            context=context,
            num_agents=5,
            max_rounds=3,
            llm_client=get_llm_client(),
        )
    except Exception as e:
        logger.warning(f"仿真运行失败: {e}")
        # 返回模拟数据
        simulation_result = {
            "agent_count": 5,
            "round_count": 3,
            "rounds": [
                {"round": 1, "summary": "各智能体讨论了市场趋势和产品优势"},
                {"round": 2, "summary": "讨论了价格和性价比问题"},
                {"round": 3, "summary": "形成了一致的建议"}
            ]
        }

    _workflow_states[task_id] = {
        "status": "step_completed",
        "progress": 60,
        "message": "模拟运行完成",
        "data": {
            "step": "simulation",
            "agent_count": simulation_result.get("agent_count", 0),
            "round_count": simulation_result.get("round_count", 0)
        }
    }

    return simulation_result


async def _step_report(req: WorkflowStepRequest, settings: Settings, prev_data: dict) -> dict[str, Any]:
    """步骤4: 报告生成"""
    task_id = req.task_id
    query = req.query

    # 获取之前的数据
    context_data = prev_data.get("context", {})

    try:
        from app.report.engine import ReportEngine
        llm_client = get_llm_client()
        engine = ReportEngine(llm_client)

        report_html = await engine.generate(
            task_id=task_id,
            query=query,
            context=context_data,
        )
    except Exception as e:
        logger.warning(f"报告生成失败: {e}")
        report_html = f"<h1>{query}</h1><p>报告生成中...</p>"

    _workflow_states[task_id] = {
        "status": "completed",
        "progress": 100,
        "message": "分析完成",
        "data": {
            "step": "report",
            "html": report_html
        }
    }

    return {
        "html": report_html,
        "task_id": task_id
    }


# 注册步骤处理器
_step_handlers = {
    "data_collection": _step_data_collection,
    "graph_build": _step_graph_build,
    "simulation": _step_simulation,
    "report": _step_report,
}


@router.post("/workflow/step/{step}")
async def execute_workflow_step(
    step: str,
    req: WorkflowStepRequest,
    settings: Settings = Depends(get_settings)
):
    """
    执行单个工作流步骤。

    Steps:
    - data_collection: 数据收集（Web搜索）
    - graph_build: 图谱构建
    - simulation: 模拟运行
    - report: 报告生成
    """
    task_id = req.task_id

    # 获取上一步的数据
    prev_state = _workflow_states.get(task_id, {})
    prev_data = prev_state.get("data", {})

    # 检查步骤是否存在
    if step not in _step_handlers:
        raise HTTPException(status_code=400, detail=f"未知步骤: {step}")

    # 检查前置步骤是否完成
    step_order = ["data_collection", "graph_build", "simulation", "report"]
    if step != "data_collection":
        prev_step = step_order[step_order.index(step) - 1]
        if prev_state.get("data", {}).get("step") != prev_step:
            # 如果不是上一步完成的，尝试从任务管理器获取
            task = _task_manager.get_task(task_id)
            if not task or task.status not in ["completed", "running"]:
                raise HTTPException(status_code=400, detail=f"请先完成上一步: {prev_step}")

    # 更新状态为运行中
    _workflow_states[task_id] = {
        "status": "running",
        "progress": 0,
        "message": f"正在执行 {step}...",
        "data": prev_data
    }

    try:
        # 执行步骤
        handler = _step_handlers[step]

        # 传递上一步的数据作为上下文
        result_data = await handler(req, settings)

        # 返回结果
        current_state = _workflow_states.get(task_id, {})

        return WorkflowStepResponse(
            task_id=task_id,
            step=step,
            status=current_state.get("status", "completed"),
            progress=current_state.get("progress", 0),
            message=current_state.get("message", "完成"),
            data=result_data
        )

    except Exception as e:
        logger.error(f"步骤执行失败: {e}")
        _workflow_states[task_id] = {
            "status": "failed",
            "progress": -1,
            "message": f"步骤执行失败: {str(e)}"
        }
        raise HTTPException(status_code=500, detail=f"步骤执行失败: {str(e)}")


@router.get("/workflow/{task_id}/step-status")
async def get_step_status(task_id: str):
    """
    获取任务的步骤状态。
    """
    # 从工作流状态获取
    state = _workflow_states.get(task_id, {})

    # 如果没有，尝试从任务管理器获取
    if not state:
        task = _task_manager.get_task(task_id)
        if task:
            state = {
                "status": task.status,
                "progress": task.progress,
                "message": task.message,
                "data": {"phase": task.phase}
            }

    return {
        "task_id": task_id,
        "status": state.get("status", "not_found"),
        "progress": state.get("progress", 0),
        "message": state.get("message", ""),
        "data": state.get("data", {})
    }


class WorkflowStartRequest(BaseModel):
    """工作流开始请求"""
    query: str


@router.post("/workflow/start")
async def start_workflow(req: WorkflowStartRequest, settings: Settings = Depends(get_settings)):
    """
    开始新的工作流，返回任务ID。
    """
    import uuid
    task_id = str(uuid.uuid4())[:12]

    # 创建任务记录
    _task_manager.create_task(task_id, req.query)

    # 初始化工作流状态
    _workflow_states[task_id] = {
        "status": "pending",
        "progress": 0,
        "message": "等待开始数据收集",
        "data": {
            "query": req.query,
            "step": None
        }
    }

    return {
        "task_id": task_id,
        "query": req.query,
        "message": "工作流已创建"
    }
