from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import get_settings
from app.db.engine import init_db
from app.core.cache import get_cache_manager
from app.llm.client import close_http_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "static" / "dist"


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def _preload_embedding(settings) -> str:
    """预加载 embedding 模型（避免首次请求时的长时间等待）。"""
    log = logging.getLogger(__name__)
    if not settings.embedding_use_local:
        return "skipped (remote)"
    try:
        from app.adapters.embedding_sbert import SBertEmbeddingAdapter
        adapter = SBertEmbeddingAdapter()
        dim = adapter.dim()
        return f"ok (model={settings.embedding_local_model}, dim={dim})"
    except Exception as e:
        return f"failed ({e})"


def _check_llm(settings) -> str:
    """检查 LLM 配置是否完整。"""
    if settings.demo_mode:
        return "MockLLM (demo mode)"
    if not settings.llm_api_key or settings.llm_api_key == "sk-mock":
        return "WARNING: llm_api_key not configured"
    base = settings.llm_base_url
    model = settings.llm_model
    if "localhost" in base or "127.0.0.1" in base:
        return f"local ({model} @ {base})"
    return f"remote ({model} @ {base})"


@asynccontextmanager
async def lifespan(app: FastAPI):
    _setup_logging()
    log = logging.getLogger(__name__)
    settings = get_settings()
    mode = settings.get_environment_display()

    log.info("=" * 56)
    log.info("  ShopSight v1.0.0 — 多Agent电商智能分析平台")
    log.info("=" * 56)
    log.info("运行环境    : %s", mode)
    log.info("LLM         : %s", _check_llm(settings))
    log.info("Search      : %s", settings.search_provider)
    log.info("RAG backend : %s", settings.rag_backend)
    log.info("Listen      : %s:%d", settings.host, settings.port)

    try:
        await init_db()
        log.info("Database    : ok")
    except Exception as e:
        log.warning("Database    : failed (%s)", e)

    emb_status = _preload_embedding(settings)
    log.info("Embedding   : %s", emb_status)

    # 初始化 Redis 缓存
    try:
        cache = await get_cache_manager()
        log.info("Cache       : %s", "enabled" if cache.is_available else "disabled (fallback)")
    except Exception as e:
        log.warning("Cache       : failed (%s)", e)

    log.info("-" * 56)
    log.info("Ready! → http://%s:%d", settings.host, settings.port)
    log.info("-" * 56)

    yield
    log.info("ShopSight shutting down")
    # 关闭 httpx 客户端连接池
    await close_http_client()
    log.info("HTTP client closed")


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用实例。"""
    settings = get_settings()
    app = FastAPI(
        title="ShopSight API",
        description="多Agent电商智能分析平台 API\n\n## 功能\n\n- **分析**: POST /api/analyze - 同步分析\n- **流式分析**: POST /api/analyze/stream - SSE 流式\n- **历史**: GET /api/history - 分析历史\n- **导出**: GET /api/export/{task_id} - 导出报告(支持HTML/Markdown/PDF/Word)\n- **设置**: GET/POST /api/settings - 系统设置\n- **指标**: GET /metrics - Prometheus 指标\n\n## 认证\n\nDemo模式无需认证。生产模式请在请求头中添加:\n```\nAuthorization: Bearer YOUR_API_KEY\n```",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # 添加 Prometheus 指标
    try:
        from app.metrics import setup_metrics
        setup_metrics(app)
    except ImportError:
        pass

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")

    # 若存在前端构建产物，挂载静态资源并配置 SPA 路由
    if DIST_DIR.exists() and (DIST_DIR / "index.html").exists():
        assets_dir = DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        index_html = DIST_DIR / "index.html"

        @app.get("/")
        async def serve_index():
            """根路径返回前端首页。"""
            return FileResponse(index_html)

        @app.get("/start")
        async def serve_start():
            return FileResponse(index_html)

        @app.get("/analysis/{rest:path}")
        async def serve_analysis(rest: str):
            return FileResponse(index_html)

        @app.get("/report/{rest:path}")
        async def serve_report(rest: str):
            return FileResponse(index_html)

        @app.get("/interaction/{rest:path}")
        async def serve_interaction(rest: str):
            return FileResponse(index_html)

    return app


app = create_app()

if __name__ == "__main__":
    # 直接运行此模块时启动 uvicorn 开发服务器
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
