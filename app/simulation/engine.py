"""
仿真引擎 - 多智能体交互模拟。

参考 MiroFish 的 SimulationManager 和 SimulationRunner：
1. SimulationManager - 管理仿真会话、状态
2. SimulationRunner - 执行仿真轮次、收集交互结果
3. 并行仿真支持
"""

from __future__ import annotations

import asyncio
import logging
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from app.agents.profile_generator import AgentProfile, BehaviorSimulator, ProfileGenerator
from app.llm.client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class SimulationRound:
    """单轮仿真结果。"""
    round_id: str = ""
    round_number: int = 0
    context: str = ""           # 本轮讨论话题
    interactions: list[dict[str, Any]] = field(default_factory=list)  # 各智能体的发言
    summary: str = ""           # 本轮总结
    timestamp: str = ""

    def __post_init__(self):
        if not self.round_id:
            self.round_id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


@dataclass
class SimulationSession:
    """仿真会话。"""
    id: str = ""
    task_id: str = ""           # 关联的任务 ID
    topic: str = ""             # 仿真主题
    profiles: list[dict[str, Any]] = field(default_factory=list)  # 智能体人设
    rounds: list[SimulationRound] = field(default_factory=list)
    status: str = "pending"     # pending / running / completed / failed
    created_at: str = ""
    completed_at: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.created_at:
            self.created_at = datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "topic": self.topic,
            "profile_count": len(self.profiles),
            "round_count": len(self.rounds),
            "status": self.status,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


class SimulationRunner:
    """
    仿真运行器。

    执行多智能体交互模拟：
    1. 初始化智能体人设
    2. 每一轮让各智能体对话题发表观点
    3. 收集交互结果，生成轮次总结
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_rounds: int = 5,
    ) -> None:
        self._llm = llm_client
        self._max_rounds = max_rounds

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    async def run_simulation(
        self,
        topic: str,
        context: str,
        num_agents: int = 5,
    ) -> SimulationSession:
        """
        运行完整仿真。

        Args:
            topic: 仿真主题
            context: 初始上下文/背景信息
            num_agents: 智能体数量

        Returns:
            仿真会话结果
        """
        session = SimulationSession(topic=topic)

        # 1. 生成智能体人设
        generator = ProfileGenerator(self.llm)
        profiles = await generator.generate_profiles(topic, num_agents)
        session.profiles = [p.to_dict() for p in profiles]
        logger.info(f"SimulationRunner: 生成了 {len(profiles)} 个智能体")

        # 2. 执行多轮仿真
        simulator = BehaviorSimulator(self.llm)
        current_context = context

        for round_num in range(1, self._max_rounds + 1):
            round_result = await self._run_round(
                round_num=round_num,
                profiles=profiles,
                simulator=simulator,
                context=current_context,
            )
            session.rounds.append(round_result)

            # 更新上下文（加入本轮讨论）
            current_context = self._update_context(
                current_context, round_result.summary, round_num
            )

            # 短暂休息，避免 API 过载
            if round_num < self._max_rounds:
                await asyncio.sleep(0.5)

        session.status = "completed"
        session.completed_at = datetime.now().isoformat()

        return session

    async def _run_round(
        self,
        round_num: int,
        profiles: list[AgentProfile],
        simulator: BehaviorSimulator,
        context: str,
    ) -> SimulationRound:
        """执行单轮仿真。"""
        round_obj = SimulationRound(round_number=round_num, context=context)

        # 随机决定本轮讨论角度
        discussion_angles = [
            "产品优缺点分析",
            "价格和性价比讨论",
            "品牌和品质对比",
            "用户体验和口碑",
            "未来发展趋势",
        ]
        angle = random.choice(discussion_angles)

        # 智能体依次发言
        random.shuffle(profiles)  # 随机顺序发言

        for profile in profiles:
            interaction = await self._simulate_agent_turn(
                profile=profile,
                simulator=simulator,
                context=context,
                angle=angle,
                other_opinions=round_obj.interactions,
            )
            round_obj.interactions.append(interaction)

        # 生成轮次总结
        round_obj.summary = await self._generate_round_summary(
            round_num, round_obj.interactions, context
        )

        return round_obj

    async def _simulate_agent_turn(
        self,
        profile: AgentProfile,
        simulator: BehaviorSimulator,
        context: str,
        angle: str,
        other_opinions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """模拟单个智能体的一轮发言。"""
        # 构建上下文（包括前序观点）
        full_context = f"{context}\n\n本轮讨论角度：{angle}"

        if other_opinions:
            others_view = "\n".join([
                f"- {o['agent_name']}：{o['content'][:80]}..."
                for o in other_opinions[-3:]
            ])
            full_context += f"\n\n其他人的观点：\n{others_view}"

        # 生成发言内容
        if self.llm:
            content = await simulator.simulate_interaction(profile, full_context, "comment")
        else:
            content = f"关于{angle}，我认为{profile.persona[:10]}...（模拟发言）"

        return {
            "agent_id": profile.id,
            "agent_name": profile.name,
            "persona_type": profile.persona[:20],
            "content": content,
            "angle": angle,
            "timestamp": datetime.now().isoformat(),
        }

    async def _generate_round_summary(
        self,
        round_num: int,
        interactions: list[dict[str, Any]],
        context: str,
    ) -> str:
        """生成轮次总结。"""
        if not self.llm:
            return f"第 {round_num} 轮讨论完成，参与者表达了不同观点。"

        # 汇总各方观点
        opinions_text = "\n".join([
            f"{i+1}. {i['agent_name']}: {i['content'][:100]}..."
            for i in interactions
        ])

        prompt = f"""根据以下多智能体讨论，生成一段 50-100 字的总结：
{opinions_text}

请概括本轮讨论的主要观点和分歧。只返回总结文字。"""

        try:
            response = await self.llm.chat([{"role": "user", "content": prompt}])
            return (response.content if hasattr(response, 'content') else str(response)).strip()[:150]
        except Exception as e:
            logger.warning(f"LLM 轮次总结生成失败: {e}")
            return f"第 {round_num} 轮讨论完成"

    def _update_context(
        self,
        previous_context: str,
        round_summary: str,
        round_num: int,
    ) -> str:
        """更新上下文，为下一轮做准备。"""
        return f"{previous_context}\n\n[第 {round_num} 轮总结] {round_summary}"


class SimulationManager:
    """
    仿真管理器。

    负责：
    1. 创建和管理仿真会话
    2. 并行运行多个仿真
    3. 收集仿真结果
    """

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self._llm = llm_client
        self._sessions: dict[str, SimulationSession] = {}

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            from app.llm.client import get_llm_client
            self._llm = get_llm_client()
        return self._llm

    def create_session(
        self,
        task_id: str,
        topic: str,
    ) -> SimulationSession:
        """创建仿真会话。"""
        session = SimulationSession(task_id=task_id, topic=topic)
        self._sessions[session.id] = session
        return session

    async def run_session(
        self,
        session: SimulationSession,
        context: str,
        num_agents: int = 5,
        max_rounds: int = 5,
    ) -> SimulationSession:
        """运行仿真会话。"""
        runner = SimulationRunner(self.llm, max_rounds=max_rounds)
        result = await runner.run_simulation(
            topic=session.topic,
            context=context,
            num_agents=num_agents,
        )

        # 更新会话
        session.profiles = result.profiles
        session.rounds = result.rounds
        session.status = result.status
        session.completed_at = result.completed_at

        return session

    def get_session(self, session_id: str) -> Optional[SimulationSession]:
        """获取会话。"""
        return self._sessions.get(session_id)

    def list_sessions(self, task_id: str) -> list[SimulationSession]:
        """列出任务的会话。"""
        return [s for s in self._sessions.values() if s.task_id == task_id]

    def get_simulation_summary(
        self,
        session: SimulationSession,
    ) -> dict[str, Any]:
        """获取仿真总结。"""
        all_interactions = []
        for round_obj in session.rounds:
            all_interactions.extend(round_obj.interactions)

        return {
            "session_id": session.id,
            "topic": session.topic,
            "agent_count": len(session.profiles),
            "round_count": len(session.rounds),
            "total_interactions": len(all_interactions),
            "status": session.status,
            "rounds_summary": [
                {
                    "round": r.round_number,
                    "summary": r.summary,
                    "participants": len(r.interactions),
                }
                for r in session.rounds
            ],
        }


async def run_simulation(
    task_id: str,
    topic: str,
    context: str,
    num_agents: int = 5,
    max_rounds: int = 5,
    llm_client: Optional[LLMClient] = None,
) -> dict[str, Any]:
    """
    便捷函数：运行仿真。

    Args:
        task_id: 任务 ID
        topic: 仿真主题
        context: 上下文/背景
        num_agents: 智能体数量
        max_rounds: 最大轮数
        llm_client: LLM 客户端

    Returns:
        仿真结果
    """
    manager = SimulationManager(llm_client)
    session = manager.create_session(task_id, topic)
    result = await manager.run_session(
        session, context, num_agents, max_rounds
    )
    return manager.get_simulation_summary(result)
