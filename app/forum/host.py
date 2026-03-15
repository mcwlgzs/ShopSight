"""论坛主持人模块。

通过 LLM 扮演论坛主持人角色，阅读所有 Agent 发言后总结分歧与盲区，
并生成下一轮研究引导方向，驱动多 Agent 协作深入讨论。
"""

from __future__ import annotations

import logging

from app.state.models import ForumMessage

logger = logging.getLogger(__name__)

FORUM_HOST_SYSTEM_PROMPT = """\
你是一个多 Agent 协作论坛的主持人。你的职责是：

1. 阅读所有 Agent 的发言，识别各方观点的**分歧点**和**信息盲区**
2. 总结当前讨论的关键发现，指出哪些结论已经形成共识
3. 提出 2-3 个具体的深入研究方向，引导 Agent 在下一轮中补充不足
4. 避免引导所有 Agent 趋同，鼓励从不同角度提供证据

请用中文回复，结构清晰，条理分明。\
"""

MAX_CONTEXT_CHARS = 6000


class ForumHost:
    """论坛主持人。基于 LLM 的多 Agent 讨论引导者。"""

    def __init__(self, llm_client) -> None:
        self._llm = llm_client

    async def guide(self, messages: list[ForumMessage], round_num: int) -> str:
        """根据当前轮次的所有发言，生成下一轮研究引导方向。"""
        conversation = self._format_messages(messages)
        if len(conversation) > MAX_CONTEXT_CHARS:
            conversation = self._compress(conversation)

        prompt = (
            f"以下是第 {round_num} 轮各 Agent 的发言记录：\n\n"
            f"{conversation}\n\n"
            f"请作为主持人，总结当前讨论成果，指出分歧和盲区，"
            f"并给出下一轮的研究引导方向。"
        )
        try:
            result = await self._llm.chat(
                [
                    {"role": "system", "content": FORUM_HOST_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ]
            )
            logger.info("Forum host generated guidance for round %d", round_num)
            return result
        except Exception as e:
            logger.warning("Forum host guidance failed for round %d: %s", round_num, e)
            return f"主持人提示：请各 Agent 在第 {round_num + 1} 轮中补充更多数据支撑和交叉验证。"

    @staticmethod
    def _format_messages(messages: list[ForumMessage]) -> str:
        lines: list[str] = []
        for msg in messages:
            lines.append(f"【{msg.agent_name}】(第{msg.round_num}轮):")
            lines.append(msg.content)
            lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _compress(text: str) -> str:
        """对超长对话做截断压缩：保留头部上下文 + 尾部最新发言。"""
        head = text[:MAX_CONTEXT_CHARS // 3]
        tail = text[-(MAX_CONTEXT_CHARS * 2 // 3):]
        return f"{head}\n\n...(中间内容已省略)...\n\n{tail}"
