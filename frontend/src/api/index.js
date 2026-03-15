/**
 * ShopSight 前端 API 层
 * 
 * 封装所有与后端的通信：
 * - Axios 实例: REST API 请求
 * - streamAnalyze: SSE 流式分析（fetch + ReadableStream）
 * - Report Chat API: 与 ReportAgent 对话
 * - Report Tools API: 获取可用工具列表
 * 
 * 后端基础路径: /api（开发环境由 Vite 代理到 localhost:8000）
 */

import axios from 'axios'

// ============ Axios 实例 ============
const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
  headers: { 'Content-Type': 'application/json' },
})

// 响应拦截器：自动解包 data，统一错误处理
api.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const msg = err.response?.data?.detail || err.message || '请求失败'
    return Promise.reject(new Error(msg))
  }
)

// ============ REST API 方法 ============

/** 系统健康检查 */
export function getHealth() {
  return api.get('/health')
}

/** 同步分析（等待完成） */
export function postAnalyze(query) {
  return api.post('/analyze', { query })
}

/** 获取最近分析历史 */
export function getHistory() {
  return api.get('/history')
}

/** 获取查询推荐 */
export function getRecommendations(query = '') {
  return api.get('/recommendations', { params: { query } })
}

/** 获取 RAG 知识库系统状态 */
export function getRagStatus() {
  return api.get('/rag/status')
}

/** 获取系统运行统计（Dashboard 用） */
export function getSystemStats() {
  return api.get('/system/stats')
}

/** 获取任务列表 */
export function getTasks(limit = 20) {
  return api.get('/tasks', { params: { limit } })
}

/** 获取单个任务详情 */
export function getTask(taskId) {
  return api.get(`/tasks/${taskId}`)
}

/** 获取任务的 Agent 操作日志 */
export function getTaskLogs(taskId) {
  return api.get(`/tasks/${taskId}/logs`)
}

// ============ Report Chat API ============

/**
 * 与 ReportAgent 对话 - 调用 /api/report/chat
 * 
 * ReportAgent 可调用 4 大工具获取补充数据:
 * - TrendForge 深度趋势归因
 * - MarketPanorama 全景市场扫描
 * - QuickLookup 快速数据检索
 * - ConsumerVoice 虚拟消费者访谈
 *
 * @param {string} taskId - 任务 ID
 * @param {string} message - 用户消息
 * @param {Array} chatHistory - 对话历史
 * @returns {Promise<{response: string, tool_calls: Array, sources: Array}>}
 */
export function chatWithReport(taskId, message, chatHistory = []) {
  return api.post('/report/chat', {
    task_id: taskId,
    message,
    chat_history: chatHistory,
  })
}

/**
 * 获取 ReportAgent 可用工具列表
 * 
 * 前端用于渲染工具卡片
 * @returns {Promise<{tools: Array}>}
 */
export function getReportTools() {
  return api.get('/report/tools')
}

/**
 * 获取报告的 Agent 操作日志（ReACT 循环详情）
 * @param {string} taskId - 任务 ID
 * @returns {Promise<Array>}
 */
export function getReportAgentLog(taskId) {
  return api.get(`/report/${taskId}/agent-log`)
}

// ============ SSE 流式分析 ============

/**
 * SSE 流式分析 - 实时推送分析进度
 * 
 * 通过 fetch + ReadableStream 手动解析 SSE 协议。
 * 
 * @param {string} query - 分析关键词
 * @param {object} callbacks - SSE 事件回调
 *   - onStarted(data): 任务创建
 *   - onAgentStarted(data): Agent 开始
 *   - onAgentCompleted(data): Agent 完成
 *   - onRagStatus(data): RAG 知识库状态
 *   - onForumActive(data): 论坛辩论状态
 *   - onReportGenerating(data): 报告生成中
 *   - onCompleted(data): 全流程完成
 *   - onError(data): 出错
 * @returns {{ abort: Function }} - 调用 abort() 取消流
 */
export function streamAnalyze(query, callbacks) {
  const ctrl = new AbortController()

  const timeout = setTimeout(() => {
    ctrl.abort()
    callbacks.onError?.({ message: '分析超时（5分钟），请重试' })
  }, 300000)

  fetch('/api/analyze/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
    signal: ctrl.signal,
  }).then(async (resp) => {
    if (!resp.ok) {
      const text = await resp.text().catch(() => resp.statusText)
      callbacks.onError?.({ message: `服务器错误 (${resp.status}): ${text}` })
      return
    }
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let lastEvent = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()

      for (const line of lines) {
        if (line.startsWith('event:')) {
          lastEvent = line.slice(6).trim()
        }
        if (line.startsWith('data:')) {
          try {
            const data = JSON.parse(line.slice(5).trim())
            dispatch(lastEvent, data, callbacks)
          } catch { /* 跳过非 JSON 数据行 */ }
        }
      }
    }
  }).catch((err) => {
    if (err.name !== 'AbortError') {
      callbacks.onError?.({ message: err.message || '网络连接失败' })
    }
  }).finally(() => {
    clearTimeout(timeout)
  })

  return { abort: () => ctrl.abort() }
}

/**
 * SSE 事件分发器 - 将事件名映射到对应回调
 */
function dispatch(event, data, cb) {
  const map = {
    started: cb.onStarted,
    agent_started: cb.onAgentStarted,
    agent_completed: cb.onAgentCompleted,
    agent_failed: cb.onAgentFailed,
    rag_status: cb.onRagStatus,
    forum_active: cb.onForumActive,
    insight_started: cb.onInsightStarted,
    insight_done: cb.onInsightDone,
    graph_building: cb.onGraphBuilding,
    graph_done: cb.onGraphDone,
    simulation_running: cb.onSimulationRunning,
    simulation_done: cb.onSimulationDone,
    report_generating: cb.onReportGenerating,
    report_progress: cb.onReportProgress,
    completed: cb.onCompleted,
    error: cb.onError,
  }
  map[event]?.(data)
}

// ============ 图谱数据 API ============

/**
 * 获取任务的知识图谱数据
 * @param {string} taskId - 任务 ID
 * @returns {Promise<{nodes: Array, edges: Array, node_count: number, edge_count: number}>}
 */
export function getGraphData(taskId) {
  return api.get(`/graph/${taskId}/data`)
}

// ============ 任务管理 API ============

/**
 * 取消正在运行的任务
 * @param {string} taskId - 任务 ID
 * @returns {Promise<{status: string, task_id: string}>}
 */
export function cancelTask(taskId) {
  return api.delete(`/tasks/${taskId}`)
}

/**
 * 获取任务的实时进度
 * @param {string} taskId - 任务 ID
 * @returns {Promise<Object>}
 */
export function getTaskProgress(taskId) {
  return api.get(`/tasks/${taskId}/progress`)
}

// ============ 报告 API ============

/**
 * 获取报告章节列表
 * @param {string} taskId - 任务 ID
 * @returns {Promise<{task_id: string, sections: Array, total: number}>}
 */
export function getReportSections(taskId) {
  return api.get(`/report/${taskId}/sections`)
}

/**
 * 导出报告
 * @param {string} taskId - 任务 ID
 * @param {string} format - 导出格式 (html, markdown, json, pdf, docx)
 * @returns {Promise<Object>}
 */
export function exportReport(taskId, format = 'html') {
  return api.get(`/export/${taskId}`, { params: { format } })
}

// ============ 反馈 API ============

/**
 * 提交用户反馈
 * @param {string} taskId - 任务 ID
 * @param {number} rating - 评分 (1-5)
 * @param {string} comment - 评价内容
 * @param {string} feedbackType - 反馈类型 (general, accuracy, usefulness, speed)
 * @returns {Promise<{status: string, message: string}>}
 */
export function submitFeedback(taskId, rating, comment = '', feedbackType = 'general') {
  return api.post('/feedback', {
    task_id: taskId,
    rating,
    comment,
    feedback_type: feedbackType,
  })
}

// ============ 搜索建议 API ============

/**
 * 获取搜索建议
 * @param {string} query - 搜索关键词
 * @param {number} limit - 返回数量限制
 * @returns {Promise<{suggestions: Array}>}
 */
export function getSearchSuggestions(query, limit = 5) {
  return api.get('/search/suggestions', { params: { q: query, limit } })
}

// ============ 设置 API ============

/**
 * 获取系统设置
 * @returns {Promise<Object>}
 */
export function getSettings() {
  return api.get('/settings')
}

/**
 * 更新系统设置
 * @param {Object} settings - 设置对象
 * @returns {Promise<{status: string, message: string}>}
 */
export function updateSettings(settings) {
  return api.post('/settings', settings)
}

// ============ 健康检查 API ============

/**
 * 深度健康检查
 * @returns {Promise<Object>}
 */
export function getSystemHealth() {
  return api.get('/system/healthz')
}

// ============ 工作流 API ============

/**
 * 开始新的工作流
 * @param {string} query - 分析查询
 * @returns {Promise<{task_id: string, query: string, message: string}>}
 */
export function startWorkflow(query) {
  return api.post('/workflow/start', null, { params: { query } })
}

/**
 * 获取工作流状态
 * @param {string} taskId - 任务 ID
 * @returns {Promise<Object>}
 */
export function getWorkflowStatus(taskId) {
  return api.get(`/workflow/${taskId}/status`)
}

/**
 * 执行工作流步骤
 * @param {string} step - 步骤名称 (data_collection, graph_build, simulation, report)
 * @param {Object} req - 请求参数
 * @returns {Promise<Object>}
 */
export function executeWorkflowStep(step, req) {
  return api.post(`/workflow/step/${step}`, req)
}

/**
 * 获取工作流图谱数据
 * @param {string} taskId - 任务 ID
 * @returns {Promise<Object>}
 */
export function getWorkflowGraphData(taskId) {
  return api.get(`/workflow/${taskId}/graph-data`)
}

/**
 * 与工作流助手对话
 * @param {string} taskId - 任务 ID
 * @param {string} message - 用户消息
 * @param {Array} chatHistory - 对话历史
 * @returns {Promise<Object>}
 */
export function workflowChat(taskId, message, chatHistory = []) {
  return api.post('/workflow/chat', {
    task_id: taskId,
    message,
    chat_history: chatHistory,
  })
}
