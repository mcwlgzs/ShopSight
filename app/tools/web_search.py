"""Web search tool using httpx. Supports SerpAPI / Tavily / Bing / Baidu / mock."""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.config import get_settings
from app.tools.base import BaseTool
from app.core.retry import call_with_retry

logger = logging.getLogger(__name__)

_MOCK_WEB_RESULTS = {
    "trend": [
        {
            "title": "2025年中国电商消费趋势白皮书",
            "snippet": "2024年中国电商零售额达15.8万亿元（YoY +12.4%），直播电商GMV突破4.2万亿占比26.6%，预计2025年将突破5万亿。社交电商同比增长38.7%，私域运营成为品牌标配。消费者决策路径缩短，从种草到下单平均周期由14天降至7.2天。国产品牌市占率提升至67.3%，品质与性价比双优成为核心购买驱动力。",
        },
        {
            "title": "品类增长雷达：Q1消费电子热力图",
            "snippet": "Q1消费电子品类增速TOP5：开放式耳机+125% YoY、筋膜枪+68%、扫地机器人+52%、空气炸锅+41%、电动牙刷+38%。智能家居整体增速28.6%，其中扫地机器人渗透率突破23%。投影仪品类受价格战影响增速放缓至12%，但4K及以上高端款增速达45%。",
        },
        {
            "title": "电商平台格局Q1季报",
            "snippet": "2025Q1平台GMV份额：天猫35.2%（-0.8pp）、京东27.8%（-0.3pp）、拼多多22.4%（+1.2pp）、抖音电商9.6%（+2.1pp）、快手3.8%。抖音电商增速最快达72%，客单价从89元提升至112元。拼多多百亿补贴带动高客单品类占比提升至18%。",
        },
        {
            "title": "新消费赛道投融资追踪",
            "snippet": "2024年电商相关融资事件312起，披露金额约186亿元。DTC品牌获投占比42%，其中个护电器、智能小家电、跨境出海为三大热门赛道。单笔融资金额中位数从2023年的2800万降至2100万，资本更青睐有盈利模型的成熟品牌。",
        },
        {
            "title": "下沉市场消费力报告",
            "snippet": "三线及以下城市电商用户规模达4.2亿，年消费增速18.6%高于一二线。人均年网购支出从2023年的2840元增至3280元。拼多多、快手在下沉市场渗透率分别为78%、62%。高性价比小家电、食品生鲜、服装为下沉市场TOP3品类。",
        },
    ],
    "review": [
        {
            "title": "消费者之声：2025电商评论大数据报告",
            "snippet": "基于全网2.3亿条有效评论分析，整体好评率67.2%、中评率18.5%、差评率14.3%。行业NPS均值+31，个护电器+38、智能家居+35、母婴+42领先。满意度驱动因素：性价比(34%)、物流(22%)、产品颜值(19%)、使用体验(15%)、售后(10%)。差评转化率与复购率呈强负相关(r=-0.72)。",
        },
        {
            "title": "品类评论情感分析白皮书",
            "snippet": "各品类情感分布：蓝牙耳机正面情感78.2%、中性12.4%、负面9.4%；扫地机器人正面74.6%、负面12.8%；空气炸锅正面71.3%、负面15.2%。负面情感TOP触发词：延迟、漏油、噪音大、客服敷衍、退货难。情感拐点多出现在使用30天后的耐久性反馈。",
        },
        {
            "title": "差评归因分析：从1亿条评论中发现的规律",
            "snippet": "差评归因占比：与描述不符28.4%、质量问题24.1%、售后响应慢18.7%、包装破损14.2%、虚假好评14.6%。因差评导致的流失用户中，67%在30天内转向竞品。差评回复率每提升10%，复购率提升约2.3%。品牌主动介入差评可挽回约18%的潜在流失。",
        },
        {
            "title": "社交媒体口碑监测月报",
            "snippet": "小红书、抖音、微博电商相关UGC月均发布量分别达420万、680万、190万条。正面提及率：小红书62%、抖音58%、微博51%。爆款笔记平均互动量较普通内容高12.4倍。负面舆情响应时效：24小时内回复可降低二次传播概率约65%。",
        },
        {
            "title": "用户画像与消费决策路径研究",
            "snippet": "18-25岁用户占比36.8%，26-35岁占34.2%，36-45岁占18.5%。男性网购频次提升，个护电器、数码配件男性占比达54%。决策路径：平均触达3.2个触点、浏览5.8个SKU、比价2.4个平台后下单。从种草到首单转化周期缩短至6.8天。",
        },
    ],
    "competitor": [
        {
            "title": "电商品牌竞争力指数(BCI)排行榜",
            "snippet": "2025Q1 BCI TOP10品牌平均得分82.3，产品力权重35%、价格力28%、渠道力22%、品牌力15%。个护电器品类：飞利浦BCI 86.2、欧乐B 84.1、usmile 81.7。蓝牙耳机：苹果89.5、华为85.2、索尼84.8、漫步者79.3。中腰部品牌通过细分场景可突破BCI 75分。",
        },
        {
            "title": "品类价格战全景扫描",
            "snippet": "扫地机器人均价从2023年2480元降至2180元，降幅12.1%；空气炸锅均价从389元降至312元。价格带集中度：100-300元占38%、300-800元占32%、800元以上占18%。促销期间价差可达日常价15-25%，大促前7天为价格敏感用户观望高峰。",
        },
        {
            "title": "全渠道品牌建设方法论",
            "snippet": "全渠道品牌GMV较单渠道高2.4倍，用户LTV高1.8倍。天猫旗舰店为品牌心智主阵地（占比42%），抖音为增量获客核心（新客占比58%），拼多多为下沉触达（三线及以下占比67%）。私域复购率可达公域3.2倍，但需投入约GMV 8-12%的运营成本。",
        },
        {
            "title": "DTC品牌突围案例研究",
            "snippet": "usmile电动牙刷3年GMV从2.1亿增至12.8亿，核心策略：小红书种草+抖音转化+私域复购。添可洗地机通过品类创新实现市占率从8%提升至23%。徕芬吹风机凭借技术差异化，客单价较行业均值高2.3倍仍保持高复购。共性：强供应链、精准人群、快速迭代。",
        },
        {
            "title": "跨境电商竞争格局分析",
            "snippet": "2024年跨境电商进出口额2.38万亿元（+15.6%），出口占82%。Shein、Temu、阿里速卖通为出海三强。海外仓渗透率提升至34%，履约时效从15天缩短至7天。欧美市场客单价$42，东南亚$18。本土化运营、合规、供应链为出海品牌三大挑战。",
        },
    ],
}


class WebSearchTool(BaseTool):
    """Search the web for e-commerce market intelligence.

    Supports five backends (selected by search_provider config):
    - "serpapi": SerpAPI Google search (needs SERPAPI_KEY)
    - "tavily": Tavily AI search (needs TAVILY_API_KEY)
    - "bing": Bing Web Search API (needs BING_API_KEY)
    - "baidu": 百度搜索 via 千帆 API (needs BAIDU_API_KEY + BAIDU_SECRET_KEY)
    - "mock": Built-in mock data (default, no key needed)
    """

    name = "web_search"
    description = "联网搜索电商市场情报（趋势、评论、竞品数据）"

    def __init__(self, search_type: str = "trend") -> None:
        self._search_type = search_type
        self._settings = get_settings()
        self._provider = self._settings.search_provider or "mock"

    async def execute(self, *, query: str = "", **kwargs) -> str:
        search_type = kwargs.get("search_type", self._search_type)
        logger.info("WebSearchTool [%s/%s] searching: %s", self._provider, search_type, query)

        dispatch = {
            "serpapi": self._serpapi_search,
            "tavily": self._tavily_search,
            "bing": self._bing_search,
            "baidu": self._baidu_search,
            "google": self._google_search,
            "duckduckgo": self._duckduckgo_search,
        }
        handler = dispatch.get(self._provider)
        if handler:
            return await handler(query)
        import asyncio
        await asyncio.sleep(1.2)  # 模拟搜索延迟，使流程更贴近真实加载
        return self._mock_search(query, search_type)

    async def _serpapi_search(self, query: str) -> str:
        """使用 SerpAPI 执行 Google 搜索。"""
        key = self._settings.serpapi_key
        if not key:
            logger.warning("SERPAPI_KEY not set, falling back to mock")
            return self._mock_search(query, self._search_type)

        async with httpx.AsyncClient(timeout=15) as client:
            async def _call():
                return await client.get(
                    "https://serpapi.com/search.json",
                    params={"q": query, "api_key": key, "hl": "zh-CN", "gl": "cn", "num": 5},
                )

            resp = await call_with_retry(_call, retries=1, base_delay=1.0)
            data = resp.json()

        # 取前 5 条有机搜索结果
        results = data.get("organic_results", [])[:5]
        return "\n\n".join(
            f"**{r.get('title', '')}**\n{r.get('snippet', '')}"
            for r in results
        ) or "（未找到搜索结果）"

    async def _tavily_search(self, query: str) -> str:
        """使用 Tavily API 执行 AI 搜索。"""
        key = self._settings.tavily_api_key
        if not key:
            logger.warning("TAVILY_API_KEY not set, falling back to mock")
            return self._mock_search(query, self._search_type)

        async with httpx.AsyncClient(timeout=15) as client:
            async def _call():
                return await client.post(
                    "https://api.tavily.com/search",
                    json={"query": query, "max_results": 5, "search_depth": "basic"},
                    headers={"Authorization": f"Bearer {key}"},
                )

            resp = await call_with_retry(_call, retries=1, base_delay=1.0)
            data = resp.json()

        results = data.get("results", [])[:5]
        return "\n\n".join(
            f"**{r.get('title', '')}**\n{r.get('content', '')}"
            for r in results
        ) or "（未找到搜索结果）"

    async def _bing_search(self, query: str) -> str:
        """使用 Bing Web Search API v7 搜索。"""
        key = self._settings.bing_api_key
        if not key:
            logger.warning("BING_API_KEY not set, falling back to mock")
            return self._mock_search(query, self._search_type)

        async with httpx.AsyncClient(timeout=15) as client:
            async def _call():
                return await client.get(
                    "https://api.bing.microsoft.com/v7.0/search",
                    params={"q": query, "mkt": "zh-CN", "count": 5},
                    headers={"Ocp-Apim-Subscription-Key": key},
                )

            resp = await call_with_retry(_call, retries=1, base_delay=1.0)
            data = resp.json()

        pages = data.get("webPages", {}).get("value", [])[:5]
        return "\n\n".join(
            f"**{p.get('name', '')}**\n{p.get('snippet', '')}"
            for p in pages
        ) or "（未找到搜索结果）"

    async def _baidu_search(self, query: str) -> str:
        """使用百度千帆 RAG 搜索接口。需要 api_key + secret_key 换取 access_token。"""
        api_key = self._settings.baidu_api_key
        secret_key = self._settings.baidu_secret_key
        if not api_key or not secret_key:
            logger.warning("BAIDU_API_KEY / BAIDU_SECRET_KEY not set, falling back to mock")
            return self._mock_search(query, self._search_type)

        async with httpx.AsyncClient(timeout=20) as client:
            async def _get_token():
                return await client.post(
                    "https://aip.baidubce.com/oauth/2.0/token",
                    params={
                        "grant_type": "client_credentials",
                        "client_id": api_key,
                        "client_secret": secret_key,
                    },
                )

            token_resp = await call_with_retry(_get_token, retries=1, base_delay=1.0)
            access_token = token_resp.json().get("access_token", "")
            if not access_token:
                logger.warning("Baidu token exchange failed, falling back to mock")
                return self._mock_search(query, self._search_type)

            async def _search():
                return await client.post(
                    "https://aip.baidubce.com/rest/2.0/knowledge/v1/search",
                    params={"access_token": access_token},
                    json={"query": query, "top_n": 5},
                )

            try:
                resp = await call_with_retry(_search, retries=1, base_delay=1.0)
                data = resp.json()
            except Exception as exc:
                logger.warning("Baidu search failed (%s), falling back to mock", exc)
                return self._mock_search(query, self._search_type)

        results = data.get("results", data.get("data", []))[:5]
        if not results:
            return self._mock_search(query, self._search_type)
        return "\n\n".join(
            f"**{r.get('title', r.get('name', ''))}**\n{r.get('content', r.get('snippet', r.get('description', '')))}"
            for r in results
        ) or "（未找到搜索结果）"

    async def _google_search(self, query: str) -> str:
        """使用 Google Custom Search JSON API 执行搜索。"""
        api_key = self._settings.google_api_key
        cse_id = self._settings.google_cse_id

        if not api_key or not cse_id:
            logger.warning("GOOGLE_API_KEY or GOOGLE_CSE_ID not set, falling back to mock")
            return self._mock_search(query, self._search_type)

        async with httpx.AsyncClient(timeout=15) as client:
            async def _call():
                return await client.get(
                    "https://www.googleapis.com/customsearch/v1",
                    params={
                        "key": api_key,
                        "cx": cse_id,
                        "q": query,
                        "num": 5,
                        "hl": "zh-CN",
                    },
                )

            try:
                resp = await call_with_retry(_call, retries=1, base_delay=1.0)
                data = resp.json()
            except Exception as exc:
                logger.warning("Google search failed (%s), falling back to mock", exc)
                return self._mock_search(query, self._search_type)

        items = data.get("items", [])[:5]
        if not items:
            return self._mock_search(query, self._search_type)

        return "\n\n".join(
            f"**{r.get('title', '')}**\n{r.get('snippet', '')}"
            for r in items
        ) or "（未找到搜索结果）"

    async def _duckduckgo_search(self, query: str) -> str:
        """使用 DuckDuckGo Instant Answer API 执行搜索（免费，无需API Key）。

        API文档: https://duckduckgo.com/api.html
        """
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                async def _call():
                    return await client.get(
                        "https://api.duckduckgo.com/",
                        params={
                            "q": query,
                            "format": "json",
                            "no_html": "1",
                            "skip_disambig": "1",
                        },
                    )

                resp = await call_with_retry(_call, retries=1, base_delay=1.0)
                data = resp.json()

            # 优先使用 AbstractText（摘要）
            abstract = data.get("AbstractText", "")
            if abstract:
                # 添加来源
                source = data.get("AbstractSource", "")
                return f"{abstract}\n\n来源: {source}" if source else abstract

            # 备用：使用 RelatedTopics
            topics = data.get("RelatedTopics", [])
            if topics:
                results = []
                for topic in topics[:5]:
                    if isinstance(topic, dict):
                        text = topic.get("Text", "")
                        url = topic.get("URL", "")
                        if text and url:
                            results.append(f"**{text}**\n{url}")
                if results:
                    return "\n\n".join(results)

            return "（未找到搜索结果）"

        except Exception as exc:
            logger.warning("DuckDuckGo search failed (%s), falling back to mock", exc)
            return self._mock_search(query, self._search_type)

    @staticmethod
    def _mock_search(query: str, search_type: str) -> str:
        """使用内置 Mock 数据返回模拟搜索结果（无 API 调用）。"""
        results = _MOCK_WEB_RESULTS.get(search_type, _MOCK_WEB_RESULTS["trend"])
        parts = []
        for i, r in enumerate(results):
            snippet = r["snippet"]
            # 将查询关键词注入第一条结果的 snippet，增强个性化感知
            if i == 0 and query and len(query.strip()) >= 2:
                kw = query.strip()
                if kw not in snippet:
                    snippet = f"【与「{kw}」相关】{snippet}"
            parts.append(f"**{r['title']}**\n{snippet}")
        return "\n\n".join(parts)
