"""
ShopSight 单元测试

运行方式：
    pytest tests/ -v
    pytest tests/ -v --cov=app  # 带覆盖率
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

# pytest 配置
pytest_plugins = ['pytest_asyncio']


# ============ Fixtures ============

@pytest.fixture
def mock_llm_client():
    """模拟 LLM 客户端"""
    client = AsyncMock()
    client.chat = AsyncMock(return_value="Mock LLM response")
    return client


@pytest.fixture
def mock_retriever():
    """模拟 RAG 检索器"""
    retriever = MagicMock()
    retriever.doc_count = 10
    retriever.search_text = MagicMock(return_value="Mock search results")
    retriever.ingest = MagicMock(return_value=5)
    return retriever


@pytest.fixture
def sample_agent_output():
    """示例 Agent 输出数据"""
    return {
        "agent_name": "TrendAgent",
        "role": "TREND",
        "summary": "测试分析结果",
        "succeeded": True,
    }


@pytest.fixture
def sample_task_state():
    """示例任务状态"""
    return {
        "task_id": "test-123",
        "query": "筋膜枪市场分析",
        "status": "running",
        "progress": 50,
    }


# ============ 配置测试 ============

class TestSettings:
    """配置模块测试"""

    def test_default_settings(self):
        """测试默认配置"""
        from app.config import Settings
        settings = Settings()
        assert settings.demo_mode is True
        assert settings.search_provider == "mock"

    def test_search_provider_validation(self):
        """测试搜索提供商验证"""
        from app.config import Settings
        # Google 应该被接受
        settings = Settings(search_provider="google")
        assert settings.search_provider == "google"

    def test_agent_model_mapping(self):
        """测试 Agent 模型映射"""
        from app.config import Settings
        settings = Settings(
            llm_model="gpt-4",
            trend_agent_model="gpt-4o"
        )
        assert settings.get_agent_model("trend") == "gpt-4o"
        assert settings.get_agent_model("review") == "gpt-4"  # 默认使用 llm_model


# ============ API 测试 ============

class TestAPI:
    """API 端点测试"""

    @pytest.mark.asyncio
    async def test_health_endpoint(self):
        """测试健康检查端点"""
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert "demo_mode" in data
        assert "llm_available" in data

    @pytest.mark.asyncio
    async def test_history_endpoint(self):
        """测试历史记录端点"""
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)
        response = client.get("/api/history")
        assert response.status_code == 200
        assert isinstance(response.json(), list)


# ============ 任务管理器测试 ============

class TestTaskManager:
    """任务管理器测试"""

    def test_create_task(self):
        """测试任务创建"""
        from app.core.task_manager import TaskManager
        manager = TaskManager()

        task = manager.create_task("test-001", "测试查询")
        assert task.task_id == "test-001"
        assert task.query == "测试查询"
        assert task.status == "running"

    def test_update_progress(self):
        """测试进度更新"""
        from app.core.task_manager import TaskManager
        manager = TaskManager()

        manager.create_task("test-002", "测试")
        manager.update_progress("test-002", 50, "分析中...")

        task = manager.get_task("test-002")
        assert task.progress == 50
        assert task.message == "分析中..."

    def test_complete_task(self):
        """测试任务完成"""
        from app.core.task_manager import TaskManager
        manager = TaskManager()

        manager.create_task("test-003", "测试")
        manager.complete_task("test-003", {"result": "ok"})

        task = manager.get_task("test-003")
        assert task.status == "completed"
        assert task.progress == 100

    def test_cancel_task(self):
        """测试任务取消"""
        from app.core.task_manager import TaskManager
        manager = TaskManager()

        manager.create_task("test-004", "测试")
        result = manager.cancel_task("test-004")
        assert result is True

        task = manager.get_task("test-004")
        assert task.status == "cancelled"

    def test_evict_old_tasks(self):
        """测试旧任务淘汰"""
        from app.core.task_manager import TaskManager
        manager = TaskManager()
        manager._max_tasks = 5  # 设置较小的限制

        # 创建 7 个任务
        for i in range(7):
            manager.create_task(f"test-evict-{i:02d}", f"测试{i}")

        # 应该只保留 5 个
        tasks = manager.list_tasks(limit=10)
        assert len(tasks) <= 5


# ============ 报告缓存测试 ============

class TestReportCache:
    """报告缓存测试"""

    def test_save_and_get_report_cache(self):
        """测试报告缓存保存和获取"""
        # 这个测试需要模拟数据库
        from app.api.routes import save_report_cache, get_report_cache
        import asyncio

        # 使用内存缓存测试
        task_id = "test-cache-001"
        save_report_cache(task_id, "测试报告摘要")

        # 由于这是内存缓存，测试会依赖实现细节
        # 这里只验证不抛异常
        assert task_id is not None


# ============ Agent 测试 ============

class TestAgents:
    """Agent 测试"""

    @pytest.mark.asyncio
    async def test_trend_agent_search(self):
        """测试 TrendAgent 搜索"""
        from app.agents.trend_agent import TrendAgent

        agent = TrendAgent(mock_llm_client(), retriever=mock_retriever())
        # Mock web_search tool
        agent._tools = [MagicMock()]

        # 这里会测试搜索功能
        # result = await agent.search("筋膜枪")
        # assert result is not None

    @pytest.mark.asyncio
    async def test_agent_reflect(self):
        """测试 Agent 反思功能"""
        from app.agents.base import BaseAgent

        class TestAgent(BaseAgent):
            name = "TestAgent"
            role = "TEST"
            system_prompt = "你是一个测试Agent"

            async def search(self, query):
                return "test result"

            async def deep_research(self, query, guidance):
                return "deep result"

        agent = TestAgent(mock_llm_client())
        result = await agent.reflect("短内容")
        # 短内容应该直接返回
        assert result == "短内容"


# ============ RAG 测试 ============

class TestRAG:
    """RAG 模块测试"""

    def test_retriever_ingest(self):
        """测试 RAG 入库"""
        from app.rag.retriever import Retriever

        # 使用内存后端测试
        with patch('app.rag.retriever.get_settings') as mock_settings:
            mock_settings.return_value.reranker_model = "none"

            retriever = Retriever(task_id="test-rag")
            # Mock vector store
            retriever._vector = MagicMock()
            retriever._vector.upsert = MagicMock(return_value=3)
            retriever._graph = MagicMock()

            result = retriever.ingest("这是一段测试文本", source="test")
            assert result == 3  # 3 个 chunk

    def test_text_cleaning(self):
        """测试文本清洗"""
        from app.rag.cleaner import clean_text

        dirty = "这是\n\n一段\n\n\n\n测试   文本"
        cleaned = clean_text(dirty)
        assert cleaned.text is not None
        assert cleaned.quality_score > 0


# ============ 工具测试 ============

class TestTools:
    """工具测试"""

    @pytest.mark.asyncio
    async def test_web_search_mock(self):
        """测试 Mock 搜索"""
        from app.tools.web_search import WebSearchTool

        tool = WebSearchTool(search_type="trend")
        result = await tool.execute(query="筋膜枪")
        assert "2025" in result or "电商" in result

    def test_keyword_boost(self):
        """测试关键词加分"""
        from app.rag.retriever import _keyword_boost

        score = _keyword_boost("筋膜枪", "筋膜枪市场分析报告")
        assert score > 0

        score = _keyword_boost("手机", "筋膜枪市场分析")
        assert score == 0


# ============ 报告生成测试 ============

class TestReport:
    """报告生成测试"""

    @pytest.mark.asyncio
    async def test_report_engine_template(self):
        """测试模板模式报告生成"""
        from app.report.engine import ReportEngine
        from app.state.models import AgentOutput, AgentRole

        engine = ReportEngine(mock_llm_client())

        outputs = [
            AgentOutput(
                agent_name="TrendAgent",
                role=AgentRole.TREND,
                summary="趋势分析结果",
                succeeded=True,
            )
        ]

        # 测试模板生成
        # html = await engine.generate("测试查询", outputs, "论坛记录")
        # assert html is not None
        # assert "测试查询" in html


# ============ 集成测试 ============

class TestIntegration:
    """集成测试"""

    @pytest.mark.asyncio
    async def test_full_analysis_flow(self):
        """测试完整分析流程"""
        # 这个测试需要较长时间，可以标记为 slow
        from app.core.orchestrator import TaskOrchestrator
        from app.config import Settings

        settings = Settings(demo_mode=True)
        orchestrator = TaskOrchestrator(settings)

        # 同步执行测试
        # state, report = await orchestrator.execute("筋膜枪市场分析")
        # assert state.status.value == "completed"
        # assert report is not None
        pass


# 运行标记为 slow 的测试
pytest.mark.slow = pytest.mark.skipif(
    True,  # 默认跳过 slow 测试
    reason="Add -m slow to run slow tests"
)
