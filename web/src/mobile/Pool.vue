<template>
  <div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索公海客户" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">公海暂无客户</div>

    <div v-for="c in list" :key="c.id" class="m-card">
      <div class="m-row">
        <span class="m-name">{{ c.name }}</span>
        <el-tag size="small" :type="typeTag(c.type)">{{ typeText(c.type) }}</el-tag>
      </div>
      <div class="m-sub">{{ c.industry || '未填行业' }} · 来源 {{ c.source || '—' }}</div>
      <div class="m-tags"><el-tag size="small" effect="plain">{{ c.customer_no }}</el-tag></div>
      <div class="m-actions">
        <el-button type="primary" size="small" :loading="c._claim" @click="claim(c)">领取</el-button>
        <el-button v-if="store.isAdmin" type="danger" plain size="small" :loading="deletingId === c.id" :disabled="deletingId !== null" @click="doDelete(c)"><el-icon><Delete /></el-icon>删除</el-button>
      </div>
    </div>

    <div v-if="hasMore" style="text-align:center;margin:10px 0 4px;">
      <el-button text @click="loadMore">加载更多</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'

const store = useUserStore()
const deletingId = ref(null)
const kw = ref('')
const list = ref([])
const page = ref(1)
const hasMore = ref(false)
const loading = ref(false)

function typeText(t) { return { A: '重点客户', B: '意向客户', C: '待确认' }[t] || t }
function typeTag(t) { return { A: 'danger', B: 'warning', C: 'info' }[t] || 'info' }

async function reload() { page.value = 1; list.value = []; await fetchList() }
async function fetchList() {
  loading.value = true
  try {
    const res = await request.get('/crm/customers', { params: { pool: 1, search: kw.value, page: page.value, size: 20 } })
    const arr = res?.list || []
    if (page.value === 1) list.value = arr; else list.value.push(...arr)
    hasMore.value = list.value.length < (res?.total || 0)
  } finally { loading.value = false }
}
function loadMore() { page.value++; fetchList() }

async function claim(c) {
  c._claim = true
  try {
    const res = await request.post('/crm/customers/claim', { ids: [c.id] })
    ElMessage.success(`领取成功（${res.claimed} 个）`)
    await reload()
  } finally { c._claim = false }
}

async function doDelete(customer) {
  if (!store.isAdmin || deletingId.value !== null) return
  deletingId.value = customer.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除公海客户「${customer.name}」？关联的联系人、跟进、拜访、合同、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除公海客户', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/customers/${customer.id}`)
    ElMessage.success('公海客户已删除')
    await reload()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(reload)
</script>
