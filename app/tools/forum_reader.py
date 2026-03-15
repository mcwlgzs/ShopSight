from __future__ import annotations

import logging

from app.tools.base import BaseTool

logger = logging.getLogger(__name__)


class ForumReaderTool(BaseTool):
    """Reads messages from the forum for cross-agent communication.

    This tool is injected with a reference to the ForumEngine at runtime
    so each agent can read what others have posted.
    """

    name = "forum_reader"
    description = "读取论坛中其他 Agent 的发言和主持人引导"

    def __init__(self) -> None:
        self._forum = None

    def bind_forum(self, forum) -> None:
        self._forum = forum

    async def execute(self, *, round_num: int = -1, **kwargs) -> str:
        if self._forum is None:
            return "论坛未绑定，无法读取。"
        return self._forum.get_transcript(round_num=round_num)
