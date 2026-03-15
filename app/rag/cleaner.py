"""入库去噪 + 元数据补全。

在文本进入 chunker 之前做一层轻量清洗：
- 去 HTML 标签
- 去广告/导航/页脚等模板噪声
- 压缩连续空白
- 返回附带元数据（quality_score, char_count）的清洗结果
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")

_NOISE_PATTERNS: list[re.Pattern] = [
    re.compile(r"(?i)copyright\s*©.*"),
    re.compile(r"(?i)all rights reserved.*"),
    re.compile(r"(?:关注|订阅|点击|下载|扫码|加入|领取|优惠券|广告|赞助|推广|免费试用).*?(?:\n|$)"),
    re.compile(r"(?:首页|导航|菜单|返回顶部|上一篇|下一篇|相关推荐|猜你喜欢).*?(?:\n|$)"),
    re.compile(r"https?://\S{80,}"),  # 超长 URL
]


@dataclass
class CleanedText:
    """清洗后的文本 + 元数据。"""
    text: str
    original_length: int
    cleaned_length: int
    quality_score: float  # 0.0 ~ 1.0
    ingested_at: float = field(default_factory=time.time)

    @property
    def metadata(self) -> dict:
        return {
            "quality_score": round(self.quality_score, 2),
            "original_length": self.original_length,
            "cleaned_length": self.cleaned_length,
            "ingested_at": self.ingested_at,
        }


def clean_text(raw: str) -> CleanedText:
    """对原始文本做去噪清洗并计算质量分。"""
    if not raw:
        return CleanedText(text="", original_length=0, cleaned_length=0, quality_score=0.0)

    original_length = len(raw)
    text = _TAG_RE.sub("", raw)

    for pat in _NOISE_PATTERNS:
        text = pat.sub("", text)

    text = _WHITESPACE_RE.sub(" ", text)
    text = _BLANK_LINES_RE.sub("\n\n", text)
    text = text.strip()

    cleaned_length = len(text)
    quality = _estimate_quality(text, original_length)

    return CleanedText(
        text=text,
        original_length=original_length,
        cleaned_length=cleaned_length,
        quality_score=quality,
    )


def _estimate_quality(text: str, original_length: int) -> float:
    """基于启发式规则估算文本质量（0 ~ 1）。"""
    if not text:
        return 0.0

    score = 0.5
    length = len(text)

    # 长度惩罚：太短可能无信息量
    if length < 50:
        score -= 0.3
    elif length > 200:
        score += 0.1

    # 信息密度：去噪后保留率
    if original_length > 0:
        retain_ratio = length / original_length
        if retain_ratio > 0.6:
            score += 0.15
        elif retain_ratio < 0.2:
            score -= 0.2

    # 中文占比（电商分析场景以中文为主）
    cn_chars = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    cn_ratio = cn_chars / max(length, 1)
    if cn_ratio > 0.3:
        score += 0.1

    # 数字/数据存在加分（含数据更有分析价值）
    digit_count = sum(1 for c in text if c.isdigit())
    if digit_count / max(length, 1) > 0.02:
        score += 0.1

    # 含表格标记加分
    if "|" in text and text.count("|") >= 4:
        score += 0.05

    return max(0.0, min(1.0, score))
