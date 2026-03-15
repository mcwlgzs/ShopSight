"""社交媒体数据搜索工具。

支持抖音、小红书等国内平台的数据采集。
"""
from __future__ import annotations

import json
import random
from typing import Any

from app.tools.base import BaseTool, ToolResult


class DouyinSearchTool(BaseTool):
    """抖音数据搜索工具。

    采集抖音平台的以下数据：
    - 话题热度
    - 视频热度榜
    - 搜索趋势
    - 热门评论

    注意：当前为模拟数据，实际使用需接入抖音开放平台 API。
    """

    name = "douyin_search"
    description = "抖音数据搜索 - 获取抖音话题热度、视频热度、搜索趋势等数据"

    def __init__(self) -> None:
        super().__init__()
        self._mock_data = self._load_mock_data()

    def _load_mock_data(self) -> dict[str, Any]:
        """加载模拟数据。"""
        return {
            "topics": [
                {"name": "#筋膜枪推荐", "views": 2850000, "posts": 12500},
                {"name": "#健身必备", "views": 1520000, "posts": 8900},
                {"name": "#筋膜枪测评", "views": 980000, "posts": 5600},
                {"name": "#放松肌肉", "views": 756000, "posts": 4200},
                {"name": "#运动恢复", "views": 620000, "posts": 3100},
            ],
            "videos": [
                {"title": "筋膜枪使用教程", "likes": 45600, "comments": 1230, "shares": 8900},
                {"title": "5款筋膜枪横评", "likes": 32100, "comments": 890, "shares": 5600},
                {"title": "健身博主推荐筋膜枪", "likes": 28500, "comments": 670, "shares": 4300},
                {"title": "筋膜枪选购指南", "likes": 21800, "comments": 450, "shares": 3200},
            ],
            "keywords": [
                {"word": "筋膜枪推荐", "index": 100},
                {"word": "筋膜枪有用吗", "index": 78},
                {"word": "筋膜枪哪个牌子好", "index": 65},
                {"word": "筋膜枪使用方法", "index": 52},
                {"word": "筋膜枪选购", "index": 45},
            ],
        }

    async def execute(self, query: str, data_type: str = "all") -> ToolResult:
        """执行抖音数据搜索。

        Args:
            query: 搜索关键词
            data_type: 数据类型 (topics/videos/keywords/all)

        Returns:
            ToolResult: 搜索结果
        """
        self.logger.info(f"抖音搜索: {query}, 类型: {data_type}")

        # 模拟搜索延迟
        await self._simulate_delay()

        result = self._format_result(query, data_type)
        return ToolResult(success=True, data=result, message="")

    def _format_result(self, query: str, data_type: str) -> str:
        """格式化搜索结果。"""
        topics = self._mock_data["topics"]
        videos = self._mock_data["videos"]
        keywords = self._mock_data["keywords"]

        lines = [f"【抖音数据 - {query}】\n"]

        if data_type in ("topics", "all"):
            lines.append("## 热门话题")
            for t in topics[:5]:
                lines.append(f"- {t['name']}: {t['views']:,} 次浏览, {t['posts']:,} 条笔记")

        if data_type in ("videos", "all"):
            lines.append("\n## 热门视频")
            for v in videos[:4]:
                lines.append(f"- {v['title']}: 👍{v['likes']:,} 💬{v['comments']:,} 🔗{v['shares']:,}")

        if data_type in ("keywords", "all"):
            lines.append("\n## 搜索关键词热度")
            for k in keywords:
                lines.append(f"- {k['word']}: {k['index']}")

        return "\n".join(lines)

    async def _simulate_delay(self) -> None:
        """模拟 API 延迟。"""
        import asyncio
        await asyncio.sleep(random.uniform(0.3, 0.8))


class XiaohongshuSearchTool(BaseTool):
    """小红书数据搜索工具。

    采集小红书平台的以下数据：
    - 笔记热度
    - 爆款笔记分析
    - 博主分析
    - 关键词趋势

    注意：当前为模拟数据，实际使用需接入小红书开放平台 API。
    """

    name = "xiaohongshu_search"
    description = "小红书数据搜索 - 获取小红书笔记热度、爆款分析、关键词趋势等数据"

    def __init__(self) -> None:
        super().__init__()
        self._mock_data = self._load_mock_data()

    def _load_mock_data(self) -> dict[str, Any]:
        """加载模拟数据。"""
        return {
            "notes": [
                {"title": "筋膜枪真实使用感受分享", "likes": 12800, "comments": 456, "collects": 8900},
                {"title": "学生党平价筋膜枪推荐", "likes": 9800, "comments": 320, "collects": 7200},
                {"title": "健身房必备筋膜枪", "likes": 8500, "comments": 280, "collects": 6100},
                {"title": "筋膜枪使用技巧大公开", "likes": 7200, "comments": 210, "collects": 5400},
            ],
            "tags": [
                {"name": "筋膜枪", "count": 125600, "engagement": 8.5},
                {"name": "健身", "count": 89200, "engagement": 7.2},
                {"name": "放松", "count": 45600, "engagement": 6.8},
                {"name": "运动恢复", "count": 38900, "engagement": 7.5},
                {"name": "测评", "count": 32100, "engagement": 8.1},
            ],
            "influencers": [
                {"name": "健身教练小王", "followers": 285000, "avg_likes": 12500},
                {"name": "运动康复师小李", "followers": 156000, "avg_likes": 8900},
                {"name": "数码测评员", "followers": 98000, "avg_likes": 5600},
            ],
        }

    async def execute(self, query: str, data_type: str = "all") -> ToolResult:
        """执行小红书数据搜索。

        Args:
            query: 搜索关键词
            data_type: 数据类型 (notes/tags/influencers/all)

        Returns:
            ToolResult: 搜索结果
        """
        self.logger.info(f"小红书搜索: {query}, 类型: {data_type}")

        # 模拟搜索延迟
        await self._simulate_delay()

        result = self._format_result(query, data_type)
        return ToolResult(success=True, data=result, message="")

    def _format_result(self, query: str, data_type: str) -> str:
        """格式化搜索结果。"""
        notes = self._mock_data["notes"]
        tags = self._mock_data["tags"]
        influencers = self._mock_data["influencers"]

        lines = [f"【小红书数据 - {query}】\n"]

        if data_type in ("notes", "all"):
            lines.append("## 热门笔记")
            for n in notes[:4]:
                lines.append(
                    f"- {n['title']}: 👍{n['likes']:,} 💬{n['comments']:,} ⭐{n['collects']:,}"
                )

        if data_type in ("tags", "all"):
            lines.append("\n## 热门标签")
            for t in tags[:5]:
                lines.append(f"- #{t['name']}: {t['count']:,} 篇笔记, 互动率 {t['engagement']}%")

        if data_type in ("influencers", "all"):
            lines.append("\n## 热门博主")
            for i in influencers[:3]:
                lines.append(
                    f"- {i['name']}: {i['followers']:,} 粉丝, 平均👍{i['avg_likes']:,}"
                )

        return "\n".join(lines)

    async def _simulate_delay(self) -> None:
        """模拟 API 延迟。"""
        import asyncio
        await asyncio.sleep(random.uniform(0.3, 0.8))


def get_social_search_tool(platform: str) -> BaseTool | None:
    """获取社交媒体搜索工具。

    Args:
        platform: 平台名称 (douyin/xiaohongshu)

    Returns:
        对应的搜索工具实例
    """
    tools = {
        "douyin": DouyinSearchTool,
        "xiaohongshu": XiaohongshuSearchTool,
    }
    tool_class = tools.get(platform.lower())
    return tool_class() if tool_class else None
