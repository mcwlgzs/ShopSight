/**
 * ShopSight 路由配置
 *
 * 5 步工作流路由设计，定义以下页面路由：
 * - / : 首页（Dashboard + 输入控制台）
 * - /analysis/:taskId : 分析执行页（图谱/双栏/工作台三模式）
 * - /report/:taskId : 报告展示页（三栏: 元信息 + 报告 + 时间线）
 * - /interaction/:taskId : 深度互动页（报告预览 + ReportAgent Chat）
 */
import { createRouter, createWebHistory } from 'vue-router'

/** @type {import('vue-router').RouteRecordRaw[]} 路由表 */
const routes = [
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/Home.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/start',
    name: 'Start',
    component: () => import('../views/StartView.vue'),
    meta: { title: '开始分析' },
  },
  {
    path: '/analysis/:taskId',
    name: 'Analysis',
    component: () => import('../views/AnalysisView.vue'),
    props: true,
    meta: { title: '分析中' },
  },
  {
    // 报告展示页 - 分栏布局展示报告内容和 Agent 工作流时间线
    path: '/report/:taskId',
    name: 'Report',
    component: () => import('../views/ReportView.vue'),
    props: true,
    meta: { title: '分析报告' },
  },
  {
    // 深度互动页 - 与 ReportAgent 对话
    path: '/interaction/:taskId',
    name: 'Interaction',
    component: () => import('../views/InteractionView.vue'),
    props: true,
    meta: { title: '深度互动' },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { title: '系统设置' },
  },
  {
    path: '/tasks',
    name: 'Tasks',
    component: () => import('../views/TasksView.vue'),
    meta: { title: '任务列表' },
  },
  {
    path: '/rag',
    name: 'Rag',
    component: () => import('../views/RagView.vue'),
    meta: { title: '知识库' },
  },
  {
    path: '/stats',
    name: 'Stats',
    component: () => import('../views/StatsView.vue'),
    meta: { title: '系统统计' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('../views/Home.vue'),
    meta: { title: 'Not Found' },
  },
]

/** Vue Router 实例 */
const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  const title = to.meta?.title || 'ShopSight'
  document.title = `${title} - ShopSight`
  next()
})

export default router
