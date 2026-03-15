<!--
  InteractionView.vue - 深度互动页面

  左右 50/50 分栏，填满视口：
  - 左侧: 报告内容直接渲染（非 iframe）
  - 右侧: Report Agent 对话面板（工具卡片 + Chat）
-->
<template>
  <div class="interaction-page">
    <Navbar :currentStep="4" stepName="深度互动" />
    <div class="top-bar">
      <button class="nav-tab" v-if="messages.length" @click="clearChat" title="清空对话">
        <Trash2 :size="12" style="margin-right: 3px;" />
        清空对话
      </button>
      <router-link :to="{ name: 'Report', params: { taskId }, query: { q: query } }" class="nav-tab">
        <ArrowLeft :size="12" style="margin-right: 3px;" />
        返回报告
      </router-link>
    </div>

    <!-- 主内容: 左右分栏 -->
    <div class="split-layout">
      <!-- 左侧: 报告内容 -->
      <div class="left-panel">
        <div class="report-header">
          <span class="report-badge">ANALYSIS REPORT</span>
          <span class="report-id">{{ taskId?.slice(0, 16) }}</span>
        </div>
        <div class="report-content" v-if="reportText" v-html="reportText"></div>
        <div class="report-empty" v-else>
          <div class="re-icon">—</div>
          <div class="re-title">报告未加载</div>
          <div class="re-desc">未找到对应的分析报告，请先完成分析后再查看。</div>
          <router-link to="/" class="re-link">← 返回首页开始分析</router-link>
        </div>
      </div>

      <!-- 右侧: 对话面板 -->
      <div class="right-panel">
        <!-- 工具区头部 -->
        <div class="tools-header">
          <div class="th-left">
            <span class="th-icon th-icon-svg" aria-hidden="true">
              <Bot :size="20" />
            </span>
            <div class="th-info">
              <span class="th-title">Report Agent - Chat</span>
              <span class="th-desc">报告智能体的快速对话版本，可调用 4 种专业工具</span>
            </div>
          </div>
        </div>

        <!-- 4 大工具卡片 2×2（可收起） -->
        <div class="tools-section">
          <div class="ts-toggle" @click="toolsOpen = !toolsOpen">
            <span class="ts-label">
              <Wrench :size="12" style="vertical-align: -2px; margin-right: 4px;" />
              可用工具 ({{ tools.length }})
            </span>
            <ChevronDown :size="14" class="ts-arrow" :class="{ open: toolsOpen }" />
          </div>
          <transition name="tools-slide">
            <div class="tools-grid" v-show="toolsOpen">
              <div class="tool-card" :class="tool.color" v-for="tool in tools" :key="tool.id">
                <div class="tc-icon-wrap">
                  <span class="tc-icon">{{ tool.icon }}</span>
                </div>
                <div class="tc-body">
                  <div class="tc-name">{{ tool.name }}</div>
                  <div class="tc-desc">{{ tool.desc }}</div>
                </div>
              </div>
            </div>
          </transition>
        </div>

        <!-- 聊天消息区 -->
        <div class="chat-area" ref="chatRef">
          <div class="chat-empty" v-if="!messages.length && !sending">
            <div class="waiting-animation">
              <div class="waiting-ring"></div>
              <div class="waiting-ring"></div>
              <div class="waiting-ring"></div>
              <div class="waiting-core">R</div>
            </div>
            <div class="ce-title">与 Report Agent 对话</div>
            <div class="ce-desc">基于已生成的报告内容，您可以提出任何问题。Agent 将调用专业工具为您深度分析。</div>
            <div class="ce-suggestions">
              <span class="ce-tag" @click="inputText = '这个品类的核心竞争格局是什么？'">核心竞争格局</span>
              <span class="ce-tag" @click="inputText = '用户最大的痛点和未满足需求是什么？'">用户痛点分析</span>
              <span class="ce-tag" @click="inputText = '新品牌切入的最佳策略是什么？'">新品牌策略</span>
            </div>
          </div>

          <div v-for="(msg, idx) in messages" :key="idx"
               class="msg" :class="msg.role"
               :style="{ animationDelay: idx * 0.05 + 's' }">
            <div class="msg-avatar" v-if="msg.role === 'user'"><User :size="15" /></div>
            <div class="msg-avatar agent" v-else aria-hidden="true">
              <Bot :size="18" class="agent-avatar-svg" />
            </div>
            <div class="msg-content">
              <div class="msg-header">
                <span class="msg-sender">{{ msg.role === 'user' ? 'You' : 'Report Agent' }}</span>
                <span class="msg-time">{{ msg.ts || '' }}</span>
              </div>
              <div class="msg-bubble" v-if="msg.role === 'user'">{{ msg.content }}</div>
              <div class="msg-bubble" v-else>
                <div class="msg-text" v-html="renderMd(msg.displayContent || msg.content)"></div>
                <button class="msg-copy-btn" v-if="msg.role === 'assistant' && (!msg.isTyping)" @click="copyMessage(msg.content)" title="复制内容">
                  <Copy :size="12" />
                </button>
                <div class="msg-tools" v-if="msg.tool_calls?.length">
                  <span class="mt-badge" v-for="tc in msg.tool_calls" :key="tc.name">
                    {{ getIcon(tc.name) }} {{ tc.name }}
                  </span>
                </div>
              </div>
            </div>
          </div>

        </div>

        <!-- 输入框 -->
        <div class="chat-input-bar">
          <input
            v-model="inputText"
            class="chat-input"
            placeholder="输入您的问题... (Enter 发送)"
            @keydown.enter="send"
            :disabled="sending"
            ref="chatInput"
          />
          <button class="send-btn" @click="send" :disabled="!inputText.trim() || sending">
            <Send :size="16" />
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, Send, Copy, Trash2, Wrench, User, ChevronDown, Bot } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import { showToast } from '../utils/toast'
import { chatWithReport } from '../api'

const route = useRoute()
const taskId = route.params.taskId
const query = ref(route.query.q || '')

const reportText = ref('')
const messages = ref([])
const inputText = ref('')
const sending = ref(false)
const chatRef = ref(null)
const chatInput = ref(null)
const toolsOpen = ref(true)

const tools = [
  { id: 'trend_forge', icon: 'S', name: 'TrendForge 深度归因', color: 'tc-purple',
    desc: '拆解子问题进行多维 RAG 检索，构建因果关联链，提供跨时段深度归因分析。支持月度/季度/年度时间粒度。' },
  { id: 'market_panorama', icon: 'M', name: 'MarketPanorama 全景扫描', color: 'tc-blue',
    desc: '基于图结构广度遍历算法，全量遍历知识库，按维度分类整理市场概览、细分数据与竞争格局全景。' },
  { id: 'quick_lookup', icon: 'Q', name: 'QuickLookup 快速检索', color: 'tc-orange',
    desc: '基于 GraphRAG 的即时查询接口，优化索引效率，快速提取具体数据点、离散事实与节点属性。' },
  { id: 'consumer_voice', icon: 'V', name: 'ConsumerVoice 虚拟访谈', color: 'tc-green',
    desc: '自主式虚拟访谈引擎，并行模拟多角色消费者对话，采集非结构化观点数据与消费心理洞察。' },
]

const iconMap = { trend_forge: 'S', market_panorama: 'M', quick_lookup: 'Q', consumer_voice: 'V' }
function getIcon(name) { return iconMap[name] || '*' }

function renderMd(text) {
  if (!text) return ''
  let html = text
  // Tables
  html = html.replace(/(?:^|\n)(\|.+\|)\n(\|[-| :]+\|)\n((?:\|.+\|\n?)+)/g, (match, header, sep, body) => {
    const headers = header.split('|').filter(c => c.trim()).map(c => `<th>${c.trim()}</th>`).join('')
    const rows = body.trim().split('\n').map(row => {
      const cells = row.split('|').filter(c => c.trim()).map(c => `<td>${c.trim()}</td>`).join('')
      return `<tr>${cells}</tr>`
    }).join('')
    return `<table><thead><tr>${headers}</tr></thead><tbody>${rows}</tbody></table>`
  })
  // Headers
  html = html.replace(/^#### (.+)$/gm, '<h5>$1</h5>')
  html = html.replace(/^### (.+)$/gm, '<h4>$1</h4>')
  html = html.replace(/^## (.+)$/gm, '<h3>$1</h3>')
  // Blockquotes
  html = html.replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>')
  // Code
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>')
  // Bold
  html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
  // Unordered lists
  html = html.replace(/(?:^|\n)((?:- .+\n?)+)/g, (match, list) => {
    const items = list.trim().split('\n').map(l => `<li>${l.replace(/^- /, '')}</li>`).join('')
    return `<ul>${items}</ul>`
  })
  // Line breaks
  html = html.replace(/\n/g, '<br>')
  return DOMPurify.sanitize(html)
}

onMounted(() => {
  // 从 localStorage 加载报告，提取纯文本（去掉 HTML 壳只保留内容）
  const items = JSON.parse(localStorage.getItem('shopsight_history') || '[]')
  const found = items.find(item => item.id === taskId)
  if (found?.html) {
    // 提取 .container 内容
    const match = found.html.match(/<div class="container">([\s\S]*?)<\/div>\s*<\/body>/)
    if (match) {
      reportText.value = DOMPurify.sanitize(match[1])
    } else {
      reportText.value = DOMPurify.sanitize(found.html)
    }
  }
})

async function send() {
  const text = inputText.value.trim()
  if (!text || sending.value) return

  const now = new Date().toLocaleTimeString('zh-CN', { hour12: false, hour: '2-digit', minute: '2-digit' })
  messages.value.push({ role: 'user', content: text, ts: now })
  inputText.value = ''
  sending.value = true
  scrollBottom()

  try {
    const history = messages.value.slice(-10).map(m => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.content,
    }))

    const data = await chatWithReport(taskId, text, history.slice(0, -1))
    const fullContent = (data && data.response) ? String(data.response).trim() : '（暂无回复，请重试）'

    const tNow = new Date().toLocaleTimeString('zh-CN', { hour12: false, hour: '2-digit', minute: '2-digit' })
    const assistantMsg = {
      role: 'assistant',
      content: fullContent,
      displayContent: '',
      tool_calls: data?.tool_calls || [],
      sources: data?.sources || [],
      ts: tNow,
      isTyping: false,
    }
    messages.value.push(assistantMsg)

    // 打字机效果：逐字显示
    let displayed = ''
    const chars = fullContent.split('')
    const speed = 12
    for (let i = 0; i < chars.length; i++) {
      displayed += chars[i]
      assistantMsg.displayContent = displayed
      scrollBottom()
      await new Promise(r => setTimeout(r, speed))
    }
  } catch (err) {
    const tNow = new Date().toLocaleTimeString('zh-CN', { hour12: false, hour: '2-digit', minute: '2-digit' })
    messages.value.push({
      role: 'assistant',
      content: `请求失败: ${err?.message || '网络或服务异常'}`,
      displayContent: `请求失败: ${err?.message || '网络或服务异常'}`,
      tool_calls: [],
      sources: [],
      ts: tNow,
      isTyping: false,
    })
    showToast('对话请求失败', 'error')
  }

  sending.value = false
  scrollBottom()
}

function clearChat() {
  if (messages.value.length === 0) return
  messages.value = []
  showToast('对话已清空', 'info')
}

async function copyMessage(content) {
  try {
    const text = content.replace(/<[^>]*>/g, '').trim()
    await navigator.clipboard.writeText(text)
    showToast('消息已复制', 'success')
  } catch {
    showToast('复制失败', 'error')
  }
}

function scrollBottom() {
  nextTick(() => {
    if (chatRef.value) chatRef.value.scrollTop = chatRef.value.scrollHeight
  })
}
</script>

<style scoped>
/* ====== 页面（填满视口） ====== */
.interaction-page {
  height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--gray-50);
}

/* ====== 顶部 ====== */
.top-bar {
  height: 40px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--gray-200);
  background: var(--white);
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 0 24px;
  z-index: 10;
}
.nav-tab {
  font-family: var(--font-mono); font-size: 0.72rem; color: var(--gray-500);
  text-decoration: none; padding: 6px 14px; border: 1px solid var(--gray-200); border-radius: 4px;
}
.nav-tab:hover { border-color: var(--black); color: var(--black); }

/* ====== 左右分栏 ====== */
.split-layout {
  flex: 1;
  display: flex;
  min-height: 0;
}

/* ====== 左侧报告 ====== */
.left-panel {
  flex: 1;
  overflow-y: auto;
  border-right: 1px solid var(--gray-200);
  background: var(--white);
}
.report-header {
  padding: 20px 28px;
  border-bottom: 1px solid var(--gray-100);
  display: flex;
  align-items: center;
  gap: 12px;
}
.report-badge {
  font-family: var(--font-mono); font-size: 0.6rem; font-weight: 700;
  padding: 4px 10px; background: #000; color: #fff; letter-spacing: 0.05em;
  text-transform: uppercase;
}
.report-id {
  font-family: var(--font-mono); font-size: 0.65rem; color: #9CA3AF; font-weight: 500;
}

.report-content {
  padding: 28px 32px;
  font-size: 0.95rem;
  line-height: 1.85;
  color: var(--gray-800);
  word-break: break-word;
}
.report-content :deep(h1) {
  font-family: 'Times New Roman', 'Noto Serif SC', serif;
  font-size: 1.5rem; color: var(--gray-900); margin-bottom: 0.5rem;
  line-height: 1.35; letter-spacing: -0.01em;
}
.report-content :deep(h2) {
  font-size: 1.1rem; margin-top: 1.8rem; padding-bottom: 0.4rem;
  border-bottom: 1px solid var(--gray-200); color: var(--gray-900); font-weight: 700;
}
.report-content :deep(h3) { font-size: 0.95rem; margin-top: 1.2rem; color: #374151; font-weight: 600; }
.report-content :deep(h4) { font-size: 0.9rem; margin-top: 1rem; color: #4B5563; font-weight: 600; }
.report-content :deep(p) { margin: 0.6rem 0; color: #374151; }
.report-content :deep(strong) { color: var(--gray-900); font-weight: 700; }
.report-content :deep(blockquote) {
  border-left: 3px solid #D1D5DB; padding: 8px 14px;
  margin: 10px 0; background: #F9FAFB; border-radius: 0 4px 4px 0;
  font-size: 0.88rem; color: #6B7280;
}
.report-content :deep(ul) { margin: 0.5rem 0 0.5rem 1.2rem; }
.report-content :deep(li) { margin: 0.25rem 0; color: #374151; font-size: 0.9rem; }
.report-content :deep(hr) { border: none; border-top: 1px solid var(--gray-200); margin: 1.5rem 0; }
.report-content :deep(table) {
  width: 100%; border-collapse: collapse; margin: 0.8rem 0; font-size: 0.85rem;
}
.report-content :deep(th),
.report-content :deep(td) {
  padding: 0.5rem 0.8rem; border: 1px solid #E5E7EB; text-align: left;
}
.report-content :deep(th) {
  background: #F9FAFB; color: var(--gray-900); font-weight: 600; font-size: 0.82rem;
}
.report-content :deep(tr:nth-child(even) td) { background: #FAFAFA; }

.report-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--gray-400);
  text-align: center;
  padding: 40px;
}
.re-icon { font-size: 2.5rem; margin-bottom: 12px; }
.re-title { font-weight: 600; font-size: 1rem; color: var(--gray-600); margin-bottom: 6px; }
.re-desc { font-size: 0.78rem; color: var(--gray-400); margin-bottom: 16px; max-width: 280px; line-height: 1.6; }
.re-link {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--black);
  border-bottom: 1px solid var(--gray-300);
  padding-bottom: 2px;
}

/* ====== 右侧对话 ====== */
.right-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--white);
}

/* 工具头部 */
.tools-header {
  padding: 16px 24px;
  border-bottom: 1px solid var(--gray-100);
}
.th-left { display: flex; align-items: center; gap: 12px; }
.th-icon {
  width: 36px; height: 36px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center; font-size: 1rem;
}
.th-icon-svg {
  background: linear-gradient(135deg, #E0E7FF 0%, #C7D2FE 100%);
  color: #4338CA;
}
.th-icon-svg svg { width: 20px; height: 20px; }
.th-title { font-family: var(--font-mono); font-size: 0.88rem; font-weight: 700; display: block; }
.th-desc { font-size: 0.72rem; color: var(--gray-400); margin-top: 2px; }

/* 工具区 */
.tools-section { border-bottom: 1px solid var(--gray-100); }
.ts-toggle {
  display: flex; align-items: center; justify-content: space-between;
  padding: 8px 24px; cursor: pointer; user-select: none;
}
.ts-toggle:hover { background: var(--gray-50); }
.ts-label { font-family: var(--font-mono); font-size: 0.68rem; color: var(--gray-400); font-weight: 600; }
.ts-arrow {
  font-size: 0.7rem; color: var(--gray-400);
  transition: transform 0.2s;
}
.ts-arrow.open { transform: rotate(180deg); }

/* 收起/展开过渡 */
.tools-slide-enter-active, .tools-slide-leave-active {
  transition: all 0.25s ease;
  overflow: hidden;
}
.tools-slide-enter-from, .tools-slide-leave-to {
  max-height: 0; opacity: 0; padding-top: 0; padding-bottom: 0;
}
.tools-slide-enter-to, .tools-slide-leave-from {
  max-height: 200px; opacity: 1;
}

/* 工具 2×2 网格 */
.tools-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 0 24px 14px;
}
.tool-card {
  display: flex; gap: 10px; align-items: flex-start;
  padding: 12px 14px;
  border: 1px solid var(--gray-100); background: var(--white);
  border-radius: 8px;
  transition: all 0.2s ease;
  position: relative;
  overflow: hidden;
}
.tool-card::before { display: none; }
.tool-card:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.06); transform: translateY(-1px); }
.tc-icon-wrap {
  width: 32px; height: 32px; min-width: 32px; border-radius: 8px;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.tc-icon { font-size: 0.85rem; font-weight: 700; font-family: var(--font-mono); }
.tc-name {
  font-family: var(--font-mono); font-size: 0.72rem; font-weight: 700; color: var(--gray-800);
}
.tc-desc {
  font-size: 0.65rem; color: var(--gray-400); margin-top: 3px; line-height: 1.4;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.tool-card.tc-purple .tc-icon-wrap { background: rgba(31,41,55,0.06); color: #1F2937; }
.tool-card.tc-blue .tc-icon-wrap { background: rgba(0,78,137,0.06); color: #004E89; }
.tool-card.tc-orange .tc-icon-wrap { background: rgba(233,114,76,0.06); color: #E9724C; }
.tool-card.tc-green .tc-icon-wrap { background: rgba(26,147,111,0.06); color: #1A936F; }

/* 聊天区 */
.chat-area {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
}
.chat-empty {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 14px; color: var(--gray-400);
}
/* ripple 等待动画 */
.waiting-animation {
  position: relative;
  width: 56px; height: 56px;
  margin-bottom: 6px;
}
.waiting-ring {
  position: absolute; width: 100%; height: 100%;
  border: 2px solid #E5E7EB; border-radius: 50%;
  animation: ripple 2s cubic-bezier(0.4, 0, 0.2, 1) infinite;
}
.waiting-ring:nth-child(2) { animation-delay: 0.4s; }
.waiting-ring:nth-child(3) { animation-delay: 0.8s; }
@keyframes ripple {
  0% { transform: scale(0.5); opacity: 1; }
  100% { transform: scale(2); opacity: 0; }
}
.waiting-core {
  position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  width: 32px; height: 32px; border-radius: 50%;
  background: var(--gray-100); color: var(--gray-500);
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700;
}
.ce-title { font-size: 0.95rem; font-weight: 600; color: var(--gray-600); }
.ce-desc { font-size: 0.78rem; color: var(--gray-400); max-width: 320px; text-align: center; line-height: 1.6; }
.ce-suggestions { display: flex; gap: 8px; margin-top: 6px; flex-wrap: wrap; justify-content: center; }
.ce-tag {
  font-family: var(--font-mono); font-size: 0.72rem; font-weight: 500;
  padding: 6px 14px; border: 1px solid var(--gray-200); border-radius: 20px;
  cursor: pointer; color: var(--gray-500); transition: all 0.15s;
}
.ce-tag:hover { border-color: var(--black); color: var(--black); background: var(--gray-50); }

/* 消息 */
.msg { display: flex; gap: 12px; animation: msg-in 0.3s var(--ease-out-expo, ease) both; }
@keyframes msg-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
.msg.user { flex-direction: row-reverse; }
.msg-avatar {
  width: 36px; height: 36px; min-width: 36px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700; flex-shrink: 0;
  background: var(--black); color: var(--white);
}
.msg-avatar.agent { background: linear-gradient(135deg, #E0E7FF 0%, #C7D2FE 100%); color: #4338CA; }
.msg-avatar.agent .agent-avatar-svg { width: 18px; height: 18px; }
.msg-content { max-width: 75%; display: flex; flex-direction: column; gap: 4px; }
.msg.user .msg-content { align-items: flex-end; }
.msg-header { display: flex; align-items: center; gap: 8px; }
.msg.user .msg-header { flex-direction: row-reverse; }
.msg-sender { font-size: 0.72rem; font-weight: 600; color: var(--gray-600); }
.msg-time { font-size: 0.62rem; color: var(--gray-400); }
.msg.user .msg-bubble {
  background: var(--black); color: var(--white);
  padding: 10px 16px; border-radius: 12px 12px 2px 12px;
  font-size: 0.88rem; line-height: 1.6;
}
.msg.assistant .msg-bubble {
  background: var(--gray-50); border: 1px solid var(--gray-200);
  padding: 14px 18px; border-radius: 12px 12px 12px 2px;
}
.msg-text { font-size: 0.88rem; line-height: 1.7; }
.msg-text :deep(strong) { color: var(--black); }
.msg-text :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0;
  font-size: 0.75rem;
}
.msg-text :deep(th),
.msg-text :deep(td) {
  border: 1px solid var(--gray-200);
  padding: 6px 10px;
  text-align: left;
}
.msg-text :deep(th) {
  background: var(--gray-50);
  font-weight: 600;
  font-size: 0.7rem;
}
.msg-text :deep(h3),
.msg-text :deep(h4),
.msg-text :deep(h5) {
  margin: 10px 0 4px;
  color: var(--black);
}
.msg-text :deep(h3) { font-size: 0.95rem; }
.msg-text :deep(h4) { font-size: 0.85rem; }
.msg-text :deep(h5) { font-size: 0.78rem; }
.msg-text :deep(blockquote) {
  border-left: 3px solid var(--gray-300);
  padding-left: 10px;
  color: var(--gray-500);
  margin: 6px 0;
}
.msg-text :deep(code) {
  background: var(--gray-100);
  padding: 1px 5px;
  border-radius: 3px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
}
.msg-text :deep(ul),
.msg-text :deep(ol) {
  padding-left: 18px;
  margin: 4px 0;
}
.msg-text :deep(li) {
  margin: 2px 0;
  font-size: 0.78rem;
}
.msg-copy-btn {
  position: absolute;
  top: 8px;
  right: 8px;
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 4px;
  padding: 4px 6px;
  cursor: pointer;
  color: var(--gray-400);
  opacity: 0;
  transition: all 0.15s;
  display: flex;
  align-items: center;
}
.msg-bubble:hover .msg-copy-btn { opacity: 1; }
.msg-copy-btn:hover { color: var(--black); border-color: var(--gray-400); }
.msg.assistant .msg-bubble { position: relative; }
.msg-tools { display: flex; gap: 6px; margin-top: 10px; flex-wrap: wrap; }
.mt-badge {
  font-family: var(--font-mono); font-size: 0.6rem; font-weight: 600;
  padding: 3px 10px; background: var(--gray-50); border: 1px solid var(--gray-200);
  color: var(--gray-600); border-radius: 4px;
  display: flex; align-items: center; gap: 4px;
}
.mt-badge::before {
  content: '';
  width: 5px; height: 5px;
  border-radius: 50%;
  background: var(--gray-400);
}

/* 输入栏 */
.chat-input-bar {
  flex-shrink: 0;
  display: flex; gap: 8px;
  padding: 14px 24px;
  border-top: 1px solid var(--gray-200);
  align-items: center;
  position: relative;
}
.chat-input {
  flex: 1;
  border: 1px solid var(--gray-200); background: var(--gray-50);
  padding: 12px 16px;
  font-family: var(--font-mono); font-size: 0.85rem;
  outline: none; border-radius: 6px;
}
.chat-input:focus { border-color: var(--black); }
.send-btn {
  width: 44px; height: 44px;
  background: var(--black); color: var(--white); border: none;
  font-size: 1.1rem; font-weight: 700; border-radius: 6px;
  cursor: pointer; transition: background 0.15s;
  display: flex; align-items: center; justify-content: center;
}
.send-btn:hover:not(:disabled) { background: var(--gray-800); }
.send-btn:disabled { background: var(--gray-200); color: var(--gray-400); cursor: not-allowed; }

/* ====== 响应式 ====== */
@media (max-width: 900px) {
  .split-layout { flex-direction: column; }
  .left-panel { flex: none; height: 40vh; border-right: none; border-bottom: 1px solid var(--gray-200); }
}
</style>
