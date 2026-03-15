<template>
  <nav class="navbar">
    <div class="nav-left">
      <router-link to="/" class="nav-brand">
        <Diamond class="brand-icon" :size="16" />
        <span class="brand-text">SHOPSIGHT</span>
      </router-link>
    </div>

    <div class="nav-center">
      <!-- 可视化步骤进度 -->
      <div class="step-progress" v-if="currentStep > 0">
        <div class="sp-item" v-for="s in steps" :key="s.num"
             :class="{ active: s.num === currentStep, done: s.num < currentStep }">
          <div class="sp-dot">
            <span class="sp-check" v-if="s.num < currentStep">&#10003;</span>
            <span class="sp-num" v-else>{{ s.num }}</span>
          </div>
          <span class="sp-label">{{ s.label }}</span>
          <div class="sp-line" v-if="s.num < 4" :class="{ filled: s.num < currentStep }"></div>
        </div>
      </div>
    </div>

    <div class="nav-right">
      <router-link to="/tasks" class="nav-link" title="任务列表">
        <List :size="16" />
      </router-link>
      <router-link to="/rag" class="nav-link" title="知识库">
        <Database :size="16" />
      </router-link>
      <router-link to="/stats" class="nav-link" title="系统统计">
        <BarChart3 :size="16" />
      </router-link>
      <router-link to="/settings" class="nav-link" title="系统设置">
        <Settings :size="16" />
      </router-link>
      <span class="mode-badge" :class="{ demo: demoMode && llmAvailable, no_llm: llmAvailable === false, disconnected: !connected, loading: llmAvailable === null }">
        <span class="mode-dot"></span>
        {{ llmAvailable === null ? 'WAITING' : (!connected ? 'OFFLINE' : (!llmAvailable ? 'NO LLM' : (demoMode ? 'DEMO' : 'LIVE'))) }}
      </span>
      <span class="nav-version">v1.0.0</span>
    </div>
  </nav>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Diamond, Settings, List, Database, BarChart3 } from 'lucide-vue-next'
import { getHealth } from '../api'

const props = defineProps({
  currentStep: { type: Number, default: 0 },
  stepName: { type: String, default: '' },
})

const steps = [
  { num: 1, label: 'Analyze' },
  { num: 2, label: 'Report' },
  { num: 3, label: 'Review' },
  { num: 4, label: 'Interact' },
]

const demoMode = ref(false)
const connected = ref(false)
const llmAvailable = ref(null)

onMounted(async () => {
  try {
    const data = await getHealth()
    demoMode.value = data.demo_mode ?? false
    llmAvailable.value = data.llm_available ?? null
    connected.value = true
  } catch (e) {
    console.warn('health check failed', e)
    demoMode.value = false
    llmAvailable.value = null
    connected.value = false
  }
})
</script>

<style scoped>
.navbar {
  height: 52px;
  background: var(--black);
  color: var(--white);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 28px;
  position: sticky;
  top: 0;
  z-index: 100;
}

.nav-left { display: flex; align-items: center; }
.nav-brand {
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 0.88rem;
  letter-spacing: 2px;
  color: var(--white);
  display: flex;
  align-items: center;
  gap: 8px;
}
.brand-icon { color: var(--gray-400); }
.brand-text { margin-top: 1px; }

/* ====== 步骤进度指示器 ====== */
.nav-center { display: flex; align-items: center; }
.step-progress {
  display: flex;
  align-items: center;
}
.sp-item {
  display: flex;
  align-items: center;
  gap: 6px;
}
.sp-dot {
  width: 22px; height: 22px;
  border-radius: 50%;
  border: 1.5px solid var(--gray-600);
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 0.6rem;
  font-weight: 600;
  color: var(--gray-500);
  transition: all 0.3s;
  position: relative;
}
.sp-num { line-height: 1; }
.sp-check { font-size: 0.55rem; line-height: 1; }
.sp-label {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  color: var(--gray-500);
  letter-spacing: 0.3px;
  transition: color 0.3s;
}
.sp-line {
  width: 24px; height: 1px;
  background: var(--gray-700);
  margin: 0 4px;
  transition: background 0.3s;
}
.sp-line.filled { background: var(--gray-400); }

.sp-item.done .sp-dot {
  border-color: var(--gray-400);
  background: var(--gray-400);
  color: var(--black);
}
.sp-item.done .sp-label { color: var(--gray-400); }

.sp-item.active .sp-dot {
  border-color: var(--white);
  color: var(--white);
  box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.15);
  animation: step-pulse 2s ease-in-out infinite;
}
.sp-item.active .sp-label { color: var(--white); font-weight: 600; }

@keyframes step-pulse {
  0%, 100% { box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.1); }
  50% { box-shadow: 0 0 0 5px rgba(255, 255, 255, 0.2); }
}

.nav-right { display: flex; align-items: center; gap: 14px; }

.nav-link {
  color: var(--gray-400);
  display: flex;
  align-items: center;
  padding: 6px;
  border-radius: 4px;
  transition: all 0.15s;
}

.nav-link:hover {
  color: var(--white);
  background: var(--gray-800);
}
.mode-badge {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 4px;
  background: rgba(52, 211, 153, 0.12);
  color: var(--green);
  letter-spacing: 1px;
  display: flex;
  align-items: center;
  gap: 6px;
}
.mode-dot {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: var(--green);
  animation: dot-blink 2s ease infinite;
}
.mode-badge.demo {
  background: rgba(245, 158, 11, 0.12);
  color: var(--orange);
}
.mode-badge.demo .mode-dot { background: var(--orange); }
.mode-badge.no_llm {
  background: rgba(245, 158, 11, 0.12);
  color: var(--orange);
}
.mode-badge.no_llm .mode-dot { background: var(--orange); }
.mode-badge.disconnected {
  background: rgba(248, 113, 113, 0.12);
  color: var(--red);
}
.mode-badge.disconnected .mode-dot { background: var(--red); }
.mode-badge.loading {
  background: rgba(107, 114, 128, 0.12);
  color: var(--gray-500);
}
.mode-badge.loading .mode-dot { background: var(--gray-500); animation: dot-blink 1s ease infinite; }
@keyframes dot-blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }

.nav-version {
  font-family: var(--font-mono);
  font-size: 0.6rem;
  color: var(--gray-500);
  padding: 2px 8px;
  border: 1px solid var(--gray-700);
  border-radius: 3px;
}
</style>
