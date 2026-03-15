"""LLM 客户端模块。

提供与 OpenAI 兼容的异步大模型调用接口，支持重试、流式输出、请求级超时，
可对接 OpenAI、Ollama、vLLM 等任何兼容 API。
"""

from __future__ import annotations

import logging
from typing import AsyncIterator

import httpx
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import get_settings

logger = logging.getLogger(__name__)

# 全局 httpx 客户端实例（用于连接复用）
_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """获取或创建全局 httpx 客户端实例（单例模式）。"""
    global _http_client
    if _http_client is None:
        settings = get_settings()
        timeout = httpx.Timeout(
            connect=10.0,
            read=float(settings.llm_request_timeout),
            write=10.0,
            pool=5.0,
        )
        _http_client = httpx.AsyncClient(
            timeout=timeout,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _http_client


def get_llm_client(model: str | None = None) -> "LLMClient":
    """
    获取 LLM 客户端实例。
    
    根据配置返回真实的 LLMClient 或 MockLLMClient（demo 模式）。
    """
    from app.config import get_settings
    from app.llm.mock import MockLLMClient
    
    settings = get_settings()
    
    if settings.demo_mode:
        return MockLLMClient(default_role="general")
    
    return LLMClient(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=model or settings.llm_model,
    )


async def close_http_client() -> None:
    """关闭全局 httpx 客户端（应用关闭时调用）。"""
    global _http_client
    if _http_client is not None:
        await _http_client.aclose()
        _http_client = None


class LLMClient:
    """OpenAI 兼容的异步 LLM 客户端。"""

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.model = model
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            http_client=get_http_client(),
        )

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
        """同步式对话。超时或连接错误自动重试最多 3 次。"""
        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""

    async def chat_stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """流式对话。按 token 逐步 yield。"""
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
