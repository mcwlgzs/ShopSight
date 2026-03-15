<template>
  <div class="mode-switch">
    <button
      v-for="mode in modes"
      :key="mode.id"
      class="mode-btn"
      :class="{ active: modelValue === mode.id }"
      @click="$emit('update:modelValue', mode.id)"
      :title="mode.tip"
    >
      <component :is="mode.icon" :size="14" class="mode-icon" />
      <span class="mode-label">{{ mode.label }}</span>
    </button>
  </div>
</template>

<script setup>
import { Network, Columns2, LayoutDashboard } from 'lucide-vue-next'

defineProps({
  modelValue: { type: String, default: 'split' },
})

defineEmits(['update:modelValue'])

const modes = [
  { id: 'graph', label: '图谱', icon: Network, tip: '全屏知识图谱视图' },
  { id: 'split', label: '双栏', icon: Columns2, tip: '图谱 + 工作面板' },
  { id: 'workbench', label: '工作台', icon: LayoutDashboard, tip: '全屏工作面板' },
]
</script>

<style scoped>
.mode-switch {
  display: flex;
  gap: 2px;
  background: #F5F5F5;
  border-radius: 6px;
  padding: 3px;
}

.mode-btn {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 5px 12px;
  border: none;
  background: transparent;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-400);
  cursor: pointer;
  transition: all 0.2s;
  border-radius: 4px;
}

.mode-btn:hover { color: var(--gray-600); }

.mode-btn.active {
  color: var(--gray-800);
  background: var(--white);
  box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}

.mode-icon { flex-shrink: 0; }
.mode-label { font-weight: 600; }
</style>
