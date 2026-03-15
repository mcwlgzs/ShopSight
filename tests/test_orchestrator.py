from __future__ import annotations

import pytest

from app.config import Settings
from app.core.orchestrator import TaskOrchestrator
from app.state.models import TaskStatus


@pytest.fixture
def demo_settings():
    return Settings(
        demo_mode=True,
        llm_api_key="sk-test",
        database_url="sqlite+aiosqlite://",
        max_forum_rounds=1,
    )


@pytest.mark.asyncio
async def test_orchestrator_demo_mode(demo_settings):
    """Full pipeline should complete in demo mode with MockLLM."""
    orch = TaskOrchestrator(demo_settings)
    state, html = await orch.execute("扫地机器人")

    assert state.status == TaskStatus.COMPLETED
    assert state.error is None
    assert len(html) > 100
    assert "ShopSight" in html


@pytest.mark.asyncio
async def test_orchestrator_produces_forum_messages(demo_settings):
    """Forum should accumulate messages from all agents."""
    orch = TaskOrchestrator(demo_settings)
    state, _ = await orch.execute("筋膜枪")

    assert len(state.forum_messages) > 0
    agent_names = {m.agent_name for m in state.forum_messages}
    assert "TrendAgent" in agent_names
    assert "ReviewAgent" in agent_names
    assert "CompetitorAgent" in agent_names


@pytest.mark.asyncio
async def test_orchestrator_stream_yields_events(demo_settings):
    """SSE stream should yield start, progress, and completion events."""
    orch = TaskOrchestrator(demo_settings)
    events = []
    async for event in orch.execute_stream("蓝牙耳机"):
        events.append(event)

    event_types = [e["event"] for e in events]
    assert "started" in event_types
    assert "completed" in event_types
