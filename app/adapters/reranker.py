"""Reranker 适配器模块。

支持 BGE-Reranker 和 Cohere Rerank，用于 RAG 结果重排序。
"""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from app.config import get_settings

logger = logging.getLogger(__name__)


@runtime_checkable
class RerankPort(Protocol):
    """Reranker 端口接口。"""

    def rerank(self, query: str, texts: list[str], top_k: int = 5) -> list[dict]:
        """对文本列表进行重排序。

        Args:
            query: 查询字符串
            texts: 待排序的文本列表
            top_k: 返回前 top_k 个结果

        Returns:
            重排序后的结果列表，每个元素包含 'index', 'text', 'score'
        """
        ...


class BGERerankerAdapter:
    """BGE-Reranker 适配器。

    使用 BAAI/bge-reranker-base 或 bge-reranker-v2-m3 模型。
    """

    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3") -> None:
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        """延迟加载模型。"""
        if self._model is not None:
            return

        try:
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(self.model_name)
            logger.info("BGE Reranker 模型加载成功: %s", self.model_name)
        except ImportError:
            logger.warning("sentence-transformers 未安装，使用 NullReranker")
            self._model = None
        except Exception as e:
            logger.warning("BGE Reranker 模型加载失败: %s", e)
            self._model = None

    def rerank(self, query: str, texts: list[str], top_k: int = 5) -> list[dict]:
        """对文本列表进行重排序。"""
        if not texts:
            return []

        self._load_model()

        if self._model is None:
            # 模型未加载，返回原始顺序
            return [{"index": i, "text": t, "score": 1.0 / (i + 1)} for i, t in enumerate(texts[:top_k])]

        try:
            pairs = [[query, text] for text in texts]
            scores = self._model.predict(pairs)

            # 构建结果并按分数排序
            results = [
                {"index": i, "text": texts[i], "score": float(scores[i])}
                for i in range(len(texts))
            ]
            results.sort(key=lambda x: x["score"], reverse=True)

            return results[:top_k]
        except Exception as e:
            logger.warning("Rerank 失败: %s，使用原始排序", e)
            return [{"index": i, "text": t, "score": 1.0 / (i + 1)} for i, t in enumerate(texts[:top_k])]


class CohereRerankerAdapter:
    """Cohere Reranker 适配器。

    使用 Cohere API 进行重排序。
    """

    def __init__(self, api_key: str, model: str = "rerank-multilingual-v3.0") -> None:
        self.api_key = api_key
        self.model = model
        self._client = None

    def _get_client(self):
        """获取 Cohere 客户端。"""
        if self._client is not None:
            return self._client

        try:
            import cohere
            self._client = cohere.Client(self.api_key)
            return self._client
        except ImportError:
            logger.warning("cohere 未安装")
            return None

    def rerank(self, query: str, texts: list[str], top_k: int = 5) -> list[dict]:
        """对文本列表进行重排序。"""
        if not texts:
            return []

        client = self._get_client()
        if client is None:
            return [{"index": i, "text": t, "score": 1.0 / (i + 1)} for i, t in enumerate(texts[:top_k])]

        try:
            response = client.rerank(
                query=query,
                documents=texts,
                top_n=top_k,
                model=self.model,
            )
            results = [
                {"index": r.index, "text": texts[r.index], "score": r.relevance_score}
                for r in response.results
            ]
            return results
        except Exception as e:
            logger.warning("Cohere Rerank 失败: %s，使用原始排序", e)
            return [{"index": i, "text": t, "score": 1.0 / (i + 1)} for i, t in enumerate(texts[:top_k])]


class NullRerankerAdapter:
    """空 Reranker（降级用）。"""

    def rerank(self, query: str, texts: list[str], top_k: int = 5) -> list[dict]:
        """不做任何重排序，返回原始顺序。"""
        if not texts:
            return []
        return [{"index": i, "text": t, "score": 1.0 / (i + 1)} for i, t in enumerate(texts[:top_k])]


# ------------------------------------------------------------------
# 工厂函数
# ------------------------------------------------------------------


def create_reranker() -> "RerankPort":
    """根据配置创建 Reranker 适配器。"""
    settings = get_settings()
    model_type = settings.reranker_model

    if model_type == "bge":
        return BGERerankerAdapter()
    elif model_type == "cohere":
        return CohereRerankerAdapter(api_key=settings.llm_api_key)  # 复用 LLM API Key
    else:
        return NullRerankerAdapter()
