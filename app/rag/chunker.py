"""RAG 管道的文本分块工具。

按句子边界切分文本为带重叠的 chunk，用于向量入库前的预处理。
支持中文（句号/叹号/问号/分号）和英文（句末 ". " 模式，避免 3.14 / e.g. 等误切）。
"""

from __future__ import annotations

import re

_ABBREV = frozenset({
    "mr", "mrs", "dr", "vs", "etc", "inc", "ltd", "jr", "sr",
    "e.g", "i.e", "fig", "vol", "no", "dept", "approx",
})

_CN_SENT_END = re.compile(r"([。！？；\n])")
_EN_SENT_END = re.compile(r"([.!?;])\s")
_NUM_DOT = re.compile(r"\d\.\d")


def split_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    """将文本按句子边界切分为带重叠的块。"""
    if not text or not text.strip():
        return []

    sentences = _split_sentences(text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sent in sentences:
        sent_len = len(sent)
        if current_len + sent_len > chunk_size and current:
            chunks.append("".join(current).strip())
            overlap_buf: list[str] = []
            overlap_len = 0
            for s in reversed(current):
                if overlap_len + len(s) > overlap:
                    break
                overlap_buf.insert(0, s)
                overlap_len += len(s)
            current = overlap_buf
            current_len = overlap_len

        current.append(sent)
        current_len += sent_len

    if current:
        chunks.append("".join(current).strip())

    return [c for c in chunks if c]


def _split_sentences(text: str) -> list[str]:
    """中英文混合智能句切分，避免在缩写、小数、序号处误切。"""
    segments = _CN_SENT_END.split(text)
    raw: list[str] = []
    i = 0
    while i < len(segments):
        s = segments[i]
        if i + 1 < len(segments) and _CN_SENT_END.fullmatch(segments[i + 1]):
            raw.append(s + segments[i + 1])
            i += 2
        else:
            raw.append(s)
            i += 1

    sentences: list[str] = []
    for seg in raw:
        if not seg:
            continue
        sentences.extend(_split_english(seg))

    return sentences


def _split_english(text: str) -> list[str]:
    """英文句切分：仅在 ". " 后切分，排除缩写和小数。"""
    parts: list[str] = []
    last = 0
    for m in _EN_SENT_END.finditer(text):
        pos = m.start()
        punct = m.group(1)
        if punct == ".":
            if _NUM_DOT.search(text[max(0, pos - 1):pos + 2]):
                continue
            word_before = text[max(0, pos - 10):pos].rsplit(None, 1)
            if word_before and len(word_before) > 0:
                wb = word_before[-1].lower().rstrip(".")
                if wb in _ABBREV:
                    continue
        parts.append(text[last:m.end()])
        last = m.end()
    if last < len(text):
        parts.append(text[last:])
    return [p for p in parts if p]
