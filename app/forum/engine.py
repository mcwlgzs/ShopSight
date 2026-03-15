"""论坛引擎模块。

管理多 Agent 协作论坛，支持 Agent 发帖、主持人（LLM）生成引导语、
按轮次获取发言记录等。通过异步锁保证并发安全，并缓存每轮引导语。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.forum.host import ForumHost
from app.state.models import ForumMessage

logger = logging.getLogger(__name__)


class ForumEngine:
    """多 Agent 论坛协作引擎。

    负责协调 Agent 发帖、主持人分析发言并生成下一轮引导语，
    确保多视角交叉验证与讨论深度。
    """

    def __init__(self, host: ForumHost) -> None:
        """初始化论坛引擎，注入主持人实例。"""
        self._host = host
        self._messages: list[ForumMessage] = []
        self._guidance_cache: dict[int, str] = {}  # 按轮次缓存主持人引导语
        self._lock = asyncio.Lock()
        self._current_round = 0

    async def post(self, agent_name: str, content: str) -> None:
        """Agent 发帖：将发言追加到当前轮次的消息列表，线程安全。"""
        async with self._lock:  # 保证并发发帖时的数据一致性
            msg = ForumMessage(
                agent_name=agent_name,
                content=content,
                round_num=self._current_round,
                timestamp=datetime.now(timezone.utc),
            )
            self._messages.append(msg)
            logger.info(
                "Forum: %s posted in round %d (%d chars)",
                agent_name,
                self._current_round,
                len(content),
            )

    async def generate_guidance(self) -> str:
        """生成当前轮次的主持人引导语。若已缓存则直接返回，否则调用 host 生成并推进轮次。"""
        async with self._lock:
            if self._current_round in self._guidance_cache:
                return self._guidance_cache[self._current_round]

            guidance = await self._host.guide(self._messages, self._current_round)
            self._guidance_cache[self._current_round] = guidance
            self._current_round += 1
            return guidance

    async def read_guidance(self) -> str:
        """读取上一轮的主持人引导语，供 Agent 参考。"""
        latest_round = self._current_round - 1
        return self._guidance_cache.get(latest_round, "尚无主持人引导，请先进行初步分析。")

    def get_transcript(self, round_num: int = -1) -> str:
        """获取论坛发言记录文本。round_num=-1 表示全部轮次，>=0 表示指定轮次。"""
        msgs = self._messages
        if round_num >= 0:
            msgs = [m for m in msgs if m.round_num == round_num]

        if not msgs:
            return "论坛暂无发言记录。"

        lines: list[str] = []
        for msg in msgs:
            lines.append(f"[{msg.agent_name}] (第{msg.round_num}轮):")
            lines.append(msg.content)
            lines.append("---")
        return "\n".join(lines)

    def get_all_messages(self) -> list[ForumMessage]:
        """返回所有论坛消息的副本。"""
        return list(self._messages)

    @property
    def current_round(self) -> int:
        """当前轮次编号。"""
        return self._current_round

    @property
    def message_count(self) -> int:
        """消息总数。"""
        return len(self._messages)
