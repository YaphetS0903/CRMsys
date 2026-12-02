<template>
  <div>
    <div class="m-page-actions">
      <el-button type="primary" size="small" @click="openForm()"><el-icon><Plus /></el-icon>新增合同</el-button>
    </div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索合同标题/编号" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">暂无合同</div>

    <div v-for="c in list" :key="c.id" class="m-card">
      <div class="m-row">
        <span class="m-name">{{ c.title }}</span>
        <el-tag size="small" type="success">已生效</el-tag>
      </div>
      <div class="m-sub">{{ c.customer_name }} · 金额 {{ fmt(c.amount) }} 元</div>
      <div class="m-tags">
        <el-tag size="small" effect="plain">{{ c.contract_no }}</el-tag>
        <el-tag size="small" effect="plain">状态 {{ c.status }}</el-tag>
      </div>
      <div class="m-actions">
        <el-button v-if="c.approval_status !== '已通过'" size="small" type="success" @click="autoPass(c)">自动通过</el-button>
        <el-button size="small" @click="openForm(c)">编辑</el-button>
        <el-button v-if="c.attachments?.length" size="small" @click="openForm(c)"><el-icon><Paperclip /></el-icon>附件({{ c.attachments.length }})</el-button>
        <el-button v-if="store.isAdmin" type="danger" plain size="small" :loading="deletingId === c.id" :disabled="deletingId !== null" @click="doDelete(c)"><el-icon><Delete /></el-icon>删除</el-button>
      </div>
    </div>

    <el-dialog v-model="visible" :title="editing ? '编辑合同' : '新建合同'" class="m-form contract-form-dialog" top="5vh" :close-on-click-modal="!saving" :close-on-press-escape="!saving" :show-close="!saving" destroy-on-close>
      <el-form :model="form" label-width="84px">
        <el-form-item label="客户" required>
          <el-select v-model="form.customer_id" filterable remote :remote-method="searchCust" :loading="customersLoading" placeholder="搜索或选择客户（含成交客户）" style="width:100%" :disabled="editing">
            <el-option v-for="o in custOptions" :key="o.id" :label="o.name + (o.follow_status === '成交' ? '（已成交）' : '')" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="合同标题" required><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="金额(元)"><el-input v-model.number="form.amount" type="number" /></el-form-item>
        <el-form-item label="开始日期" required><el-date-picker v-model="form.start_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="结束日期"><el-date-picker v-model="form.end_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="状态" required>
          <el-select v-model="form.status" style="width:100%">
            <el-option v-for="s in ['未开始','执行中','已完成','已终止']" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="回款方式">
          <el-select v-model="form.payment_template" style="width:100%" :disabled="form.approval_status === '已通过'">
            <el-option label="首付款50% + 尾款50%" value="50_50" />
            <el-option label="首付款30% + 尾款70%" value="30_70" />
            <el-option label="一次性全款" value="100" />
            <el-option label="手工制定回款计划" value="manual" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="form.latest" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="合同附件"><ContractAttachments v-if="visible" ref="attachmentEditor" :contract-id="form.id || undefined" :attachments="form.attachments || []" :disabled="saving" /></el-form-item>
        <el-form-item label="物业关联"><PropertyContractSelection v-if="visible" :contract-id="form.id || undefined" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="saving || attachmentEditor?.busy" @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="attachmentEditor?.busy" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'
import ContractAttachments from '../components/ContractAttachments.vue'
import PropertyContractSelection from '../components/PropertyContractSelection.vue'
const route = useRoute()
const store = useUserStore()
const deletingId = ref(null)
const kw = ref('')
const list = ref([])
const loading = ref(false)
const visible = ref(false)
const editing = ref(false)
const saving = ref(false)
const custOptions = ref([])
const customersLoading = ref(false)
const attachmentEditor = ref(null)
let customerSearchId = 0

const form = ref(blank())
function blank() { return { id: null, customer_id: null, title: '', amount: 0, start_date: '', end_date: '', status: '未开始', latest: '', payment_template: 'manual', approval_status: '草稿' } }
function fmt(n) { return (Number(n) || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 }) }

async function reload() {
  loading.value = true
  try { const res = await request.get('/crm/contracts', { params: { search: kw.value } }); list.value = res || [] }
  finally { loading.value = false }
}
async function searchCust(q = '') {
  const searchId = ++customerSearchId
  customersLoading.value = true
  try { const res = await request.get('/crm/contracts/customer-options', { params: { search: q } }); if (searchId === customerSearchId) custOptions.value = res }
  catch { /* 请求拦截器提示加载错误。 */ }
  finally { if (searchId === customerSearchId) customersLoading.value = false }
}
function openForm(c, customerName = '') {
  if (c) { editing.value = true; form.value = { ...blank(), ...c, amount: c.amount || 0 }; custOptions.value = [{ id: c.customer_id, name: c.customer_name }] }
  else { editing.value = false; form.value = blank(); if (!route.query.customerId) searchCust() }
  if (!editing.value && route.query.customerId) {
    form.value.customer_id = Number(route.query.customerId)
    custOptions.value = [{ id: Number(route.query.customerId), name: customerName || route.query.customerName || '' }]
  }
  visible.value = true
}
async function save() {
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
    if (editing.value) {
      await request.put('/crm/contracts/' + form.value.id, form.value)
    } else {
      const result = await request.post('/crm/contracts', form.value)
      form.value.id = result.id
      form.value.approval_status = result.approval_status
      editing.value = true
    }
    await attachmentEditor.value?.save(form.value.id)
    ElMessage.success('合同及附件已保存')
    visible.value = false; await reload()
  } catch { /* 保留表单与待上传附件，重试不会重复创建合同。 */ }
  finally { saving.value = false }
}
async function autoPass(c) {
  await ElMessageBox.confirm(`将合同「${c.title}」自动通过并生成回款计划？`, '自动通过合同')
  const result = await request.post('/crm/contracts/' + c.id + '/submit')
  ElMessage.success(result.payment_plans_created ? `合同已自动通过，已生成 ${result.payment_plans_created} 期回款计划` : '合同已自动通过')
  await reload()
}

async function doDelete(contract) {
  if (!store.isAdmin || deletingId.value !== null) return
  deletingId.value = contract.id
  try {
    const confirmed = await ElMessageBox.confirm(
      `确定删除合同「${contract.title}」？该合同的附件、回款计划和到账记录将一并删除，删除后无法恢复。`,
      '删除合同', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    ).then(() => true, () => false)
    if (!confirmed) return
    await request.delete(`/crm/contracts/${contract.id}`)
    ElMessage.success('合同已删除')
    await reload()
  } catch {
    // 请求拦截器会显示错误，保留列表以便重试。
  } finally { deletingId.value = null }
}

onMounted(async () => {
  await reload()
  if (route.query.customerId || route.query.add === '1') openForm(null, route.query.customerName || '')
})

watch(
  () => route.query.t,
  () => {
    if (route.query.add === '1') openForm()
  },
)
</script>
