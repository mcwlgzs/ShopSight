<!--
  ReportView.vue - 分析报告页面

  两栏布局（左宽右窄）：
  - 左侧主区域: 报告内容（iframe，占满宽度）
  - 右侧边栏: 报告元信息 + 操作按钮 + Agent 时间线（可折叠）
-->
<template>
  <div class="report-page">
    <Navbar :currentStep="3" stepName="分析报告" />

    <div class="report-layout">
      <!-- 左侧：报告内容（主体） -->
      <div class="report-main">
        <div class="report-hero">
          <div class="report-hero-copy">
            <div class="report-kicker">SHOPSIGHT INTELLIGENCE DOSSIER</div>
            <h1 class="report-heading">{{ query || '电商智能分析报告' }}</h1>
            <p class="report-subheading">{{ executiveSummary }}</p>
          </div>
          <div class="report-hero-meta">
            <div class="hero-chip">
              <span class="hero-chip-label">评级</span>
              <span class="hero-chip-value">{{ reportTier }}</span>
            </div>
            <div class="hero-chip">
              <span class="hero-chip-label">结构</span>
              <span class="hero-chip-value">{{ sections.length || 0 }} Sections</span>
            </div>
            <div class="hero-chip">
              <span class="hero-chip-label">证据</span>
              <span class="hero-chip-value">{{ evidenceDepth }}</span>
            </div>
          </div>
        </div>
        <div class="report-frame-wrapper">
          <div class="frame-header">
            <span class="fh-dot green"></span>
            <span class="fh-dot yellow"></span>
            <span class="fh-dot red"></span>
            <span class="fh-title">report — {{ query }}</span>
          </div>
          <iframe
            ref="reportFrame"
            class="report-iframe"
            :srcdoc="reportHtml"
            sandbox="allow-same-origin"
            title="分析报告内容"
            @load="adjustFrameHeight"
          ></iframe>
        </div>
      </div>

      <!-- 右侧：元信息 + 操作 + 时间线 -->
      <div class="report-sidebar">
        <div class="executive-card">
          <div class="executive-top">
            <span class="executive-label">EXECUTIVE SCORE</span>
            <span class="executive-score">{{ reportScore }}</span>
          </div>
          <div class="executive-tier">{{ reportTier }}</div>
          <p class="executive-desc">{{ executiveSummary }}</p>
          <div class="executive-points">
            <div class="executive-point" v-for="item in quickFacts" :key="item.label">
              <span class="executive-point-label">{{ item.label }}</span>
              <span class="executive-point-value">{{ item.value }}</span>
            </div>
          </div>
        </div>

        <!-- 章节导航 -->
        <div class="section-outline" v-if="sections.length">
          <div class="outline-header">
            <span class="outline-title">章节导航</span>
            <span class="outline-count">{{ sections.length }}</span>
          </div>
          <div class="outline-list">
            <div class="outline-item" v-for="(sec, i) in sections" :key="i"
                 :class="{ active: activeSection === i }"
                 @click="scrollToSection(i); activeSection = i">
              <div class="outline-connector">
                <div class="outline-dot"></div>
                <div class="outline-line" v-if="i < sections.length - 1"></div>
              </div>
              <div class="outline-content">
                <span class="outline-num">{{ String(i + 1).padStart(2, '0') }}</span>
                <span class="outline-text">{{ sec.title }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 报告统计卡片 -->
        <div class="stats-card">
          <div class="sc-row">
            <div class="sc-item">
              <div class="sc-val">{{ wordCount }}</div>
              <div class="sc-label">字数</div>
            </div>
            <div class="sc-item">
              <div class="sc-val">{{ readingTime }}<span class="sc-unit">min</span></div>
              <div class="sc-label">阅读时长</div>
            </div>
            <div class="sc-item">
              <div class="sc-val">{{ sections.length }}</div>
              <div class="sc-label">章节</div>
            </div>
            <div class="sc-item">
              <div class="sc-val">{{ tableCount }}</div>
              <div class="sc-label">数据表</div>
            </div>
          </div>
          <div class="sc-bar-wrap">
            <div class="sc-bar-label">数据密度</div>
            <div class="sc-bar"><div class="sc-bar-fill" :style="{ width: dataDensity + '%' }"></div></div>
            <div class="sc-bar-val">{{ dataDensity }}%</div>
          </div>
        </div>

        <!-- 元信息卡片 -->
        <div class="meta-card">
          <div class="meta-header">
            <FileText :size="14" class="diamond" /> 报告信息
          </div>
          <div class="meta-item">
            <span class="meta-label">分析目标</span>
            <span class="meta-value">{{ query }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">任务ID</span>
            <span class="meta-value mono">{{ taskId?.slice(0, 12) }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">生成时间</span>
            <span class="meta-value mono">{{ generatedAt }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">引擎版本</span>
            <span class="meta-value mono">ShopSight v0.9.1</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">数据来源</span>
            <span class="meta-value">3 Agent + RAG + Forum</span>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="action-buttons">
          <button class="action-btn primary" @click="goInteraction">
            <ArrowRight :size="14" style="vertical-align: -2px; margin-right: 4px;" />
            进入深度互动
          </button>
          <div class="action-row">
            <button class="action-btn" @click="goAnalysis">
              <ArrowLeft :size="13" style="vertical-align: -2px; margin-right: 2px;" />
              分析过程
            </button>
            <button class="action-btn" @click="downloadReport">
              <Download :size="13" style="vertical-align: -2px; margin-right: 2px;" />
              下载
            </button>
          </div>
          <div class="action-row">
            <button class="action-btn" @click="copyReportText">
              <Copy :size="13" style="vertical-align: -2px; margin-right: 2px;" />
              复制文本
            </button>
            <button class="action-btn" @click="printReport">
              <Printer :size="13" style="vertical-align: -2px; margin-right: 2px;" />
              打印
            </button>
          </div>
          <button class="action-btn" @click="$router.push('/')">
            <Plus :size="13" style="vertical-align: -2px; margin-right: 2px;" />
            新建分析
          </button>
        </div>

        <!-- Agent 时间线 -->
        <div class="timeline-section" v-if="agentLogs.length">
          <div class="tl-toggle" @click="showTimeline = !showTimeline">
            <span><Clock :size="13" style="vertical-align: -2px; margin-right: 4px;" />Agent 时间线 ({{ agentLogs.length }})</span>
            <component :is="showTimeline ? ChevronUp : ChevronDown" :size="14" class="tl-arrow" />
          </div>
          <div class="tl-body" v-show="showTimeline">
            <AgentTimeline :logs="agentLogs" :auto-scroll="false" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { FileText, Download, ArrowLeft, ArrowRight, Plus, Clock, Copy, Printer, ChevronUp, ChevronDown } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import AgentTimeline from '../components/AgentTimeline.vue'
import { showToast } from '../utils/toast'
import { getTask } from '../api'

const route = useRoute()
const router = useRouter()
const props = defineProps({ taskId: String })

const query = ref(route.query.q || '')
const reportHtml = ref('<div style="padding:40px;color:#999;font-family:monospace">加载中...</div>')
const generatedAt = ref('')
const reportFrame = ref(null)
const agentLogs = ref([])
const showTimeline = ref(false)
const sections = ref([])

const wordCount = computed(() => {
  const text = reportHtml.value.replace(/<[^>]*>/g, '').replace(/\s+/g, '')
  return text.length
})
const readingTime = computed(() => Math.max(1, Math.ceil(wordCount.value / 400)))
const tableCount = computed(() => (reportHtml.value.match(/<table/g) || []).length)
const dataDensity = computed(() => {
  const tables = tableCount.value
  const secs = sections.value.length || 1
  return Math.min(98, Math.round((tables / secs) * 30 + secs * 8 + 10))
})
const reportScore = computed(() => {
  const structure = Math.min(30, sections.value.length * 6)
  const evidence = Math.min(30, tableCount.value * 9)
  const depth = Math.min(40, Math.round(wordCount.value / 180))
  return Math.min(98, 40 + structure + evidence + depth)
})
const reportTier = computed(() => {
  if (reportScore.value >= 92) return '机构级交付'
  if (reportScore.value >= 84) return '深度决策版'
  if (reportScore.value >= 74) return '标准专业版'
  return '基础分析版'
})
const evidenceDepth = computed(() => {
  if (tableCount.value >= 4) return '高密度'
  if (tableCount.value >= 2) return '中密度'
  return '基础密度'
})
const executiveSummary = computed(() => {
  const target = query.value || '当前分析目标'
  return `围绕“${target}”完成多智能体交叉研判，整合趋势、评论、竞品与 RAG 证据，形成可直接用于业务讨论与策略判断的结构化报告。`
})
const quickFacts = computed(() => ([
  { label: '阅读时长', value: `${readingTime.value} min` },
  { label: '数据密度', value: `${dataDensity.value}%` },
  { label: '表格证据', value: `${tableCount.value} 份` },
  { label: '章节规模', value: `${sections.value.length || 0} 节` },
]))

const activeSection = ref(-1)

function extractSections() {
  const html = reportHtml.value || ''
  const regex = /<h2[^>]*>(.*?)<\/h2>/gi
  const found = []
  let match
  while ((match = regex.exec(html)) !== null) {
    found.push({ title: match[1].replace(/<[^>]*>/g, ''), index: found.length })
  }
  sections.value = found
}

function handleKeyboard(e) {
  if ((e.ctrlKey || e.metaKey) && e.key === 'p') {
    e.preventDefault()
    printReport()
  }
}

onMounted(async () => {
  window.addEventListener('keydown', handleKeyboard)
  const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
  const item = items.find(i => i.id === props.taskId)
  if (item) {
    reportHtml.value = item.html
    query.value = item.query
    generatedAt.value = new Date(item.ts).toLocaleString('zh-CN')
    extractSections()
  } else {
    reportHtml.value = '<div style="padding:40px;color:#999;font-family:monospace">未找到该报告，请重新分析</div>'
  }

  try {
    const resp = await fetch(`/api/tasks/${props.taskId}/logs`)
    if (resp.ok) agentLogs.value = await resp.json()
  } catch (e) { console.warn('Failed to load task logs', e) }

  try {
    const resp2 = await fetch(`/api/report/${props.taskId}/agent-log`)
    if (resp2.ok) {
      const logs = await resp2.json()
      if (logs.length) agentLogs.value = [...agentLogs.value, ...logs]
    }
  } catch (e) { console.warn('Failed to load agent log', e) }

  // 加载智能摘要
  loadSummary()
})

// 加载智能摘要
async function loadSummary() {
  try {
    // 从 task 获取报告摘要
    const taskData = await getTask(props.taskId)
    if (taskData?.summary) {
      executiveSummary.value = taskData.summary
    }
  } catch (e) {
    // 使用默认摘要
  }
}

function adjustFrameHeight() {
  try {
    const frame = reportFrame.value
    if (frame?.contentDocument?.body) {
      frame.style.height = frame.contentDocument.body.scrollHeight + 40 + 'px'
    }
  } catch {}
}

function printReport() {
  try { reportFrame.value?.contentWindow?.print() }
  catch { window.print() }
}

async function downloadReport() {
  try {
    const resp = await fetch(`/api/report/${props.taskId}/download`)
    if (resp.ok) {
      const blob = await resp.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `shopsight-report-${props.taskId?.slice(0, 12)}.html`
      a.click()
      URL.revokeObjectURL(url)
    } else {
      const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
      const item = items.find(i => i.id === props.taskId)
      if (item?.html) {
        const blob = new Blob([item.html], { type: 'text/html' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `shopsight-report-${props.taskId?.slice(0, 12)}.html`
        a.click()
        URL.revokeObjectURL(url)
      }
    }
  } catch (e) {
    showToast('下载失败，请重试', 'error')
  }
}

function scrollToSection(idx) {
  try {
    const frame = reportFrame.value
    if (frame?.contentDocument) {
      const headings = frame.contentDocument.querySelectorAll('h2')
      if (headings[idx]) {
        headings[idx].scrollIntoView({ behavior: 'smooth', block: 'start' })
      }
    }
  } catch {}
}

async function copyReportText() {
  try {
    const frame = reportFrame.value
    let text = ''
    if (frame?.contentDocument?.body) {
      text = frame.contentDocument.body.innerText
    } else {
      text = reportHtml.value.replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim()
    }
    await navigator.clipboard.writeText(text)
    showToast('报告文本已复制到剪贴板', 'success')
  } catch {
    showToast('复制失败，请手动选择复制', 'error')
  }
}

function goInteraction() {
  router.push({ name: 'Interaction', params: { taskId: props.taskId }, query: { q: query.value } })
}

function goAnalysis() {
  router.push({ name: 'Analysis', params: { taskId: props.taskId }, query: { q: query.value } })
}

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyboard)
})
</script>

<style scoped>
.report-page {
  min-height: 100vh;
  background: var(--gray-50);
  display: flex;
  flex-direction: column;
}

/* ====== 两栏布局（左宽右窄） ====== */
.report-layout {
  flex: 1;
  max-width: 1400px;
  width: 100%;
  margin: 0 auto;
  padding: 20px 24px;
  display: flex;
  gap: 20px;
  align-items: flex-start;
}

/* ====== 左侧报告（主体） ====== */
.report-main {
  flex: 1;
  min-width: 0;
}
.report-hero {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  padding: 24px 28px;
  margin-bottom: 16px;
  border: 1px solid var(--gray-200);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(250, 250, 250, 0.98));
  box-shadow: 0 14px 40px rgba(15, 23, 42, 0.04);
}
.report-hero-copy {
  min-width: 0;
}
.report-kicker {
  font-family: var(--font-mono);
  font-size: 0.64rem;
  letter-spacing: 0.14em;
  color: var(--gray-400);
  margin-bottom: 10px;
}
.report-heading {
  font-family: var(--font-display);
  font-size: 2.1rem;
  line-height: 1.05;
  color: var(--gray-900);
  margin: 0 0 10px;
  letter-spacing: -0.03em;
}
.report-subheading {
  max-width: 820px;
  font-size: 0.95rem;
  line-height: 1.8;
  color: var(--gray-600);
}
.report-hero-meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(110px, 1fr));
  gap: 10px;
  align-content: start;
  min-width: 360px;
}
.hero-chip {
  padding: 14px 14px 12px;
  border: 1px solid var(--gray-200);
  background: rgba(255, 255, 255, 0.9);
}
.hero-chip-label {
  display: block;
  font-family: var(--font-mono);
  font-size: 0.58rem;
  letter-spacing: 0.08em;
  color: var(--gray-400);
  margin-bottom: 6px;
}
.hero-chip-value {
  display: block;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--gray-900);
}
.report-frame-wrapper {
  background: var(--white);
  border: 1px solid var(--gray-200);
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.05);
  overflow: hidden;
}
.frame-header {
  padding: 8px 14px;
  background: var(--gray-900);
  display: flex;
  align-items: center;
  gap: 6px;
}
.fh-dot { width: 8px; height: 8px; border-radius: 50%; }
.fh-dot.green { background: #34D399; }
.fh-dot.yellow { background: #FBBF24; }
.fh-dot.red { background: #F87171; }
.fh-title {
  font-family: var(--font-mono); font-size: 0.68rem;
  color: var(--gray-400); margin-left: 6px;
}
.report-iframe {
  width: 100%;
  border: none;
  min-height: 700px;
  background: var(--white);
}

/* ====== 右侧边栏 ====== */
.report-sidebar {
  width: 300px;
  flex-shrink: 0;
  position: sticky;
  top: 76px;
  max-height: calc(100vh - 96px);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-bottom: 20px;
}
.report-sidebar::-webkit-scrollbar { width: 4px; }
.report-sidebar::-webkit-scrollbar-track { background: transparent; }
.report-sidebar::-webkit-scrollbar-thumb { background: var(--gray-200); border-radius: 2px; }
.report-sidebar::-webkit-scrollbar-thumb:hover { background: var(--gray-300); }
.executive-card {
  padding: 18px 18px 16px;
  background: var(--gray-900);
  color: var(--white);
  box-shadow: 0 14px 32px rgba(15, 23, 42, 0.12);
}
.executive-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 10px;
}
.executive-label {
  font-family: var(--font-mono);
  font-size: 0.58rem;
  letter-spacing: 0.12em;
  color: rgba(255, 255, 255, 0.58);
}
.executive-score {
  font-family: var(--font-display);
  font-size: 2rem;
  line-height: 1;
  letter-spacing: -0.04em;
}
.executive-tier {
  font-size: 1rem;
  font-weight: 600;
  margin-bottom: 8px;
}
.executive-desc {
  font-size: 0.76rem;
  line-height: 1.8;
  color: rgba(255, 255, 255, 0.72);
}
.executive-points {
  margin-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  padding-top: 12px;
  display: grid;
  gap: 10px;
}
.executive-point {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.executive-point-label {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  color: rgba(255, 255, 255, 0.52);
}
.executive-point-value {
  font-size: 0.72rem;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
}

/* 元信息 */
.meta-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  padding: 16px;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.03);
}
.meta-header {
  font-family: var(--font-mono); font-size: 0.72rem;
  color: var(--gray-400);
  display: flex; align-items: center; gap: 6px;
  margin-bottom: 14px;
}
.diamond { color: var(--black); font-size: 0.9rem; }
.meta-item { display: flex; flex-direction: column; gap: 2px; margin-bottom: 10px; }
.meta-item:last-child { margin-bottom: 0; }
.meta-label {
  font-family: var(--font-mono); font-size: 0.58rem;
  color: var(--gray-400); text-transform: uppercase; letter-spacing: 0.5px;
}
.meta-value { font-size: 0.78rem; font-weight: 500; line-height: 1.4; word-break: break-all; }
.meta-value.mono { font-family: var(--font-mono); font-size: 0.72rem; color: var(--gray-500); }

/* 按钮 */
.action-buttons { display: flex; flex-direction: column; gap: 6px; }
.action-row { display: flex; gap: 6px; }
.action-row .action-btn { flex: 1; }
.action-btn {
  padding: 10px 8px;
  background: var(--white);
  color: var(--gray-600);
  border: 1px solid var(--gray-200);
  font-family: var(--font-mono); font-size: 0.72rem; font-weight: 600;
  cursor: pointer; transition: all 0.15s; text-align: center;
}
.action-btn:hover { border-color: var(--black); color: var(--black); }
.action-btn.primary {
  background: var(--black); color: var(--white); border-color: var(--black);
}
.action-btn.primary:hover { background: var(--gray-800); border-color: var(--gray-800); }

/* 时间线 */
.timeline-section {
  background: var(--white);
  border: 1px solid var(--gray-200);
  overflow: hidden;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.03);
}
.tl-toggle {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 16px;
  font-family: var(--font-mono); font-size: 0.72rem;
  color: var(--gray-500); cursor: pointer; user-select: none;
}
.tl-toggle:hover { background: var(--gray-50); }
.tl-arrow { font-size: 0.6rem; color: var(--gray-400); }
.tl-body { max-height: 400px; overflow-y: auto; }

/* ====== 章节导航 ====== */
.section-outline {
  background: var(--white);
  border: 1px solid var(--gray-200);
  padding: 14px 16px;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.03);
}
.outline-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.outline-title {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--gray-500);
}
.outline-count {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  font-weight: 600;
  padding: 1px 6px;
  background: var(--gray-100);
  color: var(--gray-400);
  border-radius: 3px;
}
.outline-list { display: flex; flex-direction: column; }
.outline-item {
  display: flex;
  gap: 10px;
  cursor: pointer;
  transition: opacity 0.15s;
}
.outline-item:hover { opacity: 0.7; }
.outline-item.active .outline-dot { background: var(--black); box-shadow: 0 0 0 2px rgba(0,0,0,0.1); }
.outline-item.active .outline-text { color: var(--black); font-weight: 600; }
.outline-connector {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 12px;
  flex-shrink: 0;
}
.outline-dot {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: var(--gray-300);
  margin-top: 6px;
  flex-shrink: 0;
}
.outline-line {
  width: 1px; flex: 1;
  background: var(--gray-200);
  min-height: 12px;
}
.outline-content {
  display: flex;
  gap: 8px;
  align-items: baseline;
  padding-bottom: 10px;
}
.outline-num {
  font-family: var(--font-mono);
  font-size: 0.58rem;
  color: var(--gray-300);
  font-weight: 600;
  min-width: 16px;
}
.outline-text {
  font-size: 0.75rem;
  color: var(--gray-600);
  line-height: 1.5;
}

/* ====== 报告统计 ====== */
.stats-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  padding: 14px 16px;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.03);
}
.sc-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1px;
  margin-bottom: 12px;
}
.sc-item { text-align: center; }
.sc-val {
  font-family: var(--font-mono);
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--black);
}
.sc-unit {
  font-size: 0.6rem;
  color: var(--gray-400);
  font-weight: 500;
  margin-left: 1px;
}
.sc-label {
  font-size: 0.6rem;
  color: var(--gray-400);
  margin-top: 2px;
}
.sc-bar-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}
.sc-bar-label {
  font-family: var(--font-mono);
  font-size: 0.58rem;
  color: var(--gray-400);
  white-space: nowrap;
}
.sc-bar {
  flex: 1;
  height: 3px;
  background: var(--gray-100);
  border-radius: 2px;
  overflow: hidden;
}
.sc-bar-fill {
  height: 100%;
  background: var(--black);
  border-radius: 2px;
  transition: width 0.8s ease;
}
.sc-bar-val {
  font-family: var(--font-mono);
  font-size: 0.58rem;
  color: var(--gray-400);
  min-width: 28px;
  text-align: right;
}

/* ====== 响应式 ====== */
@media (max-width: 900px) {
  .report-layout { flex-direction: column-reverse; }
  .report-hero {
    flex-direction: column;
    padding: 20px;
  }
  .report-hero-meta {
    min-width: 0;
    grid-template-columns: repeat(3, 1fr);
  }
  .report-sidebar {
    width: 100%; position: static;
    flex-direction: row; flex-wrap: wrap; gap: 8px;
  }
  .executive-card { width: 100%; }
  .meta-card { flex: 1; min-width: 200px; }
  .action-buttons { flex: 1; min-width: 200px; }
  .timeline-section { width: 100%; }
}

@media (max-width: 640px) {
  .report-layout {
    padding: 16px;
  }
  .report-heading {
    font-size: 1.6rem;
  }
  .report-hero-meta {
    grid-template-columns: 1fr;
  }
  .action-row {
    flex-direction: column;
  }
}
</style>
