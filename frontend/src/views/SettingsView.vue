<!--
  SettingsView.vue - 系统设置页面

  包含：
  - LLM API 配置
  - 搜索服务配置
  - RAG 配置
  - 主题切换
-->
<template>
  <div class="settings-page">
    <Navbar :currentStep="0" stepName="系统设置" />

    <div class="settings-content">
      <div class="settings-header">
        <router-link to="/" class="back-link">
          <ArrowLeft :size="14" />
          返回首页
        </router-link>
      </div>

      <div class="settings-body">
        <!-- 左侧：设置分类 -->
        <div class="settings-nav">
          <div
            v-for="cat in categories"
            :key="cat.id"
            class="nav-item"
            :class="{ active: activeCategory === cat.id }"
            @click="activeCategory = cat.id"
          >
            <component :is="cat.icon" :size="16" />
            <span>{{ cat.name }}</span>
          </div>
        </div>

        <!-- 右侧：设置内容 -->
        <div class="settings-panel">
          <!-- LLM 配置 -->
          <div v-show="activeCategory === 'llm'" class="panel-section">
            <h2 class="section-title">LLM 模型配置</h2>
            <p class="section-desc">为不同 Agent 配置专用的 LLM 模型</p>

            <!-- Ollama 预设 -->
            <div class="ollama-section">
              <h3 class="ollama-title">
                <span class="ollama-icon">🔮</span>
                Ollama 本地模型
              </h3>
              <p class="ollama-desc">快速切换到本地 Ollama 模型（需先启动 ollama serve）</p>
              <div class="ollama-presets">
                <button
                  v-for="preset in ollamaPresets"
                  :key="preset.model"
                  class="preset-btn"
                  @click="applyOllama(preset)"
                >
                  {{ preset.name }}
                </button>
              </div>
            </div>

            <div class="config-cards">
              <div class="config-card" v-for="cfg in llmConfigs" :key="cfg.key">
                <div class="cc-header">
                  <span class="cc-name">{{ cfg.name }}</span>
                  <span class="cc-badge">{{ cfg.badge }}</span>
                </div>
                <div class="cc-body">
                  <div class="form-group">
                    <label>API Key</label>
                    <input
                      type="password"
                      v-model="settings[cfg.key + '_api_key']"
                      :placeholder="cfg.placeholder"
                    />
                  </div>
                  <div class="form-group">
                    <label>Base URL</label>
                    <input
                      type="text"
                      v-model="settings[cfg.key + '_base_url']"
                      :placeholder="cfg.baseUrl"
                    />
                  </div>
                  <div class="form-group">
                    <label>模型</label>
                    <input
                      type="text"
                      v-model="settings[cfg.key + '_model']"
                      :placeholder="cfg.defaultModel"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 搜索服务配置 -->
          <div v-show="activeCategory === 'search'" class="panel-section">
            <h2 class="section-title">搜索服务配置</h2>
            <p class="section-desc">选择和配置搜索服务提供商</p>

            <div class="config-cards">
              <div class="config-card">
                <div class="cc-header">
                  <span class="cc-name">Tavily 搜索</span>
                  <span class="cc-badge">推荐</span>
                </div>
                <div class="cc-body">
                  <div class="form-group">
                    <label>API Key</label>
                    <input
                      type="password"
                      v-model="settings.tavily_api_key"
                      placeholder="输入 Tavily API Key"
                    />
                  </div>
                </div>
              </div>

              <div class="config-card">
                <div class="cc-header">
                  <span class="cc-name">SerpAPI</span>
                </div>
                <div class="cc-body">
                  <div class="form-group">
                    <label>API Key</label>
                    <input
                      type="password"
                      v-model="settings.serpapi_key"
                      placeholder="输入 SerpAPI Key"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Agent 提示词配置 -->
          <div v-show="activeCategory === 'agent'" class="panel-section">
            <h2 class="section-title">Agent 提示词配置</h2>
            <p class="section-desc">自定义各 Agent 的系统提示词，微调分析行为</p>

            <div class="agent-prompts">
              <div class="prompt-card" v-for="agent in agentPrompts" :key="agent.id">
                <div class="pc-header">
                  <span class="pc-name">{{ agent.name }}</span>
                  <span class="pc-role">{{ agent.role }}</span>
                </div>
                <div class="pc-body">
                  <div class="form-group">
                    <label>系统提示词</label>
                    <textarea
                      v-model="agentPromptsData[agent.id]"
                      class="prompt-textarea"
                      :placeholder="agent.defaultPrompt"
                      rows="6"
                    ></textarea>
                  </div>
                  <div class="pc-actions">
                    <button class="pc-btn reset" @click="resetPrompt(agent.id)">恢复默认</button>
                    <button class="pc-btn save" @click="savePrompt(agent.id)">保存</button>
                  </div>
                </div>
              </div>
            </div>

            <div class="prompt-tips">
              <h4>💡 提示词编写建议</h4>
              <ul>
                <li>使用 <code>{query}</code> 引用用户输入的分析目标</li>
                <li>使用 <code>{context}</code> 引用 RAG 检索到的上下文</li>
                <li>明确指定输出格式，如"请用 JSON 格式返回"</li>
                <li>可设置分析深度："简洁分析" vs "深度分析"</li>
              </ul>
            </div>
          </div>

          <!-- RAG 配置 -->
          <div v-show="activeCategory === 'rag'" class="panel-section">
            <h2 class="section-title">RAG 知识库配置</h2>
            <p class="section-desc">配置向量数据库和嵌入模型</p>

            <div class="config-cards">
              <div class="config-card">
                <div class="cc-header">
                  <span class="cc-name">Qdrant 向量数据库</span>
                </div>
                <div class="cc-body">
                  <div class="form-group">
                    <label>URL</label>
                    <input
                      type="text"
                      v-model="settings.qdrant_url"
                      placeholder="http://localhost:6333"
                    />
                  </div>
                  <div class="form-group">
                    <label>API Key</label>
                    <input
                      type="password"
                      v-model="settings.qdrant_api_key"
                      placeholder="可选"
                    />
                  </div>
                </div>
              </div>

              <div class="config-card">
                <div class="cc-header">
                  <span class="cc-name">Neo4j 图数据库</span>
                </div>
                <div class="cc-body">
                  <div class="form-group">
                    <label>URI</label>
                    <input
                      type="text"
                      v-model="settings.neo4j_uri"
                      placeholder="bolt://localhost:7687"
                    />
                  </div>
                  <div class="form-group">
                    <label>用户名</label>
                    <input
                      type="text"
                      v-model="settings.neo4j_user"
                      placeholder="neo4j"
                    />
                  </div>
                  <div class="form-group">
                    <label>密码</label>
                    <input
                      type="password"
                      v-model="settings.neo4j_password"
                      placeholder="密码"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 主题配置 -->
          <div v-show="activeCategory === 'theme'" class="panel-section">
            <h2 class="section-title">外观设置</h2>
            <p class="section-desc">自定义界面外观</p>

            <div class="theme-options">
              <div
                class="theme-card"
                :class="{ active: settings.theme === 'light' }"
                @click="settings.theme = 'light'"
              >
                <div class="theme-preview light">
                  <div class="tp-header"></div>
                  <div class="tp-content"></div>
                </div>
                <span>浅色主题</span>
              </div>
              <div
                class="theme-card"
                :class="{ active: settings.theme === 'dark' }"
                @click="settings.theme = 'dark'"
              >
                <div class="theme-preview dark">
                  <div class="tp-header"></div>
                  <div class="tp-content"></div>
                </div>
                <span>深色主题</span>
              </div>
            </div>
          </div>

          <!-- 操作按钮 -->
          <div class="settings-actions">
            <button class="btn-secondary" @click="resetSettings">
              <RefreshCcw :size="14" />
              重置为默认
            </button>
            <button class="btn-primary" @click="saveSettings">
              <Save :size="14" />
              保存设置
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowLeft,
  Cpu,
  Bot,
  Globe,
  Database,
  Palette,
  Save,
  RefreshCcw,
} from 'lucide-vue-next'
import Navbar from '../components/Navbar.vue'
import { showToast } from '../utils/toast'

const router = useRouter()

const activeCategory = ref('llm')

const categories = [
  { id: 'llm', name: 'LLM 模型', icon: Cpu },
  { id: 'agent', name: 'Agent 提示词', icon: Bot },
  { id: 'search', name: '搜索服务', icon: Globe },
  { id: 'rag', name: 'RAG 知识库', icon: Database },
  { id: 'theme', name: '外观', icon: Palette },
]

// Agent 提示词配置
const agentPrompts = [
  {
    id: 'trend',
    name: 'TrendAgent',
    role: '市场趋势分析',
    defaultPrompt: '你是一个专业的市场趋势分析师。你的任务是分析给定品类的市场趋势，包括搜索热度、价格走势、季节性规律等。请基于 {context} 中的数据进行分析。',
  },
  {
    id: 'review',
    name: 'ReviewAgent',
    role: '用户评论分析',
    defaultPrompt: '你是一个专业的用户评论分析师。你的任务是分析用户评论，提取好评要点、差评痛点、情感倾向和关键词。请基于 {context} 中的评论数据进行分析。',
  },
  {
    id: 'competitor',
    name: 'CompetitorAgent',
    role: '竞品格局分析',
    defaultPrompt: '你是一个专业的竞品分析师。你的任务是分析市场竞品格局，包括品牌排名、市场份额、定价策略和差异化卖点。请基于 {context} 中的数据进行竞争分析。',
  },
]

const agentPromptsData = ref({})

// 初始化提示词数据
function initAgentPrompts() {
  agentPrompts.forEach(agent => {
    const saved = localStorage.getItem(`shopsight_prompt_${agent.id}`)
    agentPromptsData.value[agent.id] = saved || agent.defaultPrompt
  })
}

function resetPrompt(agentId) {
  const agent = agentPrompts.find(a => a.id === agentId)
  if (agent) {
    agentPromptsData.value[agentId] = agent.defaultPrompt
    showToast('已恢复默认提示词', 'info')
  }
}

function savePrompt(agentId) {
  const prompt = agentPromptsData.value[agentId]
  localStorage.setItem(`shopsight_prompt_${agentId}`, prompt)
  showToast('提示词已保存', 'success')
}

// 初始化
initAgentPrompts()

const llmConfigs = [
  {
    key: 'insight',
    name: 'Insight Engine',
    badge: '推荐 Kimi',
    placeholder: '输入 Kimi API Key',
    baseUrl: 'https://api.moonshot.cn/v1',
    defaultModel: 'kimi-k2-0711-preview',
  },
  {
    key: 'media',
    name: 'Media Engine',
    badge: '推荐 Gemini',
    placeholder: '输入 Gemini API Key',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
    defaultModel: 'gemini-2.0-flash-exp',
  },
  {
    key: 'query',
    name: 'Query Engine',
    badge: '推荐 DeepSeek',
    placeholder: '输入 DeepSeek API Key',
    baseUrl: 'https://api.deepseek.com',
    defaultModel: 'deepseek-chat',
  },
  {
    key: 'report',
    name: 'Report Engine',
    badge: '推荐 Gemini',
    placeholder: '输入 Gemini API Key',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
    defaultModel: 'gemini-2.0-flash-exp',
  },
]

// Ollama 预设配置
const ollamaPresets = [
  { name: 'Qwen2.5', model: 'qwen2.5:7b' },
  { name: 'Llama3', model: 'llama3:8b' },
  { name: 'DeepSeek Coder', model: 'deepseek-coder:6.7b' },
  { name: 'Phi3', model: 'phi3:14b' },
  { name: 'Gemma', model: 'gemma:7b' },
]

function applyOllama(preset) {
  const baseUrl = 'http://localhost:11434/v1'
  const apiKey = 'ollama'
  // 更新所有引擎的设置
  ;['insight', 'media', 'query', 'report'].forEach(key => {
    settings[key + '_base_url'] = baseUrl
    settings[key + '_api_key'] = apiKey
    settings[key + '_model'] = preset.model
  })
  showToast(`已切换到 Ollama (${preset.name})`, 'success')
}

const defaultSettings = {
  insight_api_key: '',
  insight_base_url: 'https://api.moonshot.cn/v1',
  insight_model: 'kimi-k2-0711-preview',
  media_api_key: '',
  media_base_url: 'https://generativelanguage.googleapis.com/v1beta',
  media_model: 'gemini-2.0-flash-exp',
  query_api_key: '',
  query_base_url: 'https://api.deepseek.com',
  query_model: 'deepseek-chat',
  report_api_key: '',
  report_base_url: 'https://generativelanguage.googleapis.com/v1beta',
  report_model: 'gemini-2.0-flash-exp',
  tavily_api_key: '',
  serpapi_key: '',
  qdrant_url: 'http://localhost:6333',
  qdrant_api_key: '',
  neo4j_uri: 'bolt://localhost:7687',
  neo4j_user: 'neo4j',
  neo4j_password: '',
  theme: 'light',
}

const settings = reactive({ ...defaultSettings })

onMounted(async () => {
  // 尝试从 API 加载设置
  try {
    const resp = await fetch('/api/settings')
    if (resp.ok) {
      const data = await resp.json()
      Object.assign(settings, data)
      // 也保存到 localStorage
      localStorage.setItem('shopsight_settings', JSON.stringify(data))
      return
    }
  } catch (e) {
    console.warn('Failed to load settings from API:', e)
  }
  // 如果 API 失败，从 localStorage 加载
  const saved = localStorage.getItem('shopsight_settings')
  if (saved) {
    try {
      const parsed = JSON.parse(saved)
      Object.assign(settings, parsed)
    } catch (e) {
      console.warn('Failed to load settings:', e)
    }
  }
})

async function saveSettings() {
  try {
    const resp = await fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings)
    })
    if (resp.ok) {
      const data = await resp.json()
      // 也保存到 localStorage
      localStorage.setItem('shopsight_settings', JSON.stringify(settings))
      showToast(data.message || '设置已保存', 'success')
    } else {
      showToast('保存失败', 'error')
    }
  } catch (e) {
    // 如果后端失败，至少保存到 localStorage
    localStorage.setItem('shopsight_settings', JSON.stringify(settings))
    showToast('设置已保存（本地）', 'success')
  }
}

function resetSettings() {
  Object.assign(settings, defaultSettings)
  showToast('已重置为默认设置', 'info')
}
</script>

<style scoped>
.settings-page {
  min-height: 100vh;
  background: var(--white);
}

.settings-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 30px 40px 80px;
}

.settings-header {
  margin-bottom: 30px;
}

.back-link {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--gray-400);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border: 1px solid var(--gray-200);
  transition: all 0.15s;
  text-decoration: none;
  cursor: pointer;
}

.back-link:hover {
  border-color: var(--black);
  color: var(--black);
}

.settings-body {
  display: flex;
  gap: 40px;
}

/* 左侧导航 */
.settings-nav {
  flex: 0 0 200px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  font-family: var(--font-mono);
  font-size: 0.85rem;
  color: var(--gray-500);
  cursor: pointer;
  border-radius: 6px;
  transition: all 0.15s;
}

.nav-item:hover {
  background: var(--gray-50);
  color: var(--black);
}

.nav-item.active {
  background: var(--black);
  color: var(--white);
}

/* 右侧面板 */
.settings-panel {
  flex: 1;
}

.panel-section {
  animation: fadeIn 0.2s ease;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

.section-title {
  font-size: 1.5rem;
  font-weight: 600;
  margin-bottom: 8px;
}

.section-desc {
  color: var(--gray-500);
  margin-bottom: 24px;
  font-size: 0.9rem;
}

/* Ollama 预设样式 */
.ollama-section {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 24px;
  color: white;
}

.ollama-title {
  font-size: 1.1rem;
  font-weight: 600;
  margin: 0 0 8px 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.ollama-icon {
  font-size: 1.3rem;
}

.ollama-desc {
  font-size: 0.85rem;
  opacity: 0.9;
  margin: 0 0 16px 0;
}

.ollama-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.preset-btn {
  padding: 8px 16px;
  background: rgba(255, 255, 255, 0.2);
  border: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 20px;
  color: white;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.2s;
}

.preset-btn:hover {
  background: rgba(255, 255, 255, 0.3);
  transform: translateY(-2px);
}

/* Agent 提示词配置 */
.agent-prompts {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-bottom: 20px;
}

.prompt-card {
  border: 1px solid var(--gray-200);
  border-radius: 8px;
  overflow: hidden;
}

.pc-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: var(--gray-50);
  border-bottom: 1px solid var(--gray-100);
}

.pc-name {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 0.85rem;
}

.pc-role {
  font-size: 0.72rem;
  color: var(--gray-500);
}

.pc-body {
  padding: 16px;
}

.prompt-textarea {
  width: 100%;
  padding: 12px;
  border: 1px solid var(--gray-200);
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  line-height: 1.6;
  resize: vertical;
  outline: none;
}
.prompt-textarea:focus {
  border-color: var(--black);
}

.pc-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 12px;
}

.pc-btn {
  padding: 6px 14px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  cursor: pointer;
  transition: all 0.15s;
}

.pc-btn.reset {
  background: var(--white);
  border: 1px solid var(--gray-200);
  color: var(--gray-500);
}
.pc-btn.reset:hover {
  border-color: var(--gray-400);
  color: var(--gray-700);
}

.pc-btn.save {
  background: var(--black);
  border: 1px solid var(--black);
  color: var(--white);
}
.pc-btn.save:hover {
  background: var(--gray-800);
}

.prompt-tips {
  background: var(--blue-50);
  border: 1px solid var(--blue-200);
  border-radius: 8px;
  padding: 16px;
}

.prompt-tips h4 {
  font-size: 0.85rem;
  color: var(--blue-700);
  margin-bottom: 8px;
}

.prompt-tips ul {
  margin: 0;
  padding-left: 20px;
}

.prompt-tips li {
  font-size: 0.8rem;
  color: var(--blue-600);
  margin-bottom: 4px;
}

.prompt-tips code {
  background: var(--white);
  padding: 1px 6px;
  border-radius: 3px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
}

.config-cards {
  display: grid;
  gap: 16px;
}

.config-card {
  border: 1px solid var(--gray-200);
  border-radius: 8px;
  overflow: hidden;
}

.cc-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 18px;
  background: var(--gray-50);
  border-bottom: 1px solid var(--gray-100);
}

.cc-name {
  font-weight: 600;
  font-size: 0.95rem;
}

.cc-badge {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  padding: 2px 8px;
  background: var(--blue-100);
  color: var(--blue-600);
  border-radius: 4px;
}

.cc-body {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--gray-500);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.form-group input {
  padding: 10px 14px;
  border: 1px solid var(--gray-200);
  border-radius: 6px;
  font-size: 0.9rem;
  transition: border-color 0.15s;
}

.form-group input:focus {
  outline: none;
  border-color: var(--black);
}

/* 主题选项 */
.theme-options {
  display: flex;
  gap: 20px;
}

.theme-card {
  cursor: pointer;
  text-align: center;
  transition: transform 0.2s;
}

.theme-card:hover {
  transform: translateY(-4px);
}

.theme-card.active .theme-preview {
  border-color: var(--black);
  box-shadow: 0 0 0 2px var(--black);
}

.theme-preview {
  width: 160px;
  height: 120px;
  border: 2px solid var(--gray-200);
  border-radius: 8px;
  padding: 8px;
  margin-bottom: 10px;
}

.theme-preview.light {
  background: #fff;
}

.theme-preview.dark {
  background: #1a1a1a;
}

.tp-header {
  height: 16px;
  border-radius: 4px;
  margin-bottom: 8px;
}

.light .tp-header { background: var(--gray-200); }
.dark .tp-header { background: var(--gray-700); }

.tp-content {
  height: 60px;
  border-radius: 4px;
}

.light .tp-content { background: var(--gray-100); }
.dark .tp-content { background: var(--gray-800); }

.theme-card span {
  font-size: 0.85rem;
  color: var(--gray-600);
}

/* 操作按钮 */
.settings-actions {
  display: flex;
  gap: 12px;
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid var(--gray-100);
}

.btn-secondary,
.btn-primary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 24px;
  font-family: var(--font-mono);
  font-size: 0.85rem;
  font-weight: 600;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
}

.btn-secondary {
  background: var(--white);
  border: 1px solid var(--gray-200);
  color: var(--gray-600);
}

.btn-secondary:hover {
  border-color: var(--gray-400);
  color: var(--black);
}

.btn-primary {
  background: var(--black);
  border: 1px solid var(--black);
  color: var(--white);
}

.btn-primary:hover {
  background: var(--gray-800);
}
</style>
