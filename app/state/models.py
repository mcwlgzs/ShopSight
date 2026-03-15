"""ShopSight 状态模型模块。

本模块定义任务、Agent、论坛消息等核心数据模型，用于在分析流程中
追踪任务状态、Agent 输出和论坛讨论记录。采用 Pydantic 进行数据校验与序列化。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """任务状态枚举。表示分析任务在生命周期中的当前阶段。"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentRole(str, Enum):
    """Agent 角色枚举。对应三种分析维度：趋势、评论、竞品。"""
    TREND = "trend"
    REVIEW = "review"
    COMPETITOR = "competitor"


class ForumMessage(BaseModel):
    """论坛发言消息模型。记录单个 Agent 在某一轮的发言内容及元信息。"""
    agent_name: str
    content: str
    round_num: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentOutput(BaseModel):
    """Agent 输出模型。封装单个 Agent 的分析结果、原始段落及错误信息。"""
    agent_name: str
    role: AgentRole
    summary: str
    raw_sections: list[str] = Field(default_factory=list)
    error: str | None = None

    @property
    def succeeded(self) -> bool:
        """判断 Agent 是否成功完成分析（无错误）。"""
        return self.error is None


class AgentState(BaseModel):
    """Agent 状态模型。追踪单个 Agent 的当前轮次、状态及历史输出。"""
    agent_name: str
    role: AgentRole
    status: TaskStatus = TaskStatus.PENDING
    current_round: int = 0
    outputs: list[str] = Field(default_factory=list)


class TaskState(BaseModel):
    """任务状态模型。表示整个分析任务的完整状态，包含所有 Agent 及论坛消息。"""
    task_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    query: str
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agent_states: dict[str, AgentState] = Field(default_factory=dict)
    forum_messages: list[ForumMessage] = Field(default_factory=list)
    report_html: str | None = None
    simulation_result: dict | None = None  # 多智能体仿真结果
    error: str | None = None

    def add_event(self, event: str) -> str:
        """为事件字符串添加任务 ID 前缀，便于日志追踪。"""
        return f"[{self.task_id}] {event}"
