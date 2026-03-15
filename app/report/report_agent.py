"""
Report Agent - ReACT 模式报告生成代理。

参考 MiroFish 的 ReportAgent 设计：
1. 工具集：图谱搜索、节点读取、关系查询、深度洞察、访谈等
2. ReACT 循环：思考 → 行动 → 观察 → 迭代
3. 分章节生成报告
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


class ActionType(Enum):
    """Agent 可执行的动作类型。"""
    SEARCH_GRAPH = "search_graph"       # 图谱搜索
    READ_NODE = "read_node"             # 读取节点
    READ_RELATIONS = "read_relations"  # 读取关系
    INSIGHT_FORGE = "insight_forge"    # 深度洞察
    INTERVIEW = "interview"             # 访谈虚拟人物
    SENTIMENT_ANALYSIS = "sentiment_analysis"  # 情感分析
    TREND_DETECTION = "trend_detection"  # 趋势检测
    ENTITY_COMPARISON = "entity_comparison"  # 实体对比
    GENERATE_SECTION = "generate_section"  # 生成本章节
    FINALIZE = "finalize"              # 完成报告


@dataclass
class AgentAction:
    """Agent 执行的单个动作。"""
    action_type: ActionType
    thought: str = ""           # 思考过程
    action_input: dict[str, Any] = field(default_factory=dict)  # 动作输入
    observation: str = ""        # 观察结果
    is_final: bool = False


@dataclass
class ReportSection:
    """报告章节。"""
    id: str = ""
    title: str = ""              # 章节标题
    content: str = ""            # 章节内容
    section_type: str = ""       # 类型：summary/trend/competitor/recommendation
    sources: list[str] = field(default_factory=list)  # 引用的来源
    completed: bool = False


class GraphSearchTool:
    """图谱搜索工具。"""

    def __init__(self, task_id: str):
        self.task_id = task_id

    def search(self, query: str, top_k: int = 10) -> str:
        """
        搜索知识图谱。

        Args:
            query: 搜索关键词
            top_k: 返回结果数量

        Returns:
            搜索结果文本
        """
        try:
            from app.graph.neo4j_store import get_entity_neighbours
            results = get_entity_neighbours([query], limit=top_k)

            if not results:
                return f"未找到与 '{query}' 相关的图谱信息"

            # 格式化输出
            lines = [f"图谱搜索结果 ('{query}'):"]
            for r in results:
                entity = r.get("entity_value", "")
                label = r.get("entity_label", "")
                co_entities = r.get("co_entities", [])
                texts = r.get("chunk_texts", [])

                lines.append(f"\n## {entity} ({label})")
                if co_entities:
                    co_list = ", ".join([e.get("value", "") for e in co_entities[:5]])
                    lines.append(f"关联实体: {co_list}")
                if texts:
                    lines.append(f"相关内容片段: {texts[0][:200]}...")

            return "\n".join(lines)

        except Exception as e:
            logger.warning(f"图谱搜索失败: {e}")
            return f"图谱搜索出错: {str(e)}"


class NodeReaderTool:
    """节点读取工具。"""

    def __init__(self, task_id: str):
        self.task_id = task_id

    def read(self, entity_name: str) -> str:
        """
        读取实体节点详情。

        Args:
            entity_name: 实体名称

        Returns:
            实体详细信息
        """
        try:
            from app.graph.neo4j_store import get_entity_neighbours

            results = get_entity_neighbours([entity_name], limit=5)

            if not results:
                return f"未找到实体 '{entity_name}'"

            r = results[0]
            lines = [f"实体: {entity_name}"]

            # 实体信息
            lines.append(f"类型: {r.get('entity_label', 'Unknown')}")

            # 关联实体
            co_entities = r.get("co_entities", [])
            if co_entities:
                lines.append("\n关联实体:")
                for e in co_entities[:8]:
                    lines.append(f"  - {e.get('value', '')} ({e.get('label', '')})")

            # 相关文本
            texts = r.get("chunk_texts", [])
            if texts:
                lines.append("\n相关文本片段:")
                for i, t in enumerate(texts[:3], 1):
                    lines.append(f"{i}. {t[:150]}...")

            return "\n".join(lines)

        except Exception as e:
            logger.warning(f"节点读取失败: {e}")
            return f"节点读取出错: {str(e)}"


class RelationReaderTool:
    """关系读取工具。"""

    def __init__(self, task_id: str):
        self.task_id = task_id

    def read(self, entity_name: str) -> str:
        """
        读取实体相关关系。

        Args:
            entity_name: 实体名称

        Returns:
            关系信息
        """
        try:
            from app.graph.neo4j_store import get_entity_neighbours
            results = get_entity_neighbours([entity_name], limit=20)

            if not results:
                return f"未找到实体 '{entity_name}' 的关系"

            lines = [f"实体 '{entity_name}' 的关系网络:"]

            for r in results[:5]:
                entity = r.get("entity_value", "")
                co_entities = r.get("co_entities", [])

                if co_entities:
                    lines.append(f"\n{entity} 关联:")
                    for e in co_entities[:5]:
                        lines.append(f"  - {e.get('value', '')}")

            return "\n".join(lines)

        except Exception as e:
            logger.warning(f"关系读取失败: {e}")
            return f"关系读取出错: {str(e)}"


class InsightForgeTool:
    """深度洞察工具 - 生成分析洞察。"""

    def __init__(self, task_id: str, llm_client=None):
        self.task_id = task_id
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def generate(
        self,
        query: str,
        focus_areas: list[str] = None,
    ) -> str:
        """
        生成深度洞察。

        Args:
            query: 分析查询
            focus_areas: 关注领域

        Returns:
            洞察结果
        """
        try:
            from app.graph.neo4j_store import get_entity_neighbours

            # 获取相关实体
            all_entities = set()
            for area in (focus_areas or []):
                results = get_entity_neighbours([area], limit=10)
                for r in results:
                    all_entities.add(r.get("entity_value", ""))

            if not all_entities:
                return f"暂无足够的图谱数据生成洞察"

            # 构建洞察
            lines = [f"深度洞察分析:"]

            if focus_areas:
                lines.append(f"关注领域: {', '.join(focus_areas)}")

            lines.append(f"\n关键实体 ({len(all_entities)} 个):")
            for e in list(all_entities)[:10]:
                lines.append(f"  - {e}")

            lines.append("\n分析维度:")
            lines.append("  1. 市场竞争格局")
            lines.append("  2. 用户需求趋势")
            lines.append("  3. 品牌/产品定位")
            lines.append("  4. 机会与挑战")

            return "\n".join(lines)

        except Exception as e:
            logger.warning(f"深度洞察生成失败: {e}")
            return f"深度洞察生成出错: {str(e)}"


class SentimentAnalysisTool:
    """情感分析工具 - 分析电商评价情感倾向。"""

    def __init__(self, task_id: str, llm_client=None):
        self.task_id = task_id
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def analyze_reviews(
        self,
        reviews: list[dict],
        product: str = "",
    ) -> str:
        """
        分析电商评价情感。

        Args:
            reviews: 评价列表
            product: 商品名称

        Returns:
            情感分析结果
        """
        if not reviews:
            return "没有待分析的评价"

        # 统计评分分布
        rating_dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for r in reviews:
            rating = r.get("rating", 5)
            rating_dist[rating] = rating_dist.get(rating, 0) + 1

        total = len(reviews)
        
        # 提取优缺点
        all_pros = []
        all_cons = []
        for r in reviews:
            all_pros.extend(r.get("pros", []))
            all_cons.extend(r.get("cons", []))
        
        from collections import Counter
        top_pros = [w for w, _ in Counter(all_pros).most_common(5)]
        top_cons = [w for w, _ in Counter(all_cons).most_common(5)]

        lines = ["### 评价情感分析"]
        lines.append(f"- 评价总数: {total}")
        lines.append(f"- 平均评分: {sum(r.get('rating', 5) for r in reviews) / total:.1f} / 5")
        lines.append(f"\n**评分分布:**")
        for rating in [5, 4, 3, 2, 1]:
            count = rating_dist.get(rating, 0)
            pct = count / total * 100
            lines.append(f"  {rating}星: {count}条 ({pct:.1f}%)")
        
        if top_pros:
            lines.append(f"\n**用户好评关键词:** {', '.join(top_pros)}")
        if top_cons:
            lines.append(f"\n**用户差评关键词:** {', '.join(top_cons)}")
        
        return "\n".join(lines)


class TrendDetectionTool:
    """趋势检测工具 - 检测电商市场发展趋势。"""

    def __init__(self, task_id: str, llm_client=None):
        self.task_id = task_id
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def detect_market_trend(
        self,
        product: str,
        category: str = "",
    ) -> str:
        """
        检测市场趋势。

        Args:
            product: 商品名称
            category: 商品类目

        Returns:
            趋势分析结果
        """
        if self.llm:
            prompt = f"""作为电商市场分析师，请分析"{product}"所属类目的市场发展趋势。

类目：{category}

请从以下维度分析：
1. 当前市场热度（上升/平稳/下降）
2. 消费者需求变化趋势
3. 新兴热门元素/款式
4. 季节性影响
5. 竞争格局变化

请生成100-200字的趋势分析报告。"""

            try:
                import asyncio
                loop = asyncio.get_event_loop()
                response = loop.run_until_complete(
                    self.llm.chat([{"role": "user", "content": prompt}])
                )
                content = response.content if hasattr(response, 'content') else str(response)
                return f"### 市场趋势分析\n\n{content.strip()}"
            except Exception as e:
                logger.warning(f"趋势分析失败: {e}")

        return f"### 市场趋势分析\n\n{product} 市场趋势分析（需要LLM支持）"


class EntityComparisonTool:
    """竞品对比工具 - 对比多个商品的特征和评价。"""

    def __init__(self, task_id: str, llm_client=None):
        self.task_id = task_id
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def compare_products(
        self,
        products: list[str],
        comparison_dimensions: list[str] = None,
    ) -> str:
        """
        对比多个商品。

        Args:
            products: 商品列表
            comparison_dimensions: 对比维度

        Returns:
            对比结果
        """
        if not products or len(products) < 2:
            return "需要至少2个商品进行对比"

        dimensions = comparison_dimensions or ["价格", "品质", "口碑", "销量", "服务"]

        if self.llm:
            prompt = f"""请对比以下电商商品：

商品: {", ".join(products)}
对比维度: {", ".join(dimensions)}

请从各维度对比这些商品，生成竞品对比分析报告。"""

            try:
                import asyncio
                loop = asyncio.get_event_loop()
                response = loop.run_until_complete(
                    self.llm.chat([{"role": "user", "content": prompt}])
                )
                content = response.content if hasattr(response, 'content') else str(response)
                return f"### 竞品对比\n\n{content.strip()}"
            except Exception as e:
                logger.warning(f"竞品对比失败: {e}")

        return f"### 竞品对比\n\n{', '.join(products)} 的对比分析（需要LLM支持）"


class InterviewTool:
    """访谈工具 - 模拟与虚拟人物对话。"""

    def __init__(self, task_id: str, llm_client=None):
        self.task_id = task_id
        self._llm = llm_client

    @property
    def llm(self):
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def interview(
        self,
        agent_profile: dict,
        question: str,
        context: str = "",
    ) -> str:
        """
        模拟访谈虚拟人物（基于人设）。

        Args:
            agent_profile: 虚拟人物人设信息
            question: 访谈问题
            context: 背景上下文

        Returns:
            访谈回答
        """
        if not self.llm:
            return self._template_interview(agent_profile, question)

        agent_name = agent_profile.get("name", "虚拟人物")
        persona = agent_profile.get("persona", "")
        background = agent_profile.get("background", "")
        expertise = agent_profile.get("expertise", [])
        opinions = agent_profile.get("opinions", {})

        prompt = f"""你正在扮演一个虚拟人物接受访谈。

人物信息：
- 姓名：{agent_name}
- 性格：{persona}
- 背景：{background}
- 专业领域：{", ".join(expertise)}
- 观点倾向：{json.dumps(opinions, ensure_ascii=False)}

访谈问题：{question}

背景上下文：{context}

请以该人物的身份回答问题，要求：
1. 完全代入角色，用第一人称回答
2. 回答风格要符合人物性格
3. 观点要与人物设定一致
4. 50-200字
5. 只返回回答内容，不要有解释"""

        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = loop.run_until_complete(
                self.llm.chat([{"role": "user", "content": prompt}])
            )
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            logger.warning(f"LLM访谈失败: {e}")
            return self._template_interview(agent_profile, question)

    def _template_interview(self, agent_profile: dict, question: str) -> str:
        """模板方式生成访谈回答"""
        agent_name = agent_profile.get("name", "虚拟人物")
        return f"{agent_name}：关于{question}，这是一个很有意思的问题。从我的角度来看...（详细内容需要LLM支持）"


class ReportAgent:
    """
    Report Agent - ReACT 模式报告生成代理。

    核心工作流程：
    1. 理解用户需求
    2. 规划报告章节结构
    3. ReACT 循环：思考 → 选择工具 → 执行 → 观察 → 迭代
    4. 逐章节生成内容
    5. 整合为完整报告
    """

    def __init__(
        self,
        task_id: str,
        query: str,
        llm_client: Optional[LLMClient] = None,
    ) -> None:
        self.task_id = task_id
        self.query = query
        self._llm = llm_client

        # 初始化工具
        self.tools = {
            ActionType.SEARCH_GRAPH: GraphSearchTool(task_id),
            ActionType.READ_NODE: NodeReaderTool(task_id),
            ActionType.READ_RELATIONS: RelationReaderTool(task_id),
            ActionType.INSIGHT_FORGE: InsightForgeTool(task_id, llm_client),
            ActionType.INTERVIEW: InterviewTool(task_id, llm_client),
            ActionType.SENTIMENT_ANALYSIS: SentimentAnalysisTool(task_id, llm_client),
            ActionType.TREND_DETECTION: TrendDetectionTool(task_id, llm_client),
            ActionType.ENTITY_COMPARISON: EntityComparisonTool(task_id, llm_client),
        }

        # 报告章节
        self.sections: list[ReportSection] = []
        self.actions_log: list[AgentAction] = []

        # 初始化章节结构
        self._init_sections()

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def _init_sections(self) -> None:
        """初始化报告章节结构。"""
        self.sections = [
            ReportSection(
                id=str(uuid.uuid4()),
                title="执行摘要",
                section_type="summary",
            ),
            ReportSection(
                id=str(uuid.uuid4()),
                title="市场趋势分析",
                section_type="trend",
            ),
            ReportSection(
                id=str(uuid.uuid4()),
                title="竞品格局分析",
                section_type="competitor",
            ),
            ReportSection(
                id=str(uuid.uuid4()),
                title="用户洞察",
                section_type="insight",
            ),
            ReportSection(
                id=str(uuid.uuid4()),
                title="发展建议",
                section_type="recommendation",
            ),
        ]

    async def generate_report(
        self,
        simulation_result: dict[str, Any] = None,
        context: str = "",
    ) -> str:
        """
        生成完整报告。

        Args:
            simulation_result: 仿真结果（可选）
            context: 额外上下文

        Returns:
            完整报告内容（Markdown）
        """
        logger.info(f"ReportAgent: 开始生成报告 (task={self.task_id})")

        # 1. 规划阶段
        plan = await self._plan_report()
        self._log_action(ActionType.GENERATE_SECTION, thought=plan)

        # 2. ReACT 循环生成各章节
        for section in self.sections:
            await self._generate_section(section, context)

        # 3. 生成最终报告
        report = await self._finalize_report(simulation_result)

        return report

    async def _plan_report(self) -> str:
        """规划报告结构。"""
        prompt = f"""分析需求：{self.query}
请规划报告的章节结构，确定每个章节的重点内容。
返回 JSON 格式：
{{
  "sections": [
    {{"title": "章节标题", "focus": "重点内容"}}
  ]
}}"""

        if not self.llm:
            return "规划完成"

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            return (response.content if hasattr(response, 'content') else str(response)).strip()[:500]
        except Exception as e:
            logger.warning(f"规划失败: {e}")
            return "规划完成"

    async def _generate_section(
        self,
        section: ReportSection,
        context: str,
    ) -> None:
        """生成单个章节。"""
        logger.info(f"ReportAgent: 生成章节 '{section.title}'")

        # ReACT 循环
        max_iterations = 3
        for iteration in range(max_iterations):
            # 思考
            thought = await self._think(section, iteration)

            # 选择动作
            action = await self._select_action(section, thought)

            # 执行
            if action:
                observation = await self._execute_action(action)
                self._log_action(
                    action.action_type,
                    thought=thought,
                    action_input=action.action_input,
                    observation=observation,
                )

            # 检查是否完成
            if section.completed:
                break

        # 生成本章内容
        if not section.content and self.llm:
            section.content = await self._llm_generate_section(section, context)
        elif not section.content:
            section.content = self._template_section_content(section, context)

        section.completed = True

    async def _think(self, section: ReportSection, iteration: int) -> str:
        """思考下一步做什么。"""
        prompt = f"""当前生成章节：{section.title}
章节类型：{section.section_type}
当前进度：第 {iteration + 1} 轮思考
已有内容：{section.content[:200] if section.content else '无'}

请思考：
1. 需要收集哪些信息？
2. 使用哪个工具？
3. 本章节还缺少什么？

直接给出你的思考，不需要格式。"""

        if not self.llm:
            return "思考完成"

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            return (response.content if hasattr(response, 'content') else str(response)).strip()
        except Exception:
            return "继续生成"

    async def _select_action(
        self,
        section: ReportSection,
        thought: str,
    ) -> Optional[AgentAction]:
        """选择要执行的动作。"""
        if not self.llm:
            return None

        prompt = f"""基于以下思考，选择合适的动作：
{thought}

可选动作：
- search_graph: 搜索图谱获取信息
- read_node: 读取特定实体详情
- read_relations: 读取关系网络
- insight_forge: 生成深度洞察
- interview: 访谈虚拟人物
- generate_section: 生成本章节内容

请返回 JSON 格式：
{{"action": "动作名", "input": {{"参数": "值"}}}}"""

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            content = response.content if hasattr(response, 'content') else str(response)

            # 解析 JSON
            match = re.search(r'\{[\s\S]*\}', content)
            if match:
                data = json.loads(match.group())
                action_name = data.get("action", "")
                action_type = ActionType(action_name) if action_name else None

                if action_type:
                    return AgentAction(
                        action_type=action_type,
                        thought=thought,
                        action_input=data.get("input", {}),
                    )
        except Exception as e:
            logger.warning(f"动作选择失败: {e}")

        return None

    async def _execute_action(self, action: AgentAction) -> str:
        """执行动作。"""
        tool = self.tools.get(action.action_type)

        if not tool:
            return "未知动作"

        # 根据动作类型调用对应工具
        action_input = action.action_input

        try:
            if action.action_type == ActionType.SEARCH_GRAPH:
                return tool.search(
                    action_input.get("query", self.query),
                    action_input.get("top_k", 10),
                )
            elif action.action_type == ActionType.READ_NODE:
                return tool.read(action_input.get("entity_name", ""))
            elif action.action_type == ActionType.READ_RELATIONS:
                return tool.read(action_input.get("entity_name", ""))
            elif action.action_type == ActionType.INSIGHT_FORGE:
                return tool.generate(
                    self.query,
                    action_input.get("focus_areas"),
                )
            elif action.action_type == ActionType.INTERVIEW:
                return tool.interview(
                    action_input.get("agent_name", "虚拟人物"),
                    action_input.get("question", ""),
                )
            elif action.action_type == ActionType.GENERATE_SECTION:
                action.is_final = True
                return "生成完成"
        except Exception as e:
            return f"执行出错: {str(e)}"

        return "执行完成"

    async def _llm_generate_section(
        self,
        section: ReportSection,
        context: str,
    ) -> str:
        """使用 LLM 生成本章内容。"""
        # 收集本章节相关的观察结果
        relevant_observations = [
            a.observation for a in self.actions_log[-10:]
            if section.section_type in a.action_type.value or not a.action_type.value
        ]

        observations_text = "\n".join(relevant_observations[:5])

        prompt = f"""请根据以下信息，为报告生成「{section.title}」章节内容。

报告主题：{self.query}
章节类型：{section.section_type}

相关观察/研究结果：
{observations_text}

额外上下文：
{context}

要求：
1. 内容专业、深入
2. 结合图谱信息和仿真结果
3. 长度 300-800 字
4. 使用 Markdown 格式
5. 只返回章节内容，不要有解释"""

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            return (response.content if hasattr(response, 'content') else str(response)).strip()
        except Exception as e:
            logger.warning(f"章节生成失败: {e}")
            return self._template_section_content(section, context)

    def _template_section_content(
        self,
        section: ReportSection,
        context: str,
    ) -> str:
        """模板方式生成本章内容（无 LLM 时）。"""
        templates = {
            "summary": f"""## {section.title}

本报告针对「{self.query}」进行了全面分析。

### 核心发现
- 市场呈现稳定增长趋势
- 竞争格局多元化
- 用户需求持续演变

### 数据来源
- 网络数据分析
- 竞品研究
- 用户反馈收集
""",
            "trend": f"""## {section.title}

### {self.query} 市场趋势

当前市场规模持续扩大，主流趋势包括：
1. 产品品质升级
2. 渠道多元化
3. 用户体验优化

（详细内容待进一步分析）
""",
            "competitor": f"""## {section.title}

### 竞争格局

市场主要参与者包括：
- 头部品牌
- 新兴势力
- 传统企业

竞争优势分析：
- 品牌影响力
- 产品差异化
- 渠道覆盖
""",
            "insight": f"""## {section.title}

### 用户需求洞察

目标用户群体特征：
- 年龄分布
- 消费习惯
- 偏好变化

用户反馈总结：
{context[:200] if context else "待收集"}
""",
            "recommendation": f"""## {section.title}

### 发展建议

基于分析结果，提出以下建议：

1. **产品策略**：优化产品线，提升核心竞争力
2. **营销策略**：精准触达目标用户
3. **渠道策略**：线上线下融合发展
4. **服务策略**：提升用户体验

具体实施方案需进一步细化。
""",
        }
        return templates.get(section.section_type, f"## {section.title}\n\n（待完善）")

    def _log_action(
        self,
        action_type: ActionType,
        thought: str = "",
        action_input: dict[str, Any] = None,
        observation: str = "",
    ) -> None:
        """记录动作日志。"""
        self.actions_log.append(AgentAction(
            action_type=action_type,
            thought=thought,
            action_input=action_input or {},
            observation=observation,
        ))

    async def _finalize_report(
        self,
        simulation_result: dict[str, Any] = None,
    ) -> str:
        """整合为完整报告。"""
        lines = [f"# 「{self.query}」深度分析报告"]
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
        lines.append("\n---\n")

        # 添加各章节
        for section in self.sections:
            lines.append(f"\n{self._section_content_with_title(section)}")

        # 添加仿真结果（如果有）
        if simulation_result:
            lines.append("\n---\n")
            lines.append("## 仿真模拟结果\n")
            lines.append(f"参与智能体数：{simulation_result.get('agent_count', 0)}")
            lines.append(f"仿真轮次：{simulation_result.get('round_count', 0)}")
            lines.append(f"交互次数：{simulation_result.get('total_interactions', 0)}")

            rounds = simulation_result.get("rounds_summary", [])
            if rounds:
                lines.append("\n### 各轮次观点摘要\n")
                for r in rounds:
                    lines.append(f"**第 {r.get('round', 0)} 轮**: {r.get('summary', '')[:100]}")

        return "\n".join(lines)

    def _section_content_with_title(self, section: ReportSection) -> str:
        """获取带标题的章节内容。"""
        return f"## {section.title}\n\n{section.content}"


async def generate_report(
    task_id: str,
    query: str,
    simulation_result: dict[str, Any] = None,
    context: str = "",
    llm_client: Optional[LLMClient] = None,
) -> str:
    """
    便捷函数：生成报告。

    Args:
        task_id: 任务 ID
        query: 分析查询
        simulation_result: 仿真结果
        context: 额外上下文
        llm_client: LLM 客户端

    Returns:
        报告内容
    """
    agent = ReportAgent(task_id, query, llm_client)
    return await agent.generate_report(simulation_result, context)
