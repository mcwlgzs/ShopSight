"""规则式实体抽取 + LLM 增强（GraphRAG-lite）。

从文本 chunk 中抽取：
- 品牌（Brand）
- 品类（Category）
- 价格（Price）
- 渠道/平台（Channel）

增强功能：
- LLM + Few-shot 抽取（识别新品牌/长尾实体）
- 规则 + LLM 结果合并
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# 已知电商平台/渠道
_CHANNELS = [
    "天猫", "淘宝", "京东", "拼多多", "抖音电商", "抖音", "快手",
    "小红书", "唯品会", "苏宁", "得物", "亚马逊", "Amazon",
    "Shopee", "Lazada", "速卖通", "1688",
]
_CHANNEL_RE = re.compile("|".join(re.escape(c) for c in _CHANNELS))

# 价格模式
_PRICE_RE = re.compile(
    r"(?:¥|￥|RMB|CNY)?\s*(\d[\d,]*(?:\.\d{1,2})?)\s*(?:元|块|¥)?|"
    r"(\d[\d,]*(?:\.\d{1,2})?)\s*(?:元|块)"
)
_PRICE_RANGE_RE = re.compile(
    r"(\d[\d,]*)\s*[-~～至到]\s*(\d[\d,]*)\s*(?:元|块|¥)?"
)

# 品类关键词（高频电商品类，可持续补充）
_CATEGORIES = [
    "手机", "电脑", "笔记本", "平板", "耳机", "音箱", "手表", "手环",
    "冰箱", "洗衣机", "空调", "电视", "微波炉", "烤箱", "咖啡机",
    "扫地机器人", "吸尘器", "空气净化器", "加湿器", "电动牙刷",
    "护肤品", "面膜", "精华", "防晒", "口红", "粉底",
    "奶粉", "纸尿裤", "推车", "安全座椅",
    "零食", "坚果", "咖啡", "茶叶", "酸奶", "保健品",
    "运动鞋", "跑步鞋", "瑜伽垫", "筋膜枪", "蛋白粉",
    "保温杯", "水杯", "背包", "行李箱", "充电宝",
    "家用投影仪", "投影仪", "显示器", "键盘", "鼠标",
]
_CATEGORY_RE = re.compile("|".join(re.escape(c) for c in _CATEGORIES))

# 品牌名模式：2-6 个中文字 + "牌" / 英文 Brand-like token
_BRAND_HINT_RE = re.compile(
    r"(?:品牌|厂商|厂家|旗下)\s*[:：]?\s*([^\s,，、]{2,10})|"
    r"(?:^|\s)([A-Z][a-zA-Z]{1,15}(?:\s[A-Z][a-zA-Z]{1,15})?)(?:\s|$)"
)

# 常见高频品牌白名单（减少误识别）
_KNOWN_BRANDS = {
    "华为", "小米", "OPPO", "vivo", "苹果", "Apple", "Samsung", "三星",
    "联想", "戴尔", "惠普", "ThinkPad", "荣耀", "一加", "realme",
    "海尔", "美的", "格力", "TCL", "海信", "创维", "飞利浦", "Philips",
    "欧莱雅", "兰蔻", "雅诗兰黛", "SK-II", "资生堂",
    "Nike", "Adidas", "安踏", "李宁", "New Balance",
    "悦声科技", "极简生活", "臻品坊", "快选优品", "潮玩派", "云智家",
}
_KNOWN_BRAND_RE = re.compile("|".join(re.escape(b) for b in _KNOWN_BRANDS))


@dataclass
class Entity:
    """抽取到的实体。"""
    label: str      # Brand / Category / Channel / Price
    value: str
    span: tuple[int, int] = (0, 0)


@dataclass
class ExtractResult:
    """单条 chunk 的抽取结果。"""
    chunk_id: str
    entities: list[Entity] = field(default_factory=list)

    @property
    def brands(self) -> list[str]:
        return list({e.value for e in self.entities if e.label == "Brand"})

    @property
    def categories(self) -> list[str]:
        return list({e.value for e in self.entities if e.label == "Category"})

    @property
    def channels(self) -> list[str]:
        return list({e.value for e in self.entities if e.label == "Channel"})

    @property
    def prices(self) -> list[str]:
        return list({e.value for e in self.entities if e.label == "Price"})


def extract_entities(text: str, chunk_id: str = "") -> ExtractResult:
    """从文本中抽取品牌、品类、渠道、价格实体。"""
    result = ExtractResult(chunk_id=chunk_id)

    for m in _KNOWN_BRAND_RE.finditer(text):
        result.entities.append(Entity(label="Brand", value=m.group(), span=m.span()))

    for m in _BRAND_HINT_RE.finditer(text):
        val = (m.group(1) or m.group(2) or "").strip()
        if val and val not in _KNOWN_BRANDS and len(val) >= 2:
            result.entities.append(Entity(label="Brand", value=val, span=m.span()))

    for m in _CATEGORY_RE.finditer(text):
        result.entities.append(Entity(label="Category", value=m.group(), span=m.span()))

    for m in _CHANNEL_RE.finditer(text):
        result.entities.append(Entity(label="Channel", value=m.group(), span=m.span()))

    for m in _PRICE_RANGE_RE.finditer(text):
        low, high = m.group(1).replace(",", ""), m.group(2).replace(",", "")
        result.entities.append(Entity(label="Price", value=f"{low}-{high}元", span=m.span()))

    for m in _PRICE_RE.finditer(text):
        val = (m.group(1) or m.group(2) or "").replace(",", "")
        if val:
            result.entities.append(Entity(label="Price", value=f"{val}元", span=m.span()))

    return result


def batch_extract(chunks: list[dict[str, str]]) -> list[ExtractResult]:
    """批量抽取：chunks 格式为 [{"id": ..., "text": ...}, ...]。"""
    return [extract_entities(c.get("text", ""), chunk_id=c.get("id", "")) for c in chunks]


def build_graph_triples(extractions: list[ExtractResult]) -> list[dict[str, Any]]:
    """将抽取结果转为图谱三元组，用于写入 Neo4j。

    生成两类关系：
    - (Entity)-[:MENTIONED_IN]->(Chunk)   实体出现在某 chunk
    - (Entity)-[:CO_OCCUR]->(Entity)       同一 chunk 中的实体共现
    """
    triples: list[dict[str, Any]] = []

    for ext in extractions:
        if not ext.chunk_id or not ext.entities:
            continue
        unique_vals = {(e.label, e.value) for e in ext.entities}

        for label, value in unique_vals:
            triples.append({
                "type": "MENTIONED_IN",
                "from_label": label,
                "from_value": value,
                "to_label": "Chunk",
                "to_value": ext.chunk_id,
            })

        vals = list(unique_vals)
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                triples.append({
                    "type": "CO_OCCUR",
                    "from_label": vals[i][0],
                    "from_value": vals[i][1],
                    "to_label": vals[j][0],
                    "to_value": vals[j][1],
                })

    return triples


# =============================================================================
# LLM 增强实体抽取
# =============================================================================

# Few-shot 示例
_LLM_EXTRACT_EXAMPLES = """
示例1:
文本: "iPhone 15 Pro 在天猫旗舰店售价 7999 元，月销量超过 10 万"
输出: {"brands": ["iPhone", "Apple"], "categories": ["手机"], "channels": ["天猫"], "prices": ["7999元"]}

示例2:
文本: "小米 13 Ultra 采用骁龙 8 Gen 2 处理器，京东有售，价格 5999 元起"
输出: {"brands": ["小米", "高通", "骁龙"], "categories": ["手机", "处理器"], "channels": ["京东"], "prices": ["5999元"]}

示例3:
文本: "华为 Mate 60 Pro+ 在抖音直播间热销，256GB 版本 8999 元"
输出: {"brands": ["华为"], "categories": ["手机"], "channels": ["抖音"], "prices": ["8999元", "256GB"]}
"""


async def extract_with_llm(texts: list[str]) -> dict:
    """使用 LLM 进行 Few-shot 实体抽取。

    Args:
        texts: 文本列表

    Returns:
        抽取结果 {"brands": [], "categories": [], "channels": [], "prices": []}
    """
    from app.config import get_settings
    from app.llm.client import LLMClient

    settings = get_settings()
    if settings.demo_mode:
        logger.debug("Demo 模式跳过 LLM 实体抽取")
        return {}

    # 构建 prompt
    text_list = "\n".join(f"- {t[:200]}" for t in texts[:10])
    prompt = f"""{_LLM_EXTRACT_EXAMPLES}

请从以下电商文本中抽取实体（品牌、品类、渠道、价格）：
{text_list}

输出 JSON 格式（只输出 JSON，不要其他内容）："""

    try:
        llm = LLMClient(settings.llm_api_key, settings.llm_base_url, settings.llm_model)
        response = await llm.chat([
            {"role": "system", "content": "你是一个电商实体抽取专家。请从文本中抽取品牌、品类、渠道、价格等实体。"},
            {"role": "user", "content": prompt}
        ])

        # 解析 JSON
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            result = json.loads(json_match.group())
            logger.info("LLM 实体抽取完成: %s", result)
            return result
    except Exception as e:
        logger.warning("LLM 实体抽取失败: %s", e)

    return {}


def merge_entities(rule_result: ExtractResult, llm_result: dict) -> ExtractResult:
    """合并规则抽取和 LLM 抽取的结果。

    Args:
        rule_result: 规则抽取结果
        llm_result: LLM 抽取结果

    Returns:
        合并后的结果
    """
    existing = {(e.label, e.value) for e in rule_result.entities}

    # 添加 LLM 抽取的品牌
    for brand in llm_result.get("brands", []):
        if ("Brand", brand) not in existing:
            rule_result.entities.append(Entity(label="Brand", value=brand))
            existing.add(("Brand", brand))

    # 添加 LLM 抽取的品类
    for cat in llm_result.get("categories", []):
        if ("Category", cat) not in existing:
            rule_result.entities.append(Entity(label="Category", value=cat))
            existing.add(("Category", cat))

    # 添加 LLM 抽取的渠道
    for ch in llm_result.get("channels", []):
        if ("Channel", ch) not in existing:
            rule_result.entities.append(Entity(label="Channel", value=ch))
            existing.add(("Channel", ch))

    # 添加 LLM 抽取的价格
    for price in llm_result.get("prices", []):
        if ("Price", price) not in existing:
            rule_result.entities.append(Entity(label="Price", value=price))

    return rule_result


async def batch_extract_with_llm(chunks: list[dict[str, str]], use_llm: bool = True) -> list[ExtractResult]:
    """批量实体抽取，支持 LLM 增强。

    Args:
        chunks: [{"id": ..., "text": ...}, ...]
        use_llm: 是否使用 LLM 增强

    Returns:
        ExtractResult 列表
    """
    # 先用规则抽取
    results = batch_extract(chunks)

    if not use_llm:
        return results

    # LLM 增强：识别规则遗漏的实体
    try:
        texts = [c.get("text", "") for c in chunks]
        llm_result = await extract_with_llm(texts)

        if llm_result:
            # 合并到第一个 chunk（简化处理）
            if results:
                results[0] = merge_entities(results[0], llm_result)
    except Exception as e:
        logger.warning("LLM 增强失败，使用规则结果: %s", e)

    return results
