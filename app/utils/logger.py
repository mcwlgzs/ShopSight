"""日志配置模块。

统一日志管理，支持：
- 控制台彩色输出
- 文件日志轮转
- 按模块分离日志
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

# 尝试导入 loguru
try:
    from loguru import logger as _loguru

    # 移除默认处理器
    _loguru.remove()

    # 配置日志格式
    LOG_FORMAT = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    # 添加控制台输出
    _loguru.add(
        sys.stderr,
        format=LOG_FORMAT,
        level=logging.INFO,
        colorize=True,
    )

    # 日志目录
    LOG_DIR = Path("logs")
    LOG_DIR.mkdir(exist_ok=True)

    # 添加文件日志（按日期轮转）
    _loguru.add(
        LOG_DIR / "app_{time:YYYY-MM-DD}.log",
        format=LOG_FORMAT,
        level=logging.DEBUG,
        rotation="00:00",  # 每天午夜轮转
        retention="7 days",
        compression="zip",
        encoding="utf-8",
    )

    # 错误日志单独文件
    _loguru.add(
        LOG_DIR / "error_{time:YYYY-MM-DD}.log",
        format=LOG_FORMAT,
        level=logging.ERROR,
        rotation="00:00",
        retention="30 days",
        encoding="utf-8",
    )

    # 导出 loguru 实例
    log = _loguru

except ImportError:
    # 回退到标准 logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
            logging.FileHandler("logs/app.log", encoding="utf-8"),
        ],
    )
    log = logging.getLogger("shopsight")


def get_logger(name: str) -> Any:
    """获取指定名称的日志记录器。

    Args:
        name: 日志记录器名称（通常使用 __name__）

    Returns:
        日志记录器实例
    """
    if "log" in globals() and hasattr(log, "bind"):
        return log.bind(name=name.split(".")[-1])
    return logging.getLogger(name)
