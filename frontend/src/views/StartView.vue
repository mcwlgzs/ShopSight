<!--
  StartView.vue - 开始分析页面

  独立页面，包含：
  - 工作流步骤说明
  - 输入控制台（关键词输入 + 快捷标签 + 启动按钮）
-->
<template>
  <div class="start-page">
    <Navbar :currentStep="1" stepName="开始分析" />

    <div class="start-content">
      <div class="start-header">
        <router-link to="/" class="back-link">
          <ArrowLeft :size="14" />
          返回首页
        </router-link>
      </div>

      <div class="start-body">
        <!-- 左侧：工作流说明 -->
        <div class="left-panel">
          <div class="panel-label">
            <Workflow :size="14" />
            <span>Analysis Pipeline</span>
          </div>
          <h1 class="panel-title">开始新的分析</h1>
          <p class="panel-desc">
            输入商品关键词，ShopSight 将自动启动三个 AI Agent 并行分析，
            经过 Forum 辩论交叉验证后生成深度报告。
          </p>

          <WorkflowSteps :active-step="0" />

          <div class="pipeline-info">
            <div class="info-item">
              <Clock :size="14" />
              <span>预计耗时 15~30 秒</span>
            </div>
            <div class="info-item">
              <Database :size="14" />
              <span>RAG 知识库自动构建</span>
            </div>
            <div class="info-item">
              <MessageSquare :size="14" />
              <span>多轮 Agent 辩论验证</span>
            </div>
          </div>
        </div>

        <!-- 右侧：输入控制台 -->
        <div class="right-panel">
          <div class="console-box">
            <div class="console-section">
              <div class="console-header">
                <span class="console-label">>_ 输入分析目标</span>
                <span class="console-meta kbd-hint">
                  <kbd>Ctrl</kbd>+<kbd>K</kbd> 聚焦
                </span>
              </div>
              <div class="input-wrapper">
                <input
                  v-model="query"
                  class="code-input"
                  placeholder="输入商品或品类关键词，如：筋膜枪"
                  @keydown.enter="startAnalysis"
                  :disabled="loading"
                  ref="searchInput"
                  autofocus
                />
              </div>
            </div>

            <div class="console-divider"><span>快捷选择</span></div>

            <div class="console-section">
              <div class="quick-tags">
                <span
                  v-for="tag in quickTags"
                  :key="tag"
                  class="quick-tag"
                  :class="{ active: query === tag }"
                  @click="query = tag"
                >{{ tag }}</span>
              </div>
            </div>

            <!-- 智能推荐 -->
            <div class="console-divider" v-if="recommendations.length"><span>智能推荐</span></div>
            <div class="console-section" v-if="recommendations.length">
              <div class="recommendations">
                <span
                  v-for="rec in recommendations"
                  :key="rec.query"
                  class="rec-tag"
                  :title="rec.reason"
                  @click="useRecommendation(rec.query)"
                >
                  {{ rec.query }}
                </span>
              </div>
            </div>

            <div class="console-section btn-section">
              <button
                class="start-btn"
                :disabled="!query.trim() || loading"
                @click="startAnalysis"
              >
                <span v-if="!loading">
                  <Rocket :size="16" style="vertical-align: -3px; margin-right: 6px;" />
                  启动分析引擎
                </span>
                <span v-else class="loading-text">
                  <span class="loading-spinner"></span>
                  初始化中...
                </span>
                <span class="btn-arrow">→</span>
              </button>
            </div>

            <div class="console-section engine-info">
              <span class="engine-badge">Engine ShopSight v1.0.0</span>
              <span class="engine-badge">Stack FastAPI + Vue3 + D3.js</span>
              <span class="engine-badge">RAG Qdrant + Neo4j</span>
            </div>
          </div>

          <!-- 最近分析 -->
          <div class="recent-box" v-if="recentQueries.length">
            <div class="recent-label">
              <History :size="13" />
              最近分析
            </div>
            <div class="recent-list">
              <span
                class="recent-item"
                v-for="q in recentQueries"
                :key="q"
                @click="query = q"
              >{{ q }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Rocket, ArrowLeft, Workflow, Clock, Database, MessageSquare, History } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import WorkflowSteps from '../components/WorkflowSteps.vue'
import { showToast } from '../utils/toast'
import { getRecommendations } from '../api'

const router = useRouter()
const query = ref('')
const loading = ref(false)
const searchInput = ref(null)
const recommendations = ref([])

const quickTags = ['筋膜枪', '扫地机器人', '蓝牙耳机', '空气炸锅', '电动牙刷', '投影仪']

const recentQueries = computed(() => {
  const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
  const unique = [...new Set(items.map(i => i.query))]
  return unique.slice(0, 5)
})

// 加载智能推荐
async function loadRecommendations() {
  try {
    const recs = await getRecommendations(query.value)
    recommendations.value = recs || []
  } catch (e) {
    recommendations.value = []
  }
}

// 输入时加载推荐
watch(query, (val) => {
  if (val.length >= 2) {
    loadRecommendations()
  } else {
    recommendations.value = []
  }
})

function handleKeydown(e) {
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
    e.preventDefault()
    searchInput.value?.focus()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  loadRecommendations()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function startAnalysis() {
  const q = query.value.trim()
  if (!q || loading.value) return
  loading.value = true
  showToast(`开始分析「${q}」...`, 'info')
  const taskId = 'task-' + (crypto.randomUUID?.() || Date.now() + '-' + Math.random().toString(36).slice(2, 8))
  router.push({ name: 'Analysis', params: { taskId }, query: { q } })
}

function useRecommendation(recQuery) {
  query.value = recQuery
  startAnalysis()
}

onUnmounted(() => {
  loading.value = false
})
</script>

<style scoped>
.start-page {
  min-height: 100vh;
  background: var(--white);
  display: flex;
  flex-direction: column;
}

.start-content {
  flex: 1;
  max-width: 1280px;
  width: 100%;
  margin: 0 auto;
  padding: 30px 40px 80px;
}

.start-header {
  margin-bottom: 30px;
}
.back-link {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-400);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border: 1px solid var(--gray-200);
  transition: all 0.15s;
  text-decoration: none;
}
.back-link:hover { border-color: var(--black); color: var(--black); }

.start-body {
  display: flex;
  gap: 60px;
  align-items: flex-start;
}

/* ====== 左侧 ====== */
.left-panel { flex: 1; }

.panel-label {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}

.panel-title {
  font-size: 2.2rem;
  font-weight: 520;
  margin-bottom: 12px;
  letter-spacing: -0.5px;
}

.panel-desc {
  color: var(--gray-500);
  margin-bottom: 28px;
  line-height: 1.7;
  font-size: 0.95rem;
  max-width: 480px;
}

.pipeline-info {
  margin-top: 24px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.info-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-500);
}
.info-item svg { color: var(--gray-400); }

/* ====== 右侧 ====== */
.right-panel { flex: 0 0 520px; }

.console-box {
  width: 100%;
  border: 1px solid var(--gray-300);
  padding: 6px;
  box-shadow: inset 0 0 0 1px var(--gray-100);
}
.console-section { padding: 18px; }
.console-section.btn-section { padding-top: 0; }
.console-section.engine-info {
  padding-top: 0;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.engine-badge {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
}
.console-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-500);
}
.kbd-hint {
  display: flex;
  align-items: center;
  gap: 3px;
}
.kbd-hint kbd {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  padding: 1px 5px;
  background: var(--gray-100);
  border: 1px solid var(--gray-200);
  border-radius: 3px;
  color: var(--gray-400);
}
.input-wrapper { border: 1px solid var(--gray-200); background: var(--gray-50); }
.code-input {
  width: 100%;
  border: none;
  background: transparent;
  padding: 16px 18px;
  font-family: var(--font-mono);
  font-size: 0.92rem;
  outline: none;
  color: var(--black);
}
.code-input::placeholder { color: var(--gray-400); }

.console-divider {
  display: flex;
  align-items: center;
  margin: 4px 0;
  padding: 0 18px;
}
.console-divider::before,
.console-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--gray-100);
}
.console-divider span {
  padding: 0 12px;
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-300);
  letter-spacing: 1px;
}

.quick-tags { display: flex; flex-wrap: wrap; gap: 8px; }
.quick-tag {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  padding: 6px 14px;
  border: 1px solid var(--gray-200);
  cursor: pointer;
  transition: all 0.15s;
  color: var(--gray-600);
}
.quick-tag:hover,
.quick-tag.active {
  border-color: var(--black);
  color: var(--black);
  background: var(--gray-50);
}

/* ====== 智能推荐 ====== */
.recommendations { display: flex; flex-wrap: wrap; gap: 8px; }
.rec-tag {
  font-family: var(--font-mono);
  font-size: 0.75rem;
  padding: 5px 12px;
  border: 1px solid var(--blue-200);
  background: var(--blue-50);
  color: var(--blue-600);
  cursor: pointer;
  transition: all 0.15s;
  display: flex;
  align-items: center;
  gap: 6px;
}
.rec-tag:hover {
  border-color: var(--blue-500);
  background: var(--blue-100);
}

.start-btn {
  position: relative;
  overflow: hidden;
  width: 100%;
  background: var(--black);
  color: var(--white);
  border: none;
  padding: 18px;
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  letter-spacing: 1px;
  cursor: pointer;
  transition: all 0.3s;
}
.start-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}
.start-btn:disabled {
  background: var(--gray-200);
  color: var(--gray-400);
  cursor: not-allowed;
}
.loading-text { display: flex; align-items: center; gap: 8px; }
.loading-spinner {
  width: 14px; height: 14px;
  border: 2px solid rgba(255,255,255,0.2);
  border-top-color: var(--white);
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ====== 最近分析 ====== */
.recent-box {
  margin-top: 16px;
  padding: 14px 16px;
  border: 1px solid var(--gray-200);
}
.recent-label {
  font-family: var(--font-mono);
  font-size: 0.68rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}
.recent-list { display: flex; flex-wrap: wrap; gap: 8px; }
.recent-item {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 4px 12px;
  border: 1px solid var(--gray-200);
  color: var(--gray-500);
  cursor: pointer;
  transition: all 0.15s;
}
.recent-item:hover {
  border-color: var(--black);
  color: var(--black);
}

/* ====== 响应式 ====== */
@media (max-width: 1024px) {
  .start-body { flex-direction: column; gap: 40px; }
  .right-panel { flex: 1; width: 100%; }
  .panel-title { font-size: 1.8rem; }
}
</style>
