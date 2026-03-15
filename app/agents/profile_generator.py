"""
智能体系统 - Profile 生成器、记忆管理、行为模拟。

参考 MiroFish 的智能体架构：
1. ProfileGenerator - 为虚拟人物生成人设
2. GraphProfileGenerator - 从知识图谱实体提取人设
3. AgentMemory - 长期记忆 + 短期记忆 + 时序记忆
4. BehaviorSimulator - 行为模拟引擎
"""

from __future__ import annotations

import json
import logging
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class AgentProfile:
    """智能体人设。"""
    id: str = ""
    name: str = ""              # 姓名
    persona: str = ""           # 人物性格描述
    background: str = ""       # 背景故事
    expertise: list[str] = field(default_factory=list)  # 专业领域
    opinions: dict[str, str] = field(default_factory=dict)  # 对各话题的观点
    behavior_patterns: list[str] = field(default_factory=list)  # 行为模式
    created_at: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.created_at:
            self.created_at = datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "persona": self.persona,
            "background": self.background,
            "expertise": self.expertise,
            "opinions": self.opinions,
            "behavior_patterns": self.behavior_patterns,
            "created_at": self.created_at,
        }


@dataclass
class Memory:
    """单条记忆。"""
    id: str = ""
    content: str = ""           # 记忆内容
    memory_type: str = ""       # episodic / semantic / working
    importance: float = 0.5     # 重要性 0-1
    timestamp: str = ""
    embedding: Optional[list[float]] = None

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


@dataclass
class AgentMemory:
    """智能体记忆系统。"""
    agent_id: str = ""
    episodic_memories: list[Memory] = field(default_factory=list)  # 情景记忆（经历）
    semantic_memories: list[Memory] = field(default_factory=list)  # 语义记忆（知识）
    working_memory: list[Memory] = field(default_factory=list)     # 工作记忆（当前上下文）

    def add_episodic(self, content: str, importance: float = 0.5) -> Memory:
        """添加情景记忆。"""
        memory = Memory(content=content, memory_type="episodic", importance=importance)
        self.episodic_memories.append(memory)
        return memory

    def add_semantic(self, content: str, importance: float = 0.5) -> Memory:
        """添加语义记忆。"""
        memory = Memory(content=content, memory_type="semantic", importance=importance)
        self.semantic_memories.append(memory)
        return memory

    def update_working(self, contents: list[str]) -> None:
        """更新工作记忆（保留最新 N 条）。"""
        self.working_memory = [
            Memory(content=c, memory_type="working") for c in contents[-5:]
        ]

    def get_recent_memories(self, limit: int = 10) -> list[str]:
        """获取最近的记忆内容。"""
        recent = sorted(
            self.episodic_memories,
            key=lambda m: m.timestamp,
            reverse=True
        )[:limit]
        return [m.content for m in recent]

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "episodic_count": len(self.episodic_memories),
            "semantic_count": len(self.semantic_memories),
            "working_count": len(self.working_memory),
        }


class ProfileGenerator:
    """
    智能体人设生成器。

    基于种子材料（查询主题）生成多个虚拟人物的人设，
    每人设包含：姓名、性格、背景、专业领域、观点倾向等。
    """

    # 预设人物类型池
    PERSONA_TYPES = [
        "科技爱好者", "理性分析者", "冲动消费者", "品牌忠诚者",
        "性价比追求者", "品质至上者", "跟风达人", "独立思考者",
        "行业专家", "普通用户", "KOL", "媒体从业者",
    ]

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self._llm = llm_client

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def generate_profiles(
        self,
        topic: str,
        num_profiles: int = 5,
    ) -> list[AgentProfile]:
        """
        为指定主题生成多个人设。

        Args:
            topic: 分析主题（如"蓝牙耳机"）
            num_profiles: 生成人设数量

        Returns:
            人设列表
        """
        logger.info(f"ProfileGenerator: 生成 {num_profiles} 个人设 (topic={topic})")

        if not self.llm:
            # 无 LLM 时使用模板生成
            return self._generate_template_profiles(topic, num_profiles)

        # LLM 驱动的生成
        return await self._generate_llm_profiles(topic, num_profiles)

    def _generate_template_profiles(
        self,
        topic: str,
        num_profiles: int,
    ) -> list[AgentProfile]:
        """模板方式生成人设（无需 LLM）。"""
        names = [
            "张明", "李华", "王芳", "刘强", "陈静", "杨洋", "赵磊", "孙丽",
            "周涛", "吴敏", "郑伟", "杨雪", "林峰", "黄磊", "徐丽", "何刚",
        ]
        random.shuffle(names)

        profiles = []
        for i in range(min(num_profiles, len(names))):
            persona_type = random.choice(self.PERSONA_TYPES)
            profile = AgentProfile(
                name=names[i],
                persona=self._get_persona_template(persona_type),
                background=self._get_background_template(topic, persona_type),
                expertise=self._get_expertise_template(topic, persona_type),
                opinions=self._get_opinions_template(topic, persona_type),
                behavior_patterns=self._get_behavior_template(persona_type),
            )
            profiles.append(profile)

        return profiles

    async def _generate_llm_profiles(
        self,
        topic: str,
        num_profiles: int,
    ) -> list[AgentProfile]:
        """使用 LLM 生成多样化人设。"""
        prompt = f"""为"{topic}"领域生成 {num_profiles} 个虚拟人物人设。

要求：
1. 人物类型多样化：包括普通消费者、行业专家、KOL、品牌方等
2. 每人设包含：姓名、性格描述、背景故事、专业领域、对该话题的观点倾向
3. 观点要有冲突和多样性（支持和反对、理性分析和感性体验等）
4. 返回 JSON 数组格式

示例格式：
[
  {{
    "name": "张明",
    "persona": "理性分析型，注重数据和性价比",
    "background": "在某科技公司做产品经理",
    "expertise": ["产品分析", "技术评估"],
    "opinions": {{
      "蓝牙耳机": "更看重音质和续航，价格是次要因素"
    }},
    "behavior_patterns": ["喜欢对比评测", "会被 KOL 推荐影响"]
  }}
]"""

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            content = response.content if hasattr(response, 'content') else str(response)

            import re
            json_match = re.search(r'\[[\s\S]*\]', content)
            if json_match:
                profiles_data = json.loads(json_match.group())
                return [
                    AgentProfile(
                        name=p.get("name", ""),
                        persona=p.get("persona", ""),
                        background=p.get("background", ""),
                        expertise=p.get("expertise", []),
                        opinions=p.get("opinions", {}),
                        behavior_patterns=p.get("behavior_patterns", []),
                    )
                    for p in profiles_data
                ]
        except Exception as e:
            logger.warning(f"LLM 人设生成失败: {e}, 使用模板生成")

        return self._generate_template_profiles(topic, num_profiles)

    def _get_persona_template(self, persona_type: str) -> str:
        templates = {
            "科技爱好者": "热衷于尝试新技术新产品，喜欢第一时间体验新功能",
            "理性分析者": "购物时会做大量研究，关注参数和用户评价",
            "冲动消费者": "容易被广告和促销活动吸引，购物决策较快",
            "品牌忠诚者": "对特定品牌有强烈偏好，会重复购买",
            "性价比追求者": "预算有限，会仔细对比价格寻找最优解",
            "品质至上者": "愿意为高品质支付溢价，注重使用体验",
            "跟风达人": "关注网红推荐，容易被社交媒体种草",
            "独立思考者": "有自己的判断标准，不太受他人影响",
            "行业专家": "对行业有深入了解，观点具有权威性",
            "普通用户": "从众心理较强，关注大众口碑",
        }
        return templates.get(persona_type, "普通消费者")

    def _get_background_template(self, topic: str, persona_type: str) -> str:
        backgrounds = {
            "科技爱好者": f"数码产品爱好者，关注{topic}领域最新动态",
            "理性分析者": f"从事数据相关工作，购物前必定做详细对比",
            "冲动消费者": f"看到促销活动就忍不住下单{topic}类产品",
            "品牌忠诚者": f"多年使用特定品牌，对{topic}有品牌情怀",
            "性价比追求者": f"精打细算的上班族，总在寻找{topic}的优惠",
        }
        return backgrounds.get(persona_type, f"普通消费者，偶尔购买{topic}类产品")

    def _get_expertise_template(self, topic: str, persona_type: str) -> list[str]:
        expertise_map = {
            "科技爱好者": ["新品评测", "技术参数解读"],
            "理性分析者": ["数据对比", "需求分析"],
            "行业专家": ["行业趋势", "技术发展"],
            "KOL": ["内容创作", "粉丝运营"],
        }
        base = expertise_map.get(persona_type, ["产品使用"])
        return base + [topic]

    def _get_opinions_template(self, topic: str, persona_type: str) -> dict[str, str]:
        opinions_map = {
            "科技爱好者": f"追求最新技术，愿意为新品支付溢价",
            "理性分析者": f"注重性价比，会做详细对比后决定",
            "冲动消费者": f"容易被种草，购物比较频繁",
            "品牌忠诚者": f"只买指定品牌，其他不考虑",
            "性价比追求者": f"预算有限，会等促销再入手",
            "品质至上者": f"愿意多花钱买更好的体验",
        }
        return {topic: opinions_map.get(persona_type, "根据需求选择")}

    def _get_behavior_template(self, persona_type: str) -> list[str]:
        patterns = {
            "科技爱好者": ["关注新品发布", "第一时间入手", "喜欢分享"],
            "理性分析者": ["仔细阅读评测", "对比多个产品", "记录使用感受"],
            "冲动消费者": ["被广告吸引", "促销下单", "后悔购买"],
            "品牌忠诚者": ["回购同一品牌", "向朋友推荐", "关注品牌动态"],
        }
        return patterns.get(persona_type, ["普通购物行为"])


# ============== 电商消费者人设生成 ==============

class EcommerceProfileGenerator:
    """
    电商消费者人设生成器。
    
    为 ShopSight 电商分析平台定制：
    1. 生成电商消费者画像
    2. 匹配不同电商平台的用户特征
    3. 生成符合平台风格的消费观点
    """

    # 电商消费者类型
    CONSUMER_TYPES = {
        "价格敏感型": {
            "persona": "精打细算，关注性价比，会仔细对比价格",
            "platforms": ["拼多多", "京东"],
            "shopping_behavior": ["比价", "等促销", "拼团", "凑单"],
            "review_focus": ["价格", "质量", "是否值"],
        },
        "品质追求型": {
            "persona": "注重商品品质，愿意为好产品付费",
            "platforms": ["天猫", "京东"],
            "shopping_behavior": ["看评价", "选品牌", "关注售后"],
            "review_focus": ["质量", "正品", "服务"],
        },
        "冲动消费型": {
            "persona": "容易被直播、主播推荐种草，购物决策快",
            "platforms": ["抖音", "小红书"],
            "shopping_behavior": ["看直播", "被种草", "限时优惠"],
            "review_focus": ["颜值", "使用体验", "分享欲"],
        },
        "口碑依赖型": {
            "persona": "相信KOL推荐和用户评价，跟风购买",
            "platforms": ["小红书", "抖音", "B站"],
            "shopping_behavior": ["看评测", "跟爆款", "搜攻略"],
            "review_focus": ["口碑", "推荐", "真实体验"],
        },
        "品牌忠诚型": {
            "persona": "对特定品牌有偏好，长期回购",
            "platforms": ["天猫", "京东"],
            "shopping_behavior": ["选品牌", "等新品", "会员优惠"],
            "review_focus": ["新品", "品牌", "会员服务"],
        },
        "理性分析型": {
            "persona": "购物前做大量研究，关注参数和数据",
            "platforms": ["京东", "知乎"],
            "shopping_behavior": ["看参数", "对比评测", "查口碑"],
            "review_focus": ["性能", "数据", "客观评价"],
        },
        "学生党": {
            "persona": "预算有限，追求性价比和颜值",
            "platforms": ["拼多多", "抖音", "小红书"],
            "shopping_behavior": ["等活动", "找平替", "看种草"],
            "review_focus": ["价格", "颜值", "性价比"],
        },
        "白领精英": {
            "persona": "时间宝贵，注重品质和效率",
            "platforms": ["天猫", "京东"],
            "shopping_behavior": ["快速下单", "次日达", "选品牌"],
            "review_focus": ["品质", "效率", "服务"],
        },
    }

    def __init__(self, llm_client=None) -> None:
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def generate_ecommerce_profiles(
        self,
        product: str,
        num_profiles: int = 20,
        platform_weights: dict[str, float] = None,
    ) -> list[AgentProfile]:
        """
        生成电商消费者人设。
        
        Args:
            product: 分析的商品
            num_profiles: 生成数量
            platform_weights: 平台权重
        
        Returns:
            消费者人设列表
        """
        logger.info(f"生成 {num_profiles} 个电商消费者人设")
        
        # 按权重分配消费者类型
        profiles = []
        types = list(self.CONSUMER_TYPES.keys())
        
        # 默认平台权重
        if platform_weights is None:
            platform_weights = {
                "京东": 0.3,
                "天猫": 0.25,
                "抖音": 0.2,
                "小红书": 0.15,
                "拼多多": 0.1,
            }
        
        for i in range(num_profiles):
            # 随机选择消费者类型
            consumer_type = random.choice(types)
            type_info = self.CONSUMER_TYPES[consumer_type]
            
            # 生成基本信息
            profile = await self._generate_single_profile(
                product=product,
                consumer_type=consumer_type,
                type_info=type_info,
                platform_weights=platform_weights,
            )
            profiles.append(profile)
        
        return profiles

    async def _generate_single_profile(
        self,
        product: str,
        consumer_type: str,
        type_info: dict,
        platform_weights: dict,
    ) -> AgentProfile:
        """生成单个消费者人设"""
        
        # 生成姓名
        first_names = ["张", "李", "王", "刘", "陈", "杨", "赵", "黄", "周", "吴"]
        last_names = ["明", "华", "伟", "芳", "静", "丽", "强", "磊", "军", "洋"]
        name = random.choice(first_names) + random.choice(last_names)
        
        # 随机选择主要使用的平台
        main_platform = random.choices(
            list(platform_weights.keys()),
            weights=list(platform_weights.values()),
        )[0]
        
        # 生成背景
        backgrounds = {
            "价格敏感型": f"上班族，注重预算，经常在{main_platform}上寻找优惠",
            "品质追求型": f"追求生活质量，优先考虑{main_platform}的品牌旗舰店",
            "冲动消费型": f"喜欢看直播购物，容易被{main_platform}种草",
            "口碑依赖型": f"相信KOL推荐，经常在{main_platform}刷评测",
            "品牌忠诚型": f"某品牌忠实粉丝，主要在{main_platform}购买",
            "理性分析型": f"购物前必做功课，会在{main_platform}对比参数",
            "学生党": f"大学生，预算有限，经常逛{main_platform}找优惠",
            "白领精英": f"职场人士，时间宝贵，偏好{main_platform}的配送服务",
        }
        
        # 生成观点
        opinions = self._generate_product_opinions(product, consumer_type, type_info)
        
        if self.llm:
            prompt = f"""为电商消费者生成更详细的人设信息。

基础信息：
- 姓名：{name}
- 消费者类型：{consumer_type}
- 特点：{type_info['persona']}
- 常购平台：{main_platform}
- 购买行为：{', '.join(type_info['shopping_behavior'])}
- 关注点：{', '.join(type_info['review_focus'])}

分析商品：{product}

请生成：
1. 更详细的背景故事（1-2句话）
2. 对{product}的具体购买动机和预期
3. 可能关心的产品细节

只返回JSON：
{{
    "background": "背景故事",
    "motivation": "购买动机",
    "concerns": ["关注点1", "关注点2"]
}}"""
            
            try:
                import re
                import asyncio
                loop = asyncio.get_event_loop()
                response = loop.run_until_complete(
                    self.llm.chat([{"role": "user", "content": prompt}])
                )
                content = response.content if hasattr(response, 'content') else str(response)
                
                json_match = re.search(r'\{[\s\S]*\}', content)
                if json_match:
                    import json
                    data = json.loads(json_match.group())
                    background = backgrounds.get(consumer_type, f"普通消费者，{main_platform}用户")
                    background = data.get("background", background)
                    motivation = data.get("motivation", "")
                    concerns = data.get("concerns", [])
                else:
                    background = backgrounds.get(consumer_type, f"普通消费者")
                    motivation = f"需要{product}"
                    concerns = type_info["review_focus"]
            except:
                background = backgrounds.get(consumer_type, f"普通消费者")
                motivation = f"需要{product}"
                concerns = type_info["review_focus"]
        else:
            background = backgrounds.get(consumer_type, f"普通消费者")
            motivation = f"需要{product}"
            concerns = type_info["review_focus"]
        
        return AgentProfile(
            name=name,
            persona=type_info["persona"],
            background=background,
            expertise=type_info["review_focus"],
            opinions={product: motivation},
            behavior_patterns=type_info["shopping_behavior"],
        )

    def _generate_product_opinions(
        self,
        product: str,
        consumer_type: str,
        type_info: dict,
    ) -> dict[str, str]:
        """生成对产品的观点"""
        opinions_map = {
            "价格敏感型": f"关注{product}的价格是否优惠，性价比如何",
            "品质追求型": f"关心{product}的质量和品牌，是否正品",
            "冲动消费型": f"被{product}的颜值和主播推荐吸引",
            "口碑依赖型": f"看{product}的用户评价和KOL推荐",
            "品牌忠诚型": f"优先选择{product}的知名品牌",
            "理性分析型": f"会仔细研究{product}的参数和评测",
            "学生党": f"想要{product}性价比高的款式",
            "白领精英": f"需要{product}品质好的，省时省心",
        }
        return {product: opinions_map.get(consumer_type, f"考虑购买{product}")}


async def generate_ecommerce_consumers(
    product: str,
    num_profiles: int = 20,
    platform_weights: dict[str, float] = None,
    llm_client=None,
) -> list[AgentProfile]:
    """
    便捷函数：生成电商消费者人设。
    """
    generator = EcommerceProfileGenerator(llm_client)
    return await generator.generate_ecommerce_profiles(product, num_profiles, platform_weights)


class BehaviorSimulator:
    """
    智能体行为模拟器。

    基于人设和当前环境，模拟智能体的：
    1. 发言/评论内容
    2. 决策倾向
    3. 交互行为
    """

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self._llm = llm_client

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def simulate_interaction(
        self,
        profile: AgentProfile,
        context: str,
        interaction_type: str = "comment",
    ) -> str:
        """
        模拟智能体在给定上下文中的行为。

        Args:
            profile: 智能体人设
            context: 当前话题/事件上下文
            interaction_type: 交互类型 (comment/opinion/reaction)

        Returns:
            生成的响应内容
        """
        if not self.llm:
            return self._template_response(profile, context, interaction_type)

        prompt = f"""你扮演一个人物角色，根据给定的人设和上下文，生成他的发言/评论。

人设信息：
- 姓名：{profile.name}
- 性格：{profile.persona}
- 背景：{profile.background}
- 专业领域：{", ".join(profile.expertise)}
- 观点倾向：{profile.opinions}
- 行为模式：{", ".join(profile.behavior_patterns)}

上下文/话题：
{context}

交互类型：{interaction_type}

要求：
1. 完全代入角色身份，用第一人称表达
2. 语言风格要符合人物设定
3. 内容要有个人特色，不要泛泛而谈
4. 长度控制在 50-200 字
5. 只返回发言内容，不要有解释"""

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            return (response.content if hasattr(response, 'content') else str(response)).strip()
        except Exception as e:
            logger.warning(f"LLM 行为模拟失败: {e}")
            return self._template_response(profile, context, interaction_type)

    def _template_response(
        self,
        profile: AgentProfile,
        context: str,
        interaction_type: str,
    ) -> str:
        """模板方式生成响应（无 LLM 时）。"""
        templates = {
            "comment": [
                f"我觉得{context[:20]}这个话题挺有意思的，说说我自己的想法...",
                f"关于{context[:15]}，我有一些看法...",
            ],
            "opinion": [
                f"从我的角度来看，{profile.persona}，所以我对{context[:10]}...",
            ],
            "reaction": [
                f"看完这个{context[:10]}，我有感而发...",
            ],
        }
        return random.choice(templates.get(interaction_type, templates["comment"]))


async def generate_agents(
    topic: str,
    num_agents: int = 5,
    llm_client: Optional[LLMClient] = None,
) -> list[dict[str, Any]]:
    """
    便捷函数：生成虚拟智能体。

    Args:
        topic: 分析主题
        num_agents: 智能体数量
        llm_client: LLM 客户端

    Returns:
        包含人设和记忆系统的智能体列表
    """
    generator = ProfileGenerator(llm_client)
    profiles = await generator.generate_profiles(topic, num_agents)

    agents = []
    for profile in profiles:
        memory = AgentMemory(agent_id=profile.id)
        agents.append({
            "profile": profile.to_dict(),
            "memory": memory.to_dict(),
        })

    return agents
