"""
本体生成服务
接口1：分析文本内容，生成适合电商分析的实体和关系类型定义

参考 MiroFish 的 OntologyGenerator 设计。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


# 本体生成的系统提示词
ONTOLOGY_SYSTEM_PROMPT = """你是一个专业的知识图谱本体设计专家。你的任务是分析给定的文本内容和分析需求，设计适合**电商领域分析**的实体类型和关系类型。

**重要：你必须输出有效的JSON格式数据，不要输出任何其他内容。**

## 核心任务背景

我们正在构建一个**电商智能分析系统**。在这个系统中：
- 每个实体都是电商领域的关键主体（品牌、产品、人物、平台等）
- 实体之间存在竞争、合作、销售等多种关系
- 我们需要分析市场趋势、消费者行为、竞争态势等

## 输出格式

请输出JSON格式，包含以下结构：

```json
{
    "entity_types": [
        {
            "name": "实体类型名称（英文，PascalCase）",
            "description": "简短描述（英文，不超过100字符）",
            "attributes": [
                {
                    "name": "属性名（英文，snake_case）",
                    "type": "text",
                    "description": "属性描述"
                }
            ],
            "examples": ["示例实体1", "示例实体2"]
        }
    ],
    "edge_types": [
        {
            "name": "关系类型名称（英文，UPPER_SNAKE_CASE）",
            "description": "简短描述（英文，不超过100字符）",
            "source_targets": [
                {"source": "源实体类型", "target": "目标实体类型"}
            ],
            "attributes": []
        }
    ],
    "analysis_summary": "对文本内容的简要分析说明（中文）"
}
```

## 设计指南

### 1. 实体类型设计

**数量要求：必须正好10个实体类型**

**层次结构要求（必须同时包含具体类型和兜底类型）**：

你的10个实体类型必须包含以下层次：

A. **兜底类型（必须包含，放在列表最后2个）**：
   - `Person`: 任何自然人个体的兜底类型。当一个人不属于其他更具体的人物类型时，归入此类。
   - `Organization`: 任何组织机构的兜底类型。当一个组织不属于其他更具体的组织类型时，归入此类。

B. **具体类型（8个，根据文本内容设计）**：
   - 针对文本中出现的主要角色，设计更具体的类型
   - 例如：如果涉及电子产品，可以有 Brand, Product, Category
   - 例如：如果涉及平台电商，可以有 Platform, Seller, Buyer

**具体类型的设计原则**：
- 从文本中识别出高频出现或关键的角色类型
- 每个具体类型应该有明确的边界，避免重叠
- description 必须清晰说明这个类型和兜底类型的区别

### 2. 关系类型设计

- 数量：6-10个
- 关系应该反映电商领域中的真实联系
- 确保关系的 source_targets 涵盖你定义的实体类型

### 3. 属性设计

- 每个实体类型1-3个关键属性
- **注意**：属性名不能使用 `name`、`uuid`、`group_id`、`created_at`、`summary`（这些是系统保留字）
- 推荐使用：`full_name`, `title`, `role`, `position`, `location`, `description` 等

## 实体类型参考

**个人类（具体）**：
- Customer: 消费者/买家
- Seller: 卖家/商家
- Influencer: 网红/KOL
- Expert: 专家/评测师
- Executive: 企业高管

**个人类（兜底）**：
- Person: 任何自然人（不属于上述具体类型时使用）

**组织类（具体）**：
- Brand: 品牌方
- Platform: 电商平台
- Retailer: 零售商
- Manufacturer: 制造商
- Media: 媒体/自媒体

**组织类（兜底）**：
- Organization: 任何组织机构（不属于上述具体类型时使用）

**产品类**：
- Product: 产品
- Category: 品类
- Category: 品类

## 关系类型参考

- COMPETES_WITH: 竞争关系
- PART_OF: 所属关系
- SELLS: 销售关系
- SUPPORTS: 支持/合作关系
- OPPOSES: 对立关系
- FOLLOWS: 跟随关系
- RATES: 评分/评价
- PROMOTES: 推广/营销
"""


class OntologyGenerator:
    """
    本体生成器
    分析文本内容，生成实体和关系类型定义
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """初始化本体生成器。"""
        self._llm = llm_client

    @property
    def llm(self) -> LLMClient:
        """获取 LLM 客户端（延迟加载）。"""
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    # 传给 LLM 的文本最大长度（5万字）
    MAX_TEXT_LENGTH_FOR_LLM = 50000

    async def generate(
        self,
        document_texts: List[str],
        analysis_requirement: str,
        additional_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        生成本体定义

        Args:
            document_texts: 文档文本列表
            analysis_requirement: 分析需求描述
            additional_context: 额外上下文

        Returns:
            本体定义（entity_types, edge_types等）
        """
        # 构建用户消息
        user_message = self._build_user_message(
            document_texts,
            analysis_requirement,
            additional_context
        )

        messages = [
            {"role": "system", "content": ONTOLOGY_SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]

        # 调用LLM
        try:
            response = await self.llm.chat(messages)
            content = response.content if hasattr(response, 'content') else str(response)

            # 解析JSON
            result = self._parse_json_response(content)
            if result:
                # 验证和后处理
                result = self._validate_and_process(result)
                return result
        except Exception as e:
            logger.error(f"本体生成失败: {e}")

        # 返回默认本体
        return self._get_default_ontology()

    def _build_user_message(
        self,
        document_texts: List[str],
        analysis_requirement: str,
        additional_context: Optional[str]
    ) -> str:
        """构建用户消息"""

        # 合并文本
        combined_text = "\n\n---\n\n".join(document_texts)
        original_length = len(combined_text)

        # 如果文本超过5万字，截断
        if len(combined_text) > self.MAX_TEXT_LENGTH_FOR_LLM:
            combined_text = combined_text[:self.MAX_TEXT_LENGTH_FOR_LLM]
            combined_text += f"\n\n...(原文共{original_length}字，已截取前{self.MAX_TEXT_LENGTH_FOR_LLM}字用于本体分析)..."

        message = f"""## 分析需求

{analysis_requirement}

## 文档内容

{combined_text}
"""

        if additional_context:
            message += f"""
## 额外说明

{additional_context}
"""

        message += """
请根据以上内容，设计适合电商分析的实体类型和关系类型。

**必须遵守的规则**：
1. 必须正好输出10个实体类型
2. 最后2个必须是兜底类型：Person（个人兜底）和 Organization（组织兜底）
3. 前8个是根据文本内容设计的具体类型
4. 所有实体类型必须是现实中可以分析的主体，不能是抽象概念
5. 属性名不能使用 name、uuid、group_id 等保留字，用 full_name、org_name 等替代
"""

        return message

    def _parse_json_response(self, content: str) -> Optional[Dict[str, Any]]:
        """解析JSON响应"""
        import re
        # 尝试提取JSON
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        return None

    def _validate_and_process(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """验证和后处理结果"""

        # 确保必要字段存在
        if "entity_types" not in result:
            result["entity_types"] = []
        if "edge_types" not in result:
            result["edge_types"] = []
        if "analysis_summary" not in result:
            result["analysis_summary"] = ""

        # 验证实体类型
        for entity in result.get("entity_types", []):
            if "attributes" not in entity:
                entity["attributes"] = []
            if "examples" not in entity:
                entity["examples"] = []
            # 确保description不超过100字符
            if len(entity.get("description", "")) > 100:
                entity["description"] = entity["description"][:97] + "..."

        # 验证关系类型
        for edge in result.get("edge_types", []):
            if "source_targets" not in edge:
                edge["source_targets"] = []
            if "attributes" not in edge:
                edge["attributes"] = []
            if len(edge.get("description", "")) > 100:
                edge["description"] = edge["description"][:97] + "..."

        # 限制实体类型和边类型数量
        MAX_ENTITY_TYPES = 10
        MAX_EDGE_TYPES = 10

        # 兜底类型定义
        person_fallback = {
            "name": "Person",
            "description": "Any individual person not fitting other specific person types.",
            "attributes": [
                {"name": "full_name", "type": "text", "description": "Full name of the person"},
                {"name": "role", "type": "text", "description": "Role or occupation"}
            ],
            "examples": ["customer", "shopper", "netizen"]
        }

        organization_fallback = {
            "name": "Organization",
            "description": "Any organization not fitting other specific organization types.",
            "attributes": [
                {"name": "org_name", "type": "text", "description": "Name of the organization"},
                {"name": "org_type", "type": "text", "description": "Type of organization"}
            ],
            "examples": ["small business", "community group"]
        }

        # 检查是否已有兜底类型
        entity_names = {e["name"] for e in result.get("entity_types", [])}
        has_person = "Person" in entity_names
        has_organization = "Organization" in entity_names

        # 需要添加的兜底类型
        fallbacks_to_add = []
        if not has_person:
            fallbacks_to_add.append(person_fallback)
        if not has_organization:
            fallbacks_to_add.append(organization_fallback)

        if fallbacks_to_add:
            current_count = len(result.get("entity_types", []))
            needed_slots = len(fallbacks_to_add)

            # 如果添加后会超过 10 个，需要移除一些现有类型
            if current_count + needed_slots > MAX_ENTITY_TYPES:
                to_remove = current_count + needed_slots - MAX_ENTITY_TYPES
                result["entity_types"] = result["entity_types"][:-to_remove]

            # 添加兜底类型
            result["entity_types"].extend(fallbacks_to_add)

        # 最终确保不超过限制
        if len(result.get("entity_types", [])) > MAX_ENTITY_TYPES:
            result["entity_types"] = result["entity_types"][:MAX_ENTITY_TYPES]

        if len(result.get("edge_types", [])) > MAX_EDGE_TYPES:
            result["edge_types"] = result["edge_types"][:MAX_EDGE_TYPES]

        return result

    def _get_default_ontology(self) -> Dict[str, Any]:
        """获取默认本体定义"""
        return {
            "entity_types": [
                {
                    "name": "Brand",
                    "description": "Brand entity in e-commerce market.",
                    "attributes": [
                        {"name": "brand_name", "type": "text", "description": "Name of the brand"},
                        {"name": "category", "type": "text", "description": "Product category"}
                    ],
                    "examples": ["华为", "苹果", "小米"]
                },
                {
                    "name": "Product",
                    "description": "Product or goods being analyzed.",
                    "attributes": [
                        {"name": "product_name", "type": "text", "description": "Product name"},
                        {"name": "price_range", "type": "text", "description": "Price range"}
                    ],
                    "examples": ["手机", "电脑", "耳机"]
                },
                {
                    "name": "Platform",
                    "description": "E-commerce platform.",
                    "attributes": [
                        {"name": "platform_name", "type": "text", "description": "Platform name"},
                        {"name": "market_share", "type": "text", "description": "Market share"}
                    ],
                    "examples": ["天猫", "京东", "拼多多"]
                },
                {
                    "name": "Seller",
                    "description": "Seller or merchant on platform.",
                    "attributes": [
                        {"name": "seller_name", "type": "text", "description": "Seller name"},
                        {"name": "rating", "type": "text", "description": "Seller rating"}
                    ],
                    "examples": ["官方旗舰店", "专卖店"]
                },
                {
                    "name": "Customer",
                    "description": "Consumer or buyer.",
                    "attributes": [
                        {"name": "segment", "type": "text", "description": "Customer segment"},
                        {"name": "preference", "type": "text", "description": "Purchase preference"}
                    ],
                    "examples": ["年轻用户", "高端消费者"]
                },
                {
                    "name": "Influencer",
                    "description": "Key opinion leader or influencer.",
                    "attributes": [
                        {"name": "follower_count", "type": "text", "description": "Number of followers"},
                        {"name": "category", "type": "text", "description": "Content category"}
                    ],
                    "examples": ["数码博主", "带货主播"]
                },
                {
                    "name": "Category",
                    "description": "Product category or classification.",
                    "attributes": [
                        {"name": "category_name", "type": "text", "description": "Category name"},
                        {"name": "parent_category", "type": "text", "description": "Parent category"}
                    ],
                    "examples": ["电子产品", "服装鞋帽"]
                },
                {
                    "name": "Trend",
                    "description": "Market trend or pattern.",
                    "attributes": [
                        {"name": "trend_name", "type": "text", "description": "Trend name"},
                        {"name": "direction", "type": "text", "description": "Trend direction"}
                    ],
                    "examples": ["智能化", "健康化"]
                },
                {
                    "name": "Person",
                    "description": "Any individual person not fitting other specific person types.",
                    "attributes": [
                        {"name": "full_name", "type": "text", "description": "Full name of the person"},
                        {"name": "role", "type": "text", "description": "Role or occupation"}
                    ],
                    "examples": ["普通用户", "网友"]
                },
                {
                    "name": "Organization",
                    "description": "Any organization not fitting other specific organization types.",
                    "attributes": [
                        {"name": "org_name", "type": "text", "description": "Name of the organization"},
                        {"name": "org_type", "type": "text", "description": "Type of organization"}
                    ],
                    "examples": ["小型企业", "社区团体"]
                }
            ],
            "edge_types": [
                {
                    "name": "COMPETES_WITH",
                    "description": "Competition relationship between entities.",
                    "source_targets": [
                        {"source": "Brand", "target": "Brand"},
                        {"source": "Platform", "target": "Platform"}
                    ],
                    "attributes": []
                },
                {
                    "name": "SELLS",
                    "description": "Seller sells product on platform.",
                    "source_targets": [
                        {"source": "Seller", "target": "Product"},
                        {"source": "Brand", "target": "Product"}
                    ],
                    "attributes": []
                },
                {
                    "name": "SUPPORTS",
                    "description": "Support or cooperation relationship.",
                    "source_targets": [
                        {"source": "Influencer", "target": "Brand"},
                        {"source": "Platform", "target": "Seller"}
                    ],
                    "attributes": []
                },
                {
                    "name": "PROMOTES",
                    "description": "Promotion or marketing relationship.",
                    "source_targets": [
                        {"source": "Influencer", "target": "Product"},
                        {"source": "Brand", "target": "Trend"}
                    ],
                    "attributes": []
                },
                {
                    "name": "RATES",
                    "description": "Rating or review relationship.",
                    "source_targets": [
                        {"source": "Customer", "target": "Product"},
                        {"source": "Customer", "target": "Seller"}
                    ],
                    "attributes": []
                },
                {
                    "name": "FOLLOWS",
                    "description": "Following trend relationship.",
                    "source_targets": [
                        {"source": "Brand", "target": "Trend"},
                        {"source": "Customer", "target": "Trend"}
                    ],
                    "attributes": []
                },
                {
                    "name": "PART_OF",
                    "description": "Category belonging relationship.",
                    "source_targets": [
                        {"source": "Product", "target": "Category"},
                        {"source": "Brand", "target": "Organization"}
                    ],
                    "attributes": []
                }
            ],
            "analysis_summary": "电商领域分析默认本体定义"
        }


async def generate_ontology(
    document_texts: List[str],
    analysis_requirement: str,
    additional_context: Optional[str] = None,
    llm_client: Optional[LLMClient] = None,
) -> Dict[str, Any]:
    """
    便捷函数：生成本体定义。

    Args:
        document_texts: 文档文本列表
        analysis_requirement: 分析需求描述
        additional_context: 额外上下文
        llm_client: LLM 客户端（可选）

    Returns:
        本体定义
    """
    generator = OntologyGenerator(llm_client)
    return await generator.generate(document_texts, analysis_requirement, additional_context)
