"""Celery 任务队列模块。

将长时间运行的任务放入 Celery 队列：
- 报告生成任务
- RAG 索引构建任务
- Agent 分析任务
"""

from __future__ import annotations

from celery import Celery

from app.config import get_settings


# 创建 Celery 应用
def create_celery_app() -> Celery:
    """创建 Celery 应用。"""
    settings = get_settings()

    app = Celery(
        "shopsight",
        broker=settings.celery_broker_url or "redis://localhost:6379/1",
        backend=settings.celery_result_backend or "redis://localhost:6379/2",
    )

    # 配置
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=3600,  # 1小时超时
        task_soft_time_limit=3000,  # 50分钟软超时
        worker_prefetch_multiplier=1,  # 每次只取一个任务
        worker_max_tasks_per_child=100,  # 每个 worker 最多处理 100 个任务后重启
    )

    return app


celery_app = create_celery_app()


# ------------------------------------------------------------------
# 任务定义
# ------------------------------------------------------------------


@celery_app.task(bind=True, name="shopsight.analyze")
def analyze_task(self, query: str, task_id: str) -> dict:
    """分析任务。"""
    import asyncio

    from app.core.orchestrator import TaskOrchestrator
    from app.config import get_settings

    settings = get_settings()
    orchestrator = TaskOrchestrator(settings)

    async def run():
        state, html = await orchestrator.execute(query)
        return {
            "task_id": task_id,
            "status": state.status.value,
            "html": html,
            "error": state.error,
        }

    return asyncio.run(run())


@celery_app.task(bind=True, name="shopsight.build_index")
def build_index_task(self, texts: list[str], task_id: str) -> dict:
    """构建 RAG 索引任务。"""
    from app.rag.retriever import Retriever

    retriever = Retriever(task_id=task_id)
    count = 0
    for text in texts:
        count += retriever.ingest(text)

    return {
        "task_id": task_id,
        "doc_count": count,
    }


@celery_app.task(bind=True, name="shopsight.export_report")
def export_report_task(self, task_id: str, format: str = "pdf") -> dict:
    """导出报告任务。"""
    from app.db.repo import TaskRepository
    import asyncio

    async def run():
        repo = TaskRepository()
        task = await repo.get_task(task_id)
        if not task:
            return {"error": "Task not found"}

        # TODO: 实现 PDF/DOCX 导出
        return {"task_id": task_id, "format": format, "status": "completed"}

    return asyncio.run(run())
