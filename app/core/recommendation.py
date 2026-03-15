"""个性化推荐模块。

基于历史分析记录，推荐相关查询。
功能：
- 基于查询相似度推荐
- 基于品牌/品类热度推荐
- 基于用户历史模式推荐
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class Recommendation:
    """推荐结果。"""
    query: str
    reason: str
    score: float
    source: str  # "similarity" | "popular" | "pattern"


class RecommendationEngine:
    """个性化推荐引擎。

    数据来源：
    - 历史查询记录
    - 分析完成的任务
    - 知识库中的品牌/品类
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._history_cache: list[dict] = []

    async def load_history(self, limit: int = 100) -> None:
        """加载历史记录。"""
        try:
            from app.db.repo import get_history
            self._history_cache = await get_history(limit=limit)
        except Exception as e:
            logger.warning("加载历史失败: %s", e)
            self._history_cache = []

    def recommend(
        self,
        current_query: str = "",
        limit: int = 5,
    ) -> list[Recommendation]:
        """推荐查询建议。

        Args:
            current_query: 当前查询（用于相似度匹配）
            limit: 返回数量

        Returns:
            推荐列表
        """
        recommendations = []

        # 1. 相似查询推荐
        if current_query:
            similar = self._find_similar_queries(current_query, limit=3)
            recommendations.extend(similar)

        # 2. 热门查询推荐
        popular = self._get_popular_queries(limit=2)
        recommendations.extend(popular)

        # 3. 品牌/品类扩展推荐
        if current_query:
            related = self._expand_from_entities(current_query, limit=2)
            recommendations.extend(related)

        # 去重并返回
        seen = set()
        unique = []
        for r in recommendations:
            if r.query not in seen:
                seen.add(r.query)
                unique.append(r)

        return unique[:limit]

    def _find_similar_queries(self, query: str, limit: int = 3) -> list[Recommendation]:
        """基于文本相似度推荐。"""
        if not self._history_cache:
            return []

        # 简单关键词匹配
        query_keywords = set(query.lower().split())
        scores = []

        for item in self._history_cache:
            hist_query = item.get("query", "")
            if not hist_query:
                continue

            # 计算关键词重叠
            hist_keywords = set(hist_query.lower().split())
            overlap = len(query_keywords & hist_keywords)
            if overlap > 0:
                scores.append((hist_query, overlap))

        scores.sort(key=lambda x: x[1], reverse=True)

        return [
            Recommendation(
                query=q,
                reason="与当前查询相关",
                score=s / 10,
                source="similarity"
            )
            for q, s in scores[:limit] if q != query.lower()
        ]

    def _get_popular_queries(self, limit: int = 2) -> list[Recommendation]:
        """获取热门查询。"""
        if not self._history_cache:
            return self._default_recommendations(limit)

        # 统计查询频率
        counter = Counter()
        for item in self._history_cache:
            q = item.get("query", "")
            if q:
                counter[q.lower()] += 1

        most_common = counter.most_common(limit)

        return [
            Recommendation(
                query=q,
                reason="热门查询",
                score=c / 10,
                source="popular"
            )
            for q, c in most_common
        ]

    def _expand_from_entities(self, query: str, limit: int = 2) -> list[Recommendation]:
        """基于查询中的实体扩展推荐。"""
        # 提取品牌/品类
        entities = self._extract_entities(query)

        if not entities:
            return []

        # 生成扩展查询
        recommendations = []

        templates = [
            "{entity} 趋势分析",
            "{entity} 竞品对比",
            "{entity} 用户评价",
        ]

        for entity in entities[:2]:
            for template in templates[:1]:
                rec_query = template.format(entity=entity)
                recommendations.append(Recommendation(
                    query=rec_query,
                    reason=f"基于 {entity} 的扩展查询",
                    score=0.6,
                    source="pattern"
                ))

        return recommendations[:limit]

    def _extract_entities(self, query: str) -> list[str]:
        """从查询中提取实体（简化版）。"""
        # 常见品牌
        brands = ["苹果", "华为", "小米", "三星", "OPPO", "vivo", "荣耀", "一加",
                  "戴森", "美的", "格力", "海尔", "九阳", "苏泊尔"]

        entities = []
        for brand in brands:
            if brand in query:
                entities.append(brand)

        return entities

    def _default_recommendations(self, limit: int) -> list[Recommendation]:
        """默认推荐（无历史数据时）。"""
        defaults = [
            Recommendation(
                query="手机市场趋势分析",
                reason="热门品类",
                score=0.8,
                source="popular"
            ),
            Recommendation(
                query="蓝牙耳机竞品分析",
                reason="热门品类",
                score=0.7,
                source="popular"
            ),
            Recommendation(
                query="扫地机器人用户评价",
                reason="热门品类",
                score=0.6,
                source="popular"
            ),
        ]
        return defaults[:limit]


# ------------------------------------------------------------------
# API 端点支持
# ------------------------------------------------------------------


async def get_recommendations(
    query: str = "",
    limit: int = 5,
) -> list[dict]:
    """获取查询推荐（API 友好格式）。"""
    engine = RecommendationEngine()
    await engine.load_history()

    recommendations = engine.recommend(query, limit)

    return [
        {
            "query": r.query,
            "reason": r.reason,
            "score": round(r.score, 2),
            "source": r.source,
        }
        for r in recommendations
    ]


async def get_search_suggestions(query: str = "", limit: int = 5) -> list[str]:
    """获取搜索建议（自动补全用）。"""
    if not query or len(query) < 1:
        return []

    engine = RecommendationEngine()
    await engine.load_history(limit=50)

    # 获取相似查询
    similar = engine._find_similar_queries(query, limit=limit)
    suggestions = [r.query for r in similar]

    # 如果不足，添加默认建议
    if len(suggestions) < limit:
        defaults = engine._default_recommendations(limit)
        for d in defaults:
            if d.query not in suggestions:
                suggestions.append(d.query)
                if len(suggestions) >= limit:
                    break

    return suggestions[:limit]
