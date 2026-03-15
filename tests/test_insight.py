"""Tests for app.report.insight — InsightForge sub-query + evidence pool."""

import pytest
from app.report.insight import decompose_query, build_evidence_pool, InsightResult


class _FakeLLM:
    async def chat(self, messages, **kwargs):
        return "市场规模|测试品类的市场规模有多大？\n用户画像|核心用户是谁？"


class _FakeRetriever:
    def search(self, query, top_k=5):
        return [
            {"text": f"关于 {query} 的检索结果片段一", "metadata": {"source": "test"}, "score": 0.9},
            {"text": f"关于 {query} 的检索结果片段二", "metadata": {"source": "test"}, "score": 0.8},
        ]


@pytest.mark.asyncio
async def test_decompose_demo():
    pairs = await decompose_query("手机", _FakeLLM(), demo=True)
    assert len(pairs) == 5
    assert all(isinstance(p, tuple) and len(p) == 2 for p in pairs)
    assert "手机" in pairs[0][1]


@pytest.mark.asyncio
async def test_decompose_llm():
    pairs = await decompose_query("手机", _FakeLLM(), demo=False)
    assert len(pairs) == 2
    assert pairs[0][0] == "市场规模"


@pytest.mark.asyncio
async def test_build_basic():
    result = await build_evidence_pool("手机", _FakeLLM(), _FakeRetriever(), demo=True)
    assert isinstance(result, InsightResult)
    assert len(result.sub_queries) == 5
    assert len(result.evidences) > 0


@pytest.mark.asyncio
async def test_build_max_evidences():
    result = await build_evidence_pool("手机", _FakeLLM(), _FakeRetriever(), demo=True, max_evidences=3)
    assert len(result.evidences) <= 3


@pytest.mark.asyncio
async def test_format_context():
    result = await build_evidence_pool("手机", _FakeLLM(), _FakeRetriever(), demo=True)
    ctx = result.format_context()
    assert "证据池" in ctx
    assert "证据 1" in ctx


@pytest.mark.asyncio
async def test_empty_result():
    class EmptyRetriever:
        def search(self, query, top_k=5):
            return []

    result = await build_evidence_pool("手机", _FakeLLM(), EmptyRetriever(), demo=True)
    assert len(result.evidences) == 0
    assert result.format_context() == ""
