"""Tests for app.graph.entities — rule-based entity extraction."""

from app.graph.entities import extract_entities, batch_extract, build_graph_triples


class TestExtractEntities:
    def test_brand_known(self):
        r = extract_entities("华为手机销量领先，小米紧随其后。")
        brands = r.brands
        assert "华为" in brands
        assert "小米" in brands

    def test_channel(self):
        r = extract_entities("天猫旗舰店销量最高，京东次之。拼多多增速惊人。")
        channels = r.channels
        assert "天猫" in channels
        assert "京东" in channels
        assert "拼多多" in channels

    def test_category(self):
        r = extract_entities("扫地机器人和电动牙刷增速最快。")
        cats = r.categories
        assert "扫地机器人" in cats
        assert "电动牙刷" in cats

    def test_price(self):
        r = extract_entities("价格区间在300-600元之间。单价约¥258。")
        prices = r.prices
        assert any("300" in p and "600" in p for p in prices)
        assert any("258" in p for p in prices)

    def test_empty(self):
        r = extract_entities("")
        assert r.entities == []

    def test_chunk_id(self):
        r = extract_entities("华为", chunk_id="abc123")
        assert r.chunk_id == "abc123"


class TestBatchExtract:
    def test_batch(self):
        chunks = [
            {"id": "c1", "text": "华为在天猫销量第一"},
            {"id": "c2", "text": "京东上小米销量领先"},
        ]
        results = batch_extract(chunks)
        assert len(results) == 2
        assert results[0].chunk_id == "c1"


class TestBuildTriples:
    def test_generates_triples(self):
        chunks = [{"id": "c1", "text": "华为在天猫占据38%市场份额"}]
        exts = batch_extract(chunks)
        triples = build_graph_triples(exts)
        assert len(triples) > 0
        types = {t["type"] for t in triples}
        assert "MENTIONED_IN" in types

    def test_cooccur(self):
        chunks = [{"id": "c1", "text": "华为手机在天猫卖了100元"}]
        exts = batch_extract(chunks)
        triples = build_graph_triples(exts)
        co = [t for t in triples if t["type"] == "CO_OCCUR"]
        assert len(co) > 0

    def test_empty(self):
        assert build_graph_triples([]) == []
