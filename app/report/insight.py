"""InsightForge-lite: 子问题拆解 + 多维证据池构建。

将原始用户查询拆解为 3-5 个子问题（市场规模、用户画像、渠道、价格带、竞品），
逐个检索 RAG 知识库，去重合并后输出结构化"证据池"供 ReportEngine 消费。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# demo 模式下的预设子问题模板
_DEMO_DIMENSIONS = [
    ("市场规模", "{query} 的市场规模和增长趋势如何？"),
    ("用户画像", "{query} 的核心用户群体是谁？他们有哪些消费偏好和痛点？"),
    ("渠道分布", "{query} 主要在哪些电商平台销售？各渠道份额和增速如何？"),
    ("价格带", "{query} 的主流价格带分布是怎样的？哪个价格段竞争最激烈？"),
    ("竞品格局", "{query} 赛道有哪些主要竞品品牌？它们的差异化定位是什么？"),
]

_SUBQ_SYSTEM_PROMPT = (
    "你是一位资深电商市场分析师。用户给定一个电商品类或产品关键词，"
    "请将其拆解为 3-5 个子问题，覆盖以下维度：市场规模/趋势、用户画像/痛点、"
    "渠道分布、价格带竞争、竞品格局。\n"
    "输出格式（严格遵循）：\n"
    "维度名|子问题\n"
    "维度名|子问题\n"
    "...\n"
    "不要输出其他内容。"
)


@dataclass
class Evidence:
    """单条检索证据。"""
    dimension: str
    sub_query: str
    text: str
    source: str
    score: float


@dataclass
class InsightResult:
    """InsightForge 输出：子问题列表 + 去重后的证据池。"""
    sub_queries: list[tuple[str, str]] = field(default_factory=list)
    evidences: list[Evidence] = field(default_factory=list)

    def format_context(self, max_chars: int = 6000) -> str:
        """将证据池格式化为供 LLM 使用的上下文文本。"""
        if not self.evidences:
            return ""
        parts: list[str] = ["## 多维检索证据池\n"]
        current_dim = ""
        budget = max_chars
        idx = 0
        for ev in self.evidences:
            if ev.dimension != current_dim:
                current_dim = ev.dimension
                parts.append(f"\n### {current_dim}\n")
            idx += 1
            line = f"[证据 {idx}] (来源: {ev.source}, 相关度: {ev.score:.2f})\n{ev.text}\n"
            if budget - len(line) < 0:
                break
            parts.append(line)
            budget -= len(line)
        return "\n".join(parts)


async def decompose_query(query: str, llm_client, *, demo: bool = False) -> list[tuple[str, str]]:
    """将原始 query 拆解为子问题列表，失败时 fallback 到模板。"""
    if demo:
        return [(dim, tpl.format(query=query)) for dim, tpl in _DEMO_DIMENSIONS]

    try:
        messages = [
            {"role": "system", "content": _SUBQ_SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ]
        raw = await asyncio.wait_for(
            llm_client.chat(messages, temperature=0.3, max_tokens=512),
            timeout=20,
        )
        pairs: list[tuple[str, str]] = []
        for line in raw.strip().splitlines():
            line = line.strip()
            if "|" not in line:
                continue
            parts = line.split("|", 1)
            dim = parts[0].strip()
            subq = parts[1].strip()
            if dim and subq:
                pairs.append((dim, subq))
        if pairs:
            return pairs
    except Exception as e:
        logger.warning("LLM 子问题拆解失败 (%s)，回退到模板模式", e)

    return [(dim, tpl.format(query=query)) for dim, tpl in _DEMO_DIMENSIONS]


def _search_sub(retriever, dim: str, subq: str, top_k: int) -> list[Evidence]:
    """同步执行单个子问题检索（在 asyncio.to_thread 中使用）。"""
    results = retriever.search(subq, top_k=top_k)
    return [
        Evidence(
            dimension=dim,
            sub_query=subq,
            text=r.get("text", ""),
            source=r.get("metadata", {}).get("source", "?"),
            score=r.get("score", 0.0),
        )
        for r in results
    ]


async def build_evidence_pool(
    query: str,
    llm_client,
    retriever,
    *,
    demo: bool = False,
    top_k_per_sub: int = 4,
    max_evidences: int = 20,
) -> InsightResult:
    """InsightForge 流程：拆子问题 → 并行检索 → 去重 → 证据池。"""
    sub_queries = await decompose_query(query, llm_client, demo=demo)
    logger.info("InsightForge: query='%s' → %d 个子问题", query, len(sub_queries))

    # 并行检索所有子问题
    loop = asyncio.get_running_loop()
    tasks = [
        loop.run_in_executor(None, _search_sub, retriever, dim, subq, top_k_per_sub)
        for dim, subq in sub_queries
    ]
    batch_results = await asyncio.gather(*tasks, return_exceptions=True)

    seen_texts: set[str] = set()
    evidences: list[Evidence] = []
    for batch in batch_results:
        if isinstance(batch, Exception):
            logger.warning("子问题检索失败: %s", batch)
            continue
        for ev in batch:
            fingerprint = ev.text[:120]
            if fingerprint in seen_texts:
                continue
            seen_texts.add(fingerprint)
            evidences.append(ev)
            if len(evidences) >= max_evidences:
                break
        if len(evidences) >= max_evidences:
            break

    evidences.sort(key=lambda e: e.score, reverse=True)
    logger.info("InsightForge: 最终证据 %d 条（去重后）", len(evidences))
    return InsightResult(sub_queries=sub_queries, evidences=evidences)
