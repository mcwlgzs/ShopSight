"""
ShopSight ReportAgent - 报告生成智能体。

基于 ReACT 循环设计，实现：
- ReACT 循环: Thought → Tool Call → Observation → Final Answer
- 4 大专业工具: TrendForge / MarketPanorama / QuickLookup / ConsumerVoice
- 分章节生成: Plan Outline → Section-by-Section
- Chat 对话: 基于报告内容的快速问答（可调用工具）

核心设计：
- 先规划大纲（2-5 章节），再逐章 ReACT 生成
- 每章至少调用 2 个工具，确保报告有数据支撑
- Chat 模式简化循环（最多 2 轮工具调用）
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

from app.report.tools import ReportToolsService

logger = logging.getLogger(__name__)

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

class ReportAgent:
    """
    ShopSight 报告生成智能体。

    基于 ReACT 架构，提供：
    - generate(): 完整报告生成（大纲 → 逐章 ReACT）
    - chat(): 快速对话（报告上下文 + 工具调用）

    使用方式:
        tools_service = ReportToolsService(retriever, llm_client)
        agent = ReportAgent(llm_client, tools_service)
        outline, sections = await agent.generate(query, rag_context)
    """

    def __init__(self, llm_client, tools_service: ReportToolsService) -> None:
        self._llm = llm_client
        self._tools = tools_service
        self._agent_logs: list[dict] = []  # Agent 操作日志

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

        Args:
            query: 用户查询（如"蓝牙耳机"）
            rag_context: RAG 知识库检索上下文
            agent_summaries: 三个 Agent 的分析摘要

        Returns:
            (outline, sections): 报告大纲和生成的章节
        """
        self._log("report_start", f"开始生成报告: {query}")

        # 阶段1: 规划大纲
        self._log("planning_start", "规划报告大纲...")
        outline = await self._plan_outline(query, rag_context, agent_summaries)
        self._log("planning_complete", f"大纲完成: {outline.title}, {len(outline.sections)} 章节",
                  outline={"title": outline.title, "sections": outline.sections})

        # 阶段2: 逐章 ReACT 生成
        sections: list[ReportSection] = []
        previous_content = ""

        for i, sec_def in enumerate(outline.sections):
            sec_title = sec_def.get("title", f"第{i+1}章")
            self._log("section_start", f"开始生成章节 {i+1}: {sec_title}", section_index=i)

            section = await self._generate_section_react(
                query=query,
                section_title=sec_title,
                section_desc=sec_def.get("description", ""),
                previous_content=previous_content,
                section_index=i,
            )
            sections.append(section)
            previous_content += f"\n\n## {sec_title}\n{section.content[:2000]}"

            self._log("section_complete", f"章节 {i+1} 完成 ({len(section.content)} 字, {len(section.tool_calls)} 次工具调用)",
                      section_index=i, tool_count=len(section.tool_calls))

        self._log("report_complete", f"报告生成完成: {len(sections)} 章节")
        return outline, sections

    # ============================================================
    # 大纲规划
    # ============================================================

    async def _plan_outline(
        self,
        query: str,
        rag_context: str,
        agent_summaries: str,
    ) -> ReportOutline:
        """
        规划报告大纲。

        使用 LLM 基于查询和上下文生成 JSON 格式大纲。
        """
        user_prompt = (
            f"分析主题: {query}\n\n"
            f"RAG 知识库上下文:\n{rag_context[:3000]}\n\n"
            f"Agent 分析摘要:\n{agent_summaries[:3000]}\n\n"
            f"请规划一份专业的电商市场分析报告大纲。"
        )

        resp = await self._llm.chat([
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])

        try:
            json_str = self._extract_first_json(resp)
            if json_str:
                data = json.loads(json_str)
                return ReportOutline(
                    title=data.get("title", f"「{query}」电商市场分析报告"),
                    sections=data.get("sections", [])[:5],
                )
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("大纲 JSON 解析失败: %s, 使用默认大纲", e)

        # 解析失败时使用默认 3 章节大纲
        return ReportOutline(
            title=f"「{query}」电商市场分析报告",
            sections=[
                {"title": "市场概况与趋势分析", "description": "整体市场规模、增长趋势、季节性规律"},
                {"title": "用户洞察与竞品格局", "description": "消费者画像、评论分析、竞品对比"},
                {"title": "策略建议与机会判断", "description": "切入策略、差异化方向、渠道建议"},
            ],
        )

    # ============================================================
    # ReACT 循环生成单个章节
    # ============================================================

    async def _generate_section_react(
        self,
        query: str,
        section_title: str,
        section_desc: str,
        previous_content: str,
        section_index: int,
    ) -> ReportSection:
        """
        使用 ReACT 循环生成单个章节。

        循环流程:
        1. LLM 产出 Thought（思考需要什么数据）
        2. LLM 输出 tool_call（调用工具）
        3. 系统执行工具并返回 Observation
        4. 重复直到 LLM 输出 Final Answer
        """
        # 构建工具描述
        tools_desc = "\n".join(
            f"- {t['name']}: {t['description']}\n  参数: {t['parameters']}"
            for t in ReportToolsService.TOOL_DEFINITIONS.values()
        )

        system_prompt = SECTION_SYSTEM_PROMPT.replace("{tools_desc}", tools_desc)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": (
                f"请为电商分析报告「{query}」的以下章节撰写内容：\n\n"
                f"章节标题: {section_title}\n"
                f"章节描述: {section_desc}\n\n"
                f"{'已有章节内容（避免重复）:\n' + previous_content[:2000] if previous_content else ''}\n\n"
                f"请先调用工具获取数据，然后基于数据撰写内容。"
            )},
        ]

        section = ReportSection(index=section_index, title=section_title)
        tool_calls_count = 0

        for iteration in range(MAX_REACT_ITERATIONS):
            resp = await self._llm.chat(messages)

            self._log("react_thought", f"[章节{section_index}] 第{iteration+1}轮",
                      section_index=section_index, iteration=iteration)

            # 检查是否有 Final Answer
            if "Final Answer:" in resp:
                # 确保已调用足够工具
                if tool_calls_count < MIN_TOOL_CALLS_PER_SECTION:
                    messages.append({"role": "assistant", "content": resp})
                    messages.append({"role": "user", "content": (
                        f"你目前只调用了 {tool_calls_count} 次工具，至少需要 {MIN_TOOL_CALLS_PER_SECTION} 次。"
                        f"请再调用其他工具获取更多数据后再输出 Final Answer。"
                    )})
                    continue

                # 提取 Final Answer 内容
                content = resp.split("Final Answer:", 1)[1].strip()
                section.content = content
                section.generated_at = time.time()
                self._log("section_content", f"Final Answer 提取完成 ({len(content)} 字)",
                          section_index=section_index)
                return section

            # 检查是否有工具调用
            tool_call = self._parse_tool_call(resp)

            if tool_call and tool_calls_count < MAX_TOOL_CALLS_PER_SECTION:
                tool_name = tool_call.get("name", "")
                params = tool_call.get("parameters", {})

                self._log("tool_call", f"调用工具: {tool_name}",
                          section_index=section_index, tool_name=tool_name, params=params)

                # 执行工具
                t0 = time.time()
                result = await self._tools.execute_tool(tool_name, **params)
                duration_ms = round((time.time() - t0) * 1000)

                self._log("tool_result", f"{tool_name} 返回 ({duration_ms}ms, {len(result)} 字)",
                          section_index=section_index, tool_name=tool_name, duration_ms=duration_ms)

                tool_calls_count += 1
                section.tool_calls.append({
                    "name": tool_name, "params": params,
                    "result_length": len(result), "duration_ms": duration_ms,
                })

                # 添加 Observation
                observation = REACT_OBSERVATION_TEMPLATE.format(
                    tool_name=tool_name,
                    result=result[:3000],
                    calls_count=tool_calls_count,
                    max_calls=MAX_TOOL_CALLS_PER_SECTION,
                    MIN_TOOL_CALLS_PER_SECTION=MIN_TOOL_CALLS_PER_SECTION,
                )

                messages.append({"role": "assistant", "content": resp})
                messages.append({"role": "user", "content": observation})

            elif tool_calls_count >= MAX_TOOL_CALLS_PER_SECTION:
                # 已达工具调用上限，要求输出 Final Answer
                messages.append({"role": "assistant", "content": resp})
                messages.append({"role": "user", "content": (
                    f"你已调用 {tool_calls_count} 次工具（达到上限）。"
                    f"请基于已有数据，立即输出 Final Answer: 开头的章节内容。"
                )})

            else:
                # 无工具调用也无 Final Answer
                if tool_calls_count >= MIN_TOOL_CALLS_PER_SECTION:
                    section.content = resp.strip()
                    section.generated_at = time.time()
                    return section
                messages.append({"role": "assistant", "content": resp})
                messages.append({"role": "user", "content": (
                    "请调用工具获取数据。可用工具：trend_forge, market_panorama, quick_lookup, consumer_voice。\n"
                    "调用格式：<tool_call>{\"name\": \"工具名\", \"parameters\": {\"参数\": \"值\"}}</tool_call>"
                )})

        # ReACT 循环结束仍无 Final Answer，强制获取
        messages.append({"role": "user", "content": (
            "请立即基于已获取的所有数据，输出这个章节的完整内容。不需要再调用工具。"
        )})
        resp = await self._llm.chat(messages)
        section.content = resp.replace("Final Answer:", "").strip()
        section.generated_at = time.time()
        return section

    # ============================================================
    # Chat 对话
    # ============================================================

    async def chat(
        self,
        message: str,
        report_summary: str = "",
        chat_history: list[dict] | None = None,
    ) -> dict:
        """
        与报告助手对话。

        支持基于报告内容回答问题，必要时调用工具获取补充数据。
        最多 2 轮工具调用，保持响应速度。

        Args:
            message: 用户消息
            report_summary: 已生成报告的摘要文本
            chat_history: 之前的对话历史

        Returns:
            {
                "response": "回复内容",
                "tool_calls": [调用的工具列表],
                "sources": [引用的查询来源]
            }
        """
        tools_desc = "\n".join(
            f"- {t['name']}: {t['description']}"
            for t in ReportToolsService.TOOL_DEFINITIONS.values()
        )

        system_prompt = CHAT_SYSTEM_PROMPT.format(
            report_summary=report_summary[:5000],
            tools_desc=tools_desc,
        )

        messages = [{"role": "system", "content": system_prompt}]

        # 添加历史对话（最近 10 轮）
        if chat_history:
            for turn in chat_history[-10:]:
                messages.append({"role": turn.get("role", "user"), "content": turn.get("content", "")})

        messages.append({"role": "user", "content": message})

        tool_calls_made = []
        sources = []

        # 简化 ReACT 循环（最多 2 轮）
        for i in range(MAX_TOOL_CALLS_PER_CHAT + 1):
            resp = await self._llm.chat(messages)

            tool_call = self._parse_tool_call(resp)

            if tool_call and len(tool_calls_made) < MAX_TOOL_CALLS_PER_CHAT:
                tool_name = tool_call.get("name", "")
                params = tool_call.get("parameters", {})

                result = await self._tools.execute_tool(tool_name, **params)
                result_truncated = result[:1500]

                tool_calls_made.append({"name": tool_name, "parameters": params})
                sources.append(params.get("query", params.get("topic", tool_name)))

                messages.append({"role": "assistant", "content": resp})
                messages.append({"role": "user", "content": f"[工具结果] {tool_name}:\n{result_truncated}\n\n请基于以上结果回答。"})
            else:
                # 清除可能残留的 tool_call 标记
                clean_resp = re.sub(r'<tool_call>.*?</tool_call>', '', resp, flags=re.DOTALL).strip()
                return {
                    "response": clean_resp,
                    "tool_calls": tool_calls_made,
                    "sources": sources,
                }

        # 最终兜底
        final_resp = await self._llm.chat(messages)
        clean_resp = re.sub(r'<tool_call>.*?</tool_call>', '', final_resp, flags=re.DOTALL).strip()
        return {
            "response": clean_resp,
            "tool_calls": tool_calls_made,
            "sources": sources,
        }

    # ============================================================
    # 工具调用解析
    # ============================================================

    @staticmethod
    def _parse_tool_call(text: str) -> dict | None:
        """
        从 LLM 输出中解析工具调用。支持嵌套 JSON 参数。

        支持格式:
        - <tool_call>{"name": "...", "parameters": {...}}</tool_call>
        - 裸 JSON: {"name": "...", "parameters": {...}}
        """
        def _extract_json_object(s: str, start: int) -> str | None:
            """从 start 位置提取完整的 JSON 对象（支持嵌套大括号）"""
            if start >= len(s) or s[start] != '{':
                return None
            depth = 0
            in_str = False
            escape = False
            for i in range(start, len(s)):
                c = s[i]
                if escape:
                    escape = False
                    continue
                if c == '\\' and in_str:
                    escape = True
                    continue
                if c == '"' and not escape:
                    in_str = not in_str
                    continue
                if in_str:
                    continue
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        return s[start:i + 1]
            return None

        # 尝试 XML 格式
        xml_match = re.search(r'<tool_call>\s*', text)
        if xml_match:
            json_start = xml_match.end()
            json_str = _extract_json_object(text, json_start)
            if json_str:
                try:
                    call = json.loads(json_str)
                    if call.get("name") in VALID_TOOL_NAMES:
                        return call
                except json.JSONDecodeError:
                    pass

        # 尝试裸 JSON 格式（查找所有 { 开头的位置）
        for i, c in enumerate(text):
            if c == '{':
                json_str = _extract_json_object(text, i)
                if json_str and '"name"' in json_str:
                    try:
                        call = json.loads(json_str)
                        if call.get("name") in VALID_TOOL_NAMES:
                            return call
                    except json.JSONDecodeError:
                        continue

        return None

    @staticmethod
    def _extract_first_json(text: str) -> str | None:
        """从文本中提取第一个完整 JSON 对象（括号匹配，避免贪心正则）。"""
        for i, c in enumerate(text):
            if c != '{':
                continue
            depth = 0
            in_str = False
            esc = False
            for j in range(i, len(text)):
                ch = text[j]
                if esc:
                    esc = False
                    continue
                if ch == '\\' and in_str:
                    esc = True
                    continue
                if ch == '"' and not esc:
                    in_str = not in_str
                    continue
                if in_str:
                    continue
                if ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        return text[i:j + 1]
        return None
