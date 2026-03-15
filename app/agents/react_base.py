"""ReAct Agent 基类 - 支持智能工具选择。

基于 ReAct (Reason + Act) 模式：
- Thought: 分析当前情况，决定下一步行动
- Action: 选择并调用工具
- Observation: 观察工具返回结果
- 循环直到得到满意答案
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.forum.engine import ForumEngine
from app.rag.retriever import Retriever
from app.state.models import AgentOutput, AgentRole
from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


# ReAct 循环配置
MAX_REACT_STEPS = 5
REACT_TIMEOUT = 30  # 单步超时秒数


@dataclass
class ReActStep:
    """ReAct 单步执行记录。"""
    step: int
    thought: str
    action: str | None = None
    action_input: dict | None = None
    observation: str | None = None
    error: str | None = None


@dataclass
class ToolChoice:
    """工具选择决策。"""
    tool_name: str
    reasoning: str
    parameters: dict = field(default_factory=dict)


class ReActAgentBase(ABC):
    """支持 ReAct 循环的 Agent 基类。

    工作流程：
    1. 理解任务目标
    2. Thought: 分析需要什么信息
    3. Action: 选择工具并执行
    4. Observation: 观察结果
    5. 重复直到任务完成
    """

    name: str
    role: AgentRole
    system_prompt: str

    def __init__(
        self,
        llm_client,
        tools: list[BaseTool] | None = None,
        retriever: Retriever | None = None,
    ) -> None:
        self._llm = llm_client
        self._tools = {t.name: t for t in (tools or [])}
        self._retriever = retriever
        self._sections: list[str] = []
        self._react_history: list[ReActStep] = []

    @abstractmethod
    def get_task_objective(self, query: str) -> str:
        """定义 Agent 的任务目标。"""
        ...

    def _build_tools_description(self) -> str:
        """构建工具描述。"""
        if not self._tools:
            return "无工具可用"

        lines = ["可用工具："]
        for name, tool in self._tools.items():
            lines.append(f"- {name}: {tool.description}")
        return "\n".join(lines)

    def _build_react_system_prompt(self) -> str:
        """构建 ReAct 模式的系统提示。"""
        tools_desc = self._build_tools_description()

        return f"""你是 {self.name}，专注于 {self.role.value} 领域。

任务目标：{self.get_task_objective('{{query}}')}

{tools_desc}

请按照以下格式思考和行动：
Thought: 分析当前情况，决定下一步需要做什么
Action: 调用工具名称（如 web_search）或 "finish"
Action Input: {{"query": "搜索内容"}}
Observation: 工具返回的结果（系统填充）

规则：
1. 每一步都要先思考(Thought)，再决定是否调用工具(Action)
2. 如果已有足够信息完成任务，输出 "Action: finish"
3. 调用工具后等待 Observation，再进行下一轮思考
4. 最终输出完整的分析报告"""

    async def _call_tool(self, tool_name: str, **kwargs) -> str:
        """调用工具。"""
        tool = self._tools.get(tool_name)
        if not tool:
            return f"错误：未找到工具 {tool_name}"

        try:
            result = await tool.execute(**kwargs)
            return result
        except Exception as e:
            logger.warning("[%s] 工具 %s 执行失败: %s", self.name, tool_name, e)
            return f"工具执行错误: {e}"

    def _parse_action(self, response: str) -> tuple[str, dict | None]:
        """解析 LLM 响应中的 Action。

        Returns:
            (action, action_input) 元组
        """
        # 匹配 Action: tool_name 或 Action: tool_name
        action_match = re.search(r'(?:Thought:.*?\n)?Action:\s*(\w+)', response, re.IGNORECASE | re.DOTALL)
        if not action_match:
            return "finish", {}

        action = action_match.group(1).strip().lower()
        if action == "finish":
            return "finish", {}

        # 解析 Action Input（JSON 格式）
        input_match = re.search(r'Action Input:\s*(\{[\s\S]*?\})', response)
        if input_match:
            try:
                params = json.loads(input_match.group(1))
                return action, params
            except json.JSONDecodeError:
                pass

        return action, {}

    async def run_react(self, query: str, max_steps: int = MAX_REACT_STEPS) -> str:
        """使用 ReAct 模式执行任务。"""
        self._react_history.clear()

        system_prompt = self._build_react_system_prompt()
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"任务：{query}\n\n请开始分析。"}
        ]

        final_result = ""

        for step in range(max_steps):
            # 调用 LLM
            try:
                response = await asyncio.wait_for(
                    self._llm.chat(messages),
                    timeout=REACT_TIMEOUT
                )
            except asyncio.TimeoutError:
                logger.warning("[%s] Step %d timeout", self.name, step)
                break
            except Exception as e:
                logger.error("[%s] Step %d error: %s", self.name, step, e)
                break

            # 解析 Action
            action, action_input = self._parse_action(response)
            thought_match = re.search(r'Thought:\s*(.+?)(?:\nAction:|$)', response, re.DOTALL)
            thought = thought_match.group(1).strip() if thought_match else ""

            step_record = ReActStep(step=step + 1, thought=thought, action=action, action_input=action_input)
            self._react_history.append(step_record)

            # 执行 Action
            if action == "finish":
                # 提取最终结果
                final_match = re.search(r'Final:\s*([\s\S]+)', response)
                final_result = final_match.group(1).strip() if final_match else response
                break

            # 调用工具
            observation = await self._call_tool(action, **action_input)
            step_record.observation = observation

            # 添加到对话历史
            messages.append({"role": "assistant", "content": response})
            messages.append({"role": "user", "content": f"Observation: {observation[:500]}"})

        if not final_result:
            # 如果没有完成，汇总所有 observation
            final_result = "\n\n".join(
                f"Step {s.step}: {s.observation or s.thought}"
                for s in self._react_history if s.observation
            )

        return final_result

    def get_react_history(self) -> list[ReActStep]:
        """获取 ReAct 执行历史。"""
        return list(self._react_history)


# ------------------------------------------------------------------
# 兼容原有接口
# ------------------------------------------------------------------

class LegacyAgentAdapter:
    """将 ReAct Agent 适配为原有接口。"""

    def __init__(self, react_agent: ReActAgentBase) -> None:
        self._agent = react_agent
        self.name = react_agent.name
        self.role = react_agent.role

    async def run(self, query: str, forum: ForumEngine, max_rounds: int = 2) -> AgentOutput:
        """执行完整流程。"""
        # 使用 ReAct 模式搜索
        result = await self._agent.run_react(query)

        # 发布到论坛
        await forum.post(self.name, result)

        return AgentOutput(
            agent_name=self.name,
            role=self.role,
            summary=result,
            raw_sections=[result],
        )
