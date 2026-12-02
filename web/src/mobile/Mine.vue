<template>
  <div>
    <div class="m-profile">
      <div class="m-avatar">{{ initial }}</div>
      <div class="m-info">
        <div class="m-uname">{{ user.display_name || user.username }}</div>
        <div class="m-urole">{{ user.dept_name || '' }} · {{ roleText }}</div>
      </div>
    </div>

    <div class="m-menu">
      <div class="m-item" @click="go('contract')"><el-icon><Document /></el-icon><span>合同管理</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="go('payment')"><el-icon><Money /></el-icon><span>回款管理</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="go('visit')"><el-icon><LocationFilled /></el-icon><span>拜访签到</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="go('report')"><el-icon><EditPen /></el-icon><span>工作报告</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="go('contact')"><el-icon><Phone /></el-icon><span>联系人</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="go('won')"><el-icon><CircleCheck /></el-icon><span>成交客户</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
    </div>

    <div class="m-menu">
      <div class="m-item" @click="toDesktop"><el-icon><Monitor /></el-icon><span>切换电脑版</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
      <div class="m-item" @click="logout"><el-icon><SwitchButton /></el-icon><span>退出登录</span><el-icon class="m-arrow"><ArrowRight /></el-icon></div>
    </div>

    <p style="text-align:center;color:#b0b4bb;font-size:12px;margin-top:24px;">天瑞 CRM 客户管理系统 · 移动端</p>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { useUserStore } from '../store/user'

const router = useRouter()
const store = useUserStore()
const user = computed(() => store.user || {})
const initial = computed(() => (user.value.display_name || user.value.username || '?').charAt(0))
const roleText = computed(() => ({ admin: '系统管理员', manager: '招商经理', staff: '招商经理', user: '招商经理' }[user.value.role] || '招商经理'))

function go(name) { router.push('/m/' + name) }
function toDesktop() { router.push('/dashboard') }
async function logout() {
  await ElMessageBox.confirm('确定退出登录？', '提示', { type: 'warning' })
  store.logout()
  router.replace('/m/login')
}
</script>
