<template>
  <!-- 系统日志面板：展示任务执行过程中的日志流 -->
  <div class="logs-panel">
    <!-- 头部：标题与任务 ID -->
    <div class="logs-header">
      <span class="logs-title">系统日志</span>
      <span class="logs-id" v-if="taskId">{{ taskId }}</span>
    </div>
    <!-- 日志内容区，自动滚动到底部 -->
    <div class="logs-body" ref="logsBody">
      <div v-for="(log, idx) in logs" :key="idx" class="log-line">
        <span class="log-time">{{ log.time }}</span>
        <span class="log-tag" :class="log.type">{{ log.tag }}</span>
        <span class="log-msg">{{ log.msg }}</span>
      </div>
      <!-- 运行中时的闪烁光标行 -->
      <div class="log-line cursor-line" v-if="running">
        <span class="log-time">{{ now }}</span>
        <span class="log-cursor">▌</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick, computed } from 'vue'

/** @type {Object} 组件 props */
const props = defineProps({
  logs: { type: Array, default: () => [] },
  taskId: { type: String, default: '' },
  running: { type: Boolean, default: false },
})

/** 日志内容区 DOM 引用，用于滚动到底部 */
const logsBody = ref(null)

/**
 * 当前时间（用于光标行显示），格式 HH:mm:ss
 */
const now = computed(() => {
  const d = new Date()
  return d.toLocaleTimeString('zh-CN', { hour12: false })
})

/**
 * 监听 logs 长度变化，在 DOM 更新后滚动到底部
 */
watch(() => props.logs.length, async () => {
  await nextTick()
  if (logsBody.value) {
    logsBody.value.scrollTop = logsBody.value.scrollHeight
  }
})
</script>

<style scoped>
/* 日志面板：深色终端风格 */
.logs-panel {
  background: var(--gray-900);
  color: var(--gray-300);
  border-radius: 2px;
  overflow: hidden;
  font-family: var(--font-mono);
  font-size: 0.78rem;
}

/* 头部栏 */
.logs-header {
  padding: 10px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--gray-800);
}
.logs-title {
  font-weight: 600;
  font-size: 0.7rem;
  letter-spacing: 1px;
  color: var(--gray-400);
}
.logs-id {
  font-size: 0.65rem;
  color: var(--gray-500);
}

/* 日志内容区 */
.logs-body {
  padding: 12px 16px;
  max-height: 200px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

/* 单行日志 */
.log-line {
  display: flex;
  align-items: baseline;
  gap: 10px;
  line-height: 1.6;
}
.log-time { color: var(--gray-500); font-size: 0.7rem; flex-shrink: 0; }

/* 日志类型标签（info/success/warn/error） */
.log-tag {
  font-size: 0.65rem;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 2px;
  flex-shrink: 0;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.log-tag.info { background: rgba(255, 255, 255, 0.08); color: var(--gray-400); }
.log-tag.success { background: rgba(255, 255, 255, 0.12); color: var(--gray-200); }
.log-tag.warn { background: rgba(255, 255, 255, 0.08); color: var(--gray-400); }
.log-tag.error { background: rgba(255, 255, 255, 0.08); color: #F87171; }

.log-msg { color: var(--gray-300); }

/* 光标闪烁动画 */
.log-cursor {
  color: var(--gray-400);
  animation: blink 1s step-end infinite;
}
@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
</style>
