"""Agent 任务日志记录器。

为每个 Agent 任务创建独立的日志文件，记录详细执行过程：
- 工具调用（搜索、检索等）
- LLM 响应
- 反思过程
- 中间结果

参考 MiroFish 的 ReportLogger 设计。
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import get_settings

logger_prefix = "agent_logger"


def get_agent_logger(agent_id: str, agent_type: str = "general") -> "AgentLogger":
    """获取指定 Agent 的日志记录器。

    Args:
        agent_id: Agent 唯一标识（如任务ID、报告ID）
        agent_type: Agent 类型（如 trend, review, competitor）

    Returns:
        AgentLogger 实例
    """
    return AgentLogger(agent_id, agent_type)


class AgentLogger:
    """Agent 任务日志记录器。

    在 logs/agents/ 目录下为每个任务创建独立的日志文件，
    记录 JSONL 格式的详细执行过程。
    """

    def __init__(self, agent_id: str, agent_type: str = "general"):
        """初始化 Agent 日志记录器。

        Args:
            agent_id: Agent 唯一标识
            agent_type: Agent 类型
        """
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.start_time = datetime.now()

        # 日志目录
        settings = get_settings()
        log_dir = Path("logs") / "agents" / agent_type
        log_dir.mkdir(parents=True, exist_ok=True)

        # 日志文件路径
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        self.log_file = log_dir / f"{agent_id}_{timestamp}.jsonl"

    def _get_elapsed_time(self) -> float:
        """获取从开始到现在的耗时（秒）"""
        return (datetime.now() - self.start_time).total_seconds()

    def _write(self, action: str, details: dict, stage: str = "running"):
        """写入日志条目。

        Args:
            action: 动作类型
            details: 详细信息
            stage: 执行阶段
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "elapsed_seconds": round(self._get_elapsed_time(), 2),
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "action": action,
            "stage": stage,
            "details": details,
        }

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            # 日志写入失败不应影响主流程
            import logging

            logging.warning(f"Failed to write agent log: {e}")

    def log_start(self, task_description: str, query: str, config: dict = None):
        """记录任务开始。

        Args:
            task_description: 任务描述
            query: 用户查询
            config: 配置参数
        """
        self._write(
            "task_start",
            {
                "task_description": task_description,
                "query": query,
                "config": config or {},
            },
            stage="started",
        )

    def log_tool_call(
        self,
        tool_name: str,
        tool_input: dict,
        result: str = None,
        error: str = None,
    ):
        """记录工具调用。

        Args:
            tool_name: 工具名称
            tool_input: 工具输入参数
            result: 工具返回结果
            error: 错误信息
        """
        self._write(
            "tool_call",
            {
                "tool_name": tool_name,
                "tool_input": tool_input,
                "result": result[:2000] if result else None,  # 截断长结果
                "error": error,
            },
            stage="tool_executing" if not result and not error else "tool_completed",
        )

    def log_llm_request(self, prompt: str, model: str = None):
        """记录 LLM 请求。

        Args:
            prompt: 请求的提示词
            model: 使用的模型
        """
        self._write(
            "llm_request",
            {
                "prompt": prompt[:2000],  # 截断长提示
                "model": model,
            },
            stage="llm_calling",
        )

    def log_llm_response(
        self, response: str, tokens_used: int = None, model: str = None
    ):
        """记录 LLM 响应。

        Args:
            response: LLM 响应内容
            tokens_used: 使用的 token 数量
            model: 使用的模型
        """
        self._write(
            "llm_response",
            {
                "response": response[:2000],  # 截断长响应
                "tokens_used": tokens_used,
                "model": model,
            },
            stage="llm_completed",
        )

    def log_reflection(self, thought: str, conclusion: str):
        """记录反思过程。

        Args:
            thought: 思考内容
            conclusion: 结论
        """
        self._write(
            "reflection",
            {"thought": thought, "conclusion": conclusion},
            stage="reflecting",
        )

    def log_section_complete(self, section_title: str, content_summary: str):
        """记录章节完成。

        Args:
            section_title: 章节标题
            content_summary: 内容摘要
        """
        self._write(
            "section_complete",
            {"section_title": section_title, "content_summary": content_summary[:500]},
            stage="section_completed",
        )

    def log_error(self, error: str, stack_trace: str = None):
        """记录错误。

        Args:
            error: 错误信息
            stack_trace: 堆栈跟踪
        """
        self._write(
            "error",
            {"error": error, "stack_trace": stack_trace[:2000] if stack_trace else None},
            stage="error",
        )

    def log_complete(self, result_summary: str, success: bool = True):
        """记录任务完成。

        Args:
            result_summary: 结果摘要
            success: 是否成功
        """
        self._write(
            "task_complete",
            {
                "result_summary": result_summary[:1000],
                "success": success,
                "total_duration_seconds": round(self._get_elapsed_time(), 2),
            },
            stage="completed" if success else "failed",
        )

    def get_log_file_path(self) -> str:
        """获取日志文件路径。

        Returns:
            日志文件绝对路径
        """
        return str(self.log_file.absolute())


def list_agent_logs(agent_type: str = None, limit: int = 10) -> list[dict]:
    """列出 Agent 日志文件。

    Args:
        agent_type: Agent 类型过滤（可选）
        limit: 返回数量限制

    Returns:
        日志文件信息列表
    """
    log_dir = Path("logs") / "agents"
    if not log_dir.exists():
        return []

    logs = []
    for type_dir in log_dir.iterdir():
        if not type_dir.is_dir():
            continue
        if agent_type and type_dir.name != agent_type:
            continue

        for log_file in sorted(type_dir.glob("*.jsonl"), reverse=True)[:limit]:
            stat = log_file.stat()
            logs.append(
                {
                    "agent_type": type_dir.name,
                    "log_file": str(log_file.name),
                    "path": str(log_file),
                    "size_bytes": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                }
            )

    return logs[:limit]
