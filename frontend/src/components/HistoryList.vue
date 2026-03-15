<template>
  <div class="history-panel" v-if="items.length > 0">
    <div class="history-header">
      <History :size="16" class="diamond" />
      <span>历史分析</span>
      <button class="clear-btn" @click="$emit('clear')" title="清空历史">
        <Trash2 :size="13" />
        清空
      </button>
    </div>
    <div class="history-grid">
      <div
        v-for="item in items"
        :key="item.id"
        class="history-card"
        @click="$emit('select', item)"
      >
        <div class="hc-query">{{ item.query }}</div>
        <div class="hc-meta">
          <span class="hc-time">
            <Clock :size="11" style="vertical-align: -1px; margin-right: 3px;" />
            {{ formatTime(item.ts) }}
          </span>
          <span class="hc-arrow">
            <ArrowRight :size="14" />
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { History, Clock, ArrowRight, Trash2 } from 'lucide-vue-next'

defineProps({
  items: { type: Array, default: () => [] },
})

defineEmits(['select', 'clear'])

function formatTime(ts) {
  const d = new Date(ts)
  const now = new Date()
  if (d.toDateString() === now.toDateString()) {
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  }
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}
</script>

<style scoped>
.history-panel { margin-top: 40px; }

.history-header {
  font-family: var(--font-mono);
  font-size: 0.8rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}
.diamond { color: var(--accent); }
.clear-btn {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
  background: none;
  border: 1px solid var(--gray-200);
  padding: 3px 10px;
  border-radius: 3px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
  transition: all 0.15s;
}
.clear-btn:hover { border-color: var(--red); color: var(--red); }

.history-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
}

.history-card {
  border: 1px solid var(--gray-200);
  padding: 16px;
  cursor: pointer;
  transition: all 0.2s;
}
.history-card:hover {
  border-color: var(--gray-400);
  transform: translateY(-2px);
}

.hc-query {
  font-weight: 500;
  font-size: 0.9rem;
  margin-bottom: 8px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hc-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.hc-time {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
}
.hc-arrow {
  color: var(--gray-300);
  transition: color 0.2s;
  display: flex;
  align-items: center;
}
.history-card:hover .hc-arrow { color: var(--accent); }
</style>
