<template>
  <router-view v-slot="{ Component }">
    <transition name="page-fade" mode="out-in">
      <component :is="Component" />
    </transition>
  </router-view>
  <Toast />
</template>

<script setup>
import Toast from './components/Toast.vue'
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

:root {
  --black: #000000;
  --white: #FFFFFF;
  --accent: #1F2937;
  --accent-light: #9CA3AF;
  --cyan: #22D3EE;
  --green: #34D399;
  --orange: #F59E0B;
  --red: #F87171;
  --blue-50: #EFF6FF;
  --blue-100: #DBEAFE;
  --blue-200: #BFDBFE;
  --blue-300: #93C5FD;
  --blue-400: #60A5FA;
  --blue-500: #3B82F6;
  --blue-600: #2563EB;
  --gray-50: #FAFAFA;
  --gray-100: #F5F5F5;
  --gray-200: #E5E5E5;
  --gray-300: #D4D4D4;
  --gray-400: #A3A3A3;
  --gray-500: #737373;
  --gray-600: #525252;
  --gray-700: #404040;
  --gray-800: #262626;
  --gray-900: #171717;
  --paper: #F7F6F2;
  --ink-soft: #475569;
  --shadow-soft: 0 18px 48px rgba(15, 23, 42, 0.06);
  --font-mono: 'JetBrains Mono', monospace;
  --font-sans: 'Segoe UI Variable Text', 'PingFang SC', 'Noto Sans SC', 'Microsoft YaHei', sans-serif;
  --font-display: 'Times New Roman', 'Noto Serif SC', Georgia, serif;
  --radius: 12px;
  --radius-sm: 8px;
  --radius-xs: 4px;
  --radius-full: 9999px;
  --gray-950: #0A0A0A;
  --accent-muted: rgba(31, 41, 55, 0.06);
  --gradient-brand: linear-gradient(135deg, #1F2937 0%, #374151 50%, #1F2937 100%);
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.04);
  --shadow-lg: 0 12px 32px rgba(15, 23, 42, 0.08);
  --shadow-xl: 0 20px 48px rgba(15, 23, 42, 0.1);
  --shadow-glow-lg: 0 0 40px rgba(31, 41, 55, 0.12);
  --ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);
}

html {
  background: var(--paper);
}

body {
  background:
    radial-gradient(circle at top, rgba(0, 0, 0, 0.025), transparent 32%),
    var(--paper);
}

#app {
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: var(--black);
  background: transparent;
  min-height: 100vh;
}

::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--gray-300); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--gray-400); }
::selection { background: rgba(0, 0, 0, 0.1); }

button { font-family: inherit; cursor: pointer; }
a { color: inherit; text-decoration: none; }

.page-fade-enter-active { animation: fadeSlideIn 0.35s var(--ease-out-expo); }
.page-fade-leave-active { animation: fadeSlideOut 0.2s ease; }
@keyframes fadeSlideIn { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
@keyframes fadeSlideOut { from { opacity: 1; transform: translateY(0); } to { opacity: 0; transform: translateY(-6px); } }

:focus-visible { outline: 2px solid var(--black); outline-offset: 2px; }

@keyframes stagger-in {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: translateY(0); }
}
.stagger-1 { animation: stagger-in 0.5s var(--ease-out-expo) 0.05s both; }
.stagger-2 { animation: stagger-in 0.5s var(--ease-out-expo) 0.12s both; }
.stagger-3 { animation: stagger-in 0.5s var(--ease-out-expo) 0.2s both; }
.stagger-4 { animation: stagger-in 0.5s var(--ease-out-expo) 0.28s both; }
.stagger-5 { animation: stagger-in 0.5s var(--ease-out-expo) 0.36s both; }
</style>
