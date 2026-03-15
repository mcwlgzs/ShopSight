"""数据库模型定义模块。

本模块定义 SQLAlchemy ORM 模型，用于持久化分析任务元数据及结果。
设计意图：TaskRecord 表存储每次分析任务的 ID、查询词、状态、报告 HTML、错误信息及时间戳，
支持异步查询和状态轮询。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类，所有模型继承此类。"""
    pass


class TaskRecord(Base):
    """分析任务记录表。

    持久化分析任务的元数据与结果，包括任务 ID、查询词、状态、报告 HTML、错误信息及时间戳。
    """

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(unique=True, index=True)
    query: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    phase: Mapped[str] = mapped_column(default="created")
    progress: Mapped[int] = mapped_column(default=0)
    rag_doc_count: Mapped[int] = mapped_column(default=0)
    elapsed_seconds: Mapped[float] = mapped_column(default=0.0)
    report_html: Mapped[str | None] = mapped_column(Text, default=None)
    error: Mapped[str | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(default=None)


class ReportCacheRecord(Base):
    """
    报告缓存表（用于 Report Chat / 下载 / 章节解析等）。

    说明：
    - 与 tasks 表分离，避免 tasks 表频繁增字段导致迁移复杂
    - report_summary 为纯文本摘要（用于对话上下文）
    - agent_logs_json 为 JSON 字符串（前端时间线/调试）
    """

    __tablename__ = "report_cache"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(unique=True, index=True)
    report_summary: Mapped[str] = mapped_column(Text, default="")
    agent_logs_json: Mapped[str] = mapped_column(Text, default="[]")
    report_html: Mapped[str] = mapped_column(Text, default="")
    rag_doc_count: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class FeedbackRecord(Base):
    """
    用户反馈表 - 用于收集用户对分析报告的反馈。
    """

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(index=True)
    rating: Mapped[int] = mapped_column(default=0)  # 1-5 评分
    feedback_type: Mapped[str] = mapped_column(default="general")  # general, accuracy, usefulness, speed
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
