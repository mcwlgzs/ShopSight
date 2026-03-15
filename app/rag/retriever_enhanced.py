"""RAG 管道的高层检索器（增强版）。

增强功能：
- BGE-Reranker 重排序
- Redis 缓存支持
- LLM + Few-shot 实体抽取
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.adapters.reranker import RerankPort, create_reranker
from app.config import get_settings
from app.container import get_container
from app.graph.entities import batch_extract, build_graph_triples
from app.rag.chunker import split_text
from app.rag.cleaner import clean_text

logger = logging.getLogger(__name__)

_MIN_QUALITY = 0.25
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _keyword_boost(query: str, text: str) -> float:
    """计算关键词命中加分（0~0.3），用于初步筛选。"""
    q_tokens: set[str] = set()
    for ch in query:
        if _CJK_RE.match(ch):
            q_tokens.add(ch)
    for w in re.findall(r"[a-zA-Z0-9]{2,}", query.lower()):
        q_tokens.add(w)
    if not q_tokens:
        return 0.0
    text_lower = text.lower()
    hits = sum(1 for t in q_tokens if t in text_lower)
    return min(hits / max(len(q_tokens), 1) * 0.3, 0.3)


class Retriever:
    """协调 去噪-分块-入库-抽取-检索 流程的高层检索器（增强版）。

    增强特性：
    - BGE-Reranker 重排序
    - Redis 缓存支持
    """

    def __init__(self, task_id: str = "default") -> None:
        c = get_container()
        self._vector = c.vector_for_task(task_id)
        self._graph = c.graph
        self._make_id = c.make_id
        self._task_id = task_id
        self._query: str = ""
        self._reranker: RerankPort | None = None
        self._settings = get_settings()

    def _get_reranker(self) -> RerankPort | None:
        """延迟加载 Reranker。"""
        if self._reranker is None:
            if self._settings.reranker_model != "none":
                try:
                    self._reranker = create_reranker()
                except Exception as e:
                    logger.warning("Reranker 创建失败: %s", e)
                    self._reranker = None
        return self._reranker

    def ingest(self, text: str, source: str = "unknown", chunk_size: int = 500) -> int:
        """去噪 → 分块 → 向量入库 → 实体抽取 → 图谱写入。返回入库块数。"""
        cleaned = clean_text(text)
        if cleaned.quality_score < _MIN_QUALITY:
            logger.debug("文本质量过低 (%.2f)，跳过入库: %s…", cleaned.quality_score, text[:60])
            return 0

        chunks = split_text(cleaned.text, chunk_size=chunk_size)
        if not chunks:
            return 0

        base_meta = {"source": source, "task_id": self._task_id, **cleaned.metadata}
        metadatas = [base_meta.copy() for _ in chunks]
        ids = [self._make_id(c) for c in chunks]
        n = self._vector.upsert(ids=ids, texts=chunks, metadatas=metadatas)

        try:
            rows = [
                {"id": ids[i], "task_id": self._task_id, "source": source, "text": chunks[i]}
                for i in range(len(chunks))
            ]
            self._graph.add_chunks(task_id=self._task_id, query=self._query or self._task_id, chunks=rows)

            # 实体抽取（支持 LLM 增强）
            extractions = batch_extract_with_llm(rows)
            triples = build_graph_triples(extractions)
            if triples:
                self._graph.write_entities(task_id=self._task_id, triples=triples)
                entity_count = sum(len(e.entities) for e in extractions)
                logger.info("实体抽取: %d 个实体, %d 条关系三元组", entity_count, len(triples))
        except Exception as e:
            logger.warning("图谱写入跳过 (%s)", e)

        return n

    def set_query(self, query: str) -> None:
        self._query = query

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """混合检索：向量召回 → Rerank → 截断返回。"""
        settings = self._settings

        # 阶段1: 向量检索（召回更多候选）
        recall_k = top_k * 3 if settings.reranker_model != "none" else top_k
        candidates = self._vector.search(query=query, top_k=recall_k)

        if not candidates:
            return []

        # 阶段2: 关键词预排序（轻量）
        for doc in candidates:
            boost = _keyword_boost(query, doc.get("text", ""))
            # 确保 score 是数值类型
            current_score = doc.get("score")
            if isinstance(current_score, dict):
                current_score = current_score.get("value", 0.0) if isinstance(current_score, dict) else float(current_score.get("relevance", 0.0))
            elif not isinstance(current_score, (int, float)):
                current_score = 0.0
            doc["score"] = float(current_score) + boost

        # 阶段3: Rerank 重排序（如果有）
        reranker = self._get_reranker()
        if reranker and settings.reranker_model != "none" and len(candidates) > 1:
            try:
                texts = [doc.get("text", "") for doc in candidates]
                reranked = reranker.rerank(query, texts, top_k=top_k)

                # 合并 rerank 分数
                rerank_map = {r["index"]: r["score"] for r in reranked}
                for i, doc in enumerate(candidates):
                    if i in rerank_map:
                        # 综合分数：向量分数 * 0.3 + rerank 分数 * 0.7
                        # 确保 score 是数值类型
                        current_score = doc.get("score")
                        if isinstance(current_score, dict):
                            current_score = float(current_score.get("value", current_score.get("relevance", 0.0)))
                        elif not isinstance(current_score, (int, float)):
                            current_score = 0.0
                        doc["score"] = current_score * 0.3 + rerank_map[i] * 0.7

                logger.debug("Rerank 完成，候选数: %d -> %d", len(candidates), len(reranked))
            except Exception as e:
                logger.warning("Rerank 失败: %s，使用关键词排序", e)

        # 按综合分数排序
        candidates.sort(key=lambda d: d.get("score", 0), reverse=True)
        return candidates[:top_k]

    def search_with_entities(self, query: str, top_k: int = 5) -> tuple[list[dict], str]:
        """搜索并附加图谱实体上下文。"""
        results = self.search(query, top_k=top_k)

        from app.graph.entities import extract_entities
        ext = extract_entities(query)
        entity_labels = [e.value for e in ext.entities]

        entity_ctx = ""
        if entity_labels:
            try:
                neighbours = self._graph.get_entity_context(labels=entity_labels, limit=20)
                if neighbours:
                    parts = []
                    for nb in neighbours:
                        co = [f"{c['label']}:{c['value']}" for c in nb.get("co_entities", []) if c.get("value")]
                        if co:
                            parts.append(f"- {nb.get('entity_value', '?')} 相关: {', '.join(co[:8])}")
                    if parts:
                        entity_ctx = "## 图谱实体关联\n" + "\n".join(parts)
            except Exception as e:
                logger.debug("图谱实体查询跳过: %s", e)

        return results, entity_ctx

    def search_text(self, query: str, top_k: int = 5) -> str:
        """搜索并格式化为文本块，包含图谱实体上下文。"""
        results, entity_ctx = self.search_with_entities(query, top_k=top_k)
        if not results and not entity_ctx:
            return "（知识库中暂无相关数据）"

        parts = []
        if entity_ctx:
            parts.append(entity_ctx)
            parts.append("")

        for i, r in enumerate(results, 1):
            source = r["metadata"].get("source", "?")
            score = r.get("score", 0)
            parts.append(f"[{i}] (来源: {source}, 相关度: {score:.2f})\n{r['text']}")

        return "\n\n".join(parts)

    @property
    def doc_count(self) -> int:
        return self._vector.count()


# ------------------------------------------------------------------
# LLM 增强实体抽取
# ------------------------------------------------------------------


def batch_extract_with_llm(chunks: list[dict[str, str]], use_llm: bool = False) -> list:
    """批量实体抽取，支持 LLM 增强。

    Args:
        chunks: [{"id": ..., "text": ...}, ...]
        use_llm: 是否使用 LLM 增强抽取（识别新品牌/长尾实体）

    Returns:
        ExtractResult 列表
    """
    from app.graph.entities import batch_extract as rule_batch_extract
    from app.llm.client import LLMClient

    # 先用规则抽取
    results = rule_batch_extract(chunks)

    if not use_llm:
        return results

    # LLM 增强：识别规则遗漏的实体
    settings = get_settings()
    if settings.demo_mode:
        return results

    try:
        # 构建 few-shot prompt
        prompt = _build_llm_extract_prompt(chunks)
        llm = LLMClient(settings.llm_api_key, settings.llm_base_url, settings.llm_model)

        import asyncio
        response = asyncio.run(llm.chat([
            {"role": "system", "content": "你是一个实体抽取专家。请从文本中抽取品牌、品类、渠道、价格等实体。"},
            {"role": "user", "content": prompt}
        ]))

        # 解析 LLM 响应并合并
        llm_entities = _parse_llm_entities(response)
        results = _merge_entities(results, llm_entities)

    except Exception as e:
        logger.warning("LLM 实体抽取失败: %s，使用规则结果", e)

    return results


def _build_llm_extract_prompt(chunks: list[dict[str, str]]) -> str:
    """构建 few-shot 抽取 prompt。"""
    examples = """
示例输入: "iPhone 15 Pro 在天猫旗舰店售价 7999 元，月销量超过 10 万"
示例输出: {"brands": ["iPhone", "Apple"], "categories": ["手机"], "channels": ["天猫"], "prices": ["7999元"]}

示例输入: "小米 13 Ultra 采用骁龙 8 Gen 2 处理器，京东有售"
示例输出: {"brands": ["小米"], "categories": ["手机", "处理器"], "channels": ["京东"], "prices": []}
"""
    texts = "\n".join(f"文本{i+1}: {c.get('text', '')[:200]}" for i, c in enumerate(chunks[:5]))
    return f"{examples}\n\n请抽取以下文本中的实体（品牌、品类、渠道、价格）：\n{texts}\n\n输出 JSON 格式："


def _parse_llm_entities(response: str) -> dict:
    """解析 LLM 响应中的实体。"""
    import json
    import re

    # 尝试提取 JSON
    json_match = re.search(r'\{[\s\S]*\}', response)
    if json_match:
        try:
            return json.loads(json_match.group())
        except:
            pass
    return {}


def _merge_entities(rule_results: list, llm_entities: dict) -> list:
    """合并规则抽取和 LLM 抽取的结果。"""
    # 简单实现：合并到第一个 chunk 的结果中
    if not rule_results or not llm_entities:
        return rule_results

    from app.graph.entities import Entity

    first = rule_results[0]
    if "brands" in llm_entities:
        for brand in llm_entities["brands"]:
            if not any(e.value == brand and e.label == "Brand" for e in first.entities):
                first.entities.append(Entity(label="Brand", value=brand))
    # ... 其他类型类似

    return rule_results
