<template>
  <div class="m-app">
    <div class="m-header">
      <div class="m-header-side">
        <span class="m-icon-btn" @click="goMine"><span class="m-brand-mark">TR</span></span>
      </div>
      <div class="m-title-wrap">
        <span class="m-title">{{ title }}</span>
        <span v-if="subtitle" class="m-subtitle">{{ subtitle }}</span>
      </div>
      <div class="m-header-side m-header-actions">
        <span class="m-header-role">{{ roleShort }}</span>
      </div>
    </div>

    <div class="m-body">
      <router-view />
    </div>

    <div class="m-tabbar">
      <div class="m-tab" :class="{ active: tab === 'dashboard' }" @click="tabTo('dashboard')">
        <el-icon><Odometer /></el-icon><span>工作台</span>
      </div>
      <div class="m-tab" :class="{ active: tab === 'customer' }" @click="tabTo('customer')">
        <el-icon><User /></el-icon><span>客户</span>
      </div>
      <div class="m-tab" :class="{ active: tab === 'pool' }" @click="tabTo('pool')">
        <el-icon><Box /></el-icon><span>公海</span>
      </div>
      <div class="m-tab" :class="{ active: tab === 'contract' }" @click="tabTo('contract')">
        <el-icon><Document /></el-icon><span>合同</span>
      </div>
      <div class="m-tab" :class="{ active: tab === 'mine' }" @click="tabTo('mine')">
        <el-icon><UserFilled /></el-icon><span>我的</span>
      </div>
    </div>

  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../store/user'

const route = useRoute()
const router = useRouter()
const store = useUserStore()

const title = computed(() => route.meta.title || '天瑞CRM')
const subtitle = computed(() => route.path === '/m/dashboard' ? '招商工作空间' : '')
const roleShort = computed(() => ({ admin: '管理', manager: '招商', staff: '招商', user: '招商' }[store.user?.role] || '招商'))
const tab = computed(() => {
  const p = route.path
  if (p.startsWith('/m/customer')) return 'customer'
  if (p.startsWith('/m/won')) return 'mine'
  if (p.startsWith('/m/pool')) return 'pool'
  if (p.startsWith('/m/followup')) return 'followup'
  if (p.startsWith('/m/contract')) return 'contract'
  if (p.startsWith('/m/mine')) return 'mine'
  return 'dashboard'
})

function tabTo(name) {
  router.push('/m/' + name)
}
function goMine() {
  router.push('/m/mine')
}
</script>
