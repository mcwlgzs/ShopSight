<template>
  <div class="workflow-container">
    <div class="workflow-header">
      <GitBranch :size="16" class="diamond" />
      <span class="header-text">工作流步骤</span>
    </div>
    <div class="workflow-list">
      <div
        v-for="(step, idx) in steps"
        :key="idx"
        class="workflow-item"
        :class="{ active: activeStep === idx + 1, done: activeStep > idx + 1 }"
      >
        <span class="step-num">{{ String(idx + 1).padStart(2, '0') }}</span>
        <div class="step-body">
          <div class="step-title">
            <component :is="step.icon" :size="14" style="vertical-align: -2px; margin-right: 4px;" />
            {{ step.title }}
          </div>
          <div class="step-desc">{{ step.desc }}</div>
        </div>
        <span class="step-status" v-if="activeStep > idx + 1">
          <CheckCircle :size="16" />
        </span>
        <span class="step-status running" v-else-if="activeStep === idx + 1">
          <span class="dot-pulse"></span>
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { GitBranch, Search, Users, MessageSquare, FileText, CheckCircle } from 'lucide-vue-next'

defineProps({
  activeStep: { type: Number, default: 0 },
})

const steps = [
  {
    title: '查询解析',
    desc: '接收用户输入 & 自动提取分析关键词 & 创建分析任务',
    icon: Search,
  },
  {
    title: 'Agent 并行分析',
    desc: 'TrendAgent 趋势洞察 & ReviewAgent 评论挖掘 & CompetitorAgent 竞品拆解',
    icon: Users,
  },
  {
    title: 'Forum 论坛辩论',
    desc: '多 Agent 论坛交叉验证 & LLM 主持人引导深入 & 多轮观点碰撞',
    icon: MessageSquare,
  },
  {
    title: '报告生成',
    desc: 'ReportEngine 汇总 Agent 结论 & 生成执行摘要 & 输出策略建议',
    icon: FileText,
  },
]
</script>

<style scoped>
.workflow-container {
  border: 1px solid var(--gray-200);
  padding: 16px 18px;
}

.workflow-header {
  font-family: var(--font-mono);
  font-size: 0.8rem;
  color: var(--gray-400);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}
.diamond { color: var(--accent); }

.workflow-list {
  display: flex;
  flex-direction: column;
  gap: 0;
}

.workflow-item {
  display: flex;
  align-items: flex-start;
  gap: 18px;
  padding: 10px 0;
  border-bottom: 1px solid var(--gray-100);
  transition: all 0.3s;
}
.workflow-item:last-child { border-bottom: none; }

.step-num {
  font-family: var(--font-mono);
  font-weight: 700;
  font-size: 1.1rem;
  color: var(--black);
  opacity: 0.2;
  flex-shrink: 0;
  width: 28px;
  transition: all 0.3s;
}
.workflow-item.active .step-num { opacity: 1; color: var(--accent); }
.workflow-item.done .step-num { opacity: 0.4; color: var(--gray-500); }

.step-body { flex: 1; }

.step-title {
  font-weight: 600;
  font-size: 0.85rem;
  margin-bottom: 2px;
  color: var(--gray-600);
  transition: color 0.2s;
}
.workflow-item.active .step-title { color: var(--black); }
.workflow-item.done .step-title { color: var(--gray-500); }

.step-desc {
  font-size: 0.72rem;
  color: var(--gray-400);
  line-height: 1.5;
}

.step-status {
  color: var(--gray-500);
  font-weight: 600;
  flex-shrink: 0;
  display: flex;
  align-items: center;
}
.step-status.running { color: var(--accent); }

.dot-pulse {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
  animation: pulse 1.2s ease infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.8); }
}
</style>
