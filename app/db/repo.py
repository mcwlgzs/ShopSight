from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select

from app.db.engine import get_session_factory
from app.db.models import ReportCacheRecord, TaskRecord

logger = logging.getLogger(__name__)


async def upsert_task_record(
    *,
    task_id: str,
    query: str,
    status: str,
    report_html: str | None = None,
    error: str | None = None,
    completed_at: datetime | None = None,
    phase: str | None = None,
    progress: int | None = None,
    rag_doc_count: int | None = None,
    elapsed_seconds: float | None = None,
) -> None:
    """写入/更新任务记录（用于历史、重启后可查询）。"""
    session_factory = get_session_factory()
    async with session_factory() as session:
        existing = await session.scalar(select(TaskRecord).where(TaskRecord.task_id == task_id))
        if existing is None:
            existing = TaskRecord(task_id=task_id, query=query, status=status)
            session.add(existing)
        else:
            existing.query = query
            existing.status = status
        existing.report_html = report_html
        existing.error = error
        if completed_at is not None:
            existing.completed_at = completed_at
        if phase is not None:
            existing.phase = phase
        if progress is not None:
            existing.progress = progress
        if rag_doc_count is not None:
            existing.rag_doc_count = rag_doc_count
        if elapsed_seconds is not None:
            existing.elapsed_seconds = elapsed_seconds
        await session.commit()


async def save_report_cache(
    *,
    task_id: str,
    report_summary: str,
    agent_logs: list[dict] | None = None,
    report_html: str = "",
    rag_doc_count: int = 0,
) -> None:
    """写入/更新报告缓存（Report Chat/下载/章节等使用）。"""
    session_factory = get_session_factory()
    agent_logs_json = json.dumps(agent_logs or [], ensure_ascii=False)
    async with session_factory() as session:
        existing = await session.scalar(select(ReportCacheRecord).where(ReportCacheRecord.task_id == task_id))
        if existing is None:
            existing = ReportCacheRecord(
                task_id=task_id,
                report_summary=report_summary[:8000],
                agent_logs_json=agent_logs_json,
                report_html=report_html or "",
                rag_doc_count=rag_doc_count,
            )
            session.add(existing)
        else:
            existing.report_summary = report_summary[:8000]
            existing.agent_logs_json = agent_logs_json
            if report_html:
                existing.report_html = report_html
            existing.rag_doc_count = rag_doc_count
        await session.commit()


async def get_history(limit: int = 20) -> list[dict[str, Any]]:
    """返回最近任务历史（只投影 id/query/ts，避免拉全行）。"""
    session_factory = get_session_factory()
    async with session_factory() as session:
        stmt = (
            select(TaskRecord.task_id, TaskRecord.query, TaskRecord.status, TaskRecord.created_at)
            .order_by(TaskRecord.created_at.desc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()
        return [
            {"id": r.task_id, "query": r.query, "status": r.status, "ts": r.created_at.timestamp()}
            for r in rows
        ]


async def get_report_cache(task_id: str) -> dict[str, Any] | None:
    """从 DB 读取报告缓存。"""
    session_factory = get_session_factory()
    async with session_factory() as session:
        r = await session.scalar(select(ReportCacheRecord).where(ReportCacheRecord.task_id == task_id))
        if r is None:
            return None
        try:
            agent_logs = json.loads(r.agent_logs_json or "[]")
        except json.JSONDecodeError:
            agent_logs = []
        return {
            "task_id": r.task_id,
            "report_summary": r.report_summary or "",
            "agent_logs": agent_logs,
            "report_html": r.report_html or "",
            "rag_doc_count": r.rag_doc_count,
            "ts": r.updated_at.timestamp(),
        }


async def save_feedback(
    task_id: str,
    rating: int,
    comment: str = "",
    feedback_type: str = "general",
) -> None:
    """保存用户反馈。"""
    from datetime import datetime
    from app.db.models import FeedbackRecord

    session_factory = get_session_factory()
    async with session_factory() as session:
        feedback = FeedbackRecord(
            task_id=task_id,
            rating=rating,
            comment=comment,
            feedback_type=feedback_type,
            created_at=datetime.now(),
        )
        session.add(feedback)
        await session.commit()


async def get_feedback_stats() -> dict[str, Any]:
    """获取反馈统计数据。"""
    from sqlalchemy import func, select
    from app.db.models import FeedbackRecord

    session_factory = get_session_factory()
    async with session_factory() as session:
        # 统计评分分布
        stmt = select(
            FeedbackRecord.rating,
            func.count(FeedbackRecord.id)
        ).group_by(FeedbackRecord.rating)
        rows = (await session.execute(stmt)).all()

        rating_dist = {str(r.rating): r.count for r in rows}

        # 统计总数
        total = sum(rating_dist.values())

        # 统计类型分布
        stmt_type = select(
            FeedbackRecord.feedback_type,
            func.count(FeedbackRecord.id)
        ).group_by(FeedbackRecord.feedback_type)
        rows_type = (await session.execute(stmt_type)).all()
        type_dist = {r.feedback_type: r.count for r in rows_type}

        # 平均评分
        avg_rating = 0.0
        if total > 0:
            avg_rating = sum(int(k) * v for k, v in rating_dist.items()) / total

        return {
            "total": total,
            "avg_rating": round(avg_rating, 2),
            "rating_distribution": rating_dist,
            "type_distribution": type_dist,
        }

