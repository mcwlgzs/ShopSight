"""RAG 检索结果缓存模块。

将 RAG 检索结果缓存到 Redis，提升重复查询的性能。
"""

from __future__ import annotations

import logging

from app.core.cache import CacheManager, get_cache_manager, rag_cache_key
from app.config import get_settings

logger = logging.getLogger(__name__)


class RAGCache:
    """RAG 检索结果缓存。"""

    def __init__(self, cache: CacheManager | None = None) -> None:
        self._cache = cache
        self._settings = get_settings()

    async def get(self, query: str, task_id: str, top_k: int = 5) -> list[dict] | None:
        """获取缓存的检索结果。"""
        if not self._settings.cache_enabled or not self._settings.cache_ttl_rag:
            return None

        if self._cache is None or not self._cache.is_available:
            return None

        try:
            cache_key = rag_cache_key(query, task_id, top_k)
            result = await self._cache.get(cache_key)
            if result:
                logger.debug("RAG 缓存命中: %s", cache_key[:16])
            return result
        except Exception as e:
            logger.debug("RAG 缓存获取失败: %s", e)
            return None

    async def set(
        self,
        query: str,
        task_id: str,
        results: list[dict],
        top_k: int = 5,
    ) -> bool:
        """缓存检索结果。"""
        if not self._settings.cache_enabled or not self._settings.cache_ttl_rag:
            return False

        if self._cache is None or not self._cache.is_available:
            return False

        try:
            cache_key = rag_cache_key(query, task_id, top_k)
            await self._cache.set(
                cache_key,
                results,
                ttl=self._settings.cache_ttl_rag,
            )
            logger.debug("RAG 结果已缓存: %s (%d 条)", cache_key[:16], len(results))
            return True
        except Exception as e:
            logger.debug("RAG 缓存设置失败: %s", e)
            return False

    async def invalidate(self, task_id: str) -> bool:
        """清除指定任务的所有缓存。"""
        if self._cache is None or not self._cache.is_available:
            return False

        try:
            # Redis key pattern: rag:{task_id}:*
            keys_to_delete = []
            async for key in self._cache._redis.scan_iter(f"rag:{task_id}:*"):
                keys_to_delete.append(key)
            if keys_to_delete:
                await self._cache._redis.delete(*keys_to_delete)
            return True
        except Exception as e:
            logger.debug("RAG 缓存清除失败: %s", e)
            return False


# ------------------------------------------------------------------
# 全局实例
# ------------------------------------------------------------------

_rag_cache: RAGCache | None = None


async def get_rag_cache() -> RAGCache:
    """获取 RAG 缓存实例。"""
    global _rag_cache
    if _rag_cache is None:
        cache = await get_cache_manager()
        _rag_cache = RAGCache(cache)
    return _rag_cache
