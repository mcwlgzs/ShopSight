"""数据库引擎与会话工厂模块。

本模块提供 SQLAlchemy 异步引擎和会话工厂的单例管理，以及数据库初始化逻辑。
设计意图：通过懒加载方式创建引擎和会话工厂，避免应用启动时不必要的数据库连接；
init_db 用于创建所有表结构（首次部署或迁移）。
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool

from app.config import get_settings

# 引擎和会话工厂的单例引用
_engine = None
_session_factory = None


def _resolve_sqlite_url(url: str) -> str:
    """将相对路径的 SQLite URL 解析为项目 data 目录下的绝对路径，避免 cwd 不可写导致无法打开。"""
    if "sqlite" not in url or "shopsight.db" not in url:
        return url
    # 项目根目录：app/db/engine.py -> app -> 项目根
    project_root = Path(__file__).resolve().parent.parent.parent
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "shopsight.db"
    return f"sqlite+aiosqlite:///{db_path.as_posix()}"


def get_engine():
    """获取异步数据库引擎单例，首次调用时根据配置创建。

    连接池配置：
    - pool_size: 基础连接数
    - max_overflow: 最大溢出连接数
    - pool_pre_ping: 使用前测试连接
    - pool_recycle: 连接回收时间（避免 MySQL 8小时超时）
    """
    global _engine
    if _engine is None:
        settings = get_engine._settings if hasattr(get_engine, '_settings') else get_settings()
        url = settings.database_url
        url = _resolve_sqlite_url(url)

        engine_args = {
            "echo": False,
            "poolclass": AsyncAdaptedQueuePool,
            "pool_size": 5,
            "max_overflow": 10,
            "pool_pre_ping": True,
            "pool_recycle": 1800,
        }

        if "sqlite" in url:
            engine_args = {"echo": False}

        _engine = create_async_engine(url, **engine_args)
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """获取异步会话工厂单例，用于创建数据库会话。

    expire_on_commit=False 确保提交后对象仍可访问。
    """
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def init_db() -> None:
    """初始化数据库，创建所有表结构（若不存在）。"""
    from app.db.models import Base
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
