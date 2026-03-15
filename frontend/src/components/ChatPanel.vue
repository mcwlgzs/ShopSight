<!--
  ChatPanel.vue - 与 ReportAgent 对话的聊天面板

  Chat UI 设计：
  - 展示 ReportAgent 可用工具卡片
  - 聊天消息列表（支持 Markdown 渲染）
  - 输入框 + 发送按钮
  - 工具调用标记和数据来源显示
-->
<template>
  <div class="chat-panel">
    <!-- 工具卡片区 -->
    <div class="tools-section" v-if="showTools && tools.length">
      <div class="tools-header" @click="toolsExpanded = !toolsExpanded">
        <span class="tools-icon">*</span>
        <span class="tools-title">Report Agent 可调用工具</span>
        <span class="tools-toggle">{{ toolsExpanded ? '▲' : '▼' }}</span>
      </div>
      <div class="tools-grid" v-show="toolsExpanded">
        <div class="tool-card" v-for="tool in tools" :key="tool.id">
          <div class="tc-icon">{{ tool.icon }}</div>
          <div class="tc-info">
            <div class="tc-name">{{ tool.name }}</div>
            <div class="tc-title">{{ tool.title }}</div>
            <div class="tc-desc">{{ tool.description }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 消息列表 -->
    <div class="messages-area" ref="messagesRef">
      <!-- 空状态 -->
      <div class="empty-state" v-if="!messages.length">
        <div class="empty-icon">—</div>
        <div class="empty-title">与 Report Agent 对话</div>
        <div class="empty-desc">
          基于已生成的分析报告，可以提出任何关于市场、趋势、竞品的问题。<br>
          Agent 拥有 4 种专业工具，可实时检索补充数据。
        </div>
      </div>

      <!-- 消息列表 -->
      <div
        v-for="(msg, idx) in messages"
        :key="idx"
        class="message-item"
        :class="msg.role"
      >
        <!-- 用户消息 -->
        <div class="msg-bubble" v-if="msg.role === 'user'">
          <div class="msg-content">{{ msg.content }}</div>
        </div>

        <!-- Agent 回复 -->
        <div class="msg-bubble" v-else>
          <div class="msg-header">
            <span class="msg-agent-icon">A</span>
            <span class="msg-agent-name">Report Agent</span>
          </div>
          <div class="msg-content" v-html="renderMarkdown(msg.content)"></div>
          <!-- 工具调用标记 -->
          <div class="msg-tools" v-if="msg.tool_calls?.length">
            <span class="tool-badge" v-for="tc in msg.tool_calls" :key="tc.name">
              {{ getToolIcon(tc.name) }} {{ tc.name }}
            </span>
          </div>
          <!-- 数据来源 -->
          <div class="msg-sources" v-if="msg.sources?.length">
            <span class="sources-label">数据来源:</span>
            <span class="source-tag" v-for="s in msg.sources" :key="s">{{ s }}</span>
          </div>
        </div>
      </div>

      <!-- 输入中指示器 -->
      <div class="typing-indicator" v-if="typing">
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-text">Agent 思考中...</span>
      </div>
    </div>

    <!-- 输入区域 -->
    <div class="input-area">
      <input
        v-model="inputText"
        class="chat-input"
        placeholder="向 Report Agent 提问..."
        @keydown.enter="sendMessage"
        :disabled="typing"
      />
      <button class="send-btn" @click="sendMessage" :disabled="!inputText.trim() || typing">
        发送
      </button>
    </div>
  </div>
</template>

<script setup>
/**
 * ChatPanel 组件脚本
 *
 * 管理与 ReportAgent 的对话交互，
 * 通过后端 /api/report/chat 端点实现工具增强问答。
 */
import { ref, reactive, nextTick, onMounted } from 'vue'

const props = defineProps({
  /** 任务 ID（关联已有报告） */
  taskId: { type: String, required: true },
  /** 是否展示工具卡片 */
  showTools: { type: Boolean, default: true },
})

// 状态
const messages = ref([])
const inputText = ref('')
const typing = ref(false)
const toolsExpanded = ref(true)
const tools = ref([])
const messagesRef = ref(null)

// 工具图标映射
const toolIconMap = {
  trend_forge: 'S',
  market_panorama: 'M',
  quick_lookup: 'Q',
  consumer_voice: 'V',
}

function getToolIcon(name) {
  return toolIconMap[name] || '*'
}

/** 简易 Markdown 渲染（粗体、列表） */
function renderMarkdown(text) {
  if (!text) return ''
  return text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/^\- (.+)$/gm, '<li>$1</li>')
    .replace(/\n/g, '<br>')
}

/** 加载可用工具列表 */
onMounted(async () => {
  try {
    const resp = await fetch('/api/report/tools')
    if (resp.ok) {
      const data = await resp.json()
      tools.value = data.tools || []
    }
  } catch { /* 静默 */ }
})

/** 发送消息到 ReportAgent */
async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || typing.value) return

  // 添加用户消息
  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  typing.value = true
  scrollToBottom()

  try {
    // 构建对话历史
    const history = messages.value.slice(-10).map(m => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.content,
    }))

    const resp = await fetch('/api/report/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task_id: props.taskId,
        message: text,
        chat_history: history.slice(0, -1),
      }),
    })

    if (resp.ok) {
      const data = await resp.json()
      messages.value.push({
        role: 'assistant',
        content: data.response || '（无回复）',
        tool_calls: data.tool_calls || [],
        sources: data.sources || [],
      })
    } else {
      messages.value.push({
        role: 'assistant',
        content: '抱歉，请求失败，请重试。',
      })
    }
  } catch (err) {
    messages.value.push({
      role: 'assistant',
      content: `出错了: ${err.message}`,
    })
  }

  typing.value = false
  scrollToBottom()
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    }
  })
}
</script>

<style scoped>
/* ====== 整体容器 ====== */
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--white);
  border: 1px solid var(--gray-200);
}

/* ====== 工具卡片区 ====== */
.tools-section { border-bottom: 1px solid var(--gray-100); }
.tools-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 18px;
  cursor: pointer;
  user-select: none;
}
.tools-header:hover { background: var(--gray-50); }
.tools-icon { font-size: 1rem; }
.tools-title {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--gray-600);
}
.tools-toggle {
  margin-left: auto;
  font-size: 0.7rem;
  color: var(--gray-400);
}

.tools-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 0 18px 14px;
}
.tool-card {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  background: var(--gray-50);
  border: 1px solid var(--gray-100);
  border-radius: 6px;
}
.tc-icon { font-size: 1.2rem; }
.tc-name {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--accent);
}
.tc-title {
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--gray-800);
  margin-top: 2px;
}
.tc-desc {
  font-size: 0.65rem;
  color: var(--gray-400);
  margin-top: 4px;
  line-height: 1.4;
}

/* ====== 消息区域 ====== */
.messages-area {
  flex: 1;
  overflow-y: auto;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 空状态 */
.empty-state { text-align: center; padding: 40px 20px; }
.empty-icon { font-size: 2.5rem; margin-bottom: 12px; }
.empty-title {
  font-family: var(--font-mono);
  font-size: 1rem;
  font-weight: 600;
  margin-bottom: 8px;
}
.empty-desc { font-size: 0.82rem; color: var(--gray-500); line-height: 1.6; }

/* 消息气泡 */
.message-item.user { align-self: flex-end; max-width: 80%; }
.message-item.assistant { align-self: flex-start; max-width: 90%; }

.message-item.user .msg-bubble {
  background: var(--black);
  color: var(--white);
  padding: 12px 16px;
  border-radius: 12px 12px 2px 12px;
}

.message-item.assistant .msg-bubble {
  background: var(--gray-50);
  border: 1px solid var(--gray-200);
  padding: 14px 18px;
  border-radius: 12px 12px 12px 2px;
}

.msg-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
}
.msg-agent-icon { font-size: 0.9rem; }
.msg-agent-name {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--accent);
}

.msg-content {
  font-size: 0.88rem;
  line-height: 1.7;
}
.msg-content :deep(strong) { color: var(--accent); }
.msg-content :deep(li) { margin-left: 16px; }

/* 工具调用标记 */
.msg-tools {
  display: flex;
  gap: 6px;
  margin-top: 10px;
  flex-wrap: wrap;
}
.tool-badge {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  padding: 2px 8px;
  background: rgba(108, 92, 231, 0.08);
  color: var(--accent);
  border-radius: 3px;
  font-weight: 600;
}

/* 数据来源 */
.msg-sources {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.sources-label {
  font-size: 0.62rem;
  color: var(--gray-400);
  font-family: var(--font-mono);
}
.source-tag {
  font-size: 0.6rem;
  padding: 1px 6px;
  background: var(--gray-100);
  color: var(--gray-500);
  border-radius: 2px;
  font-family: var(--font-mono);
}

/* 输入中指示器 */
.typing-indicator {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 0;
}
.typing-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: typing-bounce 1.4s infinite;
}
.typing-dot:nth-child(2) { animation-delay: 0.2s; }
.typing-dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes typing-bounce {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-6px); }
}
.typing-text {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-400);
  margin-left: 6px;
}

/* ====== 输入区域 ====== */
.input-area {
  display: flex;
  gap: 8px;
  padding: 14px 18px;
  border-top: 1px solid var(--gray-200);
}
.chat-input {
  flex: 1;
  border: 1px solid var(--gray-200);
  background: var(--gray-50);
  padding: 12px 16px;
  font-family: var(--font-mono);
  font-size: 0.85rem;
  outline: none;
  border-radius: 6px;
}
.chat-input:focus { border-color: var(--accent); }
.send-btn {
  padding: 12px 24px;
  background: var(--black);
  color: var(--white);
  border: none;
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 0.82rem;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
}
.send-btn:hover:not(:disabled) { background: var(--accent); }
.send-btn:disabled { background: var(--gray-200); color: var(--gray-400); cursor: not-allowed; }
</style>
