<template>
  <div>
    <el-card shadow="never" class="search-bar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索客户名称/行业" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button type="primary" :disabled="!selected.length" @click="claimSelected">批量领取 ({{ selected.length }})</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <el-table :data="list" stripe v-loading="loading" @selection-change="onSelect">
        <el-table-column type="selection" :width="compactTable ? 42 : 50" />
        <el-table-column v-if="!compactTable" prop="customer_no" label="编号" width="90" />
        <el-table-column prop="name" label="客户名称" :min-width="compactTable ? 140 : 140" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="type" label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="typeTag(row.type)" size="small">{{ typeLabel(row.type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="follow_status" label="跟进" :width="compactTable ? 72 : 90" />
        <el-table-column v-if="!compactTable" prop="source" label="来源" width="100" />
        <el-table-column v-if="!compactTable" prop="industry" label="行业" width="100" />
        <el-table-column v-if="!compactTable" prop="area" label="面积(m²)" width="90" align="right" />
        <el-table-column prop="contact" label="联系人" :width="compactTable ? 80 : 80" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="phone" label="电话" width="120" />
        <el-table-column v-if="!compactTable" prop="latest_follow" label="最新跟进" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <el-tag v-if="row.latest_follow && row.latest_follow.includes('超时') && row.latest_follow.includes('自动回流')" type="danger" size="small" effect="light" style="margin-right: 6px">超时自动回流</el-tag>
            {{ row.latest_follow }}
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="create_time" label="创建时间" width="140" />
        <el-table-column label="操作" :width="store.isAdmin ? 120 : (compactTable ? 66 : 100)">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="claimOne(row)">领取</el-button>
            <el-button v-if="store.isAdmin" type="danger" link size="small" :loading="deletingId === row.id" :disabled="deletingId !== null" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total > 0" layout="total, prev, pager, next" :total="total" :page-size="size"
        v-model:current-page="page" @current-change="loadData" style="margin-top: 12px; justify-content: flex-end" />
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useCompactTable } from '../composables/useCompactTable'
import { useUserStore } from '../store/user'

const { compactTable } = useCompactTable()
const store = useUserStore()
const deletingId = ref(null)

const list = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const search = ref('')
const loading = ref(false)
const selected = ref([])

function typeLabel(t) { return { A: '重点', B: '意向', C: '待确认' }[t] || t }
function typeTag(t) { return { A: 'danger', B: 'warning', C: 'info' }[t] || '' }

async function loadData() {
  loading.value = true
  try {
    const res = await request.get('/crm/customers', { params: { pool: 1, search: search.value, page: page.value, size: size.value } })
    list.value = res.list || []
    total.value = res.total || 0
  } finally { loading.value = false }
}

function onSelect(rows) { selected.value = rows }

async function claimOne(row) {
  await ElMessageBox.confirm(`确定领取客户「${row.name}」？`, '领取确认')
  const res = await request.post('/crm/customers/claim', { ids: [row.id] })
  ElMessage.success(`已领取 ${res.claimed} 个客户`)
  loadData()
}

async function claimSelected() {
  await ElMessageBox.confirm(`确定领取选中的 ${selected.value.length} 个客户？`, '批量领取')
  const res = await request.post('/crm/customers/claim', { ids: selected.value.map(r => r.id) })
  ElMessage.success(`已领取 ${res.claimed} 个客户`)
  loadData()
}

async function doDelete(row) {
  if (!store.isAdmin || deletingId.value !== null) return
  deletingId.value = row.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除公海客户「${row.name}」？关联的联系人、跟进、拜访、合同、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除公海客户', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/customers/${row.id}`)
    selected.value = selected.value.filter(customer => customer.id !== row.id)
    if (list.value.length === 1 && page.value > 1) page.value -= 1
    ElMessage.success('公海客户已删除')
    await loadData()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(loadData)
</script>

<style scoped>
.search-bar { margin-bottom: 12px; }
</style>
