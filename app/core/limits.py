from __future__ import annotations

import asyncio
import threading

from app.config import get_settings


class Limiters:
    """并发限流器，默认从 Settings 读取配置。"""

    def __init__(self) -> None:
        s = get_settings()
        # 默认值如果配置中不存在
        self.qdrant = threading.Semaphore(getattr(s, 'limit_qdrant', 10))
        self.neo4j = threading.Semaphore(getattr(s, 'limit_neo4j', 5))
        self.llm = threading.Semaphore(getattr(s, 'limit_llm', 10))
        self.web = threading.Semaphore(getattr(s, 'limit_web', 20))


class AgentConcurrencyLimiter:
    """异步并发限制器 - 用于限制同时运行的 Agent 数量。

    使用 asyncio.Semaphore 实现，确保系统资源不会被过多并发请求耗尽。
    """

    def __init__(self, max_concurrent: int = 3) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent)

    async def __aenter__(self) -> "AgentConcurrencyLimiter":
        await self._semaphore.acquire()
        return self

    async def __aexit__(self, *args: object) -> None:
        self._semaphore.release()
