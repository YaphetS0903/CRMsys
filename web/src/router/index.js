import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../store/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../views/Login.vue'), meta: { title: '登录' } },
  {
    path: '/',
    component: () => import('../layout/Layout.vue'),
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '工作台' } },
      { path: 'quick-add', component: () => import('../views/QuickAdd.vue'), meta: { title: '快捷新增' } },
      { path: 'customer', component: () => import('../views/CustomerList.vue'), meta: { title: '客户' } },
      { path: 'won', component: () => import('../views/WonCustomerList.vue'), meta: { title: '成交客户' } },
      { path: 'pool', component: () => import('../views/CustomerPool.vue'), meta: { title: '客户公海' } },
      { path: 'contact', component: () => import('../views/ContactList.vue'), meta: { title: '联系人' } },
      { path: 'contract', component: () => import('../views/ContractList.vue'), meta: { title: '合同' } },
      { path: 'payment', component: () => import('../views/PaymentList.vue'), meta: { title: '回款' } },
      { path: 'followup', component: () => import('../views/FollowupList.vue'), meta: { title: '跟进记录' } },
      { path: 'visit', component: () => import('../views/VisitList.vue'), meta: { title: '拜访签到' } },
      { path: 'report', component: () => import('../views/ReportList.vue'), meta: { title: '工作报告' } },
      { path: 'system/user', component: () => import('../views/UserList.vue'), meta: { title: '用户与权限', admin: true } }
    ]
  },
  {
    path: '/m',
    component: () => import('../mobile/MobileLayout.vue'),
    redirect: '/m/dashboard',
    children: [
      { path: 'dashboard', component: () => import('../mobile/Dashboard.vue'), meta: { title: '工作台' } },
      { path: 'customer', component: () => import('../mobile/CustomerList.vue'), meta: { title: '客户' } },
      { path: 'won', component: () => import('../mobile/WonCustomerList.vue'), meta: { title: '成交客户' } },
      { path: 'pool', component: () => import('../mobile/Pool.vue'), meta: { title: '客户公海' } },
      { path: 'followup', component: () => import('../mobile/FollowupList.vue'), meta: { title: '跟进记录' } },
      { path: 'contract', component: () => import('../mobile/ContractList.vue'), meta: { title: '合同' } },
      { path: 'payment', component: () => import('../mobile/PaymentList.vue'), meta: { title: '回款' } },
      { path: 'visit', component: () => import('../mobile/VisitList.vue'), meta: { title: '拜访签到' } },
      { path: 'report', component: () => import('../mobile/ReportList.vue'), meta: { title: '工作报告' } },
      { path: 'contact', component: () => import('../mobile/ContactList.vue'), meta: { title: '联系人' } },
      { path: 'mine', component: () => import('../mobile/Mine.vue'), meta: { title: '我的' } }
    ]
  },
  { path: '/m/login', name: 'MobileLogin', component: () => import('../mobile/MobileLogin.vue'), meta: { title: '登录' } }
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  const store = useUserStore()
  const isM = to.path.startsWith('/m')
  const appName = isM ? '天瑞CRM·移动版' : '天瑞CRM'
  document.title = (to.meta.title ? to.meta.title + ' - ' : '') + appName
  if (to.path === '/login' || to.path === '/m/login') {
    return store.token ? (isM ? '/m/dashboard' : '/dashboard') : true
  }
  if (!store.token) return isM ? '/m/login' : '/login'
  if (to.meta.admin && store.user?.role !== 'admin') return isM ? '/m/dashboard' : '/dashboard'
  return true
})

export default router
