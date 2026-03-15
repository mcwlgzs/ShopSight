"""
任务管理器 - 线程安全的全局任务生命周期追踪。

支持任务创建、状态更新、进度追踪、Agent 日志记录。
适配 ShopSight 的异步分析流程。

用法:
    manager = TaskManager()
    task = manager.create_task("扫地机器人", task_type="analysis")
    manager.update_progress(task.task_id, 30, "Agent 分析中...")
    manager.complete_task(task.task_id, result={...})
"""

from __future__ import annotations

import threading
import time
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class TaskType(str, Enum):
    """任务类型枚举"""
    ANALYSIS = "analysis"           # 完整分析流程
    RAG_INGEST = "rag_ingest"       # RAG 数据入库
    REPORT_GEN = "report_generate"  # 报告生成


class TaskProgress(str, Enum):
    """任务进度阶段"""
    CREATED = "created"                   # 任务已创建
    QUERY_PARSING = "query_parsing"       # 查询解析中
    AGENT_SEARCHING = "agent_searching"   # Agent 联网搜索中
    RAG_INGESTING = "rag_ingesting"       # RAG 知识入库中
    FORUM_DEBATING = "forum_debating"     # 论坛辩论中
    REPORT_GENERATING = "report_generating"  # 报告生成中
    COMPLETED = "completed"               # 已完成
    FAILED = "failed"                     # 失败


@dataclass
class AgentLog:
    """单条 Agent 操作日志"""
    timestamp: float            # Unix 时间戳
    agent_name: str             # Agent 名称
    action: str                 # 操作类型: search / ingest / retrieve / llm_call / error
    detail: str                 # 操作详情
    duration_ms: float = 0.0    # 操作耗时（毫秒）
    metadata: dict = field(default_factory=dict)  # 附加信息


@dataclass
class TaskRecord:
    """一次分析任务的完整记录"""
    task_id: str                            # 任务唯一 ID
    query: str                              # 用户查询
    task_type: str = "analysis"             # 任务类型
    status: str = "pending"                 # 当前状态
    phase: str = TaskProgress.CREATED       # 当前阶段
    progress: int = 0                       # 进度百分比 (0-100)
    message: str = ""                       # 当前阶段描述
    created_at: float = 0.0                 # 创建时间
    updated_at: float = 0.0                 # 最后更新时间
    completed_at: float = 0.0               # 完成时间
    agent_logs: list[AgentLog] = field(default_factory=list)  # Agent 操作日志
    result: dict = field(default_factory=dict)    # 任务结果
    error: str | None = None                # 错误信息
    rag_doc_count: int = 0                  # RAG 知识库文档数
    agents_completed: list[str] = field(default_factory=list)  # 已完成的 Agent


class TaskManager:
    """
    全局任务管理器（单例模式，线程安全）。

    提供任务的全生命周期管理：
    - 创建任务 → 更新进度 → 添加日志 → 标记完成/失败
    - 查询历史任务列表
    - 获取 Agent 操作日志

    使用内存存储（可扩展为 DB）。
    """

    _instance: TaskManager | None = None
    _lock = threading.Lock()

    def __new__(cls) -> TaskManager:
        """单例模式 - 保证全局只有一个 TaskManager"""
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._tasks: dict[str, TaskRecord] = {}  # task_id → TaskRecord
        self._task_lock = threading.Lock()
        self._max_tasks = 100  # 最大保留任务数
        self._initialized = True
        logger.info("TaskManager 初始化完成 (最大保留 %d 条任务)", self._max_tasks)

    def create_task(self, task_id: str, query: str, task_type: str = "analysis") -> TaskRecord:
        """创建新任务并返回 TaskRecord"""
        now = time.time()
        record = TaskRecord(
            task_id=task_id,
            query=query,
            task_type=task_type,
            status="running",
            phase=TaskProgress.CREATED,
            progress=0,
            message="任务已创建，正在初始化分析流程...",
            created_at=now,
            updated_at=now,
        )
        with self._task_lock:
            self._tasks[task_id] = record
            self._evict_old_tasks()
        logger.info("[TaskManager] 创建任务 %s: %s", task_id, query)
        return record

    def update_progress(
        self,
        task_id: str,
        progress: int,
        message: str = "",
        phase: str = "",
    ) -> None:
        """更新任务进度（0-100）和阶段描述"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.progress = min(100, max(0, progress))
            task.updated_at = time.time()
            if message:
                task.message = message
            if phase:
                task.phase = phase
        logger.debug("[TaskManager] 任务 %s 进度: %d%% - %s", task_id, progress, message)

    def add_agent_log(
        self,
        task_id: str,
        agent_name: str,
        action: str,
        detail: str,
        duration_ms: float = 0.0,
        metadata: dict | None = None,
        *,
        tool_name: str | None = None,
        params: dict | None = None,
        section_index: int | None = None,
        tool_count: int | None = None,
    ) -> None:
        """添加 Agent 操作日志。支持 AgentTimeline 所需字段：tool_name, params, section_index, tool_count。"""
        meta = dict(metadata or {})
        if tool_name is not None:
            meta["tool_name"] = tool_name
        if params is not None:
            meta["params"] = params
        if section_index is not None:
            meta["section_index"] = section_index
        if tool_count is not None:
            meta["tool_count"] = tool_count

        log_entry = AgentLog(
            timestamp=time.time(),
            agent_name=agent_name,
            action=action,
            detail=detail,
            duration_ms=duration_ms,
            metadata=meta,
        )
        with self._task_lock:
            task = self._tasks.get(task_id)
            if task:
                task.agent_logs.append(log_entry)

    def mark_agent_completed(self, task_id: str, agent_name: str) -> None:
        """标记某个 Agent 已完成分析"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if task and agent_name not in task.agents_completed:
                task.agents_completed.append(agent_name)

    def update_rag_count(self, task_id: str, doc_count: int) -> None:
        """更新 RAG 知识库文档计数"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if task:
                task.rag_doc_count = doc_count

    def complete_task(self, task_id: str, result: dict | None = None) -> None:
        """标记任务成功完成"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.status = "completed"
            task.phase = TaskProgress.COMPLETED
            task.progress = 100
            task.message = "分析完成"
            task.completed_at = time.time()
            if result:
                task.result = result
        logger.info("[TaskManager] 任务 %s 已完成", task_id)

    def fail_task(self, task_id: str, error: str) -> None:
        """标记任务失败"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.status = "failed"
            task.phase = TaskProgress.FAILED
            task.error = error
            task.completed_at = time.time()
            task.message = f"分析失败: {error}"
        logger.error("[TaskManager] 任务 %s 失败: %s", task_id, error)

    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        with self._task_lock:
            task = self._tasks.get(task_id)
            if not task:
                return False
            if task.status == "completed" or task.status == "failed":
                return False
            task.status = "cancelled"
            task.phase = TaskProgress.FAILED
            task.error = "任务被用户取消"
            task.completed_at = time.time()
            task.message = "任务已取消"
        logger.info("[TaskManager] 任务 %s 已取消", task_id)
        return True

    def get_task(self, task_id: str) -> TaskRecord | None:
        """获取单个任务记录"""
        return self._tasks.get(task_id)

    def get_task_dict(self, task_id: str) -> dict | None:
        """获取任务记录的字典表示（用于 API 返回）"""
        task = self._tasks.get(task_id)
        if not task:
            return None
        return self._task_to_dict(task)

    def list_tasks(self, limit: int = 20) -> list[dict]:
        """获取最近的任务列表（按创建时间倒序）"""
        with self._task_lock:
            sorted_tasks = sorted(
                self._tasks.values(),
                key=lambda t: t.created_at,
                reverse=True,
            )
            return [self._task_to_dict(t) for t in sorted_tasks[:limit]]

    def get_agent_logs(self, task_id: str) -> list[dict]:
        """获取指定任务的所有 Agent 日志。兼容 AgentTimeline 所需字段。"""
        task = self._tasks.get(task_id)
        if not task:
            return []
        result = []
        for log in task.agent_logs:
            entry = {
                "agent": log.agent_name,
                "action": log.action,
                "detail": log.detail,
                "duration_ms": log.duration_ms,
                "ts": log.timestamp,
                "timestamp": log.timestamp,
                "agent_name": log.agent_name,
                "metadata": log.metadata,
            }
            for key in ("tool_name", "params", "section_index", "tool_count"):
                if key in log.metadata:
                    entry[key] = log.metadata[key]
            result.append(entry)
        return result

    def _task_to_dict(self, task: TaskRecord) -> dict:
        """将 TaskRecord 转换为 API 友好的字典"""
        end = task.completed_at if task.completed_at > 0 else time.time()
        elapsed = end - task.created_at
        return {
            "task_id": task.task_id,
            "query": task.query,
            "task_type": task.task_type,
            "status": task.status,
            "phase": task.phase,
            "progress": task.progress,
            "message": task.message,
            "created_at": task.created_at,
            "updated_at": task.updated_at,
            "completed_at": task.completed_at,
            "elapsed_seconds": round(elapsed, 2),
            "rag_doc_count": task.rag_doc_count,
            "agents_completed": task.agents_completed,
            "agent_log_count": len(task.agent_logs),
            "error": task.error,
        }

    def _evict_old_tasks(self) -> None:
        """淘汰最旧的任务，保持内存占用可控"""
        if len(self._tasks) <= self._max_tasks:
            return
        sorted_ids = sorted(
            self._tasks.keys(),
            key=lambda tid: self._tasks[tid].created_at,
        )
        for tid in sorted_ids[: len(self._tasks) - self._max_tasks]:
            del self._tasks[tid]
            logger.debug("[TaskManager] 淘汰旧任务: %s", tid)


def get_task_manager() -> TaskManager:
    """获取全局 TaskManager 单例。"""
    return TaskManager()
