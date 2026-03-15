<template>
  <teleport to="body">
    <transition-group name="toast" tag="div" class="toast-container" role="alert" aria-live="polite">
      <div v-for="t in toasts" :key="t.id" class="toast-item" :class="t.type">
        <component :is="iconMap[t.type]" :size="16" class="toast-icon" />
        <span class="toast-msg">{{ t.message }}</span>
        <button class="toast-close" @click="remove(t.id)">
          <X :size="14" />
        </button>
      </div>
    </transition-group>
  </teleport>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { CheckCircle, XCircle, Info, AlertTriangle, X } from 'lucide-vue-next'

const toasts = ref([])
const iconMap = {
  success: CheckCircle,
  error: XCircle,
  info: Info,
  warning: AlertTriangle,
}
let nextId = 0

function add({ message, type = 'info', duration = 3500 }) {
  const id = nextId++
  toasts.value.push({ id, message, type })
  if (duration > 0) setTimeout(() => remove(id), duration)
}

function remove(id) {
  toasts.value = toasts.value.filter(t => t.id !== id)
}

function handler(e) { add(e.detail) }

onMounted(() => window.addEventListener('toast', handler))
onUnmounted(() => window.removeEventListener('toast', handler))

defineExpose({ add })
</script>

<style scoped>
.toast-container {
  position: fixed; top: 20px; right: 20px; z-index: 9999;
  display: flex; flex-direction: column; gap: 8px;
  pointer-events: none;
}
.toast-item {
  pointer-events: auto;
  display: flex; align-items: center; gap: 10px;
  padding: 12px 18px;
  background: var(--white); border: 1px solid var(--gray-200);
  box-shadow: 0 8px 24px rgba(0,0,0,0.1);
  font-family: var(--font-mono); font-size: 0.78rem;
  border-radius: 6px; min-width: 260px; max-width: 400px;
}
.toast-item.success { border-left: 3px solid var(--green); }
.toast-item.error { border-left: 3px solid var(--red); }
.toast-item.info { border-left: 3px solid var(--accent); }
.toast-item.warning { border-left: 3px solid var(--orange); }
.toast-icon { flex-shrink: 0; }
.toast-item.success .toast-icon { color: var(--green); }
.toast-item.error .toast-icon { color: var(--red); }
.toast-item.info .toast-icon { color: var(--accent); }
.toast-item.warning .toast-icon { color: var(--orange); }
.toast-msg { flex: 1; color: var(--gray-600); line-height: 1.4; }
.toast-close {
  background: none; border: none; display: flex; align-items: center;
  color: var(--gray-400); cursor: pointer; padding: 0 2px;
}
.toast-close:hover { color: var(--gray-800); }
.toast-enter-active { animation: toastIn 0.3s ease; }
.toast-leave-active { animation: toastOut 0.2s ease; }
@keyframes toastIn { from { opacity: 0; transform: translateX(40px); } to { opacity: 1; transform: translateX(0); } }
@keyframes toastOut { from { opacity: 1; transform: translateX(0); } to { opacity: 0; transform: translateX(40px); } }
</style>
