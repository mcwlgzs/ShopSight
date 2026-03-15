<!--
  AnalysisView.vue - 分析任务执行页面

  实现三种视图模式：
  - 图谱模式: 全屏 Agent 数据流知识图谱
  - 双栏模式: 左侧图谱 + 右侧工作面板（默认）
  - 工作台模式: 全屏工作面板

  工作面板包含：
  - 分析目标 + 工作流步骤
  - RAG 知识库状态面板
  - Agent 协同卡片
  - 论坛辩论面板
  - 系统日志
  - 报告生成进度
-->
<template>
  <div class="analysis-page">
    <!-- ====== 顶部导航（含视图模式切换） ====== -->
    <div class="top-bar">
      <div class="top-left">
        <router-link to="/" class="brand">SHOPSIGHT</router-link>
        <span class="top-sep"></span>
        <div class="top-steps">
          <div class="ts-dot" :class="{ done: currentStep > 1, active: currentStep === 1 }">1</div>
          <div class="ts-line" :class="{ filled: currentStep > 1 }"></div>
          <div class="ts-dot" :class="{ done: currentStep > 2, active: currentStep === 2 }">2</div>
          <div class="ts-line" :class="{ filled: currentStep > 2 }"></div>
          <div class="ts-dot" :class="{ done: currentStep > 3, active: currentStep === 3 }">3</div>
          <div class="ts-line" :class="{ filled: currentStep > 3 }"></div>
          <div class="ts-dot" :class="{ done: currentStep > 4, active: currentStep === 4 }">4</div>
        </div>
        <span class="top-name">{{ stepName }}</span>
      </div>

      <ViewModeSwitch v-model="viewMode" />

      <div class="top-right">
        <span class="top-elapsed" v-if="running || analysisComplete">
          {{ totalElapsed }}s
        </span>
        <span class="top-status" :class="{ running }">
          <span class="status-dot-sm"></span>
          {{ running ? 'Processing' : (analysisComplete ? 'Complete' : 'Ready') }}
        </span>
      </div>
    </div>

    <!-- ====== 主内容区（根据 viewMode 切换布局） ====== -->
    <div class="content-area" :class="`mode-${viewMode}`">

      <!-- 左侧: 知识图谱面板 -->
      <transition name="panel-slide">
        <div class="graph-panel" v-show="viewMode !== 'workbench'">
          <KnowledgeGraph
            :agent-status="agentStatus"
            :rag-doc-count="ragDocCount"
            :animating="running"
          />
        </div>
      </transition>

      <!-- 右侧: 工作面板 -->
      <transition name="panel-slide">
        <div class="work-panel" v-show="viewMode !== 'graph'">
          <!-- 分析目标 -->
          <div class="query-display">
            <span class="q-label">分析目标</span>
            <h2 class="q-text">{{ query }}</h2>
          </div>

          <!-- 工作流步骤 -->
          <WorkflowSteps :active-step="currentStep" />

          <!-- RAG 知识库状态 -->
          <div class="rag-panel" :class="{ active: ragDocCount > 0 }">
            <div class="rag-header">
              <span class="rag-title">RAG 知识库</span>
              <span class="rag-badge" v-if="ragDocCount > 0">{{ ragDocCount }} chunks</span>
              <span class="rag-badge idle" v-else>waiting</span>
            </div>
            <div class="rag-bar-wrap">
              <div class="rag-bar"><div class="rag-bar-fill" :style="{ width: ragBarWidth }"></div></div>
              <span class="rag-bar-label">{{ ragBarWidth }}</span>
            </div>
            <div class="rag-pipeline">
              <div class="pipe-step" :class="{ done: pipeSteps.search }">
                <span class="pipe-dot"></span><span>搜索</span>
              </div>
              <span class="pipe-arrow">→</span>
              <div class="pipe-step" :class="{ done: pipeSteps.ingest }">
                <span class="pipe-dot"></span><span>入库</span>
              </div>
              <span class="pipe-arrow">→</span>
              <div class="pipe-step" :class="{ done: pipeSteps.retrieve }">
                <span class="pipe-dot"></span><span>检索</span>
              </div>
              <span class="pipe-arrow">→</span>
              <div class="pipe-step" :class="{ done: pipeSteps.analyze }">
                <span class="pipe-dot"></span><span>分析</span>
              </div>
            </div>
            <div class="rag-message" v-if="ragMessage">{{ ragMessage }}</div>
          </div>

          <!-- Agent 协同面板 -->
          <div class="section-header">
            <span class="diamond">■</span>
            <span>Agent 协同面板</span>
          </div>
          <div class="agent-grid">
            <AgentCard name="TrendAgent" role="TREND" icon="T"
              description="市场趋势分析 · 增长数据 · 季节性波动 · 价格带分布"
              :status="agentStatus.TrendAgent"
              :elapsed="formatElapsed(agentTimers.TrendAgent)" />
            <AgentCard name="ReviewAgent" role="REVIEW" icon="R"
              description="用户评论洞察 · 情感分析 · 痛点挖掘 · TOP好评差评"
              :status="agentStatus.ReviewAgent"
              :elapsed="formatElapsed(agentTimers.ReviewAgent)" />
            <AgentCard name="CompetitorAgent" role="COMPETITOR" icon="C"
              description="竞品格局拆解 · 定价策略 · 渠道分布 · 差异化机会"
              :status="agentStatus.CompetitorAgent"
              :elapsed="formatElapsed(agentTimers.CompetitorAgent)" />
          </div>

          <!-- 论坛辩论 -->
          <div class="forum-panel" :class="{ active: forumActive }">
            <div class="forum-header">
              <span class="forum-title">ForumEngine</span>
              <span class="forum-badge" v-if="forumActive">验证中</span>
              <span class="forum-round" v-if="forumRound > 0">Round {{ forumRound }}</span>
            </div>
            <div class="forum-desc">
              多 Agent 交叉辩论，LLM 主持识别分歧并引导深入讨论
            </div>
          </div>

          <!-- 报告生成进度 -->
          <div class="report-progress" v-if="reportGenerating">
            <div class="rp-bar"><div class="rp-fill"></div></div>
            <span class="rp-text">ReportEngine 正在生成分析报告（已引用 {{ ragDocCount }} 个知识块）...</span>
          </div>

          <!-- 分析完成面板 -->
          <div class="complete-panel" v-if="analysisComplete">
            <div class="cp-header">
              <span class="cp-check">✓</span>
              <span class="cp-title">分析完成</span>
            </div>
            <div class="cp-stats">
              <span class="cp-stat">{{ ragDocCount }} 个知识块</span>
              <span class="cp-dot">·</span>
              <span class="cp-stat">3 Agent 协同</span>
              <span class="cp-dot">·</span>
              <span class="cp-stat">{{ forumRound || 2 }} 轮辩论</span>
            </div>
            <div class="cp-actions">
              <button class="cp-btn primary" @click="router.push({ name: 'Report', params: { taskId: completedTaskId }, query: { q: query } })">
                查看分析报告 →
              </button>
              <button class="cp-btn" @click="router.push({ name: 'Interaction', params: { taskId: completedTaskId }, query: { q: query } })">
                进入深度互动
              </button>
            </div>
          </div>

          <!-- 系统日志 -->
          <SystemLogs :logs="logs" :task-id="taskId" :running="running" />
        </div>
      </transition>
    </div>
  </div>
</template>

<script setup>
/**
 * AnalysisView 页面脚本
 * 
 * 核心流程：
 * 1. 挂载时通过 SSE 连接后端 /api/analyze/stream
 * 2. 实时接收各 Agent 状态、RAG 状态、论坛状态
 * 3. 完成后自动跳转到 ReportView
 * 4. 支持图谱/双栏/工作台三种视图模式切换
 */
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ViewModeSwitch from '../components/ViewModeSwitch.vue'
import KnowledgeGraph from '../components/KnowledgeGraph.vue'
import WorkflowSteps from '../components/WorkflowSteps.vue'
import AgentCard from '../components/AgentCard.vue'
import SystemLogs from '../components/SystemLogs.vue'
import { streamAnalyze } from '../api'
import { showToast } from '../utils/toast'

const route = useRoute()
const router = useRouter()
const props = defineProps({ taskId: String })

// ============ 响应式状态 ============
const query = ref(route.query.q || '')
const running = ref(false)
const currentStep = ref(1)
const forumActive = ref(false)
const forumRound = ref(0)
const reportGenerating = ref(false)
const logs = ref([])
const realTaskId = ref('')
const viewMode = ref('split')
const analysisComplete = ref(false)
const completedTaskId = ref('')

// RAG 相关状态
const ragDocCount = ref(0)
const ragMessage = ref('')
const totalElapsed = ref(0)
const estimatedTotal = ref(25)
const pipeSteps = reactive({
  search: false,
  ingest: false,
  retrieve: false,
  analyze: false,
})

// Agent 运行状态
const agentStatus = reactive({
  TrendAgent: 'idle',
  ReviewAgent: 'idle',
  CompetitorAgent: 'idle',
})

// Agent 计时器
const agentTimers = reactive({ TrendAgent: 0, ReviewAgent: 0, CompetitorAgent: 0 })
const timerStarts = {}
let timerInterval = null

function startTimer(agent) {
  timerStarts[agent] = Date.now()
}
function stopTimer(agent) {
  if (timerStarts[agent]) {
    agentTimers[agent] = ((Date.now() - timerStarts[agent]) / 1000).toFixed(1)
    delete timerStarts[agent]
  }
}
function tickTimers() {
  const now = Date.now()
  Object.keys(timerStarts).forEach(agent => {
    agentTimers[agent] = ((now - timerStarts[agent]) / 1000).toFixed(1)
  })
}

function formatElapsed(sec) {
  if (!sec || sec === '0' || sec === 0) return ''
  return sec + 's'
}

// 计算属性
const ragBarWidth = computed(() => {
  if (analysisComplete.value) return '100%'
  if (ragDocCount.value === 0) return '0%'
  const pct = Math.min(95, Math.round((ragDocCount.value / (ragDocCount.value + 8)) * 100))
  return `${pct}%`
})

const stepName = computed(() => {
  const names = ['查询解析', 'Agent 并行分析', 'Forum 论坛辩论', '报告生成']
  return names[currentStep.value - 1] || ''
})

let streamCtrl = null
let elapsedInterval = null

function requestNotificationPermission() {
  if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission()
  }
}

function sendCompletionNotification() {
  if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
    new Notification('ShopSight 分析完成', {
      body: `「${query.value}」分析报告已生成`,
      icon: '/favicon.ico',
    })
  }
}

function addLog(tag, type, msg) {
  const time = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  logs.value.push({ time, tag, type, msg })
}

// ============ 生命周期 ============
onMounted(() => {
  if (!query.value) {
    router.replace('/')
    return
  }

  const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
  const existing = items.find(i => i.id === props.taskId)
  if (existing) {
    analysisComplete.value = true
    completedTaskId.value = existing.id
    currentStep.value = 4
    Object.keys(agentStatus).forEach(k => { agentStatus[k] = 'done' })
    pipeSteps.search = true
    pipeSteps.ingest = true
    pipeSteps.retrieve = true
    pipeSteps.analyze = true
    addLog('SYSTEM', 'success', '分析已完成（从历史记录恢复）')
    return
  }

  requestNotificationPermission()
  startStream()
})

onUnmounted(() => {
  streamCtrl?.abort()
  if (timerInterval) clearInterval(timerInterval)
  if (elapsedInterval) clearInterval(elapsedInterval)
})

// ============ SSE 流式分析 ============
function startStream() {
  running.value = true
  timerInterval = setInterval(tickTimers, 100)
  elapsedInterval = setInterval(() => { totalElapsed.value++ }, 1000)
  addLog('SYSTEM', 'info', `启动分析: "${query.value}"`)

  streamCtrl = streamAnalyze(query.value, {
    /** 任务创建成功 */
    onStarted(data) {
      realTaskId.value = data.task_id || ''
      currentStep.value = 2
      pipeSteps.search = true
      addLog('ORCH', 'info', `任务已创建 [${data.task_id}]`)
      addLog('RAG', 'info', 'WebSearchTool 联网搜索启动，数据将写入 RAG 知识库')
    },

    /** Agent 开始工作 */
    onAgentStarted(data) {
      agentStatus[data.agent] = 'running'
      startTimer(data.agent)
      addLog(data.agent, 'info', `${data.agent} 开始分析（Web搜索 → RAG入库 → 语义检索）...`)
    },

    /** Agent 完成分析 */
    onAgentCompleted(data) {
      agentStatus[data.agent] = 'done'
      stopTimer(data.agent)
      addLog(data.agent, 'success', `${data.agent} 分析完成 (${agentTimers[data.agent]}s)`)
      pipeSteps.ingest = true
      pipeSteps.retrieve = true

      // 检查是否所有 Agent 都完成
      const allDone = Object.values(agentStatus).every(s => s === 'done')
      if (allDone) {
        currentStep.value = 3
        forumActive.value = true
        addLog('FORUM', 'info', 'ForumEngine 论坛辩论启动')
      }
    },

    /** RAG 知识库状态更新 */
    onRagStatus(data) {
      ragDocCount.value = data.doc_count || 0
      ragMessage.value = data.message || ''
      addLog('RAG', 'info', `知识库状态: ${data.doc_count} 个文档块已入库`)
    },

    /** 论坛辩论状态 */
    onForumActive(data) {
      forumRound.value = data?.round || 0
      addLog('FORUM', 'info', `论坛辩论 Round ${data?.round}, 共 ${data?.message_count} 条消息`)
    },

    /** 开始生成报告 */
    onReportGenerating() {
      forumActive.value = false
      currentStep.value = 4
      reportGenerating.value = true
      pipeSteps.analyze = true
      addLog('REPORT', 'info', `ReportEngine 开始生成报告（RAG检索 ${ragDocCount.value} 个知识块）...`)
    },

    onCompleted(data) {
      running.value = false
      reportGenerating.value = false
      analysisComplete.value = true
      if (timerInterval) { clearInterval(timerInterval); timerInterval = null }
      if (elapsedInterval) { clearInterval(elapsedInterval); elapsedInterval = null }
      if (data.rag_doc_count) ragDocCount.value = data.rag_doc_count
      addLog('SYSTEM', 'success', `分析完成，报告已生成（知识库 ${ragDocCount.value} chunks，耗时 ${totalElapsed.value}s）`)
      sendCompletionNotification()
      showToast(`「${query.value}」分析完成！`, 'success')

      const id = data.task_id || props.taskId
      completedTaskId.value = id
      const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
      items.unshift({ id, query: query.value, html: data.html, ts: Date.now() })
      if (items.length > 20) items.length = 20
      localStorage.setItem('shopsight_history', JSON.stringify(items))
    },

    /** 出错 */
    onError(data) {
      running.value = false
      addLog('ERROR', 'error', data.message || '分析失败')
    },
  })
}
</script>

<style scoped>
/* ====== 页面容器（固定视口高度，内部面板滚动） ====== */
.analysis-page {
  height: 100vh;
  background: var(--gray-50);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ====== 顶部导航栏 ====== */
.top-bar {
  height: 48px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--gray-200);
  background: var(--white);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  z-index: 100;
}
.top-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand {
  font-family: var(--font-mono);
  font-size: 0.9rem;
  font-weight: 800;
  letter-spacing: 2px;
  color: var(--black);
  text-decoration: none;
}
.top-sep { width: 1px; height: 20px; background: var(--gray-200); }
.top-steps {
  display: flex;
  align-items: center;
  gap: 0;
}
.ts-dot {
  width: 20px; height: 20px;
  border-radius: 50%;
  border: 1.5px solid var(--gray-300);
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 0.58rem;
  font-weight: 700;
  color: var(--gray-400);
  transition: all 0.3s;
}
.ts-dot.done {
  border-color: var(--gray-500);
  background: var(--gray-500);
  color: var(--white);
}
.ts-dot.active {
  border-color: var(--black);
  color: var(--black);
  box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.08);
  animation: a-pulse 2s ease infinite;
}
@keyframes a-pulse {
  0%, 100% { box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.06); }
  50% { box-shadow: 0 0 0 5px rgba(0, 0, 0, 0.12); }
}
.ts-line {
  width: 16px; height: 1.5px;
  background: var(--gray-200);
  transition: background 0.3s;
}
.ts-line.filled { background: var(--gray-500); }
.top-name {
  font-family: var(--font-mono);
  font-size: 0.68rem;
  color: var(--gray-600);
  font-weight: 600;
  margin-left: 4px;
}
.top-right { display: flex; align-items: center; gap: 12px; }
.top-elapsed {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-400);
  font-weight: 600;
}
.top-status {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 6px;
}
.top-status.running { color: var(--black); }
.status-dot-sm {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--gray-300);
}
.top-status.running .status-dot-sm {
  background: var(--black);
  animation: pulse-dot 1.5s ease infinite;
}
@keyframes pulse-dot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(1.3); }
}

/* ====== 主内容区（占满剩余高度） ====== */
.content-area {
  flex: 1;
  display: flex;
  gap: 0;
  overflow: hidden;
  min-height: 0;
}

/* 图谱面板 */
.graph-panel {
  background: var(--white);
  border-right: 1px solid var(--gray-200);
  transition: all 0.3s ease;
  overflow: hidden;
  min-height: 0;
}

/* 工作面板（内部独立滚动） */
.work-panel {
  padding: 16px 20px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: all 0.3s ease;
  min-height: 0;
  background: var(--white);
}

/* === 三种视图模式 === */
.mode-split .graph-panel { flex: 1; }
.mode-split .work-panel { flex: 1; }

.mode-graph .graph-panel { flex: 1; }
.mode-graph .work-panel { display: none; }

.mode-workbench .graph-panel { display: none; }
.mode-workbench .work-panel { flex: 1; }

/* 面板切换过渡 */
.panel-slide-enter-active,
.panel-slide-leave-active {
  transition: all 0.3s ease;
}
.panel-slide-enter-from,
.panel-slide-leave-to {
  opacity: 0;
  transform: translateX(-20px);
}

/* ====== 分析目标 ====== */
.query-display {
  padding: 14px 0 10px;
  border-bottom: 1px solid var(--gray-100);
}
.q-label {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
  letter-spacing: 1px;
  text-transform: uppercase;
}
.q-text { font-size: 1.2rem; font-weight: 600; margin-top: 4px; color: var(--gray-900); }

/* ====== Section Header ====== */
.section-header {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 8px;
}
.diamond { color: var(--black); font-size: 0.8rem; }

/* ====== Agent 卡片网格 ====== */
.agent-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }

/* ====== RAG 面板 ====== */
.rag-panel {
  border: 1px solid var(--gray-200);
  padding: 14px 16px;
  transition: all 0.2s;
}
.rag-panel.active {
  border-color: var(--gray-400);
}
.rag-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.rag-title {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 0.85rem;
}
.rag-badge {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  padding: 2px 8px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.06);
  color: var(--gray-600);
  font-weight: 600;
  margin-left: auto;
}
.rag-badge.idle { background: var(--gray-100); color: var(--gray-400); }

.rag-bar-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.rag-bar {
  flex: 1;
  height: 4px;
  background: var(--gray-100);
  border-radius: 2px;
  overflow: hidden;
}
.rag-bar-fill {
  height: 100%;
  background: var(--black);
  border-radius: 2px;
  transition: width 0.5s ease;
}
.rag-bar-label {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
  min-width: 36px;
  text-align: right;
}

.rag-pipeline {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.pipe-step {
  display: flex;
  align-items: center;
  gap: 5px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-400);
  padding: 3px 8px;
  background: var(--gray-50);
  border-radius: 4px;
  transition: all 0.3s;
}
.pipe-step.done { background: rgba(0, 0, 0, 0.04); color: var(--gray-700); }
.pipe-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--gray-300);
  transition: background 0.3s;
}
.pipe-step.done .pipe-dot { background: var(--gray-700); }
.pipe-arrow {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--gray-300);
}
.rag-message {
  margin-top: 10px;
  font-size: 0.75rem;
  color: var(--gray-500);
  font-family: var(--font-mono);
}

/* ====== 论坛面板 ====== */
.forum-panel {
  border: 1px solid var(--gray-200);
  padding: 14px 16px;
  transition: all 0.2s;
}
.forum-panel.active { border-color: var(--black); }
.forum-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.forum-title {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 0.9rem;
}
.forum-badge {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  padding: 2px 8px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.08);
  color: var(--black);
  font-weight: 600;
  animation: pulse-badge 1.5s ease infinite;
}
.forum-round {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
}
@keyframes pulse-badge { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
.forum-desc { font-size: 0.82rem; color: var(--gray-500); line-height: 1.5; }

/* ====== 报告生成进度 ====== */
.report-progress {
  border: 1px solid var(--gray-200);
  padding: 14px 16px;
}
.rp-bar {
  height: 3px;
  background: var(--gray-100);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 10px;
}
.rp-fill {
  height: 100%;
  background: var(--black);
  border-radius: 2px;
  animation: fill-progress 4s ease-in-out forwards;
}
@keyframes fill-progress { from { width: 10%; } to { width: 90%; } }
.rp-text {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-500);
}

/* ====== 分析完成面板 ====== */
.complete-panel {
  border: 1px solid var(--gray-900);
  padding: 20px;
}
.cp-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.cp-check {
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--gray-800);
  color: var(--white);
  border-radius: 50%;
  font-size: 0.7rem;
  font-weight: 700;
}
.cp-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--gray-800);
}
.cp-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 18px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-500);
}
.cp-dot { color: var(--gray-300); }
.cp-actions {
  display: flex;
  gap: 10px;
}
.cp-btn {
  font-family: var(--font-mono);
  font-size: 0.8rem;
  font-weight: 600;
  padding: 10px 20px;
  border: 1px solid var(--gray-300);
  background: var(--white);
  color: var(--gray-600);
  cursor: pointer;
  transition: all 0.15s;
}
.cp-btn:hover {
  border-color: var(--black);
  color: var(--black);
}
.cp-btn.primary {
  background: var(--black);
  color: var(--white);
  border-color: var(--black);
}
.cp-btn.primary:hover {
  opacity: 0.85;
}

/* ====== 响应式 ====== */
@media (max-width: 1024px) {
  .content-area { flex-direction: column; }
  .graph-panel { min-height: 300px; border-right: none; border-bottom: 1px solid var(--gray-200); }
}
</style>
