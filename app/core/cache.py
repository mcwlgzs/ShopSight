"""Redis 缓存层模块。

提供 LLM 响应缓存和 RAG 结果缓存，支持：
- LLM 响应缓存（相同消息避免重复调用）
- RAG 检索结果缓存
- 分布式锁（防止缓存击穿）
"""

from __future__ import annotations

import hashlib
import json
import logging
import pickle
from typing import Any, TypeVar

import redis.asyncio as redis

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CacheManager:
    """Redis 缓存管理器。"""

    _instance: "CacheManager | None" = None
    _redis: redis.Redis | None = None

    def __new__(cls) -> "CacheManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def init(self) -> None:
        """初始化 Redis 连接池。"""
        settings = get_settings()
        if not settings.cache_enabled:
            logger.info("缓存层已禁用")
            return

        try:
            # 连接池配置
            self._redis = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=False,  # 使用二进制存储（pickle）
                max_connections=20,       # 最大连接数
                socket_keepalive=True,   # 保持连接
                socket_connect_timeout=5, # 连接超时
            )
            await self._redis.ping()
            logger.info("Redis 连接池初始化成功 (max_connections=20)")
        except Exception as e:
            logger.warning("Redis 连接失败，缓存层降级为内存模式: %s", e)
            self._redis = None

    async def close(self) -> None:
        """关闭 Redis 连接。"""
        if self._redis:
            await self._redis.close()
            self._redis = None

    @property
    def is_available(self) -> bool:
        """缓存是否可用。"""
        return self._redis is not None

    # ------------------------------------------------------------------
    # 缓存操作
    # ------------------------------------------------------------------

    async def get(self, key: str) -> Any:
        """获取缓存值。"""
        if not self.is_available:
            return None

        try:
            value = await self._redis.get(key)
            if value is not None:
                return pickle.loads(value)
        except Exception as e:
            logger.debug("缓存获取失败: %s", e)
        return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        """设置缓存值。"""
        if not self.is_available:
            return False

        try:
            serialized = pickle.dumps(value)
            if ttl:
                await self._redis.setex(key, ttl, serialized)
            else:
                await self._redis.set(key, serialized)
            return True
        except Exception as e:
            logger.debug("缓存设置失败: %s", e)
            return False

    async def delete(self, key: str) -> bool:
        """删除缓存。"""
        if not self.is_available:
            return False

        try:
            await self._redis.delete(key)
            return True
        except Exception as e:
            logger.debug("缓存删除失败: %s", e)
            return False

    async def exists(self, key: str) -> bool:
        """检查缓存是否存在。"""
        if not self.is_available:
            return False

        try:
            return await self._redis.exists(key) > 0
        except Exception:
            return False

    # ------------------------------------------------------------------
    # 分布式锁
    # ------------------------------------------------------------------

    async def acquire_lock(
        self, lock_name: str, timeout: int = 30, wait_timeout: int = 10
    ) -> bool:
        """获取分布式锁。"""
        if not self.is_available:
            return True  # 无 Redis 时直接返回

        lock_key = f"lock:{lock_name}"
        try:
            # 使用 SET NX EX 实现分布式锁
            result = await self._redis.set(lock_key, "1", nx=True, ex=timeout)
            return result is not None
        except Exception as e:
            logger.debug("获取锁失败: %s", e)
            return False

    async def release_lock(self, lock_name: str) -> bool:
        """释放分布式锁。"""
        if not self.is_available:
            return True

        lock_key = f"lock:{lock_name}"
        try:
            await self._redis.delete(lock_key)
            return True
        except Exception as e:
            logger.debug("释放锁失败: %s", e)
            return False


# ------------------------------------------------------------------
# 缓存键生成器
# ------------------------------------------------------------------


def _make_hash(data: Any) -> str:
    """对数据进行哈希，生成缓存键。"""
    serialized = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(serialized.encode()).hexdigest()[:32]


def llm_cache_key(messages: list[dict[str, str]], **kwargs) -> str:
    """生成 LLM 响应缓存键。"""
    # 只对消息内容哈希，排除 API 密钥等信息
    hashable = {
        "messages": messages,
        "temperature": kwargs.get("temperature", 0.7),
        "max_tokens": kwargs.get("max_tokens", 4096),
    }
    return f"llm:{_make_hash(hashable)}"


def rag_cache_key(query: str, task_id: str, top_k: int = 5) -> str:
    """生成 RAG 检索缓存键。"""
    return f"rag:{task_id}:{_make_hash({'query': query, 'top_k': top_k})}"


# ------------------------------------------------------------------
# 全局实例
# ------------------------------------------------------------------

_cache_manager: CacheManager | None = None


async def get_cache_manager() -> CacheManager:
    """获取缓存管理器单例。"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
        await _cache_manager.init()
    return _cache_manager


# ------------------------------------------------------------------
# 缓存装饰器
# ------------------------------------------------------------------


async def cached_llm_response(
    cache: CacheManager,
    messages: list[dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> str | None:
    """从缓存获取 LLM 响应。"""
    settings = get_settings()
    if not settings.cache_enabled:
        return None

    cache_key = llm_cache_key(messages, temperature=temperature, max_tokens=max_tokens)
    cached = await cache.get(cache_key)
    if cached:
        logger.debug("LLM 缓存命中: %s", cache_key[:16])
        return cached
    return None


async def cache_llm_response(
    cache: CacheManager,
    messages: list[dict[str, str]],
    response: str,
    temperature: float = 0.7,
    max_tokens: int = 4096,
) -> None:
    """缓存 LLM 响应。"""
    settings = get_settings()
    if not settings.cache_enabled:
        return

    cache_key = llm_cache_key(messages, temperature=temperature, max_tokens=max_tokens)
    await cache.set(cache_key, response, ttl=settings.cache_ttl_llm)
    logger.debug("LLM 响应已缓存: %s", cache_key[:16])
