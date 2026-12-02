import { defineStore } from 'pinia'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('crm_token') || '',
    user: JSON.parse(localStorage.getItem('crm_user') || 'null')
  }),
  getters: {
    isAdmin: (s) => s.user?.role === 'admin',
    isManager: (s) => s.user?.role === 'manager',
    canApprove: (s) => s.user?.role === 'admin',
    roleName: (s) => ({ admin: '系统管理员', manager: '招商经理', staff: '招商经理', user: '招商经理' }[s.user?.role] || '招商经理')
  },
  actions: {
    setLogin(token, user) {
      this.token = token
      this.user = user
      localStorage.setItem('crm_token', token)
      localStorage.setItem('crm_user', JSON.stringify(user))
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('crm_token')
      localStorage.removeItem('crm_user')
    }
  }
})
