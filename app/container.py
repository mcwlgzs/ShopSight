from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from functools import lru_cache

from app.adapters.embedding_sbert import SBertEmbeddingAdapter
from app.adapters.graph_null import NullGraphStoreAdapter
from app.adapters.graph_neo4j import Neo4jGraphStoreAdapter
from app.adapters.vector_inmemory import InMemoryVectorSearchAdapter
from app.adapters.vector_qdrant import QdrantConfig, QdrantVectorSearchAdapter
from app.config import get_settings
from app.core.limits import Limiters
from app.ports.embedding import EmbeddingPort
from app.ports.graph_store import GraphStorePort
from app.ports.vector_search import VectorSearchPort

logger = logging.getLogger(__name__)


def _create_embedder() -> EmbeddingPort:
    """根据配置创建 Embedding 适配器。"""
    settings = get_settings()
    model = settings.embedding_local_model

    # BGE-M3 模型
    if "m3" in model.lower() or "bge-m3" in model.lower():
        try:
            from app.adapters.embedding_bge_m3 import BGEM3EmbeddingAdapter
            logger.info("使用 BGE-M3 Embedding: %s", model)
            return BGEM3EmbeddingAdapter(model)
        except ImportError as e:
            logger.warning("BGE-M3 不可用: %s，回退到 SBERT", e)

    # 默认使用 SBERT
    logger.info("使用 SBERT Embedding: %s", model)
    return SBertEmbeddingAdapter()


@dataclass
class AppContainer:
    embedder: EmbeddingPort
    graph: GraphStorePort

    def vector_for_task(self, task_id: str) -> VectorSearchPort:
        raise NotImplementedError

    def make_id(self, text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()[:16]


class _DefaultContainer(AppContainer):
    def __init__(self) -> None:
        settings = get_settings()
        self.limiters = Limiters()
        embedder = _create_embedder()
        try:
            graph = Neo4jGraphStoreAdapter(limiter=self.limiters.neo4j)
        except Exception:
            # neo4j 依赖未安装/配置不正确时自动降级
            graph = NullGraphStoreAdapter()
        super().__init__(embedder=embedder, graph=graph)

        self._backend = (settings.rag_backend or "qdrant").lower().strip()
        self._qdrant_url = settings.qdrant_url
        self._prefix = settings.qdrant_collection_prefix or "shopsight"
        # task_id -> adapter（避免重复建 client/collection）
        self._vectors: dict[str, VectorSearchPort] = {}

    def vector_for_task(self, task_id: str) -> VectorSearchPort:
        key = task_id[:12]
        existing = self._vectors.get(key)
        if existing is not None:
            return existing

        if self._backend == "qdrant":
            try:
                adapter = QdrantVectorSearchAdapter(
                    cfg=QdrantConfig(url=self._qdrant_url, collection_name=f"{self._prefix}_{key}"),
                    embedder=self.embedder,
                    limiter=self.limiters.qdrant,
                )
            except ModuleNotFoundError:
                # 未安装 qdrant-client 时自动降级（保证测试/开发环境可运行）
                adapter = InMemoryVectorSearchAdapter()
            except Exception:
                # Qdrant 服务不可用/网络异常时也降级，避免阻塞主流程
                adapter = InMemoryVectorSearchAdapter()
        else:
            adapter = InMemoryVectorSearchAdapter()
        self._vectors[key] = adapter
        return adapter


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    return _DefaultContainer()

