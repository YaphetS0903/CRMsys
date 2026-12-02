<template>
  <div>
    <div class="m-search">
      <el-input v-model="search" placeholder="搜索成交客户" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="!loading && list.length === 0" class="m-empty">暂无成交客户</div>
    <div v-for="customer in list" :key="customer.id" class="m-card won-card" @click="openDetail(customer)">
      <div class="m-row"><span class="m-name">{{ customer.name }}</span><el-tag type="success" size="small">已成交</el-tag></div>
      <div class="won-meta"><span>{{ customer.industry || '未填写行业' }}</span><span>{{ customer.owner_name || '未分配负责人' }}</span></div>
      <div class="m-sub">联系人：{{ customer.contact || '未填写' }}{{ customer.phone ? ' · ' + customer.phone : '' }}</div>
      <div class="m-sub">创建时间：{{ customer.create_time || '-' }}</div>
      <div v-if="canEdit(customer)" class="m-actions">
        <el-button type="primary" plain size="small" :disabled="deletingId !== null" @click.stop="editor.open(customer.id)"><el-icon><Edit /></el-icon>编辑</el-button>
        <el-button v-if="store.isAdmin" type="danger" plain size="small" :loading="deletingId === customer.id" :disabled="deletingId !== null" @click.stop="doDelete(customer)"><el-icon><Delete /></el-icon>删除</el-button>
      </div>
    </div>

    <div v-if="hasMore" class="more"><el-button text @click="loadMore">加载更多</el-button></div>

    <WonCustomerEditDialog ref="editor" @saved="onSaved" />

    <el-dialog v-model="detailVisible" title="成交客户" class="m-form">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="客户名称">{{ detail.name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="所属行业">{{ detail.industry || '-' }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ detail.owner_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="最新跟进">{{ detail.latest_follow || '-' }}</el-descriptions-item>
        <el-descriptions-item label="状态"><el-tag type="success">已成交</el-tag></el-descriptions-item>
      </el-descriptions>
      <template #footer><el-button @click="detailVisible = false">关闭</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'
import WonCustomerEditDialog from '../components/WonCustomerEditDialog.vue'

const store = useUserStore()
const editor = ref(null)
const deletingId = ref(null)
const search = ref('')
const list = ref([])
const page = ref(1)
const size = 20
const total = ref(0)
const loading = ref(false)
const detail = ref({})
const detailVisible = ref(false)
const hasMore = ref(false)

async function load() {
  loading.value = true
  try {
    const result = await request.get('/crm/customers/won', { params: { search: search.value, page: page.value, size } })
    const rows = result.list || []
    if (page.value === 1) list.value = rows
    else list.value.push(...rows)
    total.value = result.total || 0
    hasMore.value = list.value.length < total.value
  } finally { loading.value = false }
}

function reload() { page.value = 1; load() }
function canEdit(customer) { return store.isAdmin || customer.owner_id === store.user?.id }
async function onSaved(id) {
  if (detail.value.id === id) detailVisible.value = false
  page.value = 1
  try { await load() } catch { /* 请求拦截器会显示错误。 */ }
}
function loadMore() { page.value += 1; load() }
async function openDetail(customer) { detail.value = await request.get(`/crm/customers/${customer.id}`); detailVisible.value = true }

async function doDelete(customer) {
  if (!store.isAdmin || deletingId.value !== null) return
  deletingId.value = customer.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除成交客户「${customer.name}」？关联的联系人、跟进、拜访、合同、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除成交客户', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/customers/${customer.id}`)
    if (detail.value.id === customer.id) detailVisible.value = false
    ElMessage.success('成交客户已删除')
    page.value = 1
    await load()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(load)
</script>

<style scoped>
.won-card { cursor:pointer; }
.won-meta { display:flex; justify-content:space-between; gap:12px; padding:10px 0; color:var(--tr-text-secondary); font-size:12px; border-bottom:1px solid var(--tr-border); }
.won-meta span { min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.more { text-align:center; margin:10px 0; }
</style>
