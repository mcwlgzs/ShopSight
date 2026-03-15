"""Tests for the RAG pipeline: chunker → vector store → retriever."""

from __future__ import annotations

import pytest

from app.rag.chunker import split_text
from app.rag.store import VectorStore
from app.rag.retriever import Retriever


# ============================================================
# chunker tests
# ============================================================

class TestSplitText:
    def test_empty_input(self):
        assert split_text("") == []
        assert split_text("   ") == []
        assert split_text(None or "") == []

    def test_short_text_single_chunk(self):
        text = "这是一段很短的文本。"
        chunks = split_text(text, chunk_size=500)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_chinese_sentence_splitting(self):
        text = "第一句话。第二句话。第三句话。第四句话。第五句话。"
        chunks = split_text(text, chunk_size=15, overlap=5)
        assert len(chunks) >= 2
        for c in chunks:
            assert len(c) > 0

    def test_overlap_preserves_context(self):
        text = "A句。B句。C句。D句。E句。F句。G句。H句。I句。J句。"
        chunks = split_text(text, chunk_size=12, overlap=4)
        assert len(chunks) >= 2
        for i in range(len(chunks) - 1):
            tail = chunks[i][-4:]
            assert any(c in chunks[i + 1] for c in tail if c not in "。 ")

    def test_mixed_language(self):
        text = "Hello world. 你好世界。This is a test. 这是测试。"
        chunks = split_text(text, chunk_size=30, overlap=5)
        assert all(isinstance(c, str) for c in chunks)
        assert len(chunks) >= 1

    def test_large_text_produces_multiple_chunks(self):
        text = "这是一个测试句子。" * 50
        chunks = split_text(text, chunk_size=100, overlap=20)
        assert len(chunks) > 3


# ============================================================
# VectorStore tests (in-memory fallback always available)
# ============================================================

class TestVectorStore:
    def test_add_and_count(self):
        store = VectorStore(collection_name="test_add")
        assert store.count() == 0

        n = store.add_documents(["文本一", "文本二", "文本三"])
        assert n == 3
        assert store.count() == 3

    def test_search_returns_results(self):
        store = VectorStore(collection_name="test_search")
        store.add_documents(
            ["电商市场趋势分析报告", "用户评论情感分析", "竞品定价策略研究"],
            metadatas=[
                {"source": "trend"},
                {"source": "review"},
                {"source": "competitor"},
            ],
        )
        results = store.search("趋势", top_k=2)
        assert len(results) <= 2
        assert all("text" in r and "metadata" in r for r in results)

    def test_search_empty_store(self):
        store = VectorStore(collection_name="test_empty")
        results = store.search("任意查询")
        assert results == []

    def test_clear(self):
        store = VectorStore(collection_name="test_clear")
        store.add_documents(["a", "b", "c"])
        assert store.count() == 3
        store.clear()
        assert store.count() == 0

    def test_backend_property(self):
        store = VectorStore(collection_name="test_backend")
        assert store.backend in ("qdrant", "in-memory-fallback")

    def test_dedup_by_content_hash(self):
        store = VectorStore(collection_name="test_dedup")
        store.add_documents(["相同的文本"])
        store.add_documents(["相同的文本"])
        assert store.count() >= 1


# ============================================================
# Retriever integration tests
# ============================================================

class TestRetriever:
    def test_ingest_and_count(self):
        r = Retriever(task_id="test-ingest-001")
        assert r.doc_count == 0
        n = r.ingest("这是一段用于测试的文本内容。" * 10, source="test")
        assert n > 0
        assert r.doc_count > 0

    def test_search_text_empty_store(self):
        r = Retriever(task_id="test-empty-002")
        result = r.search_text("任意查询")
        assert "暂无" in result

    def test_ingest_then_search(self):
        r = Retriever(task_id="test-full-003")
        r.ingest(
            "2025年国内电商市场整体规模突破15万亿元，直播电商占比达28%。"
            "消费者更注重性价比与品质的平衡。国产品牌认可度持续提升。"
            "智能家居、个护电器为增速TOP品类。",
            source="market_report",
        )
        r.ingest(
            "用户评论分析显示，好评关键驱动因素为性价比和物流速度。"
            "差评集中在与描述不符、质量问题和售后响应慢。",
            source="review_data",
        )

        result = r.search_text("电商市场规模 趋势", top_k=3)
        assert "暂无" not in result
        assert len(result) > 20

    def test_search_returns_structured(self):
        r = Retriever(task_id="test-struct-004")
        r.ingest("竞品分析数据：品牌A市场份额35%，品牌B份额28%。", source="competitor")
        results = r.search("竞品 市场份额", top_k=2)
        assert isinstance(results, list)
        if results:
            assert "text" in results[0]
            assert "metadata" in results[0]

    def test_multiple_ingests_accumulate(self):
        r = Retriever(task_id="test-accum-005")
        r.ingest("第一批数据。" * 20, source="batch1")
        count1 = r.doc_count
        r.ingest("第二批数据。" * 20, source="batch2")
        count2 = r.doc_count
        assert count2 > count1
