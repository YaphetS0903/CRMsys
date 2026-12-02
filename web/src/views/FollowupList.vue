<template>
  <div class="followup-page">
    <section class="followup-hero">
      <div>
        <span class="followup-eyebrow">ACTIVITY TIMELINE</span>
        <h2>跟进记录</h2>
        <p>沉淀每一次客户触点，掌握沟通节奏与下一步行动。</p>
      </div>
      <div class="followup-metrics">
        <div><strong>{{ list.length }}</strong><span>全部触点</span></div>
        <div><strong>{{ todayCount }}</strong><span>今日跟进</span></div>
      </div>
    </section>

    <el-card shadow="never" class="search-bar followup-toolbar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索跟进内容" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button type="primary" @click="openForm()">新增跟进</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never" class="followup-table-shell">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="customer_name" label="客户" :min-width="compactTable ? 120 : 120" show-overflow-tooltip />
        <el-table-column prop="type" label="类型" :width="compactTable ? 68 : 90">
          <template #default="{ row }">
            <el-tag size="small">{{ row.type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="content" label="跟进内容" :min-width="compactTable ? 140 : 200" show-overflow-tooltip />
        <el-table-column label="最新跟进时间" :width="compactTable ? 150 : 170">
          <template #default="{ row }">{{ formatFollowTime(row.follow_time) }}</template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="owner_name" label="跟进人" width="80" />
        <el-table-column label="操作" :width="compactTable ? 94 : 140">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button type="danger" link size="small" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑跟进' : '新增跟进'" width="560px" destroy-on-close>
      <el-form :model="form" label-width="90px">
        <el-form-item label="客户" required>
          <el-select v-model="form.customer_id" filterable placeholder="选择客户" style="width: 100%" :disabled="!!form.id">
            <el-option v-for="c in customers" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="跟进类型">
              <el-select v-model="form.type" style="width: 100%">
                <el-option v-for="t in ['电话','微信','面谈','拜访','邮件','其他']" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="跟进时间">
              <el-date-picker
                v-model="form.follow_time"
                type="datetime"
                value-format="YYYY-MM-DD HH:mm:ss"
                placeholder="默认当前时间"
                :disabled-date="disablePastDate"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="跟进内容">
          <el-input v-model="form.content" type="textarea" :rows="4" placeholder="请输入跟进内容" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useCompactTable } from '../composables/useCompactTable'

const { compactTable } = useCompactTable()
const route = useRoute()

const list = ref([])
const search = ref('')
const loading = ref(false)
const customers = ref([])

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})

const todayCount = computed(() => {
  const today = formatDateTime(new Date()).slice(0, 10)
  return list.value.filter(item => String(item.follow_time || '').slice(0, 10) === today).length
})

function formatDateTime(date) {
  const pad = value => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function formatFollowTime(value) {
  const text = String(value || '')
  return text.length >= 13 ? `${text.slice(0, 13)}时` : text || '-'
}

function disablePastDate(date) {
  const todayStart = new Date()
  todayStart.setHours(0, 0, 0, 0)
  return date.getTime() < todayStart.getTime()
}

async function loadData() {
  loading.value = true
  try { list.value = await request.get('/crm/followups', { params: { search: search.value } }) }
  finally { loading.value = false }
}

async function loadCustomers() {
  const res = await request.get('/crm/customers', { params: { pool: 0, size: 999 } })
  customers.value = res.list || []
}

function openForm(row = null, customerId = null, customerName = '') {
  if (row) {
    form.value = { ...row }
  } else {
    form.value = { customer_id: customerId ? Number(customerId) : null, type: '电话', content: '', follow_time: formatDateTime(new Date()) }
    if (customerId) {
      customers.value = [{ id: Number(customerId), name: customerName }, ...customers.value.filter(c => c.id !== Number(customerId))]
    }
  }
  formVisible.value = true
}

async function saveForm() {
  if (!form.value.customer_id) return ElMessage.warning('请选择客户')
  if (form.value.follow_time && new Date(form.value.follow_time.replace(' ', 'T')).getTime() < new Date().setHours(0, 0, 0, 0)) {
    return ElMessage.warning('跟进时间不能早于今天')
  }
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/crm/followups/${form.value.id}`, form.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/crm/followups', form.value)
      ElMessage.success('新增成功')
    }
    formVisible.value = false
    loadData()
  } finally { saving.value = false }
}

async function doDelete(row) {
  await ElMessageBox.confirm('确定删除该跟进记录？', '删除确认', { type: 'warning' })
  await request.delete(`/crm/followups/${row.id}`)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(async () => {
  await Promise.all([loadData(), loadCustomers()])
  if (route.query.customerId) openForm(null, route.query.customerId, route.query.customerName || '')
})
</script>

<style scoped>
.followup-page { max-width: 1540px; margin: 0 auto; }
.followup-hero { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.followup-eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }
.followup-hero h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }
.followup-hero p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.followup-metrics { display:flex; gap:26px; padding:7px 0; }
.followup-metrics div { display:flex; flex-direction:column; align-items:flex-end; }
.followup-metrics strong { color:var(--tr-text); font-size:23px; line-height:1.1; }
.followup-metrics span { margin-top:4px; color:var(--tr-text-muted); font-size:11px; }
.search-bar { margin-bottom: 12px; }
.followup-toolbar { background:var(--tr-surface) !important; backdrop-filter:blur(16px); }
.followup-table-shell { background:var(--tr-surface) !important; backdrop-filter:blur(16px); overflow:hidden; }

@media (max-width: 768px) {
  .followup-hero { align-items:flex-start; flex-direction:column; margin-bottom:14px; }
  .followup-hero h2 { font-size:21px; }
  .followup-hero p { font-size:12px; }
  .followup-metrics { width:100%; justify-content:flex-start; gap:28px; }
  .followup-metrics div { align-items:flex-start; }
  .followup-metrics strong { font-size:20px; }
}
</style>
