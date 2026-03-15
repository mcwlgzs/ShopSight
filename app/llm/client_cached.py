"""LLM 客户端模块（带缓存支持）。

在原有基础上增加：
- LLM 响应缓存（相同消息避免重复调用）
- 缓存命中率统计
"""

from __future__ import annotations

import logging
from typing import AsyncIterator

import httpx
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import get_settings
from app.core.cache import (
    CacheManager,
    cached_llm_response,
    cache_llm_response,
    get_cache_manager,
)

logger = logging.getLogger(__name__)


class LLMClientWithCache:
    """带缓存的 LLM 客户端。"""

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        settings = get_settings()
        timeout = httpx.Timeout(
            connect=10.0,
            read=float(settings.llm_request_timeout),
            write=10.0,
            pool=5.0,
        )
        http_client = httpx.AsyncClient(
            timeout=timeout, limits=httpx.Limits(max_connections=20, max_keepalive_connections=10)
        )
        self.model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, http_client=http_client)
        self._cache: CacheManager | None = None
        self._stats = {"hits": 0, "misses": 0}

    @property
    def cache_stats(self) -> dict:
        """缓存命中率统计。"""
        total = self._stats["hits"] + self._stats["misses"]
        hit_rate = self._stats["hits"] / total if total > 0 else 0
        return {"hits": self._stats["hits"], "misses": self._stats["misses"], "hit_rate": hit_rate}

    async def _ensure_cache(self) -> CacheManager:
        """确保缓存管理器已初始化。"""
        if self._cache is None:
            self._cache = await get_cache_manager()
        return self._cache

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=retry_if_exception_type((TimeoutError, ConnectionError, httpx.TimeoutException)),
        reraise=True,
    )
    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """同步式对话（带缓存）。"""
        # 尝试从缓存获取
        cache = await self._ensure_cache()
        cached = await cached_llm_response(cache, messages, temperature, max_tokens)
        if cached is not None:
            self._stats["hits"] += 1
            return cached
        self._stats["misses"] += 1

        # 调用 LLM
        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        response_text = resp.choices[0].message.content or ""

        # 缓存响应
        await cache_llm_response(cache, messages, response_text, temperature, max_tokens)

        return response_text

    async def chat_stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """流式对话（不带缓存，因为是流式）。"""
        stream = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
