"""RAG 向量存储层（Qdrant + 本地 embedding + in-memory fallback）。

用于 /api/rag/status 和 /api/system/healthz 的探针检测。
实际的分析流程使用 app.container → Adapters 路径。
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Any

logger = logging.getLogger(__name__)

from app.config import get_settings
from app.rag.embeddings import embed_texts, embedding_dim

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http import models as qmodels

    HAS_QDRANT = True
except ImportError:
    HAS_QDRANT = False


class VectorStore:
    """统一向量存储封装。

    默认：Qdrant（需要 qdrant-client）
    兜底：in-memory keyword overlap
    """

    def __init__(self, collection_name: str = "shopsight") -> None:
        self._collection_name = collection_name
        self._client: Any = None  # chroma client or qdrant client
        self._collection: Any = None  # chroma collection or qdrant collection name marker
        self._fallback_docs: list[dict] = []

        settings = get_settings()
        backend = (settings.rag_backend or "").lower().strip()

        if backend == "qdrant":
            if not HAS_QDRANT:
                logger.warning("VectorStore: qdrant-client not installed, using fallback")
                return
            try:
                self._client = QdrantClient(url=settings.qdrant_url)
                self._ensure_qdrant_collection(collection_name)
                self._collection = {"type": "qdrant", "name": collection_name}
                logger.info("VectorStore: Qdrant collection '%s' ready (%s)", collection_name, settings.qdrant_url)
            except Exception as e:
                logger.warning("VectorStore: Qdrant init failed (%s), using fallback", e)
                self._collection = None
            return

        # 显式 fallback
        logger.info("VectorStore: backend=%s, using in-memory fallback", backend or "in-memory-fallback")

    @property
    def using_qdrant(self) -> bool:
        return isinstance(self._collection, dict) and self._collection.get("type") == "qdrant"

    @property
    def backend(self) -> str:
        """当前使用的后端名称：qdrant 或 in-memory-fallback。"""
        if isinstance(self._collection, dict) and self._collection.get("type") == "qdrant":
            return "qdrant"
        return "in-memory-fallback"

    def add_documents(
        self,
        texts: list[str],
        metadatas: list[dict] | None = None,
        source: str = "unknown",
    ) -> int:
        """将文本块加入存储。返回成功添加的文档数量。"""
        if not texts:
            return 0

        ids = [self._make_id(t) for t in texts]
        metas = metadatas or [{"source": source}] * len(texts)

        if isinstance(self._collection, dict) and self._collection.get("type") == "qdrant":
            vectors = embed_texts(texts)
            points = [
                qmodels.PointStruct(
                    id=ids[i],
                    vector=vectors[i],
                    payload={
                        "text": texts[i],
                        "source": metas[i].get("source", source),
                        **(metas[i] or {}),
                    },
                )
                for i in range(len(texts))
            ]
            self._client.upsert(collection_name=self._collection_name, points=points)
            logger.info("VectorStore: upserted %d docs to Qdrant", len(texts))
            return len(texts)

        # fallback
        else:
            for tid, text, meta in zip(ids, texts, metas):
                self._fallback_docs.append({"id": tid, "text": text, "metadata": meta})
            logger.info("VectorStore: stored %d docs in fallback", len(texts))

        return len(texts)

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """语义搜索（Qdrant）或关键词搜索（降级模式）。"""
        if isinstance(self._collection, dict) and self._collection.get("type") == "qdrant":
            # 召回更大候选集，再做融合重排/去重/多样性选择
            candidate_k = max(top_k * 6, 30)
            qv = embed_texts([query])[0]
            res = self._client.search(
                collection_name=self._collection_name,
                query_vector=qv,
                limit=candidate_k,
                with_payload=True,
            )
            docs: list[dict] = []
            for p in res:
                payload = p.payload or {}
                docs.append(
                    {
                        "text": payload.get("text", ""),
                        "metadata": {k: v for k, v in payload.items() if k != "text"},
                        "score": float(getattr(p, "score", 0.0)),
                    }
                )
            return self._rerank_and_select(query, docs, top_k=top_k)

        return self._fallback_search(query, top_k)

    def count(self) -> int:
        """返回存储中的文档数量。"""
        if isinstance(self._collection, dict) and self._collection.get("type") == "qdrant":
            try:
                info = self._client.get_collection(self._collection_name)
                return int(info.points_count or 0)
            except Exception:
                return 0
        return len(self._fallback_docs)

    def clear(self) -> None:
        """清空存储：删除 Qdrant 集合并重建，同时清空降级文档列表。"""
        if isinstance(self._collection, dict) and self._collection.get("type") == "qdrant":
            try:
                self._client.delete_collection(self._collection_name)
            except Exception:
                pass
            self._ensure_qdrant_collection(self._collection_name)
            return
        self._fallback_docs.clear()

    def _ensure_qdrant_collection(self, name: str) -> None:
        dim = embedding_dim()
        try:
            self._client.get_collection(name)
        except Exception:
            self._client.create_collection(
                collection_name=name,
                vectors_config=qmodels.VectorParams(size=dim, distance=qmodels.Distance.COSINE),
            )

    def _fallback_search(self, query: str, top_k: int) -> list[dict]:
        """ChromaDB 不可用时的简单关键词重叠排序搜索。"""
        query_chars = set(query)
        scored = []
        for doc in self._fallback_docs:
            text = doc["text"]
            # 计算查询字符在文档中的出现次数作为相关度
            overlap = sum(1 for c in query_chars if c in text)
            scored.append((overlap, doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {"text": d["text"], "metadata": d["metadata"], "score": s / max(len(query_chars), 1)}
            for s, d in scored[:top_k]
        ]

    # ----------------------------
    # Retrieval optimization layer
    # ----------------------------
    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """
        轻量分词：
        - 英文/数字：按单词切
        - 中文：按连续汉字片段切 + 2-gram 提升匹配稳定性
        """
        if not text:
            return []
        t = text.lower()
        tokens: list[str] = []
        # 英文/数字单词
        tokens.extend(re.findall(r"[a-z0-9]+", t))
        # 连续汉字片段
        zh_parts = re.findall(r"[\u4e00-\u9fff]{2,}", t)
        for part in zh_parts:
            tokens.append(part)
            if len(part) >= 4:
                tokens.extend([part[i : i + 2] for i in range(len(part) - 1)])
        return tokens

    @classmethod
    def _keyword_score(cls, query: str, doc_text: str) -> float:
        """
        BM25-lite（无索引版本）：
        - 用 token overlap 做相关度
        - 对短 query/中文场景更稳
        """
        q_tokens = cls._tokenize(query)
        d_tokens = cls._tokenize(doc_text)
        if not q_tokens or not d_tokens:
            return 0.0
        qset = set(q_tokens)
        dset = set(d_tokens)
        # Jaccard + coverage（覆盖 query token 的比例）
        inter = len(qset & dset)
        union = len(qset | dset)
        jacc = inter / union if union else 0.0
        coverage = inter / max(len(qset), 1)
        return 0.65 * coverage + 0.35 * jacc

    @staticmethod
    def _minmax_norm(values: list[float]) -> list[float]:
        if not values:
            return []
        lo = min(values)
        hi = max(values)
        if math.isclose(lo, hi):
            return [0.0 for _ in values]
        return [(v - lo) / (hi - lo) for v in values]

    @classmethod
    def _text_similarity(cls, a: str, b: str) -> float:
        """用于去重/多样性约束的轻量相似度（token Jaccard）。"""
        aset = set(cls._tokenize(a))
        bset = set(cls._tokenize(b))
        if not aset or not bset:
            return 0.0
        inter = len(aset & bset)
        union = len(aset | bset)
        return inter / union if union else 0.0

    @classmethod
    def _mmr_select(cls, items: list[dict], top_k: int, lambda_mult: float = 0.75) -> list[dict]:
        """
        MMR-lite：在相关性与多样性之间折中，减少“同一句话/同来源重复”。
        items 需包含: fused_score, text
        """
        if not items or top_k <= 0:
            return []

        selected: list[dict] = []
        candidates = items[:]

        # 先选 fused_score 最高
        candidates.sort(key=lambda x: x.get("fused_score", 0.0), reverse=True)
        selected.append(candidates.pop(0))

        while candidates and len(selected) < top_k:
            best_idx = -1
            best_val = -1e9
            for i, c in enumerate(candidates):
                rel = float(c.get("fused_score", 0.0))
                div = 0.0
                # 与已选集合的最大相似度作为“冗余惩罚”
                for s in selected:
                    div = max(div, cls._text_similarity(c.get("text", ""), s.get("text", "")))
                val = lambda_mult * rel - (1 - lambda_mult) * div
                if val > best_val:
                    best_val = val
                    best_idx = i
            selected.append(candidates.pop(best_idx))

        return selected

    @classmethod
    def _dedup(cls, items: list[dict], sim_threshold: float = 0.92) -> list[dict]:
        """按文本相似度做近重复去重。"""
        out: list[dict] = []
        for it in items:
            t = it.get("text", "")
            if not t:
                continue
            dup = False
            for kept in out:
                if cls._text_similarity(t, kept.get("text", "")) >= sim_threshold:
                    dup = True
                    break
            if not dup:
                out.append(it)
        return out

    @classmethod
    def _rerank_and_select(cls, query: str, docs: list[dict], top_k: int) -> list[dict]:
        """
        融合重排：
        - Qdrant score（语义） + keyword score（词面）
        - 近重复去重
        - MMR-lite 多样性选择
        """
        if not docs:
            return []

        semantic_scores = [float(d.get("score", 0.0)) for d in docs]
        keyword_scores = [cls._keyword_score(query, d.get("text", "")) for d in docs]
        sem_n = cls._minmax_norm(semantic_scores)
        key_n = cls._minmax_norm(keyword_scores)

        fused: list[dict] = []
        for i, d in enumerate(docs):
            # 语义为主，关键词为辅（对“专有名词/数字/型号”很有效）
            fused_score = 0.78 * sem_n[i] + 0.22 * key_n[i]
            nd = dict(d)
            nd["fused_score"] = fused_score
            fused.append(nd)

        # 先按 fused_score 排序
        fused.sort(key=lambda x: x.get("fused_score", 0.0), reverse=True)
        fused = cls._dedup(fused, sim_threshold=0.92)
        fused = cls._mmr_select(fused, top_k=top_k, lambda_mult=0.75)

        # 对外仍返回 text/metadata/score（score 用 fused_score 更符合用户感知）
        out: list[dict] = []
        for d in fused:
            out.append(
                {
                    "text": d.get("text", ""),
                    "metadata": d.get("metadata", {}),
                    "score": float(d.get("fused_score", d.get("score", 0.0))),
                }
            )
        return out

    @staticmethod
    def _make_id(text: str) -> str:
        """根据文本内容生成 16 位 MD5 哈希作为文档 ID。"""
        return hashlib.md5(text.encode()).hexdigest()[:16]
