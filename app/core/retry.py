from __future__ import annotations

import asyncio
import functools
from typing import Any, Awaitable, Callable, TypeVar

import httpx

T = TypeVar("T")


def with_retry(
    retries: int = 3,
    base_delay: float = 1.0,
    exceptions: tuple = (Exception,),
):
    """同步函数重试装饰器。

    Args:
        retries: 最大重试次数
        base_delay: 基础延迟（秒）
        exceptions: 需要重试的异常类型
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            last_exc = None
            for attempt in range(retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exc = e
                    if attempt < retries:
                        import time
                        time.sleep(base_delay * (2 ** attempt))
            raise last_exc
        return wrapper
    return decorator


async def call_with_retry(
    func: Callable[[], Awaitable[T]],
    *,
    retries: int = 2,
    base_delay: float = 1.0,
) -> T:
    """
    通用重试封装（用于 httpx 等异步调用）。
    - 对网络/超时类异常重试最多 retries 次
    - 简单指数退避：base_delay, 2*base_delay, ...
    """
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return await func()
        except (httpx.TimeoutException, httpx.TransportError) as e:
            last_exc = e
            if attempt == retries:
                break
            await asyncio.sleep(base_delay * (2**attempt))
    assert last_exc is not None
    raise last_exc

