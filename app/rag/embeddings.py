from __future__ import annotations

import logging
from functools import lru_cache

from app.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_sentence_transformer():
    """
    延迟加载本地 embedding 模型。

    说明：
    - 这里只实现本地 embedding（sentence-transformers），足够支撑 Qdrant 检索。
    - 若未来要接云端 embedding，可在此处扩展为策略模式。
    """
    settings = get_settings()
    model_name = settings.embedding_local_model
    from sentence_transformers import SentenceTransformer

    logger.info("Embedding: loading local model '%s'...", model_name)
    model = SentenceTransformer(model_name)
    logger.info("Embedding: model ready (dim=%s)", getattr(model, "get_sentence_embedding_dimension", lambda: "?")())
    return model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """将文本列表编码为向量列表（float list）。"""
    if not texts:
        return []
    model = _get_sentence_transformer()
    vecs = model.encode(texts, normalize_embeddings=True)
    # sentence-transformers 可能返回 numpy.ndarray，这里转成纯 Python list 便于序列化
    return [v.tolist() for v in vecs]


def embedding_dim() -> int:
    """返回当前 embedding 的向量维度。"""
    model = _get_sentence_transformer()
    if hasattr(model, "get_sentence_embedding_dimension"):
        return int(model.get_sentence_embedding_dimension())
    # 兜底：encode 一个空文本拿维度
    v = model.encode(["test"], normalize_embeddings=True)[0]
    return int(len(v))
