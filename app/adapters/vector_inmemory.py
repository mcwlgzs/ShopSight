from __future__ import annotations

import hashlib
import re
from typing import Any

from app.ports.vector_search import VectorSearchPort

_CJK_RANGE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")


def _tokenize(text: str) -> set[str]:
    """中文按字 + 英文按词拆分，兼顾 CJK 和西文搜索质量。"""
    tokens: set[str] = set()
    for ch in text:
        if _CJK_RANGE.match(ch):
            tokens.add(ch)
    for word in re.findall(r"[a-zA-Z0-9]+", text.lower()):
        if len(word) >= 2:
            tokens.add(word)
    bigrams = list(text)
    for i in range(len(bigrams) - 1):
        a, b = bigrams[i], bigrams[i + 1]
        if _CJK_RANGE.match(a) and _CJK_RANGE.match(b):
            tokens.add(a + b)
    return tokens


class InMemoryVectorSearchAdapter(VectorSearchPort):
    """无外部依赖的兜底向量检索（中文 bigram + 英文 word overlap）。"""

    def __init__(self) -> None:
        self._docs: dict[str, dict[str, Any]] = {}

    @property
    def backend(self) -> str:
        return "in-memory-fallback"

    def upsert(self, *, ids: list[str], texts: list[str], metadatas: list[dict]) -> int:
        added = 0
        for i, t in enumerate(texts):
            doc_id = ids[i]
            if doc_id not in self._docs:
                self._docs[doc_id] = {"text": t, "metadata": metadatas[i], "tokens": _tokenize(t)}
                added += 1
        return added

    def search(self, *, query: str, top_k: int) -> list[dict]:
        if not self._docs:
            return []
        q_tokens = _tokenize(query)
        if not q_tokens:
            return []
        scored: list[tuple[float, dict[str, Any]]] = []
        for d in self._docs.values():
            doc_tokens = d.get("tokens") or _tokenize(d["text"])
            overlap = len(q_tokens & doc_tokens)
            if overlap == 0:
                continue
            score = overlap / (len(q_tokens) + len(doc_tokens) - overlap)
            scored.append((score, d))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {"text": d["text"], "metadata": d["metadata"], "score": round(score, 4)}
            for score, d in scored[:top_k]
        ]

    def count(self) -> int:
        return len(self._docs)

    def clear(self) -> None:
        self._docs.clear()

    @staticmethod
    def make_id(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()[:16]
