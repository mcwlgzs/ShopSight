<!--
  Home.vue - ShopSight 首页

  布局：Hero（品牌+终端+CTA） → Dashboard → 历史记录
-->
<template>
  <div class="home">
    <Navbar :currentStep="0" stepName="" />

    <div class="main-content">
      <!-- ====== Hero 区域 ====== -->
      <section class="hero-section">
        <div class="hero-left">
          <div class="tag-row">
            <span class="accent-tag">Multi-Agent E-Commerce Intelligence</span>
            <span class="version-text">/ v1.0.0</span>
          </div>

          <h1 class="main-title">
            输入商品关键词<br>
            <span class="accent-text">即刻洞察市场</span>
          </h1>

          <div class="hero-desc">
            <p>
              只需一个关键词，<span class="highlight-bold">ShopSight</span> 即自动启动三个专业
              <span class="highlight-accent">AI Agent</span> 并行分析：市场趋势、用户评论、竞品格局。
              通过独创的 <span class="highlight-code">"Forum 辩论机制"</span> 交叉验证，
              <span class="highlight-code">"RAG 知识库"</span> 语义增强，生成深度分析报告。
            </p>
          </div>

          <!-- 主按钮 -->
          <button class="cta-btn" @click="$router.push({ name: 'Start' })">
            <Rocket :size="18" />
            <span>开始分析</span>
            <span class="cta-arrow">→</span>
          </button>

          <div class="hero-chips">
            <span class="hero-chip">3 Agents</span>
            <span class="hero-chip">RAG</span>
            <span class="hero-chip">Forum Debate</span>
            <span class="hero-chip">ReACT</span>
          </div>
        </div>

        <div class="hero-right">
          <div class="visual-card">
            <div class="vc-header">
              <span class="vc-dot green"></span>
              <span class="vc-dot yellow"></span>
              <span class="vc-dot red"></span>
              <span class="vc-title">shopsight — orchestrator</span>
            </div>
            <div class="vc-body">
              <div class="vc-lines">
                <div class="vc-line" v-for="(line, i) in terminalLines" :key="i">
                  <span class="vc-prefix">$</span>
                  <span class="vc-k">{{ line.k }}</span>
                  <span class="vc-op">→</span>
                  <span class="vc-v" :class="{ 'vc-green': line.green }">{{ line.v }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ====== SYSTEM DASHBOARD ====== -->
      <section class="dashboard-wrapper">
        <DashboardStats />
      </section>

      <!-- ====== 历史记录 ====== -->
      <transition name="page-fade">
        <HistoryList v-if="history.length" :items="history" @select="viewHistory" @clear="clearHistory" />
      </transition>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Rocket } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import HistoryList from '../components/HistoryList.vue'
import DashboardStats from '../components/DashboardStats.vue'
import { showToast } from '../utils/toast'

const router = useRouter()
const history = ref([])
const ragChunks = ref(0)
const terminalLines = ref([])
const allLines = ref([
  { k: 'sys.version', v: 'ShopSight v1.0.0 | Multi-Agent Analytics Engine' },
  { k: 'agents.pool', v: '[TrendAgent, ReviewAgent, CompetitorAgent] × 3 workers' },
  { k: 'pipeline', v: 'Query → WebSearch → RAG.ingest → Forum.debate → InsightForge → Report' },
  { k: 'rag.backend', v: 'Qdrant + Neo4j | 0 chunks | sbert-multilingual' },
  { k: 'tools', v: 'TrendForge / MarketPanorama / QuickLookup / ConsumerVoice' },
  { k: 'report.modes', v: 'template(fast ~8s) | ReACT(deep ~25s, max_tools=5/section)' },
  { k: 'search.provider', v: 'mock (SerpAPI / Tavily / Bing / Baidu)' },
  { k: 'status', v: 'all systems operational', green: true },
])

const LS_KEY = 'shopsight_history'

onMounted(async () => {
  history.value = JSON.parse(localStorage.getItem(LS_KEY) || '[]')
  try {
    const resp = await fetch('/api/system/stats')
    if (resp.ok) {
      const data = await resp.json()
      ragChunks.value = data.total_rag_docs || 0
      allLines.value[3].v = `${data.rag_backend || 'Qdrant'} | ${ragChunks.value} chunks | sbert-multilingual`
      allLines.value[6].v = `${data.search_provider || 'mock'} (SerpAPI / Tavily / Bing / Baidu)`
    }
  } catch (e) { console.warn('stats fetch failed', e) }
  // 直接显示所有行，不动画
  terminalLines.value = [...allLines.value]
})

function viewHistory(item) {
  router.push({ name: 'Report', params: { taskId: item.id }, query: { q: item.query } })
}

function clearHistory() {
  localStorage.removeItem(LS_KEY)
  history.value = []
  showToast('历史记录已清空', 'success')
}
</script>

<style scoped>
.home { min-height: 100vh; background: var(--white); }

.main-content {
  max-width: 1280px;
  margin: 0 auto;
  padding: 50px 40px 80px;
}

/* ====== Hero ====== */
.hero-section {
  display: flex;
  justify-content: space-between;
  gap: 60px;
  margin-bottom: 60px;
}
.hero-left { flex: 1; }

.tag-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
  font-family: var(--font-mono);
  font-size: 0.78rem;
}
.accent-tag {
  background: var(--black);
  color: var(--white);
  padding: 4px 12px;
  font-weight: 700;
  font-size: 0.72rem;
  letter-spacing: 0.5px;
}
.version-text { color: var(--gray-400); font-weight: 500; }

.main-title {
  font-size: 3.6rem;
  line-height: 1.15;
  font-weight: 500;
  margin-bottom: 32px;
  letter-spacing: -1.5px;
  color: var(--black);
}
.accent-text {
  color: var(--black);
  text-decoration: underline;
  text-decoration-color: rgba(0, 0, 0, 0.2);
  text-underline-offset: 6px;
  text-decoration-thickness: 3px;
}

.hero-desc {
  font-size: 1rem;
  line-height: 1.9;
  color: var(--gray-500);
  max-width: 580px;
  margin-bottom: 36px;
}
.hero-desc p { margin-bottom: 0; }
.highlight-bold { color: var(--black); font-weight: 700; }
.highlight-accent { color: var(--black); font-weight: 700; font-family: var(--font-mono); }
.highlight-code {
  background: rgba(0, 0, 0, 0.05);
  padding: 2px 12px;
  border-radius: 2px;
  font-family: var(--font-mono);
  font-size: 0.9em;
  color: var(--black);
  font-weight: 600;
}

/* ====== CTA 按钮 ====== */
.cta-btn {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  background: var(--black);
  color: var(--white);
  border: none;
  padding: 16px 36px;
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 1rem;
  letter-spacing: 1px;
  cursor: pointer;
  transition: all 0.25s;
}
.cta-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
}
.cta-arrow {
  margin-left: 4px;
  transition: transform 0.2s;
}
.cta-btn:hover .cta-arrow { transform: translateX(4px); }

.hero-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 24px;
}
.hero-chip {
  font-family: var(--font-mono);
  font-size: 0.68rem;
  font-weight: 600;
  padding: 4px 12px;
  border: 1px solid var(--gray-200);
  color: var(--gray-500);
  letter-spacing: 0.3px;
}

/* ====== 终端卡片 ====== */
.hero-right { flex: 0 0 420px; display: flex; align-items: center; }
.visual-card {
  width: 100%;
  height: 360px;
  background: var(--gray-900);
  border-radius: 6px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.12);
  display: flex;
  flex-direction: column;
}
.vc-header {
  padding: 10px 14px;
  background: var(--gray-800);
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
.vc-dot { width: 10px; height: 10px; border-radius: 50%; }
.vc-dot.green { background: #34D399; }
.vc-dot.yellow { background: #FBBF24; }
.vc-dot.red { background: #F87171; }
.vc-title {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--gray-400);
  margin-left: 8px;
}
.vc-body {
  padding: 16px;
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}
.vc-body::-webkit-scrollbar { width: 4px; }
.vc-body::-webkit-scrollbar-track { background: transparent; }
.vc-body::-webkit-scrollbar-thumb { background: var(--gray-700); border-radius: 2px; }
.vc-line {
  font-family: var(--font-mono);
  font-size: 0.8rem;
  color: var(--gray-300);
  line-height: 2;
}
.vc-prefix { color: var(--gray-600); margin-right: 6px; font-weight: 700; }
.vc-k { color: #A3A3A3; }
.vc-op { color: var(--gray-500); margin: 0 6px; }
.vc-v { color: var(--gray-300); }
.vc-green { color: var(--green); }

/* ====== Dashboard ====== */
.dashboard-wrapper {
  margin-bottom: 50px;
}

.page-fade-enter-active, .page-fade-leave-active { transition: opacity 0.3s ease; }
.page-fade-enter-from, .page-fade-leave-to { opacity: 0; }

/* ====== 响应式 ====== */
@media (max-width: 1024px) {
  .hero-section { flex-direction: column; gap: 40px; }
  .hero-right { flex: 1; }
  .main-title { font-size: 2.4rem; }
  .cta-btn { width: 100%; justify-content: center; }
}
</style>
