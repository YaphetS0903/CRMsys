<template>
  <div class="won-page">
    <section class="won-hero">
      <div>
        <span class="won-eyebrow">WON CUSTOMERS</span>
        <h2>成交客户</h2>
        <p>沉淀已成交客户资产；成交客户不会回流公海，也不会影响新的招商机会录入。</p>
      </div>
      <div class="won-metric"><strong>{{ total }}</strong><span>成交客户</span></div>
    </section>

    <div class="won-toolbar">
      <el-row :gutter="12" align="middle">
        <el-col :span="8">
          <el-input v-model="search" placeholder="搜索客户名称或行业" clearable prefix-icon="Search" @keyup.enter="loadData" @clear="loadData" />
        </el-col>
        <el-col :span="16" style="text-align:right">
          <el-button @click="loadData"><el-icon><Refresh /></el-icon>刷新</el-button>
        </el-col>
      </el-row>
    </div>

    <div class="won-table-shell">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="customer_no" label="编号" :width="compactTable ? 80 : 90" />
        <el-table-column prop="name" label="客户名称" :min-width="compactTable ? 150 : 180" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="industry" label="所属行业" min-width="100" show-overflow-tooltip />
        <el-table-column prop="contact" label="联系人" width="90" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="phone" label="联系电话" width="120" />
        <el-table-column prop="owner_name" label="负责人" width="90" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="create_time" label="创建时间" width="150" />
        <el-table-column label="状态" width="80">
          <template #default><el-tag type="success" effect="light">已成交</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" :width="store.isAdmin ? 174 : 128">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openDetail(row)">查看</el-button>
            <el-button v-if="canEdit(row)" type="primary" link size="small" :disabled="deletingId !== null" @click="editor.open(row.id)">编辑</el-button>
            <el-button v-if="store.isAdmin" type="danger" link size="small" :loading="deletingId === row.id" :disabled="deletingId !== null" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && list.length === 0" description="暂无成交客户" :image-size="72" />
      <el-pagination
        v-if="total > 0"
        v-model:current-page="page"
        :page-size="size"
        layout="total, prev, pager, next"
        :total="total"
        style="margin-top:16px; justify-content:flex-end"
        @current-change="loadData"
      />
    </div>

    <WonCustomerEditDialog ref="editor" @saved="onSaved" />

    <el-drawer v-model="detailVisible" :title="'成交客户 - ' + (detail.name || '')" size="560px">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="客户编号">{{ detail.customer_no || '-' }}</el-descriptions-item>
        <el-descriptions-item label="客户名称">{{ detail.name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="客户类型">{{ typeLabel(detail.type) }}</el-descriptions-item>
        <el-descriptions-item label="所属行业">{{ detail.industry || '-' }}</el-descriptions-item>
        <el-descriptions-item label="公司法人">{{ detail.legal_representative || '-' }}</el-descriptions-item>
        <el-descriptions-item label="统一社会信用代码">{{ detail.credit_code || '-' }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ detail.owner_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="最新跟进">{{ detail.latest_follow || '-' }}</el-descriptions-item>
        <el-descriptions-item label="成交状态"><el-tag type="success">已成交</el-tag></el-descriptions-item>
      </el-descriptions>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'
import { useCompactTable } from '../composables/useCompactTable'
import WonCustomerEditDialog from '../components/WonCustomerEditDialog.vue'

const store = useUserStore()
const editor = ref(null)
const { compactTable } = useCompactTable()
const deletingId = ref(null)
const list = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const search = ref('')
const loading = ref(false)
const detail = ref({})
const detailVisible = ref(false)

function typeLabel(type) { return { A: '重点客户', B: '意向客户', C: '待确认客户' }[type] || type || '-' }
function canEdit(row) { return store.isAdmin || row.owner_id === store.user?.id }
async function onSaved(id) {
  if (detail.value.id === id) detailVisible.value = false
  try { await loadData() } catch { /* 请求拦截器会显示错误。 */ }
}

async function loadData() {
  loading.value = true
  try {
    const result = await request.get('/crm/customers/won', {
      params: { search: search.value, page: page.value, size: size.value }
    })
    list.value = result.list || []
    total.value = result.total || 0
  } finally { loading.value = false }
}

async function openDetail(row) {
  detail.value = await request.get(`/crm/customers/${row.id}`)
  detailVisible.value = true
}

async function doDelete(row) {
  if (!store.isAdmin || deletingId.value !== null) return
  deletingId.value = row.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除成交客户「${row.name}」？关联的联系人、跟进、拜访、合同、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除成交客户', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/customers/${row.id}`)
    if (detail.value.id === row.id) detailVisible.value = false
    if (list.value.length === 1 && page.value > 1) page.value -= 1
    ElMessage.success('成交客户已删除')
    await loadData()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(loadData)
</script>

<style scoped>
.won-page { max-width:1540px; margin:0 auto; }
.won-hero { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.won-eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }
.won-hero h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }
.won-hero p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.won-metric { display:flex; flex-direction:column; align-items:flex-end; padding:7px 0; }
.won-metric strong { color:var(--tr-text); font-size:23px; line-height:1.1; }
.won-metric span { margin-top:4px; color:var(--tr-text-muted); font-size:11px; }
.won-toolbar, .won-table-shell { border:1px solid var(--tr-border); border-radius:6px; background:var(--tr-surface); box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.won-toolbar { padding:14px 16px; margin-bottom:12px; }
.won-table-shell { padding:0 16px 16px; overflow:hidden; }
@media (max-width:768px) { .won-hero { align-items:flex-start; flex-direction:column; margin-bottom:14px; } .won-metric { align-items:flex-start; } .won-toolbar { padding:10px; } .won-table-shell { padding:0 8px 10px; overflow-x:auto; } }
</style>
