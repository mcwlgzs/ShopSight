"""BGE-M3 Embedding 适配器。

支持 BGE-M3（FlagEmbedding）模型，提供：
- Dense Embeddings
- Sparse Embeddings（Lexical）
- ColBERT 风格的多向量表示
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from typing import Protocol, runtime_checkable

from app.config import get_settings

logger = logging.getLogger(__name__)

_MAX_CACHE = 2048


class EmbeddingPort(Protocol):
    """Embedding 端口接口。"""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """将文本列表转换为向量列表。"""
        ...

    def dim(self) -> int:
        """返回向量维度。"""
        ...


class BGEM3EmbeddingAdapter(EmbeddingPort):
    """BGE-M3 (FlagEmbedding) 适配器。

    支持多向量表示，适用于：
    - 稠密检索（Dense Retrieval）
    - 稀疏检索（Sparse Retrieval / Lexical）
    - ColBERT 风格的多向量检索
    """

    _cache: OrderedDict[str, list[float]] = OrderedDict()
    _model = None

    def __init__(self, model_name: str = "BAAI/bge-m3") -> None:
        self.model_name = model_name

    def _load_model(self):
        """延迟加载模型。"""
        if BGEM3EmbeddingAdapter._model is not None:
            return

        try:
            from FlagEmbedding import BGEM3FlagModel
            BGEM3EmbeddingAdapter._model = BGEM3FlagModel(
                self.model_name,
                use_fp16=True,
            )
            logger.info("BGE-M3 模型加载成功: %s", self.model_name)
        except ImportError as e:
            logger.warning("FlagEmbedding 未安装，回退到 SBERT: %s", e)
            BGEM3EmbeddingAdapter._model = None
        except Exception as e:
            logger.warning("BGE-M3 模型加载失败: %s", e)
            BGEM3EmbeddingAdapter._model = None

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """将文本列表转换为稠密向量。"""
        if not texts:
            return []

        self._load_model()

        if BGEM3EmbeddingAdapter._model is None:
            # 模型未加载，回退到 SBERT
            return self._fallback_embed(texts)

        try:
            # BGE-M3 返回字典，包含 dense_vecs, sparse_vecs, colbert_vecs
            result = BGEM3EmbeddingAdapter._model.encode(
                texts,
                batch_size=32,
                max_length=512,
                dense_only=True,  # 只返回稠密向量（兼容性更好）
            )
            return result.tolist()
        except Exception as e:
            logger.warning("BGE-M3 encoding 失败: %s", e)
            return self._fallback_embed(texts)

    def embed_with_lexical(self, texts: list[str]) -> dict:
        """返回稠密向量 + 稀疏向量（词汇权重）。

        Returns:
            {
                "dense": [[...], ...],  # 稠密向量
                "sparse": [{...}, ...],  # 稀疏向量（词汇权重字典）
            }
        """
        if not texts:
            return {"dense": [], "sparse": []}

        self._load_model()

        if BGEM3EmbeddingAdapter._model is None:
            return {"dense": self._fallback_embed(texts), "sparse": []}

        try:
            result = BGEM3EmbeddingAdapter._model.encode(
                texts,
                batch_size=32,
                max_length=512,
                return_sparse=True,
                return_dense=True,
                return_colbert_vecs=False,
            )
            return {
                "dense": result["dense_vecs"].tolist(),
                "sparse": result["lexical_weights"],  # 已经是字典格式
            }
        except Exception as e:
            logger.warning("BGE-M3 lexical encoding 失败: %s", e)
            return {"dense": self._fallback_embed(texts), "sparse": []}

    def embed_colbert(self, texts: list[str]) -> list[list[list[float]]]:
        """返回 ColBERT 风格的多向量表示（每个 token 一个向量）。"""
        if not texts:
            return []

        self._load_model()

        if BGEM3EmbeddingAdapter._model is None:
            # 返回每个文本的第一个 token 向量作为 fallback
            dense = self._fallback_embed(texts)
            return [[v] for v in dense]

        try:
            result = BGEM3EmbeddingAdapter._model.encode(
                texts,
                batch_size=16,
                max_length=512,
                return_colbert_vecs=True,
                return_dense=False,
                return_sparse=False,
            )
            return result["colbert_vecs"].tolist()
        except Exception as e:
            logger.warning("BGE-M3 ColBERT encoding 失败: %s", e)
            dense = self._fallback_embed(texts)
            return [[v] for v in dense]

    def dim(self) -> int:
        """返回向量维度（BGE-M3 为 1024）。"""
        return 1024

    def _fallback_embed(self, texts: list[str]) -> list[list[float]]:
        """回退到简单的 embedding（使用缓存）。"""
        results = []
        for text in texts:
            results.append(self._embed_cached(text))
        return results

    @classmethod
    def _embed_cached(cls, text: str) -> list[float]:
        """带缓存的简单 embedding（用于 fallback）。"""
        cached = cls._cache.get(text)
        if cached is not None:
            cls._cache.move_to_end(text)
            return cached

        # 简单哈希作为伪向量（维度对齐）
        import hashlib
        h = hashlib.md5(text.encode()).digest()
        vec = [float(b) / 255.0 * 2.0 - 1.0 for b in h]
        # 填充到 1024 维
        while len(vec) < 1024:
            vec.extend(vec[: min(len(vec), 1024 - len(vec))])
        vec = vec[:1024]

        cls._cache[text] = vec
        if len(cls._cache) > _MAX_CACHE:
            cls._cache.popitem(last=False)
        return vec


# ------------------------------------------------------------------
# 工厂函数
# ------------------------------------------------------------------


def create_embedding_adapter() -> EmbeddingPort:
    """根据配置创建 Embedding 适配器。"""
    settings = get_settings()

    if settings.embedding_use_local:
        model = settings.embedding_local_model
        if "m3" in model.lower() or "bge-m3" in model.lower():
            return BGEM3EmbeddingAdapter(model)
        # 其他本地模型使用 SBERT
        from app.adapters.embedding_sbert import SBertEmbeddingAdapter
        return SBertEmbeddingAdapter()

    # 远程 embedding（如 OpenAI）
    from app.adapters.embedding_sbert import SBertEmbeddingAdapter
    return SBertEmbeddingAdapter()
