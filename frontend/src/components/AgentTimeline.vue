<!--
  AgentTimeline.vue - Agent 工作流时间线组件

  垂直时间线设计：
  - 垂直时间线，展示 Agent 每一步操作
  - 不同类型操作有不同图标和颜色
  - 工具调用显示工具名和耗时
  - 支持展开/折叠详情
-->
<template>
  <div class="timeline-panel">
    <!-- 标题栏 -->
    <div class="tl-header">
      <span class="tl-icon">|</span>
      <span class="tl-title">Agent 工作流时间线</span>
      <span class="tl-count">{{ logs.length }} 条记录</span>
    </div>

    <!-- 时间线列表 -->
    <div class="tl-list" ref="listRef">
      <div class="tl-empty" v-if="!logs.length">
        <span class="tl-empty-icon">—</span>
        <span class="tl-empty-text">暂无操作日志</span>
      </div>

      <div
        v-for="(log, idx) in logs"
        :key="idx"
        class="tl-item"
        :class="log.action"
      >
        <!-- 连接线和圆点 -->
        <div class="tl-connector">
          <div class="tl-dot" :class="log.action"></div>
          <div class="tl-line" v-if="idx < logs.length - 1"></div>
        </div>

        <!-- 日志内容 -->
        <div class="tl-content">
          <div class="tl-action-row">
            <span class="tl-action-icon">{{ getActionIcon(log.action) }}</span>
            <span class="tl-action-label">{{ getActionLabel(log.action) }}</span>
            <span class="tl-time" v-if="log.duration_ms && log.duration_ms > 0">{{ log.duration_ms }}ms</span>
          </div>
          <div class="tl-detail">{{ log.detail || '' }}</div>

          <!-- 工具调用额外信息 -->
          <div class="tl-meta" v-if="log.tool_name">
            <span class="tl-tool-badge">{{ log.tool_name }}</span>
            <span class="tl-meta-text" v-if="log.params">参数: {{ JSON.stringify(log.params).slice(0, 80) }}</span>
          </div>

          <!-- 章节信息 -->
          <div class="tl-meta" v-if="log.section_index !== undefined">
            <span class="tl-section-badge">章节 {{ log.section_index + 1 }}</span>
            <span class="tl-meta-text" v-if="log.tool_count">{{ log.tool_count }} 次工具调用</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * AgentTimeline 组件脚本
 *
 * 展示 ReportAgent 的 ReACT 循环操作日志。
 * 数据来源: /api/report/{taskId}/agent-log 或 /api/tasks/{taskId}/logs
 */
import { ref, watch, nextTick } from 'vue'

const props = defineProps({
  /** Agent 操作日志数组 */
  logs: { type: Array, default: () => [] },
  /** 是否自动滚动到底部 */
  autoScroll: { type: Boolean, default: true },
})

const listRef = ref(null)

// 自动滚动
watch(() => props.logs.length, () => {
  if (props.autoScroll) {
    nextTick(() => {
      if (listRef.value) {
        listRef.value.scrollTop = listRef.value.scrollHeight
      }
    })
  }
})

// 操作类型图标映射
const actionIcons = {
  report_start: '>',
  planning_start: '#',
  planning_complete: '+',
  section_start: '-',
  react_thought: '~',
  tool_call: '*',
  tool_result: '=',
  section_content: '-',
  section_complete: '+',
  report_complete: '+',
  completed: '+',
  error: 'x',
  search: '>',
  ingest: '<',
  retrieve: '>',
  llm_call: '*',
  generate: '-',
}

// 操作类型标签映射
const actionLabels = {
  report_start: '报告开始',
  planning_start: '规划大纲',
  planning_complete: '大纲完成',
  section_start: '章节开始',
  react_thought: 'ReACT 思考',
  tool_call: '工具调用',
  tool_result: '工具返回',
  section_content: '内容生成',
  section_complete: '章节完成',
  report_complete: '报告完成',
  started: '开始',
  completed: '完成',
  error: '出错',
  search: '搜索',
  ingest: 'RAG 入库',
  retrieve: 'RAG 检索',
  llm_call: 'LLM 调用',
  generate: '生成完成',
}

function getActionIcon(action) {
  return actionIcons[action] || '·'
}

function getActionLabel(action) {
  return actionLabels[action] || action
}
</script>

<style scoped>
/* ====== 面板容器 ====== */
.timeline-panel {
  background: var(--white);
  border: 1px solid var(--gray-200);
  display: flex;
  flex-direction: column;
  max-height: 600px;
}

/* ====== 标题栏 ====== */
.tl-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--gray-100);
}
.tl-icon { font-size: 0.9rem; }
.tl-title {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--gray-600);
}
.tl-count {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.62rem;
  color: var(--gray-400);
}

/* ====== 时间线列表 ====== */
.tl-list {
  flex: 1;
  overflow-y: auto;
  padding: 14px 18px;
}

/* 空状态 */
.tl-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 30px 0;
  color: var(--gray-400);
}
.tl-empty-icon { font-size: 1.5rem; margin-bottom: 8px; }
.tl-empty-text { font-size: 0.78rem; }

/* ====== 单条时间线项 ====== */
.tl-item {
  display: flex;
  gap: 12px;
  min-height: 40px;
}

/* 连接线和圆点 */
.tl-connector {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 16px;
  flex-shrink: 0;
}
.tl-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--gray-300);
  flex-shrink: 0;
  margin-top: 6px;
}
.tl-dot.tool_call { background: var(--accent); }
.tl-dot.tool_result { background: var(--cyan); }
.tl-dot.section_complete, .tl-dot.report_complete, .tl-dot.completed { background: var(--green); }
.tl-dot.error { background: var(--red); }
.tl-dot.react_thought { background: var(--orange); }

.tl-line {
  flex: 1;
  width: 1px;
  background: var(--gray-200);
  margin: 4px 0;
}

/* 日志内容 */
.tl-content {
  flex: 1;
  padding-bottom: 14px;
}
.tl-action-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}
.tl-action-icon { font-size: 0.8rem; }
.tl-action-label {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--gray-600);
}
.tl-time {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.6rem;
  color: var(--gray-400);
}

.tl-detail {
  font-size: 0.75rem;
  color: var(--gray-500);
  line-height: 1.5;
}

/* 额外元数据 */
.tl-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.tl-tool-badge {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  padding: 1px 6px;
  background: rgba(108, 92, 231, 0.08);
  color: var(--accent);
  border-radius: 3px;
  font-weight: 600;
}
.tl-section-badge {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  padding: 1px 6px;
  background: rgba(34, 211, 238, 0.08);
  color: var(--cyan);
  border-radius: 3px;
  font-weight: 600;
}
.tl-meta-text {
  font-size: 0.62rem;
  color: var(--gray-400);
  font-family: var(--font-mono);
}
</style>
