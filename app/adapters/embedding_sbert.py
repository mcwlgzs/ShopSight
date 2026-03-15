from __future__ import annotations

from collections import OrderedDict

from app.ports.embedding import EmbeddingPort
from app.rag.embeddings import embed_texts as _embed_texts
from app.rag.embeddings import embedding_dim as _embedding_dim

_MAX_CACHE = 2048


class SBertEmbeddingAdapter(EmbeddingPort):
    """sentence-transformers 本地 embedding 适配器。

    - 短文本批次走缓存（命中率高、避免重复计算）
    - 大批次直接调模型的 batch encode（throughput 更高）
    """

    _cache: OrderedDict[str, list[float]] = OrderedDict()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if len(texts) <= 8:
            return [self._embed_cached(t) for t in texts]
        return _embed_texts(texts)

    def dim(self) -> int:
        return _embedding_dim()

    @classmethod
    def _embed_cached(cls, text: str) -> list[float]:
        cached = cls._cache.get(text)
        if cached is not None:
            cls._cache.move_to_end(text)
            return cached
        vec = _embed_texts([text])[0]
        cls._cache[text] = vec
        if len(cls._cache) > _MAX_CACHE:
            cls._cache.popitem(last=False)
        return vec
