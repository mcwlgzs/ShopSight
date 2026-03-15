"""
任务编排器 - ShopSight 分析流水线的核心调度中枢。

负责完整的 RAG 增强分析流程：
1. 创建共享 Retriever（每个任务独立的向量知识库）
2. 并行启动三个专业 Agent（Web搜索 → RAG入库 → 语义检索 → LLM分析）
3. ForumEngine 多轮论坛辩论（LLM主持人引导交叉验证）
4. 收集结果（优雅降级：部分 Agent 失败不影响整体）
5. RAG 知识注入报告生成

特性：
- TaskManager 集成（全局任务状态追踪）
- AgentLog 记录（每步操作可追溯）
- SSE 推送 RAG 状态事件
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import AsyncIterator

from app.agents.competitor_agent import CompetitorAgent
from app.agents.review_agent import ReviewAgent
from app.agents.trend_agent import TrendAgent
from app.config import Settings
from app.core.task_manager import TaskProgress, get_task_manager
from app.forum.engine import ForumEngine
from app.forum.host import ForumHost
from app.llm.client import LLMClient
from app.llm.mock import MockLLMClient
from app.rag.retriever import Retriever
from app.report.engine import ReportEngine
from app.report.insight import build_evidence_pool
from app.state.models import AgentOutput, TaskState, TaskStatus

logger = logging.getLogger(__name__)

_task_manager = get_task_manager()


class TaskOrchestrator:
    """
    分析任务编排器。

    支持两种执行模式：
    - execute(): 同步执行，等待全部完成后返回
    - execute_stream(): SSE 流式推送进度事件

    每次执行会创建：
    - 一个共享 Retriever（任务级向量知识库）
    - 三个专业 Agent（TrendAgent / ReviewAgent / CompetitorAgent）
    - 一个 ForumEngine（含 LLM 主持人）
    - 一个 ReportEngine（RAG 增强报告生成）
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._last_rag_doc_count: int = 0

    @property
    def last_rag_doc_count(self) -> int:
        """上次执行完成后的 RAG 文档数"""
        return self._last_rag_doc_count

    # ------------------------------------------------------------------
    # 同步执行（完整等待）
    # ------------------------------------------------------------------
    async def execute(self, query: str) -> tuple[TaskState, str]:
        """同步执行完整分析流程（受 pipeline_timeout 配置控制）。"""
        timeout_seconds = self._settings.pipeline_timeout
        try:
            return await asyncio.wait_for(self._execute_inner(query), timeout=timeout_seconds)
        except asyncio.TimeoutError:
            error_msg = f"分析超时（超过 {timeout_seconds // 60} 分钟限制），请缩短查询或重试。"
            return TaskState(query=query, status=TaskStatus.FAILED, error=error_msg), f"<h1>分析超时</h1><p>{error_msg}</p>"

    async def _execute_inner(self, query: str) -> tuple[TaskState, str]:
        """execute 的内部实现（可被超时包裹）。"""
        state = TaskState(query=query, status=TaskStatus.RUNNING)
        retriever = Retriever(task_id=state.task_id)
        retriever.set_query(query)

        # 在 TaskManager 中注册任务
        _task_manager.create_task(state.task_id, query)
        logger.info(state.add_event(f"启动分析: {query}"))

        try:
            # 阶段1: 构建各组件
            _task_manager.update_progress(state.task_id, 5, "初始化 Agent 和知识库...", TaskProgress.QUERY_PARSING)
            llm_clients = self._build_llm_clients()
            forum = self._build_forum(llm_clients["forum_host"])
            agents = self._build_agents(llm_clients, retriever)

            # 阶段2: Agent 并行分析
            _task_manager.update_progress(state.task_id, 15, "Agent 并行分析中...", TaskProgress.AGENT_SEARCHING)
            results = await self._run_agents_with_forum(
                agents, query, forum, self._settings.max_forum_rounds, state.task_id
            )

            # 阶段3: 过滤结果
            valid_results = self._filter_results(results, state)
            self._last_rag_doc_count = retriever.doc_count
            _task_manager.update_rag_count(state.task_id, retriever.doc_count)
            _task_manager.update_progress(state.task_id, 30, f"RAG 知识库: {retriever.doc_count} 个文档块", TaskProgress.RAG_INGESTING)
            logger.info(state.add_event(f"RAG 知识库已积累 {retriever.doc_count} 个文档块"))

            # 阶段3.5: 构建知识图谱（GraphRAG）
            _task_manager.update_progress(state.task_id, 40, "构建知识图谱...", TaskProgress.RAG_INGESTING)
            try:
                from app.graph.graph_builder import build_graph
                # 将搜索结果转为 chunks
                chunks = []
                for r in valid_results:
                    if hasattr(r, 'content'):
                        chunks.append({
                            "id": f"chunk_{r.agent_name}_{hash(r.content[:100])}",
                            "text": r.content[:1500],
                            "source": r.agent_name,
                        })
                if chunks:
                    graph_result = await build_graph(
                        task_id=state.task_id,
                        query=query,
                        chunks=chunks,
                        llm_client=llm_clients.get("main"),
                    )
                    logger.info(state.add_event(f"知识图谱构建完成: {graph_result.get('entity_count', 0)} 个实体, {graph_result.get('relation_count', 0)} 条关系"))
            except Exception as e:
                logger.warning(f"知识图谱构建失败: {e}")

            # 阶段3.6: 多智能体仿真
            _task_manager.update_progress(state.task_id, 50, "运行多智能体仿真...", TaskProgress.RAG_INGESTING)
            try:
                from app.simulation.engine import run_simulation
                simulation_result = await run_simulation(
                    task_id=state.task_id,
                    topic=query,
                    context=combined_context if combined_context else query,
                    num_agents=5,
                    max_rounds=3,
                    llm_client=llm_clients.get("main"),
                )
                logger.info(state.add_event(f"仿真完成: {simulation_result.get('agent_count', 0)} 个智能体, {simulation_result.get('round_count', 0)} 轮交互"))
                state.simulation_result = simulation_result
            except Exception as e:
                logger.warning(f"仿真运行失败: {e}")
                state.simulation_result = None

            # 阶段4: InsightForge 子问题检索 + RAG 增强报告生成
            _task_manager.update_progress(state.task_id, 75, "InsightForge 多维检索...", TaskProgress.RAG_INGESTING)
            insight = await build_evidence_pool(
                query, llm_clients["report"], retriever,
                demo=self._settings.demo_mode,
            )
            insight_context = insight.format_context()

            _task_manager.update_progress(state.task_id, 85, "生成分析报告...", TaskProgress.REPORT_GENERATING)
            rag_summary = retriever.search_text(query, top_k=8)
            combined_context = f"{insight_context}\n\n{rag_summary}" if insight_context else rag_summary
            engine = ReportEngine(llm_clients["report"])

            if self._settings.report_mode == "react":
                # 使用新 ReportAgent 生成深度报告（带仿真结果）
                from app.report.report_agent import generate_report as generate_report_agent
                from app.report.charts import generate_comprehensive_charts
                
                report_content = await generate_report_agent(
                    task_id=state.task_id,
                    query=query,
                    simulation_result=state.simulation_result,
                    context=combined_context,
                    llm_client=llm_clients.get("main"),
                )
                
                # 提取 Agent 输出用于生成图表
                sections_data = {}
                for result in valid_results:
                    if hasattr(result, 'role') and hasattr(result, 'content'):
                        sections_data[result.role.value if hasattr(result.role, 'value') else str(result.role)] = result.content
                
                # 生成图表数据
                charts_data = generate_comprehensive_charts(
                    query=query,
                    trend_data=sections_data.get("trend", ""),
                    review_data=sections_data.get("review", ""),
                    competitor_data=sections_data.get("competitor", ""),
                )
                
                # 转为 HTML（带图表）
                from app.report.renderer import markdown_to_html
                report_html = markdown_to_html(report_content, charts_data)
                # 兼容旧格式日志
                _task_manager.add_agent_log(state.task_id, "ReportAgent", "report_generated", "报告生成完成")
            else:
                report_html = await engine.generate(
                    query, valid_results, forum.get_transcript(), rag_context=combined_context
                )

            # 完成
            state.status = TaskStatus.COMPLETED
            state.report_html = report_html
            state.forum_messages = forum.get_all_messages()
            _task_manager.complete_task(state.task_id, result={"rag_doc_count": retriever.doc_count})
            logger.info(state.add_event("分析完成"))

        except Exception as e:
            state.status = TaskStatus.FAILED
            state.error = str(e)
            report_html = f"<h1>分析失败</h1><p>{e}</p>"
            _task_manager.fail_task(state.task_id, str(e))
            logger.error(state.add_event(f"分析失败: {e}"), exc_info=True)

        return state, report_html

    # ------------------------------------------------------------------
    # SSE 流式执行
    # ------------------------------------------------------------------
    async def execute_stream(self, query: str) -> AsyncIterator[dict]:
        """
        流式执行分析流程，通过 yield 推送 SSE 事件。

        事件类型：
        - started: 任务创建
        - agent_started: Agent 开始工作
        - agent_completed: Agent 完成分析
        - rag_status: RAG 知识库状态更新
        - forum_active: 论坛辩论激活
        - report_generating: 报告生成中
        - completed: 全流程完成
        - error: 出错
        """
        state = TaskState(query=query, status=TaskStatus.RUNNING)
        retriever = Retriever(task_id=state.task_id)
        retriever.set_query(query)
        _task_manager.create_task(state.task_id, query)

        yield {"event": "started", "data": {"task_id": state.task_id, "query": query}}

        try:
            # 构建组件
            _task_manager.update_progress(state.task_id, 5, "初始化...", TaskProgress.QUERY_PARSING)
            llm_clients = self._build_llm_clients()
            forum = self._build_forum(llm_clients["forum_host"])
            agents = self._build_agents(llm_clients, retriever)

            # 推送 Agent 启动事件
            for i, agent in enumerate(agents):
                yield {"event": "agent_started", "data": {"agent": agent.name, "index": i}}
                _task_manager.add_agent_log(state.task_id, agent.name, "started", "Agent 开始分析")

            # Agent 并行执行
            _task_manager.update_progress(state.task_id, 15, "Agent 并行分析中...", TaskProgress.AGENT_SEARCHING)
            results = await self._run_agents_with_forum(
                agents, query, forum, self._settings.max_forum_rounds, state.task_id
            )
            valid_results = self._filter_results(results, state)

            # 推送各 Agent 完成/失败事件（确保所有 Agent 都有状态事件）
            for i, agent in enumerate(agents):
                agent_name = agent.name
                # 查找该 Agent 的结果
                result = next((r for r in results if hasattr(r, 'agent_name') and r.agent_name == agent_name), None)
                if result is not None and not isinstance(result, Exception):
                    if hasattr(result, 'succeeded') and result.succeeded:
                        yield {"event": "agent_completed", "data": {"agent": agent_name, "success": True}}
                        _task_manager.mark_agent_completed(state.task_id, agent_name)
                        _task_manager.add_agent_log(state.task_id, agent_name, "completed", "分析完成")
                    else:
                        error_msg = getattr(result, 'error', '未知错误')
                        yield {"event": "agent_failed", "data": {"agent": agent_name, "error": error_msg, "success": False}}
                        _task_manager.add_agent_log(state.task_id, agent_name, "failed", f"分析失败: {error_msg}")
                else:
                    # 结果不存在或异常
                    error_msg = str(result) if isinstance(result, Exception) else "未返回结果"
                    yield {"event": "agent_failed", "data": {"agent": agent_name, "error": error_msg, "success": False}}
                    _task_manager.add_agent_log(state.task_id, agent_name, "failed", f"分析异常: {error_msg}")

            # 推送 RAG 状态
            _task_manager.update_rag_count(state.task_id, retriever.doc_count)
            yield {
                "event": "rag_status",
                "data": {
                    "doc_count": retriever.doc_count,
                    "message": f"知识库已积累 {retriever.doc_count} 个文档块",
                },
            }

            # 论坛辩论状态
            yield {
                "event": "forum_active",
                "data": {
                    "round": forum.current_round,
                    "message_count": forum.message_count,
                },
            }

            # InsightForge 多维检索
            yield {"event": "insight_started", "data": {"message": "InsightForge 子问题检索中..."}}
            insight = await build_evidence_pool(
                query, llm_clients["report"], retriever,
                demo=self._settings.demo_mode,
            )
            insight_context = insight.format_context()
            yield {
                "event": "insight_done",
                "data": {
                    "sub_queries": len(insight.sub_queries),
                    "evidences": len(insight.evidences),
                },
            }

            # 报告生成
            _task_manager.update_progress(state.task_id, 85, "生成报告...", TaskProgress.REPORT_GENERATING)
            yield {"event": "report_generating", "data": {"message": "正在生成报告...", "mode": self._settings.report_mode}}

            rag_summary = retriever.search_text(query, top_k=8)
            combined_context = f"{insight_context}\n\n{rag_summary}" if insight_context else rag_summary

            # 构建知识图谱
            yield {"event": "graph_building", "data": {"message": "构建知识图谱..."}}
            try:
                from app.graph.graph_builder import build_graph
                chunks = []
                for r in valid_results:
                    if hasattr(r, 'content'):
                        chunks.append({
                            "id": f"chunk_{r.agent_name}_{hash(r.content[:100])}",
                            "text": r.content[:1500],
                            "source": r.agent_name,
                        })
                if chunks:
                    graph_result = await build_graph(
                        task_id=state.task_id,
                        query=query,
                        chunks=chunks,
                        llm_client=llm_clients.get("main"),
                    )
                    yield {"event": "graph_done", "data": {"entities": graph_result.get("entity_count", 0), "relations": graph_result.get("relation_count", 0)}}
            except Exception as e:
                logger.warning(f"知识图谱构建失败: {e}")

            # 运行仿真
            yield {"event": "simulation_running", "data": {"message": "运行多智能体仿真..."}}
            try:
                from app.simulation.engine import run_simulation
                simulation_result = await run_simulation(
                    task_id=state.task_id,
                    topic=query,
                    context=combined_context if combined_context else query,
                    num_agents=5,
                    max_rounds=3,
                    llm_client=llm_clients.get("main"),
                )
                state.simulation_result = simulation_result
                yield {"event": "simulation_done", "data": {"agents": simulation_result.get("agent_count", 0), "rounds": simulation_result.get("round_count", 0)}}
            except Exception as e:
                logger.warning(f"仿真运行失败: {e}")

            # 生成报告
            t0 = time.time()
            from app.report.report_agent import generate_report as generate_report_agent
            from app.report.charts import generate_comprehensive_charts
            
            report_content = await generate_report_agent(
                task_id=state.task_id,
                query=query,
                simulation_result=state.simulation_result,
                context=combined_context,
                llm_client=llm_clients.get("main"),
            )
            
            # 提取 Agent 输出用于生成图表
            sections_data = {}
            for result in valid_results:
                if hasattr(result, 'role') and hasattr(result, 'content'):
                    sections_data[result.role.value if hasattr(result.role, 'value') else str(result.role)] = result.content
            
            # 生成图表数据
            charts_data = generate_comprehensive_charts(
                query=query,
                trend_data=sections_data.get("trend", ""),
                review_data=sections_data.get("review", ""),
                competitor_data=sections_data.get("competitor", ""),
            )
            
            from app.report.renderer import markdown_to_html
            report_html = markdown_to_html(report_content, charts_data)

            report_ms = round((time.time() - t0) * 1000)
            _task_manager.add_agent_log(state.task_id, "ReportEngine", "generate", f"报告生成完成 ({self._settings.report_mode})", report_ms)

            state.status = TaskStatus.COMPLETED
            state.report_html = report_html
            self._last_rag_doc_count = retriever.doc_count

            _task_manager.complete_task(state.task_id, result={"rag_doc_count": retriever.doc_count})

            yield {
                "event": "completed",
                "data": {
                    "task_id": state.task_id,
                    "html": report_html,
                    "rag_doc_count": retriever.doc_count,
                },
            }

        except Exception as e:
            _task_manager.fail_task(state.task_id, str(e))
            yield {"event": "error", "data": {"message": str(e)}}

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------
    async def _run_agents_with_forum(
        self,
        agents,
        query: str,
        forum: ForumEngine,
        max_rounds: int,
        task_id: str = "",
    ) -> list[AgentOutput | Exception]:
        """分轮驱动：所有 Agent 先并行 search → 主持人 guidance → 并行 deep_research。

        这样确保主持人能在看到所有 Agent 的初始分析后再给出交叉验证引导，
        而不是让每个 Agent 各自独立循环（之前 guidance 始终为空）。

        优化特性：
        - 使用 asyncio.Semaphore 控制并发数
        - 支持 Agent 失败时继续执行
        - 记录每个 Agent 的执行时间
        """
        from app.core.limits import AgentConcurrencyLimiter

        # 并发限制器
        max_concurrent = self._settings.max_concurrent_tasks
        limiter = AgentConcurrencyLimiter(max_concurrent=max_concurrent)

        # 阶段 1：所有 Agent 并行搜索并发布到论坛
        async def run_search_with_limit(agent):
            async with limiter:
                return await agent.run_search(query, forum)

        search_results = await asyncio.gather(
            *[run_search_with_limit(agent) for agent in agents],
            return_exceptions=True,
        )
        for i, r in enumerate(search_results):
            if isinstance(r, Exception):
                logger.warning("Agent %s search failed: %s", agents[i].name, r)

        if task_id:
            _task_manager.update_progress(task_id, 30, "Agent 初始搜索完成，主持人引导中...", TaskProgress.AGENT_SEARCHING)

        # 多轮辩论
        for round_num in range(max_rounds):
            # 主持人生成引导（此时论坛中已有所有 Agent 的发言）
            try:
                guidance = await asyncio.wait_for(forum.generate_guidance(), timeout=30)
                logger.info("Forum host guidance (round %d): %s…", round_num, guidance[:80])
            except asyncio.TimeoutError:
                logger.warning("Forum guidance timed out at round %d, continuing", round_num)
            except Exception as e:
                logger.warning("Forum guidance failed at round %d: %s", round_num, e)

            progress = 35 + round_num * 15
            if task_id:
                _task_manager.update_progress(task_id, progress, f"第 {round_num + 1} 轮深度研究...", TaskProgress.AGENT_SEARCHING)

            # 所有 Agent 并行执行深度研究
            async def run_deep_with_limit(agent):
                async with limiter:
                    return await agent.run_deep_round(query, forum, round_num)

            await asyncio.gather(
                *[run_deep_with_limit(agent) for agent in agents],
                return_exceptions=True,
            )

        # 收集最终结果
        results: list[AgentOutput | BaseException] = []
        for agent in agents:
            try:
                results.append(agent._compile_output())
            except Exception as e:
                results.append(e)
        return results

    def _filter_results(
        self, results: list[AgentOutput | Exception], state: TaskState
    ) -> list[AgentOutput]:
        """过滤 Agent 结果，优雅降级。只要一个成功就继续。"""
        valid: list[AgentOutput] = []
        for r in results:
            if isinstance(r, Exception):
                logger.warning("Agent 异常: %s", r)
                continue
            if r.succeeded:
                valid.append(r)
            else:
                logger.warning("Agent %s 返回错误: %s", r.agent_name, r.error)
        if not valid:
            raise RuntimeError("所有 Agent 均失败，无法生成报告")
        logger.info(state.add_event(f"{len(valid)}/{len(results)} 个 Agent 执行成功"))
        return valid

    def _build_llm_clients(self) -> dict:
        """
        构建 LLM 客户端字典。

        demo_mode 下使用 MockLLMClient（无需 API Key），
        正式模式下使用真实 OpenAI 兼容客户端。
        """
        s = self._settings
        if s.demo_mode:
            return {
                "trend": MockLLMClient(default_role="trend"),
                "review": MockLLMClient(default_role="review"),
                "competitor": MockLLMClient(default_role="competitor"),
                "forum_host": MockLLMClient(default_role="forum_host"),
                "report": MockLLMClient(default_role="report"),
            }
        return {
            "trend": LLMClient(s.llm_api_key, s.llm_base_url, s.get_agent_model("trend")),
            "review": LLMClient(s.llm_api_key, s.llm_base_url, s.get_agent_model("review")),
            "competitor": LLMClient(s.llm_api_key, s.llm_base_url, s.get_agent_model("competitor")),
            "forum_host": LLMClient(s.llm_api_key, s.llm_base_url, s.get_forum_host_model()),
            "report": LLMClient(s.llm_api_key, s.llm_base_url, s.llm_model),
        }

    @staticmethod
    def _build_forum(host_llm) -> ForumEngine:
        """构建论坛引擎（含 LLM 主持人）"""
        return ForumEngine(host=ForumHost(host_llm))

    @staticmethod
    def _build_agents(clients: dict, retriever: Retriever) -> list:
        """
        构建三个专业分析 Agent，注入共享的 Retriever。

        所有 Agent 共享同一个 Retriever 实例，
        这样 TrendAgent 搜索到的数据也能被 ReviewAgent 检索到。
        """
        return [
            TrendAgent(clients["trend"], retriever=retriever),
            ReviewAgent(clients["review"], retriever=retriever),
            CompetitorAgent(clients["competitor"], retriever=retriever),
        ]
