<!--
  StatsView.vue - 系统统计页

  展示系统运行统计、Dashboard 详细数据
-->
<template>
  <div class="stats-page">
    <Navbar :currentStep="0" stepName="" />

    <div class="page-content">
      <div class="page-header">
        <h1 class="page-title">系统统计</h1>
        <p class="page-desc">系统运行状态与详细数据</p>
      </div>

      <!-- 加载状态 -->
      <div v-if="loading" class="loading-state">
        <div class="spinner"></div>
        <span>加载中...</span>
      </div>

      <!-- 错误状态 -->
      <div v-else-if="error" class="error-state">
        <AlertCircle :size="20" />
        <span>{{ error }}</span>
        <button class="retry-btn" @click="fetchStats">重试</button>
      </div>

      <!-- 统计详情 -->
      <div v-else class="stats-container">
        <!-- 核心指标卡片 -->
        <div class="stats-grid">
          <div class="stat-card">
            <div class="stat-header">
              <Activity :size="20" />
              <span class="stat-title">总任务数</span>
            </div>
            <div class="stat-value">{{ stats.total_tasks || 0 }}</div>
            <div class="stat-detail">
              <span>完成: {{ stats.completed_tasks || 0 }}</span>
              <span>失败: {{ stats.failed_tasks || 0 }}</span>
            </div>
          </div>

          <div class="stat-card">
            <div class="stat-header">
              <Clock :size="20" />
              <span class="stat-title">平均耗时</span>
            </div>
            <div class="stat-value">{{ formatDuration(stats.avg_duration) }}</div>
            <div class="stat-detail">
              <span>最长: {{ formatDuration(stats.max_duration) }}</span>
            </div>
          </div>

          <div class="stat-card">
            <div class="stat-header">
              <Zap :size="20" />
              <span class="stat-title">API 调用</span>
            </div>
            <div class="stat-value">{{ stats.total_api_calls || 0 }}</div>
            <div class="stat-detail">
              <span>今日: {{ stats.today_api_calls || 0 }}</span>
            </div>
          </div>

          <div class="stat-card">
            <div class="stat-header">
              <Users :size="20" />
              <span class="stat-title">Agent 执行</span>
            </div>
            <div class="stat-value">{{ stats.total_agent_runs || 0 }}</div>
            <div class="stat-detail">
              <span>成功: {{ stats.successful_runs || 0 }}</span>
            </div>
          </div>
        </div>

        <!-- 系统配置信息 -->
        <div class="info-section">
          <h3 class="section-title">系统配置</h3>
          <div class="config-grid">
            <div class="config-item">
              <span class="config-label">搜索服务</span>
              <span class="config-value">{{ stats.search_provider || 'mock' }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">RAG 后端</span>
              <span class="config-value">{{ stats.rag_backend || 'Qdrant' }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">嵌入模型</span>
              <span class="config-value">{{ stats.embedding_model || 'sbert-multilingual' }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">LLM 模型</span>
              <span class="config-value">{{ stats.llm_model || '未配置' }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">RAG 文档数</span>
              <span class="config-value">{{ stats.total_rag_docs || 0 }}</span>
            </div>
            <div class="config-item">
              <span class="config-label">工作线程</span>
              <span class="config-value">{{ stats.worker_threads || 3 }}</span>
            </div>
          </div>
        </div>

        <!-- 性能指标 -->
        <div class="info-section">
          <h3 class="section-title">性能指标</h3>
          <div class="metrics-grid">
            <div class="metric-card">
              <TrendingUp :size="20" />
              <div class="metric-content">
                <span class="metric-label">成功率</span>
                <span class="metric-value">{{ stats.success_rate || 0 }}%</span>
              </div>
            </div>
            <div class="metric-card">
              <Gauge :size="20" />
              <div class="metric-content">
                <span class="metric-label">平均响应</span>
                <span class="metric-value">{{ formatDuration(stats.avg_response_time) }}</span>
              </div>
            </div>
            <div class="metric-card">
              <Database :size="20" />
              <div class="metric-content">
                <span class="metric-label">内存使用</span>
                <span class="metric-value">{{ stats.memory_usage || 'N/A' }}</span>
              </div>
            </div>
            <div class="metric-card">
              <Cpu :size="20" />
              <div class="metric-content">
                <span class="metric-label">CPU 使用</span>
                <span class="metric-value">{{ stats.cpu_usage || 'N/A' }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Agent 统计 -->
        <div class="info-section" v-if="stats.agents">
          <h3 class="section-title">Agent 统计</h3>
          <div class="agents-list">
            <div v-for="(agent, name) in stats.agents" :key="name" class="agent-item">
              <div class="agent-header">
                <span class="agent-name">{{ name }}</span>
                <span class="agent-runs">{{ agent.runs || 0 }} 次运行</span>
              </div>
              <div class="agent-stats">
                <span>成功: {{ agent.successful || 0 }}</span>
                <span>平均耗时: {{ formatDuration(agent.avg_duration) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import {
  Activity, Clock, Zap, Users,
  TrendingUp, Gauge, Database, Cpu,
  BarChart3,
  AlertCircle
} from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import { getSystemStats } from '../api'

const loading = ref(true)
const error = ref('')
const stats = ref({})

onMounted(async () => {
  await fetchStats()
})

async function fetchStats() {
  loading.value = true
  error.value = ''
  try {
    const data = await getSystemStats()
    stats.value = data || {}
  } catch (e) {
    error.value = e.message || '获取系统统计失败'
  } finally {
    loading.value = false
  }
}

function formatDuration(seconds) {
  if (!seconds) return '-'
  if (seconds < 60) return `${seconds.toFixed(1)}s`
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}m`
  return `${(seconds / 3600).toFixed(1)}h`
}
</script>

<style scoped>
.stats-page {
  min-height: 100vh;
  background: var(--white);
}

.page-content {
  max-width: 1100px;
  margin: 0 auto;
  padding: 40px 32px 80px;
}

.page-header {
  margin-bottom: 32px;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--gray-900);
  margin: 0 0 8px;
}

.page-desc {
  color: var(--gray-500);
  margin: 0;
}

.loading-state,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  color: var(--gray-500);
  gap: 12px;
}

.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--gray-200);
  border-top-color: var(--black);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-state {
  color: var(--red);
}

.retry-btn {
  margin-top: 8px;
  padding: 8px 16px;
  background: var(--black);
  color: var(--white);
  border: none;
  border-radius: 6px;
  cursor: pointer;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 32px;
}

@media (max-width: 900px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.stat-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 12px;
  padding: 20px;
}

.stat-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  color: var(--gray-500);
}

.stat-title {
  font-size: 0.85rem;
  font-weight: 500;
}

.stat-value {
  font-size: 2rem;
  font-weight: 700;
  color: var(--gray-900);
  margin-bottom: 8px;
}

.stat-detail {
  display: flex;
  gap: 16px;
  font-size: 0.8rem;
  color: var(--gray-500);
}

.info-section {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 12px;
  padding: 24px;
  margin-bottom: 20px;
}

.section-title {
  font-size: 1rem;
  font-weight: 600;
  color: var(--gray-900);
  margin: 0 0 16px;
}

.config-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

@media (max-width: 768px) {
  .config-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.config-item {
  display: flex;
  justify-content: space-between;
  padding: 12px 16px;
  background: var(--gray-50);
  border-radius: 8px;
}

.config-label {
  font-size: 0.85rem;
  color: var(--gray-600);
}

.config-value {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--gray-900);
  font-family: var(--font-mono);
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

@media (max-width: 768px) {
  .metrics-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.metric-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  background: var(--gray-50);
  border-radius: 10px;
  color: var(--gray-600);
}

.metric-content {
  display: flex;
  flex-direction: column;
}

.metric-label {
  font-size: 0.75rem;
  color: var(--gray-500);
}

.metric-value {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--gray-900);
}

.agents-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.agent-item {
  padding: 16px;
  background: var(--gray-50);
  border-radius: 8px;
}

.agent-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.agent-name {
  font-weight: 600;
  color: var(--gray-900);
}

.agent-runs {
  font-size: 0.85rem;
  color: var(--gray-600);
}

.agent-stats {
  display: flex;
  gap: 16px;
  font-size: 0.8rem;
  color: var(--gray-500);
}
</style>