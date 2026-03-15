"""
电商平台仿真引擎 - 模拟京东、天猫、抖音电商、小红书等电商平台。

为 ShopSight 电商分析平台定制：
1. PlatformAdapter - 电商平台适配器
2. PlatformSimulator - 电商场景仿真（评论/问答/直播/榜单）
3. MultiPlatformManager - 多平台并行仿真
"""

from __future__ import annotations

import asyncio
import logging
import random
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from app.agents.profile_generator import AgentProfile, BehaviorSimulator

logger = logging.getLogger(__name__)


class EcommercePlatform(str, Enum):
    """电商平台类型"""
    JD = "jd"           # 京东
    TAOBAO = "taobao"   # 淘宝/天猫
    DOUYIN = "douyin"   # 抖音电商
    XIAOHONGSHU = "xiaohongshu"  # 小红书电商
    PINDUODUO = "pinduoduo"  # 拼多多
    BILIBILI = "bilibili"  # B站电商


@dataclass
class ProductReview:
    """商品评价"""
    review_id: str = ""
    platform: str = ""
    product_name: str = ""
    user_id: str = ""
    user_name: str = ""
    rating: int = 5  # 1-5星
    content: str = ""
    pros: list[str] = field(default_factory=list)  # 优点
    cons: list[str] = field(default_factory=list)  # 缺点
    images: list[str] = field(default_factory=list)
    likes: int = 0
    replies: int = 0
    timestamp: str = ""
    
    def __post_init__(self):
        if not self.review_id:
            self.review_id = str(uuid.uuid4())[:8]
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


@dataclass  
class ProductQuestion:
    """商品问答"""
    question_id: str = ""
    platform: str = ""
    product_name: str = ""
    question: str = ""
    answer: str = ""
    asker: str = ""
    answerer: str = ""
    votes: int = 0
    timestamp: str = ""
    
    def __post_init__(self):
        if not self.question_id:
            self.question_id = str(uuid.uuid4())[:8]
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


@dataclass
class PlatformSimulationResult:
    """平台仿真结果"""
    platform: str = ""
    reviews: list[ProductReview] = field(default_factory=list)
    questions: list[ProductQuestion] = field(default_factory=list)
    sentiment_distribution: dict[str, float] = field(default_factory=dict)  # 正面/中性/负面比例
    top_keywords: list[str] = field(default_factory=list)
    summary: str = ""


class EcommercePlatformAdapter(ABC):
    """
    电商平台适配器基类。
    
    各电商平台有不同的评价风格和用户行为：
    - 京东：真实用户评价，注重物流和售后
    - 天猫：品牌店铺，评价较为正式
    - 抖音电商：直播风格，种草安利
    - 小红书：图文笔记，口碑种草
    - 拼多多：价格敏感，性价比讨论
    """
    
    def __init__(self, llm_client=None):
        self._llm = llm_client
    
    @property
    @abstractmethod
    def platform_type(self) -> EcommercePlatform:
        """平台类型"""
        pass
    
    @property
    @abstractmethod
    def content_style(self) -> dict[str, str]:
        """内容风格配置"""
        pass
    
    @abstractmethod
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成商品评价"""
        pass
    
    @abstractmethod
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        """生成用户问答"""
        pass
    
    @property
    def llm(self):
        return self._llm


class JDAdapter(EcommercePlatformAdapter):
    """京东平台适配器"""
    
    PLATFORM = EcommercePlatform.JD
    
    CONTENT_STYLE = {
        "name": "京东",
        "tone": "真实、直接、注重物流和品质",
        "focus": ["物流速度", "商品质量", "售后服务", "正品保证"],
        "rating_distribution": {"5星": 0.7, "4星": 0.15, "3星": 0.08, "2星": 0.04, "1星": 0.03},
    }
    
    @property
    def platform_type(self) -> EcommercePlatform:
        return self.PLATFORM
    
    @property
    def content_style(self) -> dict[str, str]:
        return self.CONTENT_STYLE
    
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成京东评价"""
        if rating is None:
            # 按京东真实分布
            rand = random.random()
            if rand < 0.7: rating = 5
            elif rand < 0.85: rating = 4
            elif rand < 0.93: rating = 3
            elif rand < 0.97: rating = 2
            else: rating = 1
        
        if self._llm:
            prompt = f"""你是一位{profile.persona}，正在京东平台对"{product}"进行评价。

用户背景：{profile.name} - {profile.background}
购买背景：{context}

请生成一段真实的京东用户评价，要求：
1. 语言风格真实、口语化
2. 重点关注：物流速度、商品质量、是否正品
3. {rating}星评价要符合对应的态度
4. 如实描述优点和不足
5. 50-150字

只返回评价内容。"""
            try:
                response = await self._llm.chat([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, 'content') else str(response)
                content = content.strip()
            except Exception as e:
                logger.warning(f"LLM生成京东评价失败: {e}")
                content = f"商品收到了，{product}质量不错，物流也挺快的。"
        else:
            content = f"收到货了，{product}用着还不错，物流速度快！"
        
        # 提取优缺点
        pros = ["物流快", "包装好", "正品"] if rating >= 4 else []
        cons = ["物流慢", "有瑕疵"] if rating <= 2 else []
        
        return ProductReview(
            platform=self.PLATFORM.value,
            product_name=product,
            user_id=profile.id,
            user_name=profile.name,
            rating=rating,
            content=content,
            pros=pros,
            cons=cons,
            likes=random.randint(0, 100),
            replies=random.randint(0, 20),
        )
    
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        """生成京东问答"""
        questions = [
            f"{product}是正品吗？",
            f"{product}质量怎么样？",
            f"{product}发货速度快吗？",
            f"{product}有质保吗？",
            f"{product}适合什么人群使用？",
        ]
        
        return ProductQuestion(
            platform=self.PLATFORM.value,
            product_name=product,
            question=random.choice(questions),
            asker=profile.name,
            answerer="店铺客服",
            votes=random.randint(0, 50),
        )


class TmallAdapter(EcommercePlatformAdapter):
    """天猫平台适配器"""
    
    PLATFORM = EcommercePlatform.TAOBAO
    
    CONTENT_STYLE = {
        "name": "天猫",
        "tone": "品牌化、正式、注重服务",
        "focus": ["品牌正品", "店铺服务", "包装档次", "优惠活动"],
        "rating_distribution": {"5星": 0.75, "4星": 0.12, "3星": 0.07, "2星": 0.03, "1星": 0.03},
    }
    
    @property
    def platform_type(self) -> EcommercePlatform:
        return self.PLATFORM
    
    @property
    def content_style(self) -> dict[str, str]:
        return self.CONTENT_STYLE
    
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成天猫评价"""
        if rating is None:
            rand = random.random()
            if rand < 0.75: rating = 5
            elif rand < 0.87: rating = 4
            elif rand < 0.94: rating = 3
            else: rating = random.choice([1, 2])
        
        if self._llm:
            prompt = f"""你是一位{profile.persona}，正在天猫平台对"{product}"进行评价。

用户背景：{profile.name} - {profile.background}
购买背景：{context}

请生成一段天猫用户的正式评价，要求：
1. 语言较为正式、书面化
2. 重点关注：品牌正品、店铺服务、包装档次
3. 适当提及优惠活动
4. {rating}星评价要符合对应的态度
5. 50-150字

只返回评价内容。"""
            try:
                response = await self._llm.chat([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, 'content') else str(response)
                content = content.strip()
            except:
                content = f"{product}收到了，天猫品质有保障，推荐购买！"
        else:
            content = f"天猫店铺就是靠谱，{product}非常满意！"
        
        pros = ["正品保障", "服务好", "包装精美"] if rating >= 4 else []
        cons = ["发货慢"] if rating <= 2 else []
        
        return ProductReview(
            platform=self.PLATFORM.value,
            product_name=product,
            user_id=profile.id,
            user_name=profile.name,
            rating=rating,
            content=content,
            pros=pros,
            cons=cons,
            likes=random.randint(0, 150),
            replies=random.randint(0, 30),
        )
    
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        questions = [
            f"{product}有没有优惠？",
            f"{product}是正品吗？",
            f"{product}什么时候发货？",
            f"{product}支持7天无理由退换吗？",
        ]
        
        return ProductQuestion(
            platform=self.PLATFORM.value,
            product_name=product,
            question=random.choice(questions),
            asker=profile.name,
            answerer="天猫客服",
            votes=random.randint(0, 30),
        )


class DouyinEcommerceAdapter(EcommercePlatformAdapter):
    """抖音电商适配器"""
    
    PLATFORM = EcommercePlatform.DOUYIN
    
    CONTENT_STYLE = {
        "name": "抖音电商",
        "tone": "直播风格、种草安利、冲动消费",
        "focus": ["直播间优惠", "网红推荐", "短视频种草", "限时秒杀"],
        "rating_distribution": {"5星": 0.65, "4星": 0.18, "3星": 0.1, "2星": 0.04, "1星": 0.03},
    }
    
    @property
    def platform_type(self) -> EcommercePlatform:
        return self.PLATFORM
    
    @property
    def content_style(self) -> dict[str, str]:
        return self.CONTENT_STYLE
    
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成抖音电商评价"""
        if rating is None:
            rand = random.random()
            if rand < 0.65: rating = 5
            elif rand < 0.83: rating = 4
            elif rand < 0.93: rating = 3
            else: rating = random.choice([1, 2])
        
        if self._llm:
            prompt = f"""你是一位{profile.persona}，正在抖音电商平台对"{product}"进行评价。

用户背景：{profile.name}
购买渠道：{context}

请生成一段抖音风格的种草评价，要求：
1. 口语化、热情、激动
2. 经常提到"直播间"、"秒杀"、"网红推荐"
3. 带有emoji更真实
4. {rating}星评价要符合对应的态度
5. 50-150字

只返回评价内容。"""
            try:
                response = await self._llm.chat([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, 'content') else str(response)
                content = content.strip()
            except:
                content = f"姐妹们！{product}太香了！直播间抢的，太划算了！"
        else:
            content = f"直播间入手的{product}，真的爱了！推荐！"
        
        pros = ["便宜", "好看", "好用"] if rating >= 4 else []
        cons = ["有色差"] if rating <= 2 else []
        
        return ProductReview(
            platform=self.PLATFORM.value,
            product_name=product,
            user_id=profile.id,
            user_name=profile.name,
            rating=rating,
            content=content,
            pros=pros,
            cons=cons,
            likes=random.randint(10, 500),
            replies=random.randint(5, 100),
        )
    
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        questions = [
            f"{product}直播间什么价格？",
            f"{product}还有库存吗？",
            f"{product}怎么拍？",
        ]
        
        return ProductQuestion(
            platform=self.PLATFORM.value,
            product_name=product,
            question=random.choice(questions),
            asker=profile.name,
            answerer="主播",
            votes=random.randint(0, 100),
        )


class XiaohongshuAdapter(EcommercePlatformAdapter):
    """小红书电商适配器"""
    
    PLATFORM = EcommercePlatform.XIAOHONGSHU
    
    CONTENT_STYLE = {
        "name": "小红书",
        "tone": "精致种草、真实分享、生活方式",
        "focus": ["颜值", "使用体验", "搭配", "生活方式"],
        "rating_distribution": {"5星": 0.8, "4星": 0.12, "3星": 0.05, "2星": 0.02, "1星": 0.01},
    }
    
    @property
    def platform_type(self) -> EcommercePlatform:
        return self.PLATFORM
    
    @property
    def content_style(self) -> dict[str, str]:
        return self.CONTENT_STYLE
    
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成小红书评价"""
        if rating is None:
            rand = random.random()
            if rand < 0.8: rating = 5
            elif rand < 0.92: rating = 4
            else: rating = 3
        
        if self._llm:
            prompt = f"""你是一位{profile.persona}，正在小红书平台分享"{product}"的使用体验。

人设：{profile.name} - {profile.background}
分享场景：{context}

请生成一段小红书风格的种草笔记，要求：
1. 精致、生活方式感
2. 重点分享使用体验、颜值、搭配
3. 适当添加emoji
4. 真实但不吝赞美
5. 80-200字

只返回内容。"""
            try:
                response = await self._llm.chat([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, 'content') else str(response)
                content = content.strip()
            except:
                content = f"💕 姐妹们！今天来分享{product}～\n\n用了两周了，真的太喜欢了！颜值超高，使用感也很棒！"
        else:
            content = f"💕 超爱的{product}！姐妹们快冲！"
        
        pros = ["颜值高", "好用", "推荐"] if rating >= 4 else []
        
        return ProductReview(
            platform=self.PLATFORM.value,
            product_name=product,
            user_id=profile.id,
            user_name=profile.name,
            rating=rating,
            content=content,
            pros=pros,
            cons=[],
            likes=random.randint(50, 2000),
            replies=random.randint(10, 200),
        )
    
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        questions = [
            f"{product}在哪里买最便宜？",
            f"{product}和XX哪个好？",
            f"{product}适合黄皮吗？",
        ]
        
        return ProductQuestion(
            platform=self.PLATFORM.value,
            product_name=product,
            question=random.choice(questions),
            asker=profile.name,
            answerer="热心姐妹",
            votes=random.randint(0, 50),
        )


class PinduoduoAdapter(EcommercePlatformAdapter):
    """拼多多适配器"""
    
    PLATFORM = EcommercePlatform.PINDUODUO
    
    CONTENT_STYLE = {
        "name": "拼多多",
        "tone": "价格敏感、性价比、拼团",
        "focus": ["价格", "性价比", "拼团", "补贴"],
        "rating_distribution": {"5星": 0.6, "4星": 0.15, "3星": 0.1, "2星": 0.08, "1星": 0.07},
    }
    
    @property
    def platform_type(self) -> EcommercePlatform:
        return self.PLATFORM
    
    @property
    def content_style(self) -> dict[str, str]:
        return self.CONTENT_STYLE
    
    async def generate_review(
        self,
        profile: AgentProfile,
        product: str,
        context: str,
        rating: int = None,
    ) -> ProductReview:
        """生成拼多多评价"""
        if rating is None:
            rand = random.random()
            if rand < 0.6: rating = 5
            elif rand < 0.75: rating = 4
            elif rand < 0.85: rating = 3
            elif rand < 0.93: rating = 2
            else: rating = 1
        
        if self._llm:
            prompt = f"""你是一位{profile.persona}，正在拼多多平台对"{product}"进行评价。

用户背景：{profile.name}
购买背景：{context}

请生成一段拼多多用户的评价，要求：
1. 语言口语化、接地气
2. 重点关注：价格、性价比、是否值
3. 提到"拼团"、"补贴"、"便宜"
4. {rating}星评价要符合对应的态度
5. 50-120字

只返回评价内容。"""
            try:
                response = await self._llm.chat([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, 'content') else str(response)
                content = content.strip()
            except:
                content = f"拼多多买的{product}，价格太香了！跟实体店比省了不少钱！"
        else:
            content = f"便宜！{product}这个价格还要什么自行车！"
        
        pros = ["便宜", "性价比高"] if rating >= 4 else []
        cons = ["质量一般"] if rating <= 2 else []
        
        return ProductReview(
            platform=self.PLATFORM.value,
            product_name=product,
            user_id=profile.id,
            user_name=profile.name,
            rating=rating,
            content=content,
            pros=pros,
            cons=cons,
            likes=random.randint(0, 50),
            replies=random.randint(0, 10),
        )
    
    async def generate_question(
        self,
        profile: AgentProfile,
        product: str,
    ) -> ProductQuestion:
        questions = [
            f"{product}怎么那么便宜？",
            f"{product}质量怎么样？",
            f"{product}是正品吗？",
        ]
        
        return ProductQuestion(
            platform=self.PLATFORM.value,
            product_name=product,
            question=random.choice(questions),
            asker=profile.name,
            answerer="商家",
            votes=random.randint(0, 20),
        )


# 平台适配器注册表
PLATFORM_ADAPTERS: dict[EcommercePlatform, type[EcommercePlatformAdapter]] = {
    EcommercePlatform.JD: JDAdapter,
    EcommercePlatform.TAOBAO: TmallAdapter,
    EcommercePlatform.DOUYIN: DouyinEcommerceAdapter,
    EcommercePlatform.XIAOHONGSHU: XiaohongshuAdapter,
    EcommercePlatform.PINDUODUO: PinduoduoAdapter,
}


def get_platform_adapter(platform: EcommercePlatform, llm_client=None) -> EcommercePlatformAdapter:
    """获取电商平台适配器"""
    adapter_class = PLATFORM_ADAPTERS.get(platform)
    if not adapter_class:
        raise ValueError(f"不支持的电商平台: {platform}")
    return adapter_class(llm_client)


def get_all_ecommerce_platforms() -> list[EcommercePlatform]:
    """获取所有支持的电商平台"""
    return list(PLATFORM_ADAPTERS.keys())


# ============== 电商多平台仿真管理器 ==============

class EcommerceMultiPlatformSimulator:
    """
    电商多平台仿真管理器。
    
    为 ShopSight 电商分析定制：
    1. 并行模拟多个电商平台的评价和问答
    2. 汇总各平台的情感倾向
    3. 生成跨平台综合分析
    """
    
    def __init__(
        self,
        llm_client=None,
        enabled_platforms: list[EcommercePlatform] = None,
    ):
        self._llm = llm_client
        self._adapters: dict[EcommercePlatform, EcommercePlatformAdapter] = {}
        
        # 默认启用京东、天猫、抖音、小红书
        if enabled_platforms is None:
            enabled_platforms = [
                EcommercePlatform.JD,
                EcommercePlatform.TAOBAO,
                EcommercePlatform.DOUYIN,
                EcommercePlatform.XIAOHONGSHU,
            ]
        
        for platform in enabled_platforms:
            self._adapters[platform] = get_platform_adapter(platform, llm_client)
    
    @property
    def llm(self):
        return self._llm
    
    async def simulate_multi_platform_reviews(
        self,
        product: str,
        context: str,
        profiles: list[AgentProfile],
        reviews_per_platform: int = 20,
    ) -> dict[str, PlatformSimulationResult]:
        """
        运行多平台评价仿真。
        
        Args:
            product: 商品名称
            context: 商品/市场背景
            profiles: 消费者人设列表
            reviews_per_platform: 每个平台生成评价数量
        
        Returns:
            各平台仿真结果
        """
        logger.info(f"开始电商多平台仿真，商品: {product}")
        
        all_results = {}
        
        for platform, adapter in self._adapters.items():
            logger.info(f"开始平台仿真: {platform.value}")
            platform_result = await self._simulate_platform_reviews(
                platform=platform,
                adapter=adapter,
                product=product,
                context=context,
                profiles=profiles,
                review_count=reviews_per_platform,
            )
            all_results[platform.value] = platform_result
        
        # 生成跨平台分析
        cross_platform_summary = await self._generate_cross_platform_summary(
            product, all_results
        )
        
        # 添加汇总信息
        for result in all_results.values():
            result.summary = cross_platform_summary
        
        return all_results
    
    async def _simulate_platform_reviews(
        self,
        platform: EcommercePlatform,
        adapter: EcommercePlatformAdapter,
        product: str,
        context: str,
        profiles: list[AgentProfile],
        review_count: int,
    ) -> PlatformSimulationResult:
        """模拟单个电商平台的评价"""
        reviews = []
        
        # 为每个profile生成评价
        for profile in profiles:
            if len(reviews) >= review_count:
                break
            
            # 生成评价
            review = await adapter.generate_review(
                profile=profile,
                product=product,
                context=context,
            )
            reviews.append(review)
        
        # 统计情感分布
        sentiment_dist = {"positive": 0, "neutral": 0, "negative": 0}
        for r in reviews:
            if r.rating >= 4:
                sentiment_dist["positive"] += 1
            elif r.rating == 3:
                sentiment_dist["neutral"] += 1
            else:
                sentiment_dist["negative"] += 1
        
        # 转换为百分比
        total = len(reviews) or 1
        sentiment_dist = {k: round(v/total * 100, 1) for k, v in sentiment_dist.items()}
        
        # 提取关键词
        keywords = self._extract_keywords(reviews)
        
        return PlatformSimulationResult(
            platform=platform.value,
            reviews=reviews,
            sentiment_distribution=sentiment_dist,
            top_keywords=keywords,
        )
    
    def _extract_keywords(self, reviews: list[ProductReview]) -> list[str]:
        """提取评价关键词"""
        all_words = []
        for r in reviews:
            all_words.extend(r.pros)
            all_words.extend(r.cons)
        
        # 简单统计
        from collections import Counter
        counter = Counter(all_words)
        return [w for w, _ in counter.most_common(10)]
    
    async def _generate_cross_platform_summary(
        self,
        product: str,
        platform_results: dict[str, PlatformSimulationResult],
    ) -> str:
        """生成跨平台综合分析"""
        if not self._llm:
            return f"多平台评价仿真完成，共覆盖 {len(platform_results)} 个电商平台。"
        
        # 汇总各平台评价概要
        summary_parts = []
        for platform, result in platform_results.items():
            sample_reviews = result.reviews[:3]
            sample_content = "\n".join([
                f"- {r.user_name} ({r.rating}星): {r.content[:50]}..."
                for r in sample_reviews
            ])
            sentiment = result.sentiment_distribution
            summary_parts.append(
                f"【{platform}】 正面:{sentiment.get('positive', 0)}% "
                f"中性:{sentiment.get('neutral', 0)}% 负面:{sentiment.get('negative', 0)}%\n{sample_content}"
            )
        
        prompt = f"""你是电商数据分析专家。请根据以下各电商平台关于"{product}"的用户评价，生成一段跨平台综合分析。

各平台评价概要：
{chr(10).join(summary_parts)}

请分析：
1. 各平台的用户口碑差异
2. 产品的整体优缺点
3. 不同平台的用户画像特征
4. 营销建议

要求：150-300字，只返回分析内容。"""
        
        try:
            response = await self._llm.chat([{"role": "user", "content": prompt}])
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            logger.warning(f"跨平台分析生成失败: {e}")
            return f"评价仿真完成，覆盖 {len(platform_results)} 个平台。"


async def simulate_ecommerce_reviews(
    product: str,
    context: str,
    profiles: list[AgentProfile],
    enabled_platforms: list[EcommercePlatform] = None,
    reviews_per_platform: int = 20,
    llm_client=None,
) -> dict[str, PlatformSimulationResult]:
    """
    便捷函数：运行电商多平台评价仿真。
    """
    simulator = EcommerceMultiPlatformSimulator(llm_client, enabled_platforms)
    return await simulator.simulate_multi_platform_reviews(
        product, context, profiles, reviews_per_platform
    )
