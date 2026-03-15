<!--
  KnowledgeGraph.vue - Agent 数据流知识图谱组件

  D3.js 力导向图 + 节点详情面板：
  - 中心节点: Orchestrator（任务编排器）
  - Agent 节点: TrendAgent / ReviewAgent / CompetitorAgent
  - 引擎节点: RAG知识库 / ForumEngine / ReportEngine / ReportAgent
  - 工具节点: Web Search / TrendForge / MarketPanorama / QuickLookup / ConsumerVoice
  - 点击节点弹出详情面板（Node Details）
  - 动态效果: Agent 运行时节点高亮
-->
<template>
  <div class="graph-container" ref="containerRef">
    <!-- 图谱标题栏 -->
    <div class="graph-header">
      <span class="gh-icon">◇</span>
      <span class="gh-title">Agent 数据流图谱</span>
      <span class="gh-stat">{{ nodes.length }} nodes · {{ links.length }} edges</span>
      <span class="gh-badge" v-if="animating">数据流动中</span>
      <span class="gh-badge idle" v-else>待命</span>
      <div class="gh-actions">
        <button class="gh-btn" @click="refreshGraph" title="Refresh">↻ Refresh</button>
        <label class="gh-toggle">
          <input type="checkbox" v-model="showEdgeLabels" @change="toggleEdgeLabels">
          <span class="toggle-slider"></span>
          <span class="toggle-text">Show Edge Labels</span>
        </label>
      </div>
    </div>

    <!-- D3 SVG 画布 -->
    <div class="graph-canvas" ref="canvasRef" @click.self="closeDetail">
      <div class="zoom-controls" @click.stop>
        <button @click="zoomIn" title="放大">+</button>
        <button @click="zoomReset" title="重置">⟲</button>
        <button @click="zoomOut" title="缩小">−</button>
      </div>
    </div>

    <!-- 节点详情面板 -->
    <transition name="detail-slide">
      <div class="node-detail" v-if="selectedNode">
        <div class="nd-header">
          <span class="nd-title">Node Details</span>
          <span class="nd-type-badge" :style="{ background: groupColors[selectedNode.group] || '#999' }">
            {{ getGroupLabel(selectedNode.group) }}
          </span>
          <button class="nd-close" @click="closeDetail">×</button>
        </div>

        <div class="nd-body">
          <!-- Name -->
          <div class="nd-row">
            <span class="nd-label">Name:</span>
            <span class="nd-value nd-name-val">{{ selectedNode.label }}</span>
          </div>
          <!-- UUID -->
          <div class="nd-row">
            <span class="nd-label">UUID:</span>
            <span class="nd-value nd-uuid">{{ getNodeUUID(selectedNode) }}</span>
          </div>
          <!-- Created -->
          <div class="nd-row">
            <span class="nd-label">Created:</span>
            <span class="nd-value">{{ getNodeCreatedTime(selectedNode) }}</span>
          </div>
          <!-- Status -->
          <div class="nd-row">
            <span class="nd-label">Status:</span>
            <span class="nd-value" :class="'nd-status-' + getNodeStatus(selectedNode)">
              {{ getNodeStatusText(selectedNode) }}
            </span>
          </div>

          <!-- Properties -->
          <div class="nd-section">
            <div class="nd-section-title">Properties:</div>
            <div class="nd-props-list">
              <div class="nd-prop" v-for="(val, key) in getNodeProperties(selectedNode)" :key="key">
                <span class="nd-prop-key">{{ key }}:</span>
                <span class="nd-prop-val">{{ val }}</span>
              </div>
            </div>
          </div>

          <!-- Summary -->
          <div class="nd-section">
            <div class="nd-section-title">Summary:</div>
            <div class="nd-summary-text">{{ getNodeSummary(selectedNode) }}</div>
          </div>

          <!-- Labels -->
          <div class="nd-section">
            <div class="nd-section-title">Labels:</div>
            <div class="nd-labels">
              <span class="nd-label-tag">{{ getGroupLabel(selectedNode.group) }}</span>
              <span class="nd-label-tag">ShopSight</span>
              <span class="nd-label-tag" v-if="selectedNode.group === 'agent'">Autonomous</span>
              <span class="nd-label-tag" v-if="selectedNode.group === 'tool'">Callable</span>
              <span class="nd-label-tag" v-if="selectedNode.group === 'engine'">Pipeline</span>
            </div>
          </div>

          <!-- Connections -->
          <div class="nd-section">
            <div class="nd-section-title">Connections ({{ getNodeConnections(selectedNode).length }}):</div>
            <div class="nd-conn-list">
              <div class="nd-conn" v-for="conn in getNodeConnections(selectedNode)" :key="conn.id">
                <span class="conn-dir">{{ conn.dir === 'out' ? '→' : '←' }}</span>
                <span class="conn-name">{{ conn.name }}</span>
                <span class="conn-edge">{{ conn.edgeLabel }}</span>
              </div>
              <div class="nd-empty" v-if="!getNodeConnections(selectedNode).length">No connections</div>
            </div>
          </div>
        </div>
      </div>
    </transition>

    <!-- 图例 -->
    <div class="graph-legend">
      <div class="legend-item" v-for="item in legendItems" :key="item.label">
        <span class="legend-dot" :style="{ background: item.color }"></span>
        <span class="legend-text">{{ item.label }}</span>
      </div>
      <span class="legend-hint">点击节点查看详情</span>
    </div>
  </div>
</template>

<script setup>
/**
 * KnowledgeGraph 组件脚本
 *
 * D3.js 力导向图 + 节点点击详情面板。
 * 展示 ShopSight 多 Agent 协作数据流拓扑。
 */
import { ref, reactive, onMounted, onUnmounted, watch, nextTick, computed } from 'vue'
import * as d3 from 'd3'

const props = defineProps({
  /** Agent 运行状态 { TrendAgent: 'running', ... } */
  agentStatus: { type: Object, default: () => ({}) },
  /** RAG 文档数 */
  ragDocCount: { type: Number, default: 0 },
  /** 是否播放数据流动画 */
  animating: { type: Boolean, default: false },
})

const containerRef = ref(null)
const canvasRef = ref(null)
const selectedNode = ref(null)
const showEdgeLabels = ref(false)

const legendItems = [
  { label: '编排器', color: '#1F2937' },
  { label: '分析Agent', color: '#004E89' },
  { label: '知识/引擎', color: '#1A936F' },
  { label: '专业工具', color: '#E9724C' },
]

// ============ 节点定义（扩展属性） ============
const nodes = [
  { id: 'orch', label: 'Orchestrator', group: 'core', icon: 'O',
    desc: '任务编排器，负责调度所有 Agent、管理 RAG 知识库、协调 Forum 辩论和报告生成的全流程。',
    props: { role: '核心编排', pipeline: 'Search → RAG → Forum → Report', max_concurrent: '3 Agents' } },
  { id: 'trend', label: 'TrendAgent', group: 'agent', icon: 'T',
    desc: '市场趋势分析智能体，聚焦电商品类的搜索热度、价格走势、季节性规律分析。',
    props: { role: '趋势分析', focus: '搜索热度 / 价格走势 / 季节性', tools: 'WebSearch + RAG' } },
  { id: 'review', label: 'ReviewAgent', group: 'agent', icon: 'R',
    desc: '用户评论分析智能体，深挖好评差评、情感倾向、高频关键词和用户痛点。',
    props: { role: '评论分析', focus: '情感分析 / 痛点提取 / 关键词', tools: 'WebSearch + RAG' } },
  { id: 'competitor', label: 'CompetitorAgent', group: 'agent', icon: 'C',
    desc: '竞品分析智能体，追踪品牌排名、市场份额、定价策略和差异化卖点。',
    props: { role: '竞品分析', focus: '品牌排名 / 市场份额 / 定价策略', tools: 'WebSearch + RAG' } },
  { id: 'rag', label: 'RAG 知识库', group: 'engine', icon: 'K',
    desc: 'Retrieval Augmented Generation 知识库，基于 ChromaDB 向量存储，为所有 Agent 提供语义检索能力。',
    props: { backend: 'ChromaDB', embedding: 'sentence-transformers', chunk_size: '500 tokens' } },
  { id: 'forum', label: 'ForumEngine', group: 'engine', icon: 'F',
    desc: 'Agent 论坛辩论引擎，三个 Agent 基于各自分析结果进行多轮交叉辩论，由 LLM 主持形成共识。',
    props: { mechanism: '多轮辩论', moderator: 'LLM 主持人', output: '共识摘要' } },
  { id: 'report', label: 'ReportEngine', group: 'engine', icon: 'E',
    desc: '报告生成引擎，支持模板模式（快速）和 ReACT 模式（深度），输出结构化 HTML 报告。',
    props: { modes: '模板 / ReACT', format: 'HTML', tools: '4 大专业工具' } },
  { id: 'report_agent', label: 'ReportAgent', group: 'engine', icon: 'A',
    desc: '报告生成智能体，使用 ReACT 循环调用 4 大专业工具，分章节深度生成报告，并支持 Chat 对话。',
    props: { loop: 'Thought → Tool → Observation → Answer', max_tools_per_section: '5', chat: '支持' } },
  { id: 'web', label: 'Web Search', group: 'tool', icon: 'W',
    desc: '网络搜索工具，支持 SerpAPI / Tavily / Mock 三种模式，为 Agent 采集实时电商数据。',
    props: { providers: 'SerpAPI / Tavily / Mock', data: '实时电商数据' } },
  { id: 'tf', label: 'TrendForge', group: 'tool', icon: 'S',
    desc: '深度趋势归因工具 - 拆解子问题进行多维 RAG 检索，构建因果关联链，提供深度归因分析。',
    props: { method: '子问题拆解 + 多维检索', output: '因果关联链 + 关键洞察' } },
  { id: 'mp', label: 'MarketPanorama', group: 'tool', icon: 'M',
    desc: '全景市场扫描工具 - 全量遍历知识库，按维度分类整理市场概览、细分数据、竞争格局。',
    props: { method: '多角度全量检索', output: '市场概览 / 细分 / 竞争格局' } },
  { id: 'ql', label: 'QuickLookup', group: 'tool', icon: 'Q',
    desc: '快速数据检索工具 - 基于 RAG 知识库的即时查询，提取具体数据点和离散事实。',
    props: { method: 'RAG 直接检索', output: '数据点 / 离散事实' } },
  { id: 'cv', label: 'ConsumerVoice', group: 'tool', icon: 'V',
    desc: '虚拟消费者访谈工具 - 基于评论数据模拟多角色消费者，采集观点和消费心理。',
    props: { method: '评论数据 + LLM 模拟', output: '多角色观点 + 访谈总结' } },
]

// ============ 边定义 ============
const links = [
  { source: 'orch', target: 'trend', label: '调度' },
  { source: 'orch', target: 'review', label: '调度' },
  { source: 'orch', target: 'competitor', label: '调度' },
  { source: 'trend', target: 'web', label: '搜索' },
  { source: 'review', target: 'web', label: '搜索' },
  { source: 'competitor', target: 'web', label: '搜索' },
  { source: 'web', target: 'rag', label: '入库' },
  { source: 'rag', target: 'trend', label: '检索' },
  { source: 'rag', target: 'review', label: '检索' },
  { source: 'rag', target: 'competitor', label: '检索' },
  { source: 'trend', target: 'forum', label: '发言' },
  { source: 'review', target: 'forum', label: '发言' },
  { source: 'competitor', target: 'forum', label: '发言' },
  { source: 'forum', target: 'report', label: '汇总' },
  { source: 'rag', target: 'report', label: '注入' },
  { source: 'report', target: 'report_agent', label: 'ReACT' },
  { source: 'report_agent', target: 'tf', label: '调用' },
  { source: 'report_agent', target: 'mp', label: '调用' },
  { source: 'report_agent', target: 'ql', label: '调用' },
  { source: 'report_agent', target: 'cv', label: '调用' },
  { source: 'rag', target: 'tf', label: '知识' },
  { source: 'rag', target: 'mp', label: '知识' },
  { source: 'rag', target: 'ql', label: '知识' },
]

const groupColors = {
  core: '#1F2937',
  agent: '#004E89',
  engine: '#1A936F',
  tool: '#E9724C',
}

let simulation = null
let svg = null
let zoom = null
let resizeObserver = null
let currentWidth = 0
let currentHeight = 0

// ============ 节点详情方法 ============

function getGroupLabel(group) {
  return { core: 'Core', agent: 'Agent', engine: 'Engine', tool: 'Tool' }[group] || group
}

function getNodeStatus(node) {
  const nameMap = { trend: 'TrendAgent', review: 'ReviewAgent', competitor: 'CompetitorAgent' }
  const agentName = nameMap[node.id]
  if (agentName) {
    const st = props.agentStatus[agentName]
    if (st === 'running') return 'running'
    if (st === 'done') return 'done'
  }
  if (node.id === 'rag' && props.ragDocCount > 0) return 'active'
  if (props.animating && ['orch', 'forum', 'report', 'report_agent'].includes(node.id)) return 'active'
  return 'idle'
}

function getNodeStatusText(node) {
  const s = getNodeStatus(node)
  return { running: '● 运行中', done: '● 已完成', active: '● 活跃', idle: '○ 待命' }[s] || '○ 待命'
}

function getNodeProperties(node) {
  const base = { ...(node.props || {}) }
  if (node.id === 'rag') {
    base.doc_count = `${props.ragDocCount} 文档块`
  }
  return base
}

function getNodeUUID(node) {
  const base = 'ss-' + node.id + '-' + node.group
  let hash = 0
  for (let i = 0; i < base.length; i++) hash = ((hash << 5) - hash) + base.charCodeAt(i)
  const hex = Math.abs(hash).toString(16).padStart(8, '0')
  return `${hex.slice(0,8)}-${hex.slice(0,4)}-4${hex.slice(1,4)}-a${hex.slice(2,5)}-${hex.slice(0,12).padEnd(12,'0')}`
}

function getNodeCreatedTime(node) {
  const seeds = { orch: 3, trend: 5, review: 7, competitor: 9, rag: 11, forum: 2, report: 4, report_agent: 6, web: 8, tf: 10, mp: 12, ql: 1, cv: 13 }
  const day = seeds[node.id] || 1
  const hour = ((day * 7) % 12) + 8
  const min = (day * 13) % 60
  return `Mar ${day}, 2026, ${hour}:${min.toString().padStart(2, '0')} ${hour >= 12 ? 'PM' : 'AM'}`
}

function getNodeSummary(node) {
  return node.desc || '暂无描述'
}

function getNodeConnections(node) {
  const conns = []
  for (const l of links) {
    if (l.source === node.id || l.source?.id === node.id) {
      const target = nodes.find(n => n.id === (l.target?.id || l.target))
      if (target) conns.push({ id: target.id, dir: 'out', icon: target.icon, name: target.label, edgeLabel: l.label })
    }
    if (l.target === node.id || l.target?.id === node.id) {
      const source = nodes.find(n => n.id === (l.source?.id || l.source))
      if (source) conns.push({ id: source.id, dir: 'in', icon: source.icon, name: source.label, edgeLabel: l.label })
    }
  }
  return conns
}

function closeDetail() {
  selectedNode.value = null
}

function toggleEdgeLabels() {
  if (!svg) return
  svg.selectAll('.edge-label')
    .attr('display', showEdgeLabels.value ? 'block' : 'none')
}

function refreshGraph() {
  if (simulation) simulation.stop()
  initGraph()
}

// ============ D3 图谱 ============

onMounted(() => {
  nextTick(() => {
    initGraph()
    if (canvasRef.value) {
      resizeObserver = new ResizeObserver(() => {
        handleResize()
      })
      resizeObserver.observe(canvasRef.value)
    }
  })
})
onUnmounted(() => {
  if (simulation) simulation.stop()
  if (resizeObserver) resizeObserver.disconnect()
})

watch(() => props.agentStatus, () => updateNodeStyles(), { deep: true })
watch(() => props.ragDocCount, () => updateRagNode())

function linkPath(d) {
  const x1 = d.source.x
  const y1 = d.source.y
  const x2 = d.target.x
  const y2 = d.target.y
  const total = d._parallelTotal || 1
  const idx = d._parallelIndex || 0
  if (total <= 1) {
    return `M${x1},${y1}L${x2},${y2}`
  }
  const midX = (x1 + x2) / 2
  const midY = (y1 + y2) / 2
  const dx = x2 - x1
  const dy = y2 - y1
  const len = Math.sqrt(dx * dx + dy * dy) || 1
  const perpX = -dy / len
  const perpY = dx / len
  const offset = (idx - (total - 1) / 2) * 12
  const cx = midX + perpX * offset
  const cy = midY + perpY * offset
  return `M${x1},${y1}Q${cx},${cy}${x2},${y2}`
}

function zoomIn() {
  if (svg && zoom) svg.transition().duration(200).call(zoom.scaleBy, 1.3)
}
function zoomOut() {
  if (svg && zoom) svg.transition().duration(200).call(zoom.scaleBy, 0.7)
}
function zoomReset() {
  if (svg && zoom) svg.transition().duration(200).call(zoom.transform, d3.zoomIdentity)
}

function handleResize() {
  const container = canvasRef.value
  if (!container || !svg) return
  const w = container.clientWidth || 700
  const h = container.clientHeight || 480
  if (w === currentWidth && h === currentHeight) return
  currentWidth = w
  currentHeight = h
  svg.attr('width', w).attr('height', h).attr('viewBox', [0, 0, w, h])
  if (simulation) {
    simulation.force('center', d3.forceCenter(w / 2, h / 2))
    simulation.force('x', d3.forceX(w / 2).strength(0.05))
    simulation.force('y', d3.forceY(h / 2).strength(0.05))
    simulation.alpha(0.3).restart()
  }
}

function initGraph() {
  const container = canvasRef.value
  if (!container) return

  const width = container.clientWidth || 700
  const height = container.clientHeight || 480
  currentWidth = width
  currentHeight = height

  d3.select(container).selectAll('svg').remove()

  svg = d3.select(container)
    .append('svg')
    .attr('width', width)
    .attr('height', height)
    .attr('viewBox', [0, 0, width, height])

  const defs = svg.append('defs')
  defs.append('marker')
    .attr('id', 'arrowhead')
    .attr('viewBox', '0 -5 10 10')
    .attr('refX', 28).attr('refY', 0)
    .attr('markerWidth', 6).attr('markerHeight', 6)
    .attr('orient', 'auto')
    .append('path').attr('d', 'M0,-5L10,0L0,5').attr('fill', '#D4D4D4')

  const filter = defs.append('filter').attr('id', 'glow')
  filter.append('feGaussianBlur').attr('stdDeviation', '3').attr('result', 'coloredBlur')
  const feMerge = filter.append('feMerge')
  feMerge.append('feMergeNode').attr('in', 'coloredBlur')
  feMerge.append('feMergeNode').attr('in', 'SourceGraphic')

  zoom = d3.zoom().scaleExtent([0.3, 3]).on('zoom', (event) => {
    root.attr('transform', event.transform)
  })
  svg.call(zoom)

  const root = svg.append('g')

  const pairCount = {}
  links.forEach(l => {
    const key = `${l.source}-${l.target}`
    pairCount[key] = (pairCount[key] || 0) + 1
  })
  const pairIndex = {}
  const linkData = links.map(l => {
    const key = `${l.source}-${l.target}`
    pairIndex[key] = (pairIndex[key] || 0)
    const idx = pairIndex[key]++
    return { ...l, _parallelIndex: idx, _parallelTotal: pairCount[key] }
  })

  const nodeData = nodes.map(n => ({ ...n }))

  simulation = d3.forceSimulation(nodeData)
    .force('link', d3.forceLink(linkData).id(d => d.id).distance(140))
    .force('charge', d3.forceManyBody().strength(-600))
    .force('center', d3.forceCenter(width / 2, height / 2))
    .force('collision', d3.forceCollide().radius(55))
    .force('x', d3.forceX(width / 2).strength(0.05))
    .force('y', d3.forceY(height / 2).strength(0.05))

  const link = root.append('g')
    .selectAll('path').data(linkData).join('path')
    .attr('stroke', '#E5E5E5').attr('stroke-width', 1)
    .attr('fill', 'none')
    .attr('marker-end', 'url(#arrowhead)')

  const linkLabel = root.append('g')
    .selectAll('text').data(linkData).join('text')
    .attr('class', 'edge-label')
    .attr('text-anchor', 'middle')
    .attr('font-size', '7px')
    .attr('font-family', 'var(--font-mono)')
    .attr('fill', '#A3A3A3')
    .attr('display', showEdgeLabels.value ? 'block' : 'none')
    .text(d => d.label || '')

  const node = root.append('g')
    .selectAll('g').data(nodeData).join('g')
    .attr('class', d => `graph-node node-${d.group}`)
    .style('cursor', 'pointer')
    .on('click', (event, d) => {
      event.stopPropagation()
      selectedNode.value = d
    })
    .on('mouseover', function () {
      d3.select(this).select('circle').attr('filter', 'url(#glow)')
    })
    .on('mouseout', function () {
      d3.select(this).select('circle').attr('filter', null)
    })
    .call(d3.drag()
      .on('start', dragStarted)
      .on('drag', dragged)
      .on('end', dragEnded))

  node.append('circle')
    .attr('r', d => d.group === 'core' ? 24 : 18)
    .attr('fill', d => groupColors[d.group] || '#999')
    .attr('opacity', 0.15)
    .attr('stroke', d => groupColors[d.group] || '#999')
    .attr('stroke-width', 2)

  node.append('circle')
    .attr('r', d => d.group === 'core' ? 14 : 10)
    .attr('fill', d => groupColors[d.group] || '#999')
    .attr('stroke', '#fff')
    .attr('stroke-width', 2.5)

  node.append('text')
    .attr('text-anchor', 'middle').attr('dominant-baseline', 'central')
    .attr('font-size', d => d.group === 'core' ? '11px' : '9px')
    .text(d => d.icon)

  node.append('text')
    .attr('text-anchor', 'middle').attr('y', 28)
    .attr('font-size', '8px').attr('font-family', 'var(--font-mono)')
    .attr('font-weight', '600').attr('fill', '#525252')
    .text(d => d.label)

  simulation.on('tick', () => {
    nodeData.forEach(d => {
      d.x = Math.max(40, Math.min(currentWidth - 40, d.x))
      d.y = Math.max(40, Math.min(currentHeight - 40, d.y))
    })
    link.attr('d', linkPath)
    linkLabel
      .attr('x', d => (d.source.x + d.target.x) / 2)
      .attr('y', d => (d.source.y + d.target.y) / 2 - 4)
    node.attr('transform', d => `translate(${d.x},${d.y})`)
  })

  function dragStarted(event, d) {
    if (!event.active) simulation.alphaTarget(0.3).restart()
    d.fx = d.x; d.fy = d.y
  }
  function dragged(event, d) { d.fx = event.x; d.fy = event.y }
  function dragEnded(event, d) {
    if (!event.active) simulation.alphaTarget(0)
    d.fx = null; d.fy = null
  }
}

function updateNodeStyles() {
  if (!svg) return
  const nameMap = { trend: 'TrendAgent', review: 'ReviewAgent', competitor: 'CompetitorAgent' }
  svg.selectAll('.graph-node')
    .classed('running', function (d) {
      const agentName = nameMap[d.id]
      return agentName && props.agentStatus[agentName] === 'running'
    })
  svg.selectAll('.graph-node circle')
    .attr('opacity', function (d) {
      const agentName = nameMap[d.id]
      if (agentName && props.agentStatus[agentName] === 'running') return 0.35
      if (agentName && props.agentStatus[agentName] === 'done') return 0.22
      return 0.1
    })
    .attr('stroke-width', function (d) {
      const agentName = nameMap[d.id]
      if (agentName && props.agentStatus[agentName] === 'running') return 2.5
      return 1.5
    })
}

function updateRagNode() {
  if (!svg) return
  svg.selectAll('.graph-node')
    .filter(d => d.id === 'rag')
    .select('text:last-of-type')
    .text(d => props.ragDocCount > 0 ? `RAG (${props.ragDocCount})` : d.label)
}
</script>

<style scoped>
/* ====== 图谱容器 ====== */
.graph-container {
  background: #FAFAFA;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  position: relative;
}

/* ====== 标题栏 ====== */
.graph-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--gray-100);
}
.gh-icon { color: var(--black); font-size: 0.7rem; }
.gh-title { font-family: var(--font-mono); font-size: 0.78rem; font-weight: 600; color: var(--gray-600); }
.gh-stat { font-family: var(--font-mono); font-size: 0.6rem; color: var(--gray-400); }
.gh-badge {
  font-family: var(--font-mono); font-size: 0.62rem; font-weight: 600;
  padding: 2px 8px; border-radius: 3px;
  background: rgba(0, 0, 0, 0.08); color: var(--black);
  animation: pulse-badge 1.5s ease infinite;
}
.gh-badge.idle { background: var(--gray-100); color: var(--gray-400); animation: none; }
@keyframes pulse-badge { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }

.gh-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 12px;
}
.gh-btn {
  font-family: var(--font-mono);
  font-size: 0.62rem;
  color: var(--gray-500);
  background: none;
  border: 1px solid var(--gray-200);
  padding: 3px 10px;
  border-radius: 4px;
  cursor: pointer;
}
.gh-btn:hover { border-color: var(--gray-400); color: var(--gray-800); }
.gh-toggle {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  font-family: var(--font-mono);
  font-size: 0.6rem;
  color: var(--gray-400);
}
.gh-toggle input { display: none; }
.toggle-slider {
  width: 28px;
  height: 14px;
  background: var(--gray-200);
  border-radius: 7px;
  position: relative;
  transition: background 0.2s;
}
.toggle-slider::after {
  content: '';
  position: absolute;
  top: 2px;
  left: 2px;
  width: 10px;
  height: 10px;
  background: var(--white);
  border-radius: 50%;
  transition: transform 0.2s;
}
.gh-toggle input:checked + .toggle-slider {
  background: var(--black);
}
.gh-toggle input:checked + .toggle-slider::after {
  transform: translateX(14px);
}

/* ====== SVG 画布 ====== */
.graph-canvas {
  flex: 1;
  overflow: hidden;
  cursor: grab;
  position: relative;
  background-color: #FAFAFA;
  background-image: radial-gradient(#D0D0D0 1.5px, transparent 1.5px);
  background-size: 24px 24px;
}
.graph-canvas:active { cursor: grabbing; }
.graph-canvas :deep(svg) { display: block; }

.zoom-controls {
  position: absolute;
  bottom: 50px;
  right: 16px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.zoom-controls button {
  width: 28px;
  height: 28px;
  border: 1px solid var(--gray-200);
  background: var(--white);
  font-size: 0.9rem;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--gray-500);
  transition: all 0.15s;
}
.zoom-controls button:hover {
  border-color: var(--gray-400);
  color: var(--gray-800);
}

@keyframes breathe {
  0%, 100% { opacity: 0.2; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.08); }
}
.graph-node.running circle {
  animation: breathe 1.5s ease-in-out infinite;
}

/* ====== 节点详情面板 (MiroFish 风格) ====== */
.node-detail {
  position: absolute;
  top: 60px;
  right: 20px;
  width: 320px;
  max-height: calc(100% - 100px);
  background: #FFF;
  border: 1px solid #EAEAEA;
  border-radius: 10px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  z-index: 20;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
  font-family: 'Noto Sans SC', system-ui, sans-serif;
  font-size: 13px;
}

.nd-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  background: #FAFAFA;
  border-bottom: 1px solid #EEE;
  flex-shrink: 0;
}
.nd-title { font-size: 14px; font-weight: 600; color: #333; }
.nd-type-badge {
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 11px;
  font-weight: 500;
  color: #fff;
  margin-left: auto;
  margin-right: 12px;
}
.nd-close {
  background: none; border: none;
  font-size: 20px; color: #999; cursor: pointer;
  line-height: 1; padding: 0;
  transition: color 0.2s;
}
.nd-close:hover { color: #333; }

.nd-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}
.nd-body::-webkit-scrollbar { width: 4px; }
.nd-body::-webkit-scrollbar-track { background: transparent; }
.nd-body::-webkit-scrollbar-thumb { background: #E0E0E0; border-radius: 2px; }

/* 行信息 */
.nd-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 12px;
}
.nd-label {
  color: #888;
  font-size: 12px;
  font-weight: 500;
  min-width: 80px;
}
.nd-value {
  color: #333;
  flex: 1;
  word-break: break-word;
}
.nd-name-val {
  font-weight: 600;
}
.nd-uuid {
  font-family: 'JetBrains Mono', 'Consolas', monospace;
  font-size: 11px;
  color: #666;
}

/* 状态 */
.nd-status-running { color: #E9724C; font-weight: 600; }
.nd-status-done { color: #1A936F; font-weight: 600; }
.nd-status-active { color: #004E89; font-weight: 600; }
.nd-status-idle { color: #999; }

/* 分区 */
.nd-section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #F0F0F0;
}
.nd-section-title {
  font-size: 12px;
  font-weight: 600;
  color: #666;
  margin-bottom: 10px;
}

/* Properties */
.nd-props-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.nd-prop {
  display: flex;
  gap: 8px;
}
.nd-prop-key {
  color: #888;
  font-weight: 500;
  min-width: 90px;
  font-size: 12px;
}
.nd-prop-val {
  color: #333;
  flex: 1;
  font-size: 12px;
}

/* Summary */
.nd-summary-text {
  line-height: 1.6;
  color: #444;
  font-size: 12px;
}

/* Labels */
.nd-labels {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.nd-label-tag {
  display: inline-block;
  padding: 4px 12px;
  background: #F5F5F5;
  border: 1px solid #E0E0E0;
  border-radius: 16px;
  font-size: 11px;
  color: #555;
}

/* Connections */
.nd-conn-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.nd-conn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  background: #F8F8F8;
  border: 1px solid #F0F0F0;
  border-radius: 6px;
}
.conn-dir {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: #999;
}
.conn-name {
  font-size: 12px;
  font-weight: 600;
  color: #333;
}
.conn-edge {
  margin-left: auto;
  font-size: 10px;
  color: #888;
  background: #fff;
  padding: 2px 8px;
  border-radius: 4px;
  border: 1px solid #EEE;
}
.nd-empty { font-size: 12px; color: #999; padding: 8px 0; }

/* 面板过渡动画 */
.detail-slide-enter-active, .detail-slide-leave-active { transition: all 0.25s ease; }
.detail-slide-enter-from, .detail-slide-leave-to { opacity: 0; transform: translateX(16px); }

/* ====== 图例（浮动面板） ====== */
.graph-legend {
  position: absolute;
  bottom: 16px;
  left: 16px;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 10px 16px;
  background: rgba(255,255,255,0.95);
  border: 1px solid #EAEAEA;
  border-radius: 8px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.06);
  z-index: 10;
}
.legend-item { display: flex; align-items: center; gap: 6px; }
.legend-dot { width: 8px; height: 8px; border-radius: 50%; }
.legend-text { font-family: var(--font-mono); font-size: 0.62rem; color: #666; }
.legend-hint {
  margin-left: auto;
  font-family: var(--font-mono); font-size: 0.58rem; color: #9CA3AF;
}
</style>
