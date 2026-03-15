<template>
  <div class="agent-card" :class="status">
    <div class="card-top-bar"></div>
    <div class="card-header">
      <div class="agent-icon-wrap">
        <component :is="agentIcon" :size="18" />
      </div>
      <div class="agent-meta">
        <div class="agent-name">{{ name }}</div>
        <div class="agent-role">{{ role }}</div>
      </div>
      <div class="card-status-badge" :class="status">{{ statusText }}</div>
    </div>
    <div class="agent-desc">{{ description }}</div>
    <div class="card-footer">
      <span class="status-indicator">
        <span class="status-dot"></span>
        <span class="status-label">{{ statusText }}</span>
      </span>
      <span class="elapsed" v-if="elapsed">{{ elapsed }}</span>
      <div class="progress-track" v-if="status === 'running'">
        <div class="progress-fill"></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { TrendingUp, MessageSquareText, Target, Bot } from 'lucide-vue-next'

const props = defineProps({
  name: { type: String, required: true },
  role: { type: String, default: '' },
  icon: { type: String, default: 'A' },
  description: { type: String, default: '' },
  status: { type: String, default: 'idle' },
  elapsed: { type: String, default: '' },
})

const iconMap = {
  T: TrendingUp,
  R: MessageSquareText,
  C: Target,
}

const agentIcon = computed(() => iconMap[props.icon] || Bot)

const statusText = computed(() => {
  const map = { idle: '待命中', running: '分析中...', done: '已完成', error: '异常' }
  return map[props.status] || props.status
})
</script>

<style scoped>
.agent-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 0;
  padding: 14px 18px;
  position: relative;
  overflow: hidden;
  transition: all 0.2s ease;
}
.agent-card:hover {
  border-color: var(--gray-300);
}

.card-top-bar {
  position: absolute;
  top: 0; left: 0; right: 0; height: 3px;
  background: var(--gray-200);
  transition: background 0.4s;
}
.agent-card.running .card-top-bar {
  background: linear-gradient(90deg, var(--black) 0%, rgba(0,0,0,0.3) 50%, var(--black) 100%);
  background-size: 200% 100%;
  animation: bar-sweep 2s linear infinite;
}
.agent-card.done .card-top-bar { background: var(--gray-400); }
.agent-card.error .card-top-bar { background: var(--red); }

@keyframes bar-sweep {
  0% { background-position: -100% 0; }
  100% { background-position: 200% 0; }
}

.card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.agent-icon-wrap {
  width: 34px; height: 34px; border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  background: var(--gray-50); transition: background 0.2s;
  color: var(--gray-600);
}
.agent-card.running .agent-icon-wrap { background: rgba(0, 0, 0, 0.05); color: var(--black); }
.agent-card.done .agent-icon-wrap { background: var(--gray-50); color: var(--gray-500); }
.agent-name {
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 0.78rem;
}
.agent-role {
  font-size: 0.68rem;
  color: var(--gray-400);
  font-family: var(--font-mono);
}
.card-status-badge {
  margin-left: auto;
  font-family: var(--font-mono); font-size: 0.58rem; font-weight: 600;
  padding: 2px 8px; border-radius: 10px;
  background: var(--gray-100); color: var(--gray-400);
}
.card-status-badge.running { background: rgba(0,0,0,0.08); color: var(--black); }
.card-status-badge.done { background: rgba(0,0,0,0.05); color: var(--gray-600); }
.card-status-badge.error { background: rgba(248,113,113,0.1); color: var(--red); }

.agent-desc {
  font-size: 0.75rem;
  color: var(--gray-400);
  line-height: 1.5;
  margin-bottom: 10px;
}

.card-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
}
.status-dot {
  width: 7px; height: 7px; border-radius: 50%;
  background: var(--gray-300);
  transition: all 0.3s;
}
.agent-card.running .status-dot {
  background: var(--black);
  box-shadow: 0 0 6px rgba(0, 0, 0, 0.3);
  animation: pulse 1.2s ease infinite;
}
.agent-card.done .status-dot { background: var(--gray-500); }
.agent-card.error .status-dot { background: var(--red); }
.status-label { color: var(--gray-500); }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.elapsed {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 0.65rem;
  color: var(--gray-400);
}

.progress-track {
  width: 100%; height: 2px; background: var(--gray-100); border-radius: 1px;
  overflow: hidden; margin-top: 4px;
}
.progress-fill {
  height: 100%; width: 40%; background: var(--black); border-radius: 1px;
  animation: progress-slide 1.8s ease-in-out infinite;
}
@keyframes progress-slide {
  0% { transform: translateX(-100%); }
  100% { transform: translateX(350%); }
}
</style>
