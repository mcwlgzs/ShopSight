"""并发任务管理器。

支持多任务并发执行：
- asyncio.TaskGroup 并发控制
- 任务状态追踪
- 限流器集成
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class TaskResult:
    """任务结果。"""
    task_id: str
    success: bool
    result: Any = None
    error: str | None = None
    duration_ms: float = 0.0


@dataclass
class TaskContext:
    """任务上下文。"""
    task_id: str
    name: str
    coroutine: Callable
    priority: int = 0  # 优先级，数值越大优先级越高


class ConcurrentTaskManager:
    """并发任务管理器。

    使用 asyncio.Semaphore 控制并发数，
    支持任务优先级调度。
    """

    def __init__(self, max_concurrent: int | None = None) -> None:
        settings = get_settings()
        self._max_concurrent = max_concurrent or settings.max_concurrent_tasks
        self._semaphore = asyncio.Semaphore(self._max_concurrent)
        self._running_tasks: dict[str, asyncio.Task] = {}
        self._results: dict[str, TaskResult] = {}

    @property
    def max_concurrent(self) -> int:
        return self._max_concurrent

    @property
    def running_count(self) -> int:
        """当前运行中的任务数。"""
        return len(self._running_tasks)

    async def submit(
        self,
        task_id: str,
        coroutine: Callable,
        name: str = "",
        priority: int = 0,
    ) -> asyncio.Task:
        """提交一个任务。"""
        # 如果已有同名任务在运行，不重复提交
        if task_id in self._running_tasks:
            logger.debug("任务 %s 已在运行中，跳过", task_id)
            return self._running_tasks[task_id]

        async def _run_with_semaphore():
            async with self._semaphore:
                logger.info("任务开始: %s (并发: %d/%d)", task_id, self.running_count, self._max_concurrent)
                try:
                    result = await coroutine()
                    self._results[task_id] = TaskResult(
                        task_id=task_id,
                        success=True,
                        result=result,
                    )
                    return result
                except asyncio.CancelledError:
                    self._results[task_id] = TaskResult(
                        task_id=task_id,
                        success=False,
                        error="Task cancelled",
                    )
                    raise
                except Exception as e:
                    logger.error("任务 %s 失败: %s", task_id, e, exc_info=True)
                    self._results[task_id] = TaskResult(
                        task_id=task_id,
                        success=False,
                        error=str(e),
                    )
                    raise
                finally:
                    self._running_tasks.pop(task_id, None)
                    logger.info("任务完成: %s (剩余运行: %d)", task_id, self.running_count)

        task = asyncio.create_task(_run_with_semaphore(), name=name or task_id)
        self._running_tasks[task_id] = task
        return task

    async def submit_batch(
        self,
        tasks: list[TaskContext],
    ) -> list[TaskResult]:
        """批量提交任务（按优先级排序后并发执行）。"""
        if not tasks:
            return []

        # 按优先级排序
        tasks_sorted = sorted(tasks, key=lambda t: t.priority, reverse=True)

        # 创建任务协程
        coroutines = []
        for tc in tasks_sorted:
            coroutines.append(
                self.submit(tc.task_id, tc.coroutine, tc.name, tc.priority)
            )

        # 并发执行
        results = await asyncio.gather(*[c for c in coroutines], return_exceptions=True)

        # 整理结果
        output = []
        for i, tc in enumerate(tasks_sorted):
            result = results[i]
            if isinstance(result, Exception):
                output.append(TaskResult(
                    task_id=tc.task_id,
                    success=False,
                    error=str(result),
                ))
            else:
                output.append(self._results.get(tc.task_id, TaskResult(
                    task_id=tc.task_id,
                    success=True,
                    result=result,
                )))

        return output

    def get_result(self, task_id: str) -> TaskResult | None:
        """获取任务结果。"""
        return self._results.get(task_id)

    async def cancel(self, task_id: str) -> bool:
        """取消任务。"""
        task = self._running_tasks.get(task_id)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            return True
        return False

    async def cancel_all(self) -> None:
        """取消所有运行中的任务。"""
        for task in list(self._running_tasks.values()):
            task.cancel()
        # 等待所有任务取消
        if self._running_tasks:
            await asyncio.gather(
                *[asyncio.create_task(t) for t in self._running_tasks.values()],
                return_exceptions=True,
            )

    def clear_results(self) -> None:
        """清除历史结果。"""
        self._results.clear()


# ------------------------------------------------------------------
# 全局实例
# ------------------------------------------------------------------

_task_manager: ConcurrentTaskManager | None = None


def get_concurrent_task_manager() -> ConcurrentTaskManager:
    """获取并发任务管理器单例。"""
    global _task_manager
    if _task_manager is None:
        _task_manager = ConcurrentTaskManager()
    return _task_manager
