<!--
  TasksView.vue - 任务列表页

  展示所有分析任务及其状态、进度
-->
<template>
  <div class="tasks-page">
    <Navbar :currentStep="0" stepName="" />

    <div class="page-content">
      <div class="page-header">
        <h1 class="page-title">任务列表</h1>
        <p class="page-desc">查看所有分析任务的状态与进度</p>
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
        <button class="retry-btn" @click="fetchTasks">重试</button>
      </div>

      <!-- 任务列表 -->
      <div v-else class="tasks-container">
        <div v-if="tasks.length === 0" class="empty-state">
          <Inbox :size="48" />
          <p>暂无任务记录</p>
          <router-link to="/start" class="start-btn">开始分析</router-link>
        </div>

        <div v-else class="task-list">
          <div v-for="task in tasks" :key="task.task_id" class="task-card" @click="viewTask(task)">
            <div class="task-header">
              <span class="task-query">{{ task.query || '未命名任务' }}</span>
              <span class="task-status" :class="getStatusClass(task.status)">
                {{ getStatusText(task.status) }}
              </span>
            </div>
            <div class="task-meta">
              <span class="task-id">ID: {{ task.task_id.slice(0, 8) }}...</span>
              <span class="task-time">{{ formatTime(task.created_at) }}</span>
            </div>
            <div v-if="task.progress !== undefined" class="task-progress">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: task.progress + '%' }"></div>
              </div>
              <span class="progress-text">{{ task.progress }}%</span>
            </div>
            <div v-if="task.current_step" class="task-step">
              当前步骤: {{ task.current_step }}
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Inbox, AlertCircle } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import { getTasks } from '../api'

const router = useRouter()
const tasks = ref([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  await fetchTasks()
})

async function fetchTasks() {
  loading.value = true
  error.value = ''
  try {
    const data = await getTasks(50)
    tasks.value = data.tasks || data || []
  } catch (e) {
    error.value = e.message || '获取任务列表失败'
  } finally {
    loading.value = false
  }
}

function viewTask(task) {
  router.push({ name: 'Report', params: { taskId: task.task_id }, query: { q: task.query } })
}

function getStatusClass(status) {
  const map = {
    pending: 'status-pending',
    running: 'status-running',
    completed: 'status-completed',
    failed: 'status-failed',
    cancelled: 'status-cancelled',
  }
  return map[status] || 'status-unknown'
}

function getStatusText(status) {
  const map = {
    pending: '等待中',
    running: '运行中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消',
  }
  return map[status] || status
}

function formatTime(timeStr) {
  if (!timeStr) return '-'
  const date = new Date(timeStr)
  return date.toLocaleString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
</script>

<style scoped>
.tasks-page {
  min-height: 100vh;
  background: var(--white);
}

.page-content {
  max-width: 1000px;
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
.error-state,
.empty-state {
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

.empty-state p {
  margin: 12px 0;
}

.start-btn {
  padding: 10px 20px;
  background: var(--black);
  color: var(--white);
  text-decoration: none;
  border-radius: 6px;
  font-weight: 500;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.task-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 10px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.2s;
}

.task-card:hover {
  border-color: var(--gray-400);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.task-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.task-query {
  font-weight: 600;
  color: var(--gray-900);
  font-size: 1.05rem;
}

.task-status {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.status-pending {
  background: var(--gray-100);
  color: var(--gray-600);
}

.status-running {
  background: rgba(59, 130, 246, 0.1);
  color: var(--blue);
}

.status-completed {
  background: rgba(34, 197, 94, 0.1);
  color: var(--green);
}

.status-failed {
  background: rgba(239, 68, 68, 0.1);
  color: var(--red);
}

.status-cancelled {
  background: var(--gray-100);
  color: var(--gray-500);
}

.task-meta {
  display: flex;
  gap: 16px;
  font-size: 0.8rem;
  color: var(--gray-500);
  margin-bottom: 12px;
}

.task-progress {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: var(--gray-100);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--black);
  border-radius: 3px;
  transition: width 0.3s;
}

.progress-text {
  font-size: 0.75rem;
  color: var(--gray-500);
  font-family: var(--font-mono);
  min-width: 40px;
}

.task-step {
  margin-top: 10px;
  font-size: 0.8rem;
  color: var(--gray-600);
  padding: 8px 12px;
  background: var(--gray-50);
  border-radius: 6px;
}
</style>