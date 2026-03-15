"""
电商仿真配置生成器 - 为ShopSight电商分析平台定制。

基于电商分析场景生成仿真参数：
1. 电商平台选择（京东/天猫/抖音等）
2. 消费者类型分布
3. 评价数量和情感分布
4. 竞品分析参数
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class EcommerceSimulationConfig:
    """电商仿真配置"""
    # 商品信息
    product: str = ""
    product_category: str = ""  # 商品类目
    price_range: str = ""  # 价格区间
    
    # 平台配置
    enabled_platforms: list[str] = field(default_factory=lambda: ["jd", "taobao", "douyin"])
    platform_weights: dict[str, float] = field(default_factory=dict)
    
    # 消费者配置
    total_consumers: int = 100  # 总消费者数量
    consumer_type_distribution: dict[str, float] = field(default_factory=dict)  # 消费者类型分布
    
    # 评价配置
    reviews_per_platform: int = 20  # 每个平台评价数量
    sentiment_distribution: dict[str, float] = field(default_factory=lambda: {"positive": 0.6, "neutral": 0.25, "negative": 0.15})
    
    # 竞品配置
    competitor_count: int = 5  # 竞品数量
    competitor_analysis_depth: str = "medium"  # deep/medium/shallow
    
    # 仿真参数
    simulation_rounds: int = 3  # 仿真轮次
    
    # 备注
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "product": self.product,
            "product_category": self.product_category,
            "price_range": self.price_range,
            "enabled_platforms": self.enabled_platforms,
            "platform_weights": self.platform_weights,
            "total_consumers": self.total_consumers,
            "consumer_type_distribution": self.consumer_type_distribution,
            "reviews_per_platform": self.reviews_per_platform,
            "sentiment_distribution": self.sentiment_distribution,
            "competitor_count": self.competitor_count,
            "competitor_analysis_depth": self.competitor_analysis_depth,
            "simulation_rounds": self.simulation_rounds,
            "notes": self.notes,
        }


class EcommerceConfigGenerator:
    """
    电商仿真配置生成器。
    
    根据商品信息自动生成仿真配置：
    1. 分析商品类目，确定适合的平台
    2. 生成消费者类型分布
    3. 设置评价情感分布
    """

    # 商品类目到平台的映射
    CATEGORY_PLATFORM_MAP = {
        "数码家电": {"jd": 0.35, "taobao": 0.25, "douyin": 0.2, "xiaohongshu": 0.1, "pinduoduo": 0.1},
        "服装鞋包": {"taobao": 0.35, "jd": 0.2, "douyin": 0.2, "xiaohongshu": 0.15, "pinduoduo": 0.1},
        "美妆护肤": {"xiaohongshu": 0.35, "taobao": 0.25, "jd": 0.15, "douyin": 0.15, "pinduoduo": 0.1},
        "食品饮料": {"jd": 0.3, "taobao": 0.3, "douyin": 0.2, "pinduoduo": 0.15, "xiaohongshu": 0.05},
        "家居家装": {"taobao": 0.35, "jd": 0.3, "xiaohongshu": 0.15, "douyin": 0.1, "pinduoduo": 0.1},
        "图书文具": {"jd": 0.4, "taobao": 0.35, "douyin": 0.1, "xiaohongshu": 0.1, "pinduoduo": 0.05},
        "运动户外": {"jd": 0.3, "taobao": 0.3, "xiaohongshu": 0.2, "douyin": 0.15, "pinduoduo": 0.05},
        "母婴玩具": {"jd": 0.35, "taobao": 0.3, "douyin": 0.15, "xiaohongshu": 0.1, "pinduoduo": 0.1},
        "医药保健": {"jd": 0.45, "taobao": 0.3, "xiaohongshu": 0.1, "douyin": 0.1, "pinduoduo": 0.05},
        "珠宝首饰": {"jd": 0.3, "taobao": 0.3, "xiaohongshu": 0.25, "douyin": 0.1, "pinduoduo": 0.05},
    }
    
    # 商品类目到消费者类型的映射
    CATEGORY_CONSUMER_MAP = {
        "数码家电": {"价格敏感型": 0.2, "品质追求型": 0.3, "理性分析型": 0.25, "冲动消费型": 0.15, "口碑依赖型": 0.1},
        "服装鞋包": {"冲动消费型": 0.3, "口碑依赖型": 0.25, "价格敏感型": 0.2, "品质追求型": 0.15, "品牌忠诚型": 0.1},
        "美妆护肤": {"口碑依赖型": 0.35, "冲动消费型": 0.25, "品质追求型": 0.2, "学生党": 0.1, "价格敏感型": 0.1},
        "食品饮料": {"价格敏感型": 0.35, "口碑依赖型": 0.25, "冲动消费型": 0.2, "品质追求型": 0.1, "学生党": 0.1},
        "家居家装": {"品质追求型": 0.3, "价格敏感型": 0.25, "口碑依赖型": 0.2, "理性分析型": 0.15, "品牌忠诚型": 0.1},
        "图书文具": {"理性分析型": 0.3, "品质追求型": 0.25, "学生党": 0.25, "价格敏感型": 0.1, "口碑依赖型": 0.1},
        "运动户外": {"品质追求型": 0.3, "冲动消费型": 0.25, "口碑依赖型": 0.2, "价格敏感型": 0.15, "学生党": 0.1},
        "母婴玩具": {"品质追求型": 0.4, "口碑依赖型": 0.25, "理性分析型": 0.15, "价格敏感型": 0.1, "品牌忠诚型": 0.1},
        "医药保健": {"品质追求型": 0.35, "理性分析型": 0.25, "口碑依赖型": 0.2, "价格敏感型": 0.1, "品牌忠诚型": 0.1},
        "珠宝首饰": {"品质追求型": 0.35, "品牌忠诚型": 0.25, "口碑依赖型": 0.2, "冲动消费型": 0.1, "价格敏感型": 0.1},
    }
    
    # 消费者类型分布（默认）
    DEFAULT_CONSUMER_DIST = {
        "价格敏感型": 0.2,
        "品质追求型": 0.2,
        "冲动消费型": 0.15,
        "口碑依赖型": 0.15,
        "品牌忠诚型": 0.1,
        "理性分析型": 0.1,
        "学生党": 0.05,
        "白领精英": 0.05,
    }

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self._llm = llm_client

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def generate_config(
        self,
        product: str,
        product_category: str = "",
        price_range: str = "",
        target_platforms: list[str] = None,
        num_reviews: int = 20,
    ) -> EcommerceSimulationConfig:
        """
        生成电商仿真配置。
        
        Args:
            product: 商品名称
            product_category: 商品类目
            price_range: 价格区间
            target_platforms: 目标平台（可选）
            num_reviews: 每平台评价数量
        
        Returns:
            EcommerceSimulationConfig
        """
        logger.info(f"生成电商仿真配置: {product}")
        
        # 如果没有指定类目，使用LLM识别
        if not product_category and self.llm:
            product_category = await self._identify_category(product)
        
        # 获取平台权重
        platform_weights = self._get_platform_weights(product_category, target_platforms)
        
        # 获取消费者类型分布
        consumer_dist = self._get_consumer_distribution(product_category)
        
        # 生成情感分布（根据类目特点）
        sentiment_dist = self._get_sentiment_distribution(product_category)
        
        # 确定竞品数量
        competitor_count = self._get_competitor_count(product_category)
        
        # 构建配置
        config = EcommerceSimulationConfig(
            product=product,
            product_category=product_category or "综合",
            price_range=price_range,
            enabled_platforms=list(platform_weights.keys()),
            platform_weights=platform_weights,
            total_consumers=num_reviews,
            consumer_type_distribution=consumer_dist,
            reviews_per_platform=num_reviews,
            sentiment_distribution=sentiment_dist,
            competitor_count=competitor_count,
            simulation_rounds=3,
            notes=f"基于{product_category}类目的电商仿真配置",
        )
        
        return config

    async def _identify_category(self, product: str) -> str:
        """使用LLM识别商品类目"""
        prompt = f"""请判断以下商品属于哪个类目。

商品：{product}

类目选项：数码家电、服装鞋包、美妆护肤、食品饮料、家居家装、图书文具、运动户外、母婴玩具、医药保健、珠宝首饰

只返回类目名称，不要有其他内容。"""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = loop.run_until_complete(
                self.llm.chat([{"role": "user", "content": prompt}])
            )
            content = response.content if hasattr(response, 'content') else str(response)
            category = content.strip()
            
            # 验证类目是否有效
            for valid_cat in self.CATEGORY_PLATFORM_MAP.keys():
                if valid_cat in category:
                    return valid_cat
        except Exception as e:
            logger.warning(f"类目识别失败: {e}")
        
        return "综合"  # 默认

    def _get_platform_weights(
        self,
        category: str,
        target_platforms: list[str] = None,
    ) -> dict[str, float]:
        """获取平台权重"""
        if target_platforms:
            # 指定平台，等权重
            return {p: 1.0/len(target_platforms) for p in target_platforms}
        
        # 根据类目获取
        weights = self.CATEGORY_PLATFORM_MAP.get(category, {})
        if weights:
            return weights
        
        # 默认权重
        return {"jd": 0.3, "taobao": 0.25, "douyin": 0.2, "xiaohongshu": 0.15, "pinduoduo": 0.1}

    def _get_consumer_distribution(self, category: str) -> dict[str, float]:
        """获取消费者类型分布"""
        dist = self.CATEGORY_CONSUMER_MAP.get(category, {})
        if dist:
            return dist
        return self.DEFAULT_CONSUMER_DIST.copy()

    def _get_sentiment_distribution(self, category: str) -> dict[str, float]:
        """获取情感分布（根据类目特点调整）"""
        # 基础分布
        base_dist = {"positive": 0.6, "neutral": 0.25, "negative": 0.15}
        
        # 某些类目负面评价可能更多
        high_complaint_categories = {"美妆护肤": 0.2, "食品饮料": 0.2, "数码家电": 0.15}
        
        if category in high_complaint_categories:
            base_dist["negative"] = high_complaint_categories[category]
            base_dist["positive"] = 1 - base_dist["negative"] - base_dist["neutral"]
        
        return base_dist

    def _get_competitor_count(self, category: str) -> int:
        """获取竞品数量"""
        # 根据类目确定竞品数量
        competitor_map = {
            "数码家电": 8,
            "服装鞋包": 10,
            "美妆护肤": 8,
            "食品饮料": 6,
            "家居家装": 7,
            "图书文具": 5,
            "运动户外": 6,
            "母婴玩具": 7,
            "医药保健": 5,
            "珠宝首饰": 6,
        }
        return competitor_map.get(category, 5)


async def generate_ecommerce_config(
    product: str,
    product_category: str = "",
    price_range: str = "",
    target_platforms: list[str] = None,
    num_reviews: int = 20,
    llm_client: Optional[LLMClient] = None,
) -> EcommerceSimulationConfig:
    """
    便捷函数：生成电商仿真配置。
    """
    generator = EcommerceConfigGenerator(llm_client)
    return await generator.generate_config(
        product, product_category, price_range, target_platforms, num_reviews
    )
