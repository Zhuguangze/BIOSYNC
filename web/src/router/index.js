import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: '状态仪表盘' } },
  { path: '/chat', name: 'chat', component: () => import('@/views/ChatView.vue'), meta: { title: 'Agent 对话' } },
  { path: '/session', name: 'session', component: () => import('@/views/SessionView.vue'), meta: { title: '训练会话' } },
  { path: '/probe', name: 'probe', component: () => import('@/views/ProbeView.vue'), meta: { title: '探针 & 记忆' } },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
