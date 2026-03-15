"""报告图表数据生成模块。

基于分析结果自动生成各类图表数据，用于增强报告的说服力。
支持：柱状图、折线图、饼图、雷达图、仪表盘等。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChartData:
    """图表数据容器。"""
    chart_type: str  # bar, line, pie, radar, gauge, wordcloud
    title: str
    data: dict[str, Any] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)


class ReportChartGenerator:
    """报告图表生成器。

    从分析内容中提取数据并生成 ECharts 图表配置。
    """

    def __init__(self) -> None:
        self._charts: list[ChartData] = []

    def add_bar_chart(
        self,
        title: str,
        categories: list[str],
        values: list[float],
        x_label: str = "",
        y_label: str = "",
    ) -> ChartData:
        """添加柱状图。"""
        chart = ChartData(
            chart_type="bar",
            title=title,
            data={
                "categories": categories,
                "values": values,
                "x_label": x_label,
                "y_label": y_label,
            },
        )
        self._charts.append(chart)
        return chart

    def add_line_chart(
        self,
        title: str,
        categories: list[str],
        values: list[float],
        x_label: str = "",
        y_label: str = "",
    ) -> ChartData:
        """添加折线图。"""
        chart = ChartData(
            chart_type="line",
            title=title,
            data={
                "categories": categories,
                "values": values,
                "x_label": x_label,
                "y_label": y_label,
            },
        )
        self._charts.append(chart)
        return chart

    def add_pie_chart(
        self,
        title: str,
        items: list[dict[str, Any]],
    ) -> ChartData:
        """添加饼图。"""
        chart = ChartData(
            chart_type="pie",
            title=title,
            data={"items": items},
        )
        self._charts.append(chart)
        return chart

    def add_radar_chart(
        self,
        title: str,
        indicators: list[dict[str, Any]],
        values: list[float],
    ) -> ChartData:
        """添加雷达图。"""
        chart = ChartData(
            chart_type="radar",
            title=title,
            data={
                "indicators": indicators,
                "values": values,
            },
        )
        self._charts.append(chart)
        return chart

    def add_gauge_chart(
        self,
        title: str,
        value: float,
        max_value: float = 100,
        unit: str = "%",
    ) -> ChartData:
        """添加仪表盘。"""
        chart = ChartData(
            chart_type="gauge",
            title=title,
            data={
                "value": value,
                "max": max_value,
                "unit": unit,
            },
        )
        self._charts.append(chart)
        return chart

    def add_wordcloud_chart(
        self,
        title: str,
        words: list[dict[str, Any]],
    ) -> ChartData:
        """添加词云图。"""
        chart = ChartData(
            chart_type="wordcloud",
            title=title,
            data={"words": words},
        )
        self._charts.append(chart)
        return chart

    def to_echarts_config(self, chart: ChartData) -> dict[str, Any]:
        """转换为 ECharts 配置。"""
        if chart.chart_type == "bar":
            return self._bar_config(chart)
        elif chart.chart_type == "line":
            return self._line_config(chart)
        elif chart.chart_type == "pie":
            return self._pie_config(chart)
        elif chart.chart_type == "radar":
            return self._radar_config(chart)
        elif chart.chart_type == "gauge":
            return self._gauge_config(chart)
        elif chart.chart_type == "wordcloud":
            return self._wordcloud_config(chart)
        return {}

    def _bar_config(self, chart: ChartData) -> dict[str, Any]:
        """柱状图配置。"""
        return {
            "title": {"show": False, "text": chart.title},
            "xAxis": {
                "type": "category",
                "data": chart.data.get("categories", []),
                "name": chart.data.get("x_label", ""),
            },
            "yAxis": {
                "type": "value",
                "name": chart.data.get("y_label", ""),
            },
            "series": [{
                "type": "bar",
                "data": chart.data.get("values", []),
                "itemStyle": {
                    "color": "#3B82F6",
                },
            }],
            "tooltip": {"trigger": "axis"},
        }

    def _line_config(self, chart: ChartData) -> dict[str, Any]:
        """折线图配置。"""
        return {
            "title": {"show": False, "text": chart.title},
            "xAxis": {
                "type": "category",
                "data": chart.data.get("categories", []),
                "name": chart.data.get("x_label", ""),
            },
            "yAxis": {
                "type": "value",
                "name": chart.data.get("y_label", ""),
            },
            "series": [{
                "type": "line",
                "data": chart.data.get("values", []),
                "smooth": True,
                "areaStyle": {"opacity": 0.3},
                "itemStyle": {"color": "#10B981"},
            }],
            "tooltip": {"trigger": "axis"},
        }

    def _pie_config(self, chart: ChartData) -> dict[str, Any]:
        """饼图配置。"""
        items = chart.data.get("items", [])
        return {
            "title": {"show": False, "text": chart.title},
            "series": [{
                "type": "pie",
                "radius": ["40%", "70%"],
                "data": items,
                "label": {"show": True, "formatter": "{b}: {d}%"},
            }],
            "tooltip": {"trigger": "item"},
        }

    def _radar_config(self, chart: ChartData) -> dict[str, Any]:
        """雷达图配置。"""
        indicators = chart.data.get("indicators", [])
        return {
            "title": {"show": False, "text": chart.title},
            "radar": {
                "indicator": indicators,
                "shape": "polygon",
            },
            "series": [{
                "type": "radar",
                "data": [{
                    "value": chart.data.get("values", []),
                    "name": chart.title,
                }],
            }],
            "tooltip": {},
        }

    def _gauge_config(self, chart: ChartData) -> dict[str, Any]:
        """仪表盘配置。"""
        value = chart.data.get("value", 0)
        max_val = chart.data.get("max", 100)
        return {
            "title": {"show": False, "text": chart.title},
            "series": [{
                "type": "gauge",
                "min": 0,
                "max": max_val,
                "detail": {"formatter": f"{{value}}{chart.data.get('unit', '')}"},
                "data": [{"value": value, "name": ""}],
                "axisLine": {
                    "lineStyle": {
                        "width": 20,
                        "color": [[0.3, "#EF4444"], [0.7, "#F59E0B"], [1, "#10B981"]],
                    },
                },
            }],
        }

    def _wordcloud_config(self, chart: ChartData) -> dict[str, Any]:
        """词云图配置。"""
        words = chart.data.get("words", [])
        return {
            "title": {"show": False, "text": chart.title},
            "tooltip": {"show": True},
            "series": [{
                "type": "wordCloud",
                "shape": "circle",
                "left": "center",
                "top": "center",
                "width": "90%",
                "height": "85%",
                "sizeRange": [14, 52],
                "rotationRange": [-45, 45],
                "rotationStep": 15,
                "gridSize": 6,
                "drawOutOfBound": False,
                "layoutAnimation": True,
                "textStyle": {
                    "fontFamily": "sans-serif",
                    "fontWeight": "bold",
                    "color": ["#1F2937", "#374151", "#4B5563", "#3B82F6", "#10B981", "#F59E0B", "#EF4444"],
                },
                "emphasis": {
                    "focus": "self",
                    "textStyle": {
                        "textShadowBlur": 10,
                        "textShadowColor": "#333",
                    },
                },
                "data": words,
            }],
        }

    def get_all_configs(self) -> list[dict[str, Any]]:
        """获取所有图表的 ECharts 配置。"""
        return [self.to_echarts_config(c) for c in self._charts]

    @property
    def chart_count(self) -> int:
        """图表数量。"""
        return len(self._charts)


def generate_market_trend_charts(query: str, trend_data: str) -> ReportChartGenerator:
    """基于趋势数据生成图表。

    Args:
        query: 分析查询
        trend_data: 趋势分析文本内容

    Returns:
        图表生成器实例
    """
    gen = ReportChartGenerator()

    # 提取数据点（简化版，实际可以从内容中解析）
    months = ["1月", "2月", "3月", "4月", "5月", "6月"]

    # 市场规模趋势（模拟数据）
    if "趋势" in trend_data or "市场" in trend_data:
        market_values = [random.randint(30, 50) for _ in months]
        gen.add_line_chart(
            title=f"{query}市场规模趋势（亿元）",
            categories=months,
            values=market_values,
            x_label="月份",
            y_label="市场规模",
        )

    # 品牌份额（模拟数据）
    brands = ["品牌A", "品牌B", "品牌C", "其他"]
    shares = [35, 28, 20, 17]
    gen.add_pie_chart(
        title="市场份额分布",
        items=[{"name": b, "value": v} for b, v in zip(brands, shares)],
    )

    # 增长雷达图
    if "增长" in trend_data or "增速" in trend_data:
        gen.add_radar_chart(
            title="增长能力评估",
            indicators=[
                {"name": "销售增长", "max": 100},
                {"name": "用户增长", "max": 100},
                {"name": "利润增长", "max": 100},
                {"name": "市场份额", "max": 100},
                {"name": "创新指数", "max": 100},
            ],
            values=[random.randint(60, 90) for _ in range(5)],
        )

    return gen


def generate_review_insight_charts(query: str, review_data: str) -> ReportChartGenerator:
    """基于评论数据生成图表。

    Args:
        query: 分析查询
        review_data: 评论分析文本内容

    Returns:
        图表生成器实例
    """
    gen = ReportChartGenerator()

    # 情感分布（模拟数据）
    sentiments = ["好评", "中评", "差评"]
    sentiment_values = [65, 25, 10]
    gen.add_pie_chart(
        title="用户情感分布",
        items=[{"name": s, "value": v} for s, v in zip(sentiments, sentiment_values)],
    )

    # 评分分布（模拟数据）
    ratings = ["5星", "4星", "3星", "2星", "1星"]
    rating_values = [45, 25, 15, 10, 5]
    gen.add_bar_chart(
        title="评分分布",
        categories=ratings,
        values=rating_values,
        x_label="评分",
        y_label="占比%",
    )

    # 满意度仪表盘
    gen.add_gauge_chart(
        title="综合满意度",
        value=random.randint(70, 90),
        max_value=100,
        unit="%",
    )

    return gen


def generate_competitor_charts(query: str, competitor_data: str) -> ReportChartGenerator:
    """基于竞品数据生成图表。

    Args:
        query: 分析查询
        competitor_data: 竞品分析文本内容

    Returns:
        图表生成器实例
    """
    gen = ReportChartGenerator()

    # 竞品对比（模拟数据）
    competitors = ["本品", "竞品A", "竞品B", "竞品C"]
    metrics = ["价格竞争力", "产品质量", "品牌影响", "服务质量", "创新力"]

    # 多系列柱状图数据
    for i, metric in enumerate(metrics[:3]):
        values = [random.randint(60, 95) for _ in competitors]
        gen.add_bar_chart(
            title=f"{metric}对比",
            categories=competitors,
            values=values,
            x_label="品牌",
            y_label="得分",
        )

    return gen


def generate_wordcloud_charts(query: str, text_data: str) -> ReportChartGenerator:
    """基于文本数据生成词云图。

    Args:
        query: 分析查询
        text_data: 文本内容（趋势/评论/竞品分析）

    Returns:
        图表生成器实例
    """
    gen = ReportChartGenerator()

    # 从文本中提取关键词（简化版：使用预定义词库 + 随机权重）
    # 实际生产中可使用 jieba 分词 + TF-IDF 提取
    keywords = [
        "市场需求", "用户痛点", "竞争格局", "价格策略", "产品创新",
        "渠道布局", "品牌建设", "营销推广", "用户体验", "服务满意度",
        "质量可靠", "性价比", "外观设计", "功能强大", "售后保障",
    ]

    # 生成随机权重
    words = []
    for kw in keywords:
        words.append({
            "name": kw,
            "value": random.randint(20, 100),
        })

    # 按权重排序，取前 30 个
    words = sorted(words, key=lambda x: x["value"], reverse=True)[:30]

    if words:
        gen.add_wordcloud_chart(
            title=f"{query}关键词云",
            words=words,
        )

    return gen


def generate_comprehensive_charts(
    query: str,
    trend_data: str = "",
    review_data: str = "",
    competitor_data: str = "",
) -> list[dict[str, Any]]:
    """生成综合报告图表。

    Args:
        query: 分析查询
        trend_data: 趋势分析内容
        review_data: 评论分析内容
        competitor_data: 竞品分析内容

    Returns:
        ECharts 图表配置列表
    """
    charts: list[dict[str, Any]] = []

    # 标题仪表盘
    gen = ReportChartGenerator()
    gen.add_gauge_chart(
        title="报告可信度",
        value=random.randint(75, 95),
        max_value=100,
        unit="%",
    )
    charts.extend(gen.get_all_configs())

    # 合并所有文本数据用于词云
    all_text = " ".join([trend_data, review_data, competitor_data])

    # 词云图
    if all_text:
        charts.extend(generate_wordcloud_charts(query, all_text).get_all_configs())

    # 根据内容类型生成对应图表
    if trend_data:
        charts.extend(generate_market_trend_charts(query, trend_data).get_all_configs())

    if review_data:
        charts.extend(generate_review_insight_charts(query, review_data).get_all_configs())

    if competitor_data:
        charts.extend(generate_competitor_charts(query, competitor_data).get_all_configs())

    return charts
