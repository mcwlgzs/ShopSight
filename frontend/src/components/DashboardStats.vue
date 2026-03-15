<!--
  DashboardStats.vue - 系统仪表盘组件
  
  系统仪表盘设计，展示系统运行状态、Agent 统计、RAG 知识库信息。
  
  通过 /api/system/stats 获取后端实时数据。
-->
<template>
  <div class="dashboard" :class="{ loaded: statsLoaded }">
    <div class="dash-header">
      <LayoutDashboard :size="14" class="dash-icon" />
      <span class="dash-title">SYSTEM DASHBOARD</span>
      <span class="dash-status" :class="statusClass">{{ statusText }}</span>
    </div>

    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-icon"><Hash :size="20" /></div>
        <div class="metric-info">
          <div class="metric-val">{{ animatedTotal }}</div>
          <div class="metric-lbl">总分析次数</div>
          <div class="metric-sub" v-if="stats.completed">
            {{ stats.completed }} 完成 / {{ stats.failed }} 失败
          </div>
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-icon"><TrendingUp :size="20" /></div>
        <div class="metric-info">
          <div class="metric-val">{{ animatedRate }}<span class="unit">%</span></div>
          <div class="metric-lbl">成功率</div>
          <div class="metric-bar">
            <div class="bar-fill" :style="{ width: stats.success_rate + '%' }"></div>
          </div>
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-icon"><Database :size="20" /></div>
        <div class="metric-info">
          <div class="metric-val">{{ formatNum(animatedRag) }}</div>
          <div class="metric-lbl">RAG 知识块</div>
          <div class="metric-sub">{{ stats.rag_backend || '-' }}</div>
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-icon"><Timer :size="20" /></div>
        <div class="metric-info">
          <div class="metric-val">{{ animatedAvgTime }}<span class="unit">s</span></div>
          <div class="metric-lbl">平均耗时</div>
          <div class="metric-sub" v-if="stats.peak_qps">峰值 {{ stats.peak_qps }} QPS</div>
        </div>
      </div>
    </div>

    <div class="metrics-grid secondary" v-if="stats.uptime_hours">
      <div class="metric-card compact">
        <div class="metric-info">
          <div class="metric-val sm">{{ stats.uptime_hours }}<span class="unit">h</span></div>
          <div class="metric-lbl">运行时长</div>
        </div>
      </div>
      <div class="metric-card compact">
        <div class="metric-info">
          <div class="metric-val sm">{{ stats.cache_hit_rate }}<span class="unit">%</span></div>
          <div class="metric-lbl">缓存命中率</div>
        </div>
      </div>
      <div class="metric-card compact">
        <div class="metric-info">
          <div class="metric-val sm">{{ stats.agent_count || 3 }}</div>
          <div class="metric-lbl">Active Agents</div>
        </div>
      </div>
      <div class="metric-card compact">
        <div class="metric-info">
          <div class="metric-val sm">{{ stats.version || '-' }}</div>
          <div class="metric-lbl">版本</div>
        </div>
      </div>
    </div>

    <div class="config-row">
      <div class="config-item">
        <span class="config-key">运行模式</span>
        <span class="config-val" :class="{ demo: stats.demo_mode }">
          {{ stats.demo_mode ? 'DEMO' : 'LIVE' }}
        </span>
      </div>
      <div class="config-item">
        <span class="config-key">搜索引擎</span>
        <span class="config-val">{{ stats.search_provider || 'mock' }}</span>
      </div>
      <div class="config-item">
        <span class="config-key">LLM 模型</span>
        <span class="config-val">{{ stats.llm_model || '-' }}</span>
      </div>
      <div class="config-item">
        <span class="config-key">RAG 后端</span>
        <span class="config-val">{{ stats.rag_backend || '-' }}</span>
      </div>
      <div class="config-item">
        <span class="config-key">论坛轮次</span>
        <span class="config-val">{{ stats.forum_rounds || 2 }}</span>
      </div>
    </div>

    <div class="agents-section">
      <div class="agents-label">Active Agents</div>
      <div class="agents-row">
        <div class="agent-chip" v-for="a in agentList" :key="a.name">
          <component :is="a.icon" :size="14" class="agent-icon-svg" :style="{ color: a.color }" />
          <span class="agent-name">{{ a.name }}</span>
          <span class="agent-role">{{ a.role }}</span>
        </div>
      </div>
    </div>

    <div class="recent-section" v-if="stats.recent_queries?.length">
      <div class="recent-label">Recent Queries</div>
      <div class="recent-list">
        <span class="recent-tag" v-for="(q, i) in stats.recent_queries" :key="i">{{ q }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { LayoutDashboard, Hash, TrendingUp, Database, Timer, LineChart, MessageSquareText, Target } from 'lucide-vue-next'

const stats = reactive({
  demo_mode: true,
  search_provider: 'mock',
  llm_model: '-',
  total_analyses: 0,
  completed: 0,
  failed: 0,
  running: 0,
  success_rate: 0,
  avg_elapsed_seconds: 0,
  total_rag_docs: 0,
  rag_backend: '-',
  agent_count: 3,
  forum_rounds: 2,
  uptime_hours: 0,
  peak_qps: 0,
  cache_hit_rate: 0,
  version: '-',
  recent_queries: [],
})

const statsLoaded = ref(false)

const animatedTotal = ref(0)
const animatedRate = ref(0)
const animatedRag = ref(0)
const animatedAvgTime = ref(0)

function animateValue(from, to, duration, setter, isFloat = false) {
  const start = performance.now()
  const diff = to - from
  function step(now) {
    const elapsed = now - start
    const progress = Math.min(elapsed / duration, 1)
    const eased = 1 - Math.pow(1 - progress, 3)
    const current = from + diff * eased
    setter(isFloat ? parseFloat(current.toFixed(1)) : Math.round(current))
    if (progress < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

function formatNum(n) {
  if (n >= 10000) return (n / 10000).toFixed(1) + '万'
  if (n >= 1000) return (n / 1000).toFixed(1) + 'k'
  return n
}

const agentList = [
  { name: 'TrendAgent', role: '趋势分析', color: '#1F2937', icon: LineChart },
  { name: 'ReviewAgent', role: '评论洞察', color: '#4B5563', icon: MessageSquareText },
  { name: 'CompetitorAgent', role: '竞品分析', color: '#6B7280', icon: Target },
]

const statusClass = computed(() => {
  if (stats.running > 0) return 'running'
  if (stats.total_analyses > 0) return 'ready'
  return 'idle'
})

const statusText = computed(() => {
  if (stats.running > 0) return `运行中 (${stats.running})`
  if (stats.total_analyses > 0) return 'READY'
  return 'STANDBY'
})

onMounted(async () => {
  try {
    const resp = await fetch('/api/system/stats')
    if (resp.ok) {
      const data = await resp.json()
      Object.assign(stats, data)
    }
  } catch (e) { console.warn('stats fetch failed', e) }
  statsLoaded.value = true
  setTimeout(() => {
    animateValue(0, stats.total_analyses, 800, v => { animatedTotal.value = v })
    animateValue(0, stats.success_rate, 1000, v => { animatedRate.value = v })
    animateValue(0, stats.total_rag_docs, 900, v => { animatedRag.value = v })
    animateValue(0, stats.avg_elapsed_seconds, 700, v => { animatedAvgTime.value = v }, true)
  }, 200)
})
</script>

<style scoped>
.dashboard {
  border: 1px solid var(--gray-200);
  background: var(--white);
  opacity: 0;
  transform: translateY(8px);
  transition: all 0.4s ease;
}
.dashboard.loaded {
  opacity: 1;
  transform: translateY(0);
}

.dash-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 20px;
  border-bottom: 1px solid var(--gray-100);
}
.dash-icon { color: var(--accent); }
.dash-title {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--gray-500);
}
.dash-status {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.65rem;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 3px;
}
.dash-status.idle { background: var(--gray-100); color: var(--gray-400); }
.dash-status.ready { background: rgba(52, 211, 153, 0.1); color: var(--green); }
.dash-status.running {
  background: rgba(108, 92, 231, 0.1);
  color: var(--accent);
  animation: pulse-badge 1.5s ease infinite;
}
@keyframes pulse-badge { 0%, 100% { opacity: 1; } 50% { opacity: 0.6; } }

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1px;
  background: var(--gray-100);
  border-bottom: 1px solid var(--gray-100);
}
.metric-card {
  background: var(--white);
  padding: 18px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
}
.metric-icon { color: var(--gray-400); }
.metric-val {
  font-family: var(--font-mono);
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--black);
}
.metric-val .unit {
  font-size: 0.7rem;
  color: var(--gray-400);
  font-weight: 500;
  margin-left: 2px;
}
.metric-lbl {
  font-size: 0.7rem;
  color: var(--gray-400);
  margin-top: 2px;
}

.config-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0;
  border-bottom: 1px solid var(--gray-100);
}
.config-item {
  flex: 1;
  min-width: 120px;
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  border-right: 1px solid var(--gray-100);
}
.config-item:last-child { border-right: none; }
.config-key {
  font-size: 0.62rem;
  font-family: var(--font-mono);
  color: var(--gray-400);
  letter-spacing: 0.5px;
  text-transform: uppercase;
}
.config-val {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--gray-600);
}
.config-val.demo { color: var(--orange); }

.agents-section { padding: 14px 20px; }
.agents-label {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  color: var(--gray-400);
  letter-spacing: 1px;
  text-transform: uppercase;
  margin-bottom: 10px;
}
.agents-row { display: flex; gap: 10px; flex-wrap: wrap; }
.agent-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  background: var(--gray-50);
  border: 1px solid var(--gray-100);
  border-radius: 4px;
}
.agent-icon-svg { flex-shrink: 0; }
.agent-name {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  font-weight: 600;
}
.agent-role { font-size: 0.7rem; color: var(--gray-400); }

.metrics-grid.secondary { border-top: none; }
.metric-card.compact { padding: 12px 16px; }
.metric-val.sm { font-size: 1rem; }
.metric-sub {
  font-size: 0.62rem;
  color: var(--gray-400);
  font-family: var(--font-mono);
  margin-top: 2px;
}
.metric-bar {
  width: 100%;
  height: 3px;
  background: var(--gray-100);
  border-radius: 2px;
  margin-top: 6px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  background: var(--black);
  border-radius: 2px;
  transition: width 0.8s ease;
}

.recent-section {
  padding: 14px 20px;
  border-top: 1px solid var(--gray-100);
}
.recent-label {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  color: var(--gray-400);
  letter-spacing: 1px;
  text-transform: uppercase;
  margin-bottom: 10px;
}
.recent-list { display: flex; gap: 8px; flex-wrap: wrap; }
.recent-tag {
  font-size: 0.7rem;
  padding: 4px 10px;
  background: var(--gray-50);
  border: 1px solid var(--gray-100);
  border-radius: 3px;
  color: var(--gray-500);
  font-family: var(--font-mono);
}

@media (max-width: 768px) {
  .metrics-grid { grid-template-columns: repeat(2, 1fr); }
  .config-row { flex-direction: column; }
  .config-item { border-right: none; border-bottom: 1px solid var(--gray-100); }
}
</style>
