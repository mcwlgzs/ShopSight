"""ShopSight 自定义异常模块。

集中定义项目中的所有自定义异常类型，便于错误处理和日志记录。
使用 discriminated union 模式使错误状态可穷举。
"""

from __future__ import annotations

from typing import Any


class ShopSightError(Exception):
    """ShopSight 基础异常类。"""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


# ============================================================
# LLM 相关异常
# ============================================================

class LLMError(ShopSightError):
    """LLM 调用基础异常。"""
    pass


class LLMTimeoutError(LLMError):
    """LLM 请求超时异常。"""
    pass


class LLMRateLimitError(LLMError):
    """LLM 速率限制异常。"""
    pass


class LLMAPIError(LLMError):
    """LLM API 返回错误异常。"""
    pass


# ============================================================
# RAG 相关异常
# ============================================================

class RAGError(ShopSightError):
    """RAG 基础异常。"""
    pass


class VectorStoreError(RAGError):
    """向量存储操作异常。"""
    pass


class EmbeddingError(RAGError):
    """Embedding 生成异常。"""
    pass


class ChunkingError(RAGError):
    """文本分块异常。"""
    pass


class RetrievalError(RAGError):
    """检索异常。"""
    pass


# ============================================================
# Agent 相关异常
# ============================================================

class AgentError(ShopSightError):
    """Agent 基础异常。"""
    pass


class AgentInitError(AgentError):
    """Agent 初始化异常。"""
    pass


class AgentExecutionError(AgentError):
    """Agent 执行异常。"""
    pass


class ToolNotFoundError(AgentError):
    """工具未找到异常。"""
    pass


class ToolExecutionError(AgentError):
    """工具执行异常。"""
    pass


# ============================================================
# 搜索相关异常
# ============================================================

class SearchError(ShopSightError):
    """搜索基础异常。"""
    pass


class SearchProviderError(SearchError):
    """搜索服务提供商异常。"""
    pass


class SearchRateLimitError(SearchError):
    """搜索速率限制异常。"""
    pass


# ============================================================
# 数据库相关异常
# ============================================================

class DatabaseError(ShopSightError):
    """数据库基础异常。"""
    pass


class ConnectionError(DatabaseError):
    """数据库连接异常。"""
    pass


class QueryError(DatabaseError):
    """数据库查询异常。"""
    pass


# ============================================================
# 配置相关异常
# ============================================================

class ConfigError(ShopSightError):
    """配置基础异常。"""
    pass


class ConfigMissingError(ConfigError):
    """配置项缺失异常。"""
    pass


class ConfigValidationError(ConfigError):
    """配置验证失败异常。"""
    pass


# ============================================================
# 任务/编排相关异常
# ============================================================

class TaskError(ShopSightError):
    """任务基础异常。"""
    pass


class TaskNotFoundError(TaskError):
    """任务未找到异常。"""
    pass


class TaskTimeoutError(TaskError):
    """任务执行超时异常。"""
    pass


class TaskCancelledError(TaskError):
    """任务被取消异常。"""
    pass


# ============================================================
# 报告生成异常
# ============================================================

class ReportError(ShopSightError):
    """报告生成基础异常。"""
    pass


class ReportRenderError(ReportError):
    """报告渲染异常。"""
    pass


class ReportCacheError(ReportError):
    """报告缓存异常。"""
    pass


# ============================================================
# 工具函数
# ============================================================

def format_error_chain(exc: Exception) -> str:
    """格式化异常链为可读字符串。"""
    parts = [str(exc)]
    current = exc.__cause__
    while current is not None:
        parts.append(f"  Caused by: {current}")
        current = current.__cause__
    return "\n".join(parts)
