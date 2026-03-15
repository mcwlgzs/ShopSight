from __future__ import annotations

import os

import pytest

os.environ["DEMO_MODE"] = "true"
os.environ["LLM_API_KEY"] = "sk-test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"


@pytest.fixture
def settings():
    from app.config import Settings
    return Settings(demo_mode=True, llm_api_key="sk-test", database_url="sqlite+aiosqlite://")


@pytest.fixture
def mock_llm():
    from app.llm.mock import MockLLMClient
    return MockLLMClient()
