<template>
  <div class="contract-page">
    <div class="contract-hero">
      <div>
        <div class="eyebrow">DEAL PIPELINE</div>
        <h2>合同推进</h2>
        <p>合同提交后自动生效，并按回款方式生成后续计划。</p>
      </div>
      <el-button type="primary" @click="openForm()"><el-icon><Plus /></el-icon>新增合同</el-button>
    </div>

    <div class="contract-toolbar">
      <el-row :gutter="12" align="middle">
        <el-col :span="5">
          <el-input v-model="search" placeholder="搜索合同标题/编号" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="19" style="text-align: right">
        </el-col>
      </el-row>
    </div>

    <div class="contract-table-shell">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column v-if="!compactTable" prop="contract_no" label="编号" width="90" />
        <el-table-column prop="title" label="合同标题" :min-width="compactTable ? 130 : 140" show-overflow-tooltip>
          <template #default="{ row }">
            <span>{{ row.title }}</span>
            <el-button v-if="row.attachments?.length" type="primary" link size="small" @click="openForm(row)"><el-icon><Paperclip /></el-icon>附件({{ row.attachments.length }})</el-button>
          </template>
        </el-table-column>
        <el-table-column prop="customer_name" label="客户" :width="compactTable ? 90 : 120" show-overflow-tooltip />
        <el-table-column prop="amount" label="金额" :width="compactTable ? 94 : 110" align="right">
          <template #default="{ row }">¥{{ Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
        </el-table-column>
        <el-table-column prop="start_date" label="开始" :width="compactTable ? 94 : 110" />
        <el-table-column v-if="!compactTable" prop="end_date" label="结束日期" width="110" />
        <el-table-column prop="status" label="状态" :width="compactTable ? 72 : 80">
          <template #default="{ row }">
            <el-tag :type="contractStatusType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="owner_name" label="负责人" width="80" />
        <el-table-column v-if="!compactTable" prop="latest" label="最新动态" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" :width="compactTable ? 128 : 180">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button v-if="row.approval_status !== '已通过'" type="success" link size="small" @click="autoPassContract(row)">自动通过</el-button>
            <el-button v-if="store.isAdmin || row.approval_status === '草稿' || row.approval_status === '已驳回'" type="danger" link size="small" :loading="deletingId === row.id" :disabled="deletingId !== null" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑合同' : '新增合同'" width="600px" top="5vh" class="contract-form-dialog" :close-on-click-modal="!saving" :close-on-press-escape="!saving" :show-close="!saving" destroy-on-close>
      <el-form :model="form" label-width="90px">
        <el-form-item label="客户" required>
          <el-select v-model="form.customer_id" filterable remote :remote-method="loadCustomers" :loading="customersLoading" placeholder="搜索或选择客户（含成交客户）" style="width: 100%" :disabled="!!form.id">
            <el-option v-for="c in customers" :key="c.id" :label="c.name + (c.follow_status === '成交' ? '（已成交）' : '')" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="合同标题" required>
          <el-input v-model="form.title" placeholder="请输入合同标题" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="合同金额">
              <el-input-number v-model="form.amount" :min="0" :precision="2" style="width: 100%" :disabled="form.approval_status === '已通过'" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="合同状态" required>
              <el-select v-model="form.status" style="width: 100%">
                <el-option v-for="s in ['未开始','执行中','已完成','已终止']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="form.start_date" type="date" value-format="YYYY-MM-DD" placeholder="开始日期" style="width: 100%" :disabled="form.approval_status === '已通过'" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="结束日期">
              <el-date-picker v-model="form.end_date" type="date" value-format="YYYY-MM-DD" placeholder="结束日期" style="width: 100%" :disabled="form.approval_status === '已通过'" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="回款方式">
          <el-select v-model="form.payment_template" style="width: 100%" :disabled="form.approval_status === '已通过'">
            <el-option label="首付款50% + 尾款50%" value="50_50" />
            <el-option label="首付款30% + 尾款70%" value="30_70" />
            <el-option label="一次性全款" value="100" />
            <el-option label="手工制定回款计划" value="manual" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.latest" type="textarea" :rows="2" placeholder="合同备注" />
        </el-form-item>
        <el-form-item label="合同附件"><ContractAttachments v-if="formVisible" ref="attachmentEditor" :contract-id="form.id || undefined" :attachments="form.attachments || []" :disabled="saving" /></el-form-item>
        <el-form-item label="物业关联"><PropertyContractSelection v-if="formVisible" :contract-id="form.id || undefined" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="saving || attachmentEditor?.busy" @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="attachmentEditor?.busy" @click="saveForm">确定</el-button>
      </template>
    </el-dialog>

  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useCompactTable } from '../composables/useCompactTable'
import { useUserStore } from '../store/user'
import ContractAttachments from '../components/ContractAttachments.vue'
import PropertyContractSelection from '../components/PropertyContractSelection.vue'

const { compactTable } = useCompactTable()
const store = useUserStore()
const deletingId = ref(null)
const list = ref([])
const search = ref('')
const loading = ref(false)
const customers = ref([])
const customersLoading = ref(false)
const attachmentEditor = ref(null)
let customerSearchId = 0

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})

function contractStatusType(s) { return { '未开始': 'info', '执行中': '', '已完成': 'success', '已终止': 'danger' }[s] || '' }

async function loadData() {
  loading.value = true
  try {
    list.value = await request.get('/crm/contracts', { params: { search: search.value } })
  } finally { loading.value = false }
}

async function loadCustomers(search = '') {
  const searchId = ++customerSearchId
  customersLoading.value = true
  try {
    const res = await request.get('/crm/contracts/customer-options', { params: { search } })
    if (searchId === customerSearchId) customers.value = res
  } catch { /* 请求拦截器提示加载错误。 */ }
  finally { if (searchId === customerSearchId) customersLoading.value = false }
}

function openForm(row) {
  if (row) {
    form.value = { ...row }
    customers.value = [{ id: row.customer_id, name: row.customer_name }]
  } else {
    form.value = { customer_id: null, title: '', amount: 0, start_date: '', end_date: '', status: '未开始', latest: '', approval_status: '草稿', payment_template: 'manual' }
    loadCustomers()
  }
  formVisible.value = true
}

async function saveForm() {
  if (saving.value || attachmentEditor.value?.busy) return
  const missing = []
  if (!form.value.customer_id) missing.push('客户')
  if (!form.value.title?.trim()) missing.push('合同标题')
  if (!form.value.status) missing.push('合同状态')
  if (!form.value.start_date) missing.push('开始日期')
  if (missing.length) {
    return ElMessageBox.alert(`请填写：${missing.join('、')}`, '请完善必填信息', { type: 'warning', confirmButtonText: '我知道了' })
  }
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/crm/contracts/${form.value.id}`, form.value)
    } else {
      const result = await request.post('/crm/contracts', form.value)
      form.value.id = result.id
      form.value.approval_status = result.approval_status
    }
    await attachmentEditor.value?.save(form.value.id)
    ElMessage.success('合同及附件已保存')
    formVisible.value = false
    await loadData()
  } catch { /* 保留表单与待上传附件，重试不会重复创建合同。 */ }
  finally { saving.value = false }
}

async function autoPassContract(row) {
  await ElMessageBox.confirm(`将合同「${row.title}」自动通过并生成回款计划？`, '自动通过合同')
  const result = await request.post(`/crm/contracts/${row.id}/submit`)
  ElMessage.success(result.payment_plans_created ? `合同已自动通过，已生成 ${result.payment_plans_created} 期回款计划` : '合同已自动通过')
  loadData()
}

async function doDelete(row) {
  if (deletingId.value !== null) return
  deletingId.value = row.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除合同「${row.title}」？该合同的附件、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除合同', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/contracts/${row.id}`)
    ElMessage.success('合同已删除')
    await loadData()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(loadData)
</script>

<style scoped>
.contract-page { max-width: 1540px; margin:0 auto; }
.contract-hero { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }.contract-hero h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }.contract-hero p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.contract-toolbar { padding:14px 16px; margin-bottom:12px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }.contract-table-shell { padding:0 16px 16px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); overflow:hidden; backdrop-filter:blur(16px); }
@media (max-width:768px) { .contract-hero { align-items:flex-start; flex-direction:column; margin-bottom:14px; }.contract-hero h2 { font-size:21px; }.contract-hero p { font-size:12px; }.contract-hero .el-button { align-self:stretch; }.contract-toolbar { padding:10px; }.contract-table-shell { padding:0 8px 10px; overflow-x:auto; } }
</style>

