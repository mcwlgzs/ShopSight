"""Report Agent 增强版 - 集成详细日志记录。

基于 app/report/agent.py，增加了：
- 与 AgentLogger 集成，记录详细执行过程到文件
- 更丰富的日志类型
- 可追溯的调试信息
"""

import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.report.tools import ReportToolsService

logger = logging.getLogger(__name__)

from app.utils.agent_logger import get_agent_logger

# ReACT 循环限制
MAX_TOOL_CALLS_PER_SECTION = 5
MIN_TOOL_CALLS_PER_SECTION = 2
MAX_REACT_ITERATIONS = 6
MAX_TOOL_CALLS_PER_CHAT = 2

# 有效工具名
VALID_TOOL_NAMES = {"trend_forge", "market_panorama", "quick_lookup", "consumer_voice"}


# ================================================================
# 数据模型
# ================================================================


@dataclass
class ReportSection:
    """报告章节"""
    index: int
    title: str
    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    generated_at: float = 0.0


@dataclass
class ReportOutline:
    """报告大纲"""
    title: str
    sections: list[dict] = field(default_factory=list)


# ================================================================
# 提示词模板
# ================================================================

PLAN_SYSTEM_PROMPT = """\
你是 ShopSight 电商分析报告规划专家。
请基于用户查询和知识库上下文，规划一份专业的电商市场分析报告大纲。

要求：
- 章节数量：3-5 章
- 每章有明确的标题和 1 句话描述
- 章节逻辑递进：从市场概况 → 细分分析 → 策略建议

请以 JSON 格式输出：
{
  "title": "报告标题",
  "sections": [
    {"title": "章节标题", "description": "章节描述"},
    ...
  ]
}\
"""

SECTION_SYSTEM_PROMPT = """\
你是 ShopSight 报告智能体，正在生成电商分析报告的一个章节。

你可以调用以下工具获取数据：
{tools_desc}

调用工具的格式：
<tool_call>{{"name": "工具名", "parameters": {{"参数名": "参数值"}}}}</tool_call>

规则：
1. 每个章节至少调用 2 个不同工具，确保数据充分
2. 调用工具后，系统会返回 [Observation] 结果
3. 基于工具返回的数据撰写内容，引用具体数据
4. 完成分析后，输出 "Final Answer:" 开头的最终内容
5. 内容使用 Markdown 格式，用 **粗体** 标注关键信息
6. 必须包含具体数据和百分比，不要空泛描述\
"""

REACT_OBSERVATION_TEMPLATE = """\
[Observation] 工具 {tool_name} 返回结果：

{result}

提示：你已调用 {calls_count}/{max_calls} 次工具。{'请继续调用其他工具获取更多数据。' if calls_count < MIN_TOOL_CALLS_PER_SECTION else '你可以输出 "Final Answer:" 开始撰写最终内容。'}\
"""

CHAT_SYSTEM_PROMPT = """\
你是 ShopSight 报告助手，可以基于已生成的分析报告回答用户问题。

已有报告内容（摘要）：
{report_summary}

你可以调用以下工具获取补充数据：
{tools_desc}

调用工具格式：<tool_call>{{"name": "工具名", "parameters": {{"参数名": "参数值"}}}}</tool_call>

规则：
1. 优先基于已有报告回答，只在需要补充数据时调用工具
2. 最多调用 2 次工具
3. 回答简洁专业，引用报告中的具体数据
4. 不要输出 "Final Answer:" 前缀\
"""


# ================================================================
# ReportAgent 主类
# ================================================================


class ReportAgentEnhanced:
    """
    ShopSight 报告生成智能体（增强版）。

    基于 ReACT 架构，提供：
    - generate(): 完整报告生成（大纲 → 逐章 ReACT）
    - chat(): 快速对话（报告上下文 + 工具调用）

    增强功能：
    - 集成 AgentLogger，记录详细执行过程到文件
    - 支持调试和追溯

    使用方式:
        tools_service = ReportToolsService(retriever, llm_client)
        agent = ReportAgentEnhanced(llm_client, tools_service, report_id="report_001")
        outline, sections = await agent.generate(query, rag_context)
    """

    def __init__(
        self,
        llm_client,
        tools_service: ReportToolsService,
        report_id: str = None,
    ) -> None:
        self._llm = llm_client
        self._tools = tools_service
        self._agent_logs: list[dict] = []

        # 初始化 Agent Logger（增强版日志）
        self._report_id = report_id or f"report_{int(time.time())}"
        self._file_logger = get_agent_logger(self._report_id, "report")

    @property
    def agent_logs(self) -> list[dict]:
        """获取全部 Agent 操作日志"""
        return list(self._agent_logs)

    def _log(self, action: str, detail: str, **extra) -> None:
        """记录一条 Agent 操作日志"""
        entry = {
            "timestamp": time.time(),
            "action": action,
            "detail": detail,
            **extra,
        }
        self._agent_logs.append(entry)
        logger.info("[ReportAgent] %s: %s", action, detail[:100])

    # ============================================================
    # 完整报告生成
    # ============================================================

    async def generate(
        self,
        query: str,
        rag_context: str = "",
        agent_summaries: str = "",
    ) -> tuple[ReportOutline, list[ReportSection]]:
        """
        生成完整分析报告。

        流程：
        1. 规划大纲（plan_outline）
        2. 逐章 ReACT 生成（_generate_section_react）
        3. 返回大纲 + 章节列表
        """
        # 记录任务开始
        self._file_logger.log_start(
            task_description="生成电商分析报告",
            query=query,
            config={"max_sections": 5},
        )
        self._log("generate_start", f"开始生成报告: {query[:50]}...")

        # Step 1: 规划大纲
        outline = await self._plan_outline(query, rag_context, agent_summaries)
        self._file_logger.log_section_complete(
            section_title="报告大纲",
            content_summary=json.dumps(outline.sections, ensure_ascii=False),
        )

        # Step 2: 逐章生成
        sections = []
        for i, sec in enumerate(outline.sections):
            section = await self._generate_section_react(
                query=query,
                section_title=sec.get("title", ""),
                section_desc=sec.get("description", ""),
                outline=outline,
                rag_context=rag_context,
            )
            sections.append(section)

            self._file_logger.log_section_complete(
                section_title=sec.get("title", ""),
                content_summary=section.content[:500] if section.content else "",
            )

        # 记录任务完成
        self._file_logger.log_complete(
            result_summary=f"报告生成完成，共 {len(sections)} 章",
            success=True,
        )
        self._log("generate_complete", f"报告生成完成，共 {len(sections)} 章")

        return outline, sections

    async def _plan_outline(
        self,
        query: str,
        rag_context: str,
        agent_summaries: str,
    ) -> ReportOutline:
        """规划报告大纲"""
        self._log("plan_outline", "开始规划报告大纲")

        context_parts = []
        if rag_context:
            context_parts.append(f"【知识库上下文】\n{rag_context[:2000]}")
        if agent_summaries:
            context_parts.append(f"【Agent 分析摘要】\n{agent_summaries[:2000]}")

        context = "\n\n".join(context_parts) or "（无额外上下文）"

        prompt = f"""\
用户查询：{query}

{context}

请基于以上信息，规划一份专业的电商市场分析报告大纲。
"""

        # 记录 LLM 请求
        self._file_logger.log_llm_request(prompt[:2000], model=getattr(self._llm, 'model', 'unknown'))

        response = await self._llm.chat([
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ])

        # 记录 LLM 响应
        self._file_logger.log_llm_response(response[:2000], model=getattr(self._llm, 'model', 'unknown'))

        # 解析 JSON
        try:
            data = json.loads(response)
            outline = ReportOutline(
                title=data.get("title", "电商市场分析报告"),
                sections=data.get("sections", []),
            )
            self._log("plan_outline_success", f"大纲规划成功: {outline.title}")
            return outline
        except json.JSONDecodeError:
            # 降级处理
            self._log("plan_outline_fallback", "JSON 解析失败，使用默认大纲")
            return ReportOutline(
                title="电商市场分析报告",
                sections=[
                    {"title": "市场概况", "description": "整体市场规模和增长趋势"},
                    {"title": "消费者分析", "description": "用户画像和购买行为"},
                    {"title": "竞争格局", "description": "主要竞争对手市场份额"},
                    {"title": "趋势预测", "description": "未来发展方向和建议"},
                ],
            )

    async def _generate_section_react(
        self,
        query: str,
        section_title: str,
        section_desc: str,
        outline: ReportOutline,
        rag_context: str,
    ) -> ReportSection:
        """使用 ReACT 循环生成单个章节"""
        self._log("section_start", f"开始生成章节: {section_title}")

        # 构建工具描述
        tools_desc = self._tools.get_tools_description()

        # 构建提示
        prompt = f"""\
报告章节：{section_title}
章节描述：{section_desc}

报告主题：{outline.title}

知识库上下文：
{rag_context[:3000]}

请生成这个章节的内容。必须调用工具获取真实数据，不能空写。
"""

        system_prompt = SECTION_SYSTEM_PROMPT.format(tools_desc=tools_desc)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]

        tool_calls = []
        content = ""

        # ReACT 循环
        for iteration in range(MAX_REACT_ITERATIONS):
            # 调用 LLM
            self._file_logger.log_llm_request(
                f"章节 {section_title} - 第 {iteration + 1} 轮",
                model=getattr(self._llm, 'model', 'unknown'),
            )

            response = await self._llm.chat(messages)

            self._file_logger.log_llm_response(
                response[:1000],
                model=getattr(self._llm, 'model', 'unknown'),
            )

            # 解析工具调用
            tool_call = self._parse_tool_call(response)

            if not tool_call:
                # 没有工具调用，提取最终内容
                final_match = re.search(r"Final Answer:\s*([\s\S]+)", response)
                if final_match:
                    content = final_match.group(1).strip()
                else:
                    content = response
                break

            # 执行工具
            tool_name = tool_call.get("name", "")
            tool_params = tool_call.get("parameters", {})

            self._file_logger.log_tool_call(
                tool_name=tool_name,
                tool_input=tool_params,
            )

            result = await self._tools.call(tool_name, **tool_params)

            self._file_logger.log_tool_call(
                tool_name=tool_name,
                tool_input=tool_params,
                result=result[:1000],
            )

            tool_calls.append({
                "tool": tool_name,
                "params": tool_params,
                "result": result,
            })

            # 添加 Observation
            observation = REACT_OBSERVATION_TEMPLATE.format(
                tool_name=tool_name,
                result=result[:3000],
                calls_count=len(tool_calls),
                max_calls=MAX_TOOL_CALLS_PER_SECTION,
            )

            messages.append({"role": "user", "content": observation})

            # 检查是否达到最少工具调用
            if len(tool_calls) >= MIN_TOOL_CALLS_PER_SECTION:
                # 尝试提取最终内容
                final_match = re.search(r"Final Answer:\s*([\s\S]+)", response)
                if final_match:
                    content = final_match.group(1).strip()
                    break

        section = ReportSection(
            index=len(tool_calls),
            title=section_title,
            content=content,
            tool_calls=tool_calls,
            generated_at=time.time(),
        )

        self._log(
            "section_complete",
            f"章节 {section_title} 生成完成，调用 {len(tool_calls)} 次工具",
        )

        return section

    def _parse_tool_call(self, response: str) -> dict | None:
        """从 LLM 响应中解析工具调用"""
        # 匹配 <tool_call>...</tool_call> 格式
        match = re.search(r"<tool_call>(\{[\s\S]*?\})</tool_call>", response)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # 尝试匹配 JSON 格式
        for pattern in [
            r'"name"\s*:\s*"(\w+)"',
            r"'name'\s*:\s*'(\w+)'",
        ]:
            name_match = re.search(pattern, response)
            if name_match:
                tool_name = name_match.group(1)
                if tool_name in VALID_TOOL_NAMES:
                    # 尝试提取参数
                    params_match = re.search(
                        r'"parameters"\s*:\s*(\{[\s\S]*?\})',
                        response,
                    )
                    if params_match:
                        try:
                            params = json.loads(params_match.group(1))
                            return {"name": tool_name, "parameters": params}
                        except json.JSONDecodeError:
                            pass
                    return {"name": tool_name, "parameters": {}}

        return None

    # ============================================================
    # Chat 对话
    # ============================================================

    async def chat(
        self,
        question: str,
        report_content: str,
        rag_context: str = "",
    ) -> str:
        """基于报告内容回答用户问题"""
        self._file_logger.log_start(
            task_description="报告问答",
            query=question,
        )

        tools_desc = self._tools.get_tools_description()

        # 生成报告摘要（截取前 3000 字符）
        report_summary = report_content[:3000] + "..." if len(report_content) > 3000 else report_content

        prompt = f"""\
用户问题：{question}

请基于以下报告内容回答问题。
"""

        system_prompt = CHAT_SYSTEM_PROMPT.format(
            report_summary=report_summary,
            tools_desc=tools_desc,
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]

        # 最多 2 轮工具调用
        for i in range(MAX_TOOL_CALLS_PER_CHAT):
            response = await self._llm.chat(messages)

            tool_call = self._parse_tool_call(response)
            if not tool_call:
                break

            # 执行工具
            tool_name = tool_call.get("name", "")
            tool_params = tool_call.get("parameters", {})

            result = await self._tools.call(tool_name, **tool_params)

            # 添加 Observation
            messages.append({
                "role": "user",
                "content": f"[Observation]\n{result[:2000]}",
            })

        # 提取最终回答
        answer = re.sub(r"<tool_call>[\s\S]*?</tool_call>", "", response)
        answer = answer.strip()

        self._file_logger.log_complete(
            result_summary=answer[:500],
            success=True,
        )

        return answer

    def get_log_file_path(self) -> str:
        """获取日志文件路径"""
        return self._file_logger.get_log_file_path()
