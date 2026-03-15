"""Tests for app.rag.cleaner — text cleaning and quality scoring."""

from app.rag.cleaner import clean_text


class TestCleanText:
    def test_empty(self):
        r = clean_text("")
        assert r.text == ""
        assert r.quality_score == 0.0

    def test_strips_html(self):
        r = clean_text("<p>Hello <b>world</b></p>")
        assert "<" not in r.text
        assert "Hello" in r.text

    def test_removes_noise(self):
        r = clean_text("正文内容很丰富，包含很多数据。\n关注我们获取更多优惠\n更多正文")
        assert "关注" not in r.text

    def test_compresses_whitespace(self):
        r = clean_text("a   b    c")
        assert "   " not in r.text
        assert "a b c" in r.text

    def test_quality_short(self):
        r = clean_text("hi")
        assert r.quality_score < 0.5

    def test_quality_good(self):
        text = "2025年中国电商市场规模突破15万亿元，同比增长12.4%。直播电商GMV达4.2万亿。" * 3
        r = clean_text(text)
        assert r.quality_score > 0.5

    def test_metadata(self):
        r = clean_text("测试文本内容。" * 10)
        m = r.metadata
        assert "quality_score" in m
        assert "ingested_at" in m
        assert m["original_length"] > 0
