<!--
  RagView.vue - RAG 知识库管理页

  展示知识库状态、文档管理、向量存储等信息
-->
<template>
  <div class="rag-page">
    <Navbar :currentStep="0" stepName="" />

    <div class="page-content">
      <div class="page-header">
        <h1 class="page-title">知识库管理</h1>
        <p class="page-desc">RAG 向量知识库状态与文档管理</p>
      </div>

      <!-- 加载状态 -->
      <div v-if="loading" class="loading-state">
        <div class="spinner"></div>
        <span>加载中...</span>
      </div>

      <!-- 错误状态 -->
      <div v-else-if="error" class="error-state">
        <AlertCircle :size="20" />
        <span>{{ error }}</span>
        <button class="retry-btn" @click="fetchRagStatus">重试</button>
      </div>

      <!-- RAG 状态详情 -->
      <div v-else class="rag-container">
        <!-- 系统状态卡片 -->
        <div class="status-cards">
          <div class="status-card">
            <div class="sc-icon"><Database :size="24" /></div>
            <div class="sc-content">
              <span class="sc-value">{{ status.total_documents || 0 }}</span>
              <span class="sc-label">文档总数</span>
            </div>
          </div>

          <div class="status-card">
            <div class="sc-icon"><FileText :size="24" /></div>
            <div class="sc-content">
              <span class="sc-value">{{ status.total_chunks || 0 }}</span>
              <span class="sc-label">向量片段</span>
            </div>
          </div>

          <div class="status-card">
            <div class="sc-icon"><Brain :size="24" /></div>
            <div class="sc-content">
              <span class="sc-value">{{ status.embedding_model || 'sbert-multilingual' }}</span>
              <span class="sc-label">嵌入模型</span>
            </div>
          </div>

          <div class="status-card">
            <div class="sc-icon"><HardDrive :size="24" /></div>
            <div class="sc-content">
              <span class="sc-value">{{ status.vector_db || 'Qdrant' }}</span>
              <span class="sc-label">向量数据库</span>
            </div>
          </div>
        </div>

        <!-- 详细状态信息 -->
        <div class="detail-section" v-if="status.collections">
          <h3 class="section-title">向量集合</h3>
          <div class="collections-list">
            <div v-for="(col, name) in status.collections" :key="name" class="collection-item">
              <div class="col-header">
                <span class="col-name">{{ name }}</span>
                <span class="col-size">{{ col.vector_count || 0 }} 向量</span>
              </div>
              <div class="col-meta" v-if="col.dimension">
                维度: {{ col.dimension }} | 距离: {{ col.distance || 'cosine' }}
              </div>
            </div>
          </div>
        </div>

        <!-- 最近文档 -->
        <div class="detail-section" v-if="status.recent_documents?.length">
          <h3 class="section-title">最近添加的文档</h3>
          <div class="doc-list">
            <div v-for="doc in status.recent_documents" :key="doc.id" class="doc-item">
              <FileText :size="16" class="doc-icon" />
              <div class="doc-info">
                <span class="doc-name">{{ doc.filename || doc.name }}</span>
                <span class="doc-time">{{ formatTime(doc.created_at) }}</span>
              </div>
              <span class="doc-chunks">{{ doc.chunk_count || 0 }} 片段</span>
            </div>
          </div>
        </div>

        <!-- 索引状态 -->
        <div class="detail-section">
          <h3 class="section-title">索引状态</h3>
          <div class="index-status">
            <div class="index-item">
              <span class="index-label">向量索引</span>
              <span class="index-value" :class="status.vector_index_ready ? 'ready' : 'not-ready'">
                {{ status.vector_index_ready ? '就绪' : '未就绪' }}
              </span>
            </div>
            <div class="index-item">
              <span class="index-label">图谱索引</span>
              <span class="index-value" :class="status.graph_index_ready ? 'ready' : 'not-ready'">
                {{ status.graph_index_ready ? '就绪' : '未就绪' }}
              </span>
            </div>
            <div class="index-item">
              <span class="index-label">全文索引</span>
              <span class="index-value" :class="status.fulltext_index_ready ? 'ready' : 'not-ready'">
                {{ status.fulltext_index_ready ? '就绪' : '未就绪' }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Database, FileText, Brain, HardDrive, AlertCircle } from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import { getRagStatus } from '../api'

const loading = ref(true)
const error = ref('')
const status = ref({})

onMounted(async () => {
  await fetchRagStatus()
})

async function fetchRagStatus() {
  loading.value = true
  error.value = ''
  try {
    const data = await getRagStatus()
    status.value = data || {}
  } catch (e) {
    error.value = e.message || '获取知识库状态失败'
  } finally {
    loading.value = false
  }
}

function formatTime(timeStr) {
  if (!timeStr) return '-'
  const date = new Date(timeStr)
  return date.toLocaleString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
</script>

<style scoped>
.rag-page {
  min-height: 100vh;
  background: var(--white);
}

.page-content {
  max-width: 1000px;
  margin: 0 auto;
  padding: 40px 32px 80px;
}

.page-header {
  margin-bottom: 32px;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--gray-900);
  margin: 0 0 8px;
}

.page-desc {
  color: var(--gray-500);
  margin: 0;
}

.loading-state,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  color: var(--gray-500);
  gap: 12px;
}

.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--gray-200);
  border-top-color: var(--black);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-state {
  color: var(--red);
}

.retry-btn {
  margin-top: 8px;
  padding: 8px 16px;
  background: var(--black);
  color: var(--white);
  border: none;
  border-radius: 6px;
  cursor: pointer;
}

.status-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 32px;
}

@media (max-width: 768px) {
  .status-cards {
    grid-template-columns: repeat(2, 1fr);
  }
}

.status-card {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 16px;
}

.sc-icon {
  width: 48px;
  height: 48px;
  background: var(--gray-50);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--gray-600);
}

.sc-content {
  display: flex;
  flex-direction: column;
}

.sc-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--gray-900);
}

.sc-label {
  font-size: 0.8rem;
  color: var(--gray-500);
}

.detail-section {
  background: var(--white);
  border: 1px solid var(--gray-200);
  border-radius: 12px;
  padding: 24px;
  margin-bottom: 20px;
}

.section-title {
  font-size: 1rem;
  font-weight: 600;
  color: var(--gray-900);
  margin: 0 0 16px;
}

.collections-list,
.doc-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.collection-item {
  padding: 16px;
  background: var(--gray-50);
  border-radius: 8px;
}

.col-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.col-name {
  font-weight: 600;
  color: var(--gray-900);
}

.col-size {
  font-size: 0.85rem;
  color: var(--gray-600);
}

.col-meta {
  font-size: 0.8rem;
  color: var(--gray-500);
}

.doc-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: var(--gray-50);
  border-radius: 8px;
}

.doc-icon {
  color: var(--gray-400);
}

.doc-info {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.doc-name {
  font-weight: 500;
  color: var(--gray-900);
}

.doc-time {
  font-size: 0.75rem;
  color: var(--gray-500);
}

.doc-chunks {
  font-size: 0.8rem;
  color: var(--gray-500);
  font-family: var(--font-mono);
}

.index-status {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.index-item {
  display: flex;
  justify-content: space-between;
  padding: 12px;
  background: var(--gray-50);
  border-radius: 8px;
}

.index-label {
  font-weight: 500;
  color: var(--gray-700);
}

.index-value {
  font-size: 0.85rem;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 4px;
}

.index-value.ready {
  background: rgba(34, 197, 94, 0.1);
  color: var(--green);
}

.index-value.not-ready {
  background: var(--gray-200);
  color: var(--gray-500);
}
</style>