<template>
  <div class="payment-page">
    <PropertyFinancePanel @authority-change="financeReadonly = $event" />
    <template v-if="!financeReadonly">
    <div class="payment-intro">
      <div>
        <div class="eyebrow">CASH FLOW</div>
        <h2>回款管理</h2>
        <p>跟踪合同回款节奏，及时处理逾期和待到账事项。</p>
      </div>
      <el-button type="primary" @click="openRecordForm(plans.find(p => p.status !== '已回款'))" :disabled="!plans.length">
        <el-icon><CircleCheck /></el-icon>登记到账
      </el-button>
    </div>

    <div class="payment-overview">
      <div class="overview-card overview-main">
        <div class="overview-label">计划回款总额</div>
        <div class="overview-value">¥{{ money(totalPlanned) }}</div>
        <div class="overview-foot">{{ plans.length }} 个回款节点</div>
      </div>
      <div class="overview-card">
        <div class="overview-label">已到账</div>
        <div class="overview-value green">¥{{ money(totalPaid) }}</div>
        <el-progress :percentage="paidRate" :show-text="false" :stroke-width="5" color="#0f9f6e" />
      </div>
      <div class="overview-card">
        <div class="overview-label">待到账</div>
        <div class="overview-value orange">¥{{ money(totalUnpaid) }}</div>
        <div class="overview-foot">按计划持续跟进</div>
      </div>
      <div class="overview-card risk-card">
        <div class="overview-label">逾期节点</div>
        <div class="overview-value red">{{ overdueCount }}<small> 个</small></div>
        <div class="overview-foot red-text">{{ overdueCount ? '需要尽快处理' : '当前无逾期' }}</div>
      </div>
    </div>

    <el-tabs v-model="tab" @tab-change="tabChange">
      <!-- 回款计划 -->
      <el-tab-pane label="回款计划" name="plans">
        <div class="list-toolbar">
          <el-row :gutter="12" align="middle">
            <el-col :span="6">
              <el-input v-model="planSearch" placeholder="搜索期次/编号" clearable prefix-icon="Search" @keyup.enter="loadPlans" />
            </el-col>
            <el-col :span="18" style="text-align: right">
              <el-button @click="loadPlans"><el-icon><Refresh /></el-icon>刷新</el-button>
              <el-button type="primary" @click="openPlanForm()"><el-icon><Plus /></el-icon>新增计划</el-button>
            </el-col>
          </el-row>
        </div>
        <div class="table-shell">
          <el-table class="payment-table" :class="{ 'is-compact': compactTable }" :data="plans" stripe v-loading="planLoading">
            <el-table-column v-if="!compactTable" prop="plan_no" label="编号" width="90" />
            <el-table-column prop="contract_title" label="合同" :min-width="compactTable ? 130 : 120" show-overflow-tooltip />
            <el-table-column v-if="!compactTable" prop="customer_name" label="客户" width="120" />
            <el-table-column prop="phase" label="期次" :width="compactTable ? 66 : 80" />
            <el-table-column v-if="!compactTable" prop="plan_date" label="计划日期" width="110" />
            <el-table-column prop="plan_amount" label="计划" :width="compactTable ? 104 : 110" align="right">
              <template #default="{ row }">¥{{ Number(row.plan_amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
            </el-table-column>
            <el-table-column v-if="!compactTable" prop="paid_amount" label="已回款" width="110" align="right">
              <template #default="{ row }">¥{{ Number(row.paid_amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
            </el-table-column>
            <el-table-column v-if="!compactTable" prop="unpaid" label="未回款" width="110" align="right">
              <template #default="{ row }">¥{{ Number(row.unpaid).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
            </el-table-column>
            <el-table-column prop="status" label="状态" :width="compactTable ? 78 : 90">
              <template #default="{ row }">
                <el-tag :type="planStatusType(row.status)" size="small">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column v-if="!compactTable" prop="overdue_days" label="逾期天数" width="90" align="center">
              <template #default="{ row }">
                <span v-if="row.overdue_days > 0" style="color: #f56c6c">{{ row.overdue_days }}天</span>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" :width="compactTable ? 132 : 160">
              <template #default="{ row }">
                <el-button type="primary" link size="small" @click="openPlanForm(row)">编辑</el-button>
                <el-button type="success" link size="small" @click="openRecordForm(row)">登记到账</el-button>
                <el-button type="danger" link size="small" @click="deletePlan(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <!-- 到账记录 -->
      <el-tab-pane label="到账记录" name="records">
        <div class="table-shell records-shell">
          <el-table class="record-table" :class="{ 'is-compact': compactTable }" :data="records" stripe v-loading="recordLoading">
            <el-table-column v-if="!compactTable" prop="record_no" label="编号" width="90" />
            <el-table-column prop="phase" label="期次" :width="compactTable ? 80 : 80" />
            <el-table-column prop="amount" label="到账金额" :width="compactTable ? 116 : 120" align="right">
              <template #default="{ row }">¥{{ Number(row.amount).toLocaleString('zh-CN', { minimumFractionDigits: 2 }) }}</template>
            </el-table-column>
            <el-table-column prop="received_at" label="到账日期" :width="compactTable ? 108 : 110" />
            <el-table-column v-if="!compactTable" prop="method" label="收款方式" width="100" />
            <el-table-column v-if="!compactTable" prop="reference" label="参考号" width="120" />
            <el-table-column v-if="!compactTable" prop="handler_name" label="经办人" width="80" />
            <el-table-column v-if="!compactTable" prop="note" label="备注" min-width="120" show-overflow-tooltip />
            <el-table-column v-if="!compactTable" prop="create_time" label="创建时间" width="140" />
            <el-table-column label="操作" :width="compactTable ? 64 : 80">
              <template #default="{ row }">
                <el-button type="danger" link size="small" @click="deleteRecord(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 新增/编辑回款计划 -->
    <el-dialog v-model="planFormVisible" :title="planForm.id ? '编辑回款计划' : '新增回款计划'" width="520px" destroy-on-close>
      <el-form :model="planForm" label-width="90px">
        <el-form-item label="合同" required>
          <el-select v-model="planForm.contract_id" filterable placeholder="选择已通过合同" style="width: 100%" :disabled="!!planForm.id">
            <el-option v-for="c in approvedContracts" :key="c.id" :label="`${c.contract_no} - ${c.title}`" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="期次">
              <el-input v-model="planForm.phase" placeholder="如：第一期" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="计划日期">
              <el-date-picker v-model="planForm.plan_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="计划金额" required>
          <el-input-number v-model="planForm.plan_amount" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="planForm.note" type="textarea" :rows="2" placeholder="备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="planFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="planSaving" @click="savePlanForm">确定</el-button>
      </template>
    </el-dialog>

    <!-- 登记到账 -->
    <el-dialog v-model="recordFormVisible" title="登记到账" width="480px" destroy-on-close>
      <el-form :model="recordForm" label-width="90px">
        <el-form-item label="回款计划">
          <el-input :value="currentPlan?.plan_no + ' - ' + currentPlan?.phase" disabled />
        </el-form-item>
        <el-form-item label="到账金额" required>
          <el-input-number v-model="recordForm.amount" :min="0.01" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="到账日期">
              <el-date-picker v-model="recordForm.received_at" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收款方式">
              <el-select v-model="recordForm.method" style="width: 100%">
                <el-option v-for="m in ['银行转账','现金','支票','其他']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="参考号">
          <el-input v-model="recordForm.reference" placeholder="银行流水号等" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="recordForm.note" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="recordFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="recordSaving" @click="saveRecordForm">确定</el-button>
      </template>
    </el-dialog>
    </template>
</div>
</template>

<script setup>
import PropertyFinancePanel from '../components/PropertyFinancePanel.vue'
import { onMounted, ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
const financeReadonly = ref(true)
import { useCompactTable } from '../composables/useCompactTable'

const { compactTable } = useCompactTable()

const tab = ref('plans')
const plans = ref([])
const records = ref([])
const planSearch = ref('')
const planLoading = ref(false)
const recordLoading = ref(false)
const contracts = ref([])

const planFormVisible = ref(false)
const planSaving = ref(false)
const planForm = ref({})

const recordFormVisible = ref(false)
const recordSaving = ref(false)
const recordForm = ref({})
const currentPlanId = ref(null)
const currentPlan = computed(() => plans.value.find(p => p.id === currentPlanId.value))

const approvedContracts = computed(() => contracts.value.filter(c => c.approval_status === '已通过'))
const totalPlanned = computed(() => plans.value.reduce((sum, item) => sum + Number(item.plan_amount || 0), 0))
const totalPaid = computed(() => plans.value.reduce((sum, item) => sum + Number(item.paid_amount || 0), 0))
const totalUnpaid = computed(() => plans.value.reduce((sum, item) => sum + Number(item.unpaid || 0), 0))
const overdueCount = computed(() => plans.value.filter(item => Number(item.overdue_days || 0) > 0 || item.status === '逾期').length)
const paidRate = computed(() => totalPlanned.value ? Math.min(100, Math.round(totalPaid.value / totalPlanned.value * 100)) : 0)

function planStatusType(s) { return { '未回款': 'info', '部分回款': 'warning', '已回款': 'success', '逾期': 'danger' }[s] || '' }
function money(value) { return Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }

async function loadPlans() {
  planLoading.value = true
  try { plans.value = await request.get('/crm/payments/plans', { params: { search: planSearch.value } }) }
  finally { planLoading.value = false }
}

async function loadRecords() {
  recordLoading.value = true
  try { records.value = await request.get('/crm/payments/records') }
  finally { recordLoading.value = false }
}

async function loadContracts() {
  contracts.value = await request.get('/crm/contracts')
}

function tabChange() {
  if (tab.value === 'plans') loadPlans()
  else loadRecords()
}

function openPlanForm(row) {
  if (row) {
    planForm.value = { ...row }
  } else {
    planForm.value = { contract_id: null, phase: '', plan_date: '', plan_amount: 0, note: '' }
  }
  planFormVisible.value = true
}

async function savePlanForm() {
  if (!planForm.value.contract_id) return ElMessage.warning('请选择合同')
  if (planForm.value.plan_amount <= 0) return ElMessage.warning('计划金额必须大于0')
  planSaving.value = true
  try {
    if (planForm.value.id) {
      await request.put(`/crm/payments/plans/${planForm.value.id}`, planForm.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/crm/payments/plans', planForm.value)
      ElMessage.success('新增成功')
    }
    planFormVisible.value = false
    loadPlans()
  } finally { planSaving.value = false }
}

async function deletePlan(row) {
  await ElMessageBox.confirm('确定删除该回款计划？', '删除确认', { type: 'warning' })
  await request.delete(`/crm/payments/plans/${row.id}`)
  ElMessage.success('删除成功')
  loadPlans()
}

function openRecordForm(plan) {
  currentPlanId.value = plan.id
  recordForm.value = { plan_id: plan.id, amount: plan.unpaid || 0, received_at: '', method: '银行转账', reference: '', note: '' }
  recordFormVisible.value = true
}

async function saveRecordForm() {
  if (recordForm.value.amount <= 0) return ElMessage.warning('到账金额必须大于0')
  recordSaving.value = true
  try {
    await request.post('/crm/payments/records', recordForm.value)
    ElMessage.success('登记成功')
    recordFormVisible.value = false
    loadPlans()
    if (tab.value === 'records') loadRecords()
  } finally { recordSaving.value = false }
}

async function deleteRecord(row) {
  await ElMessageBox.confirm('确定删除该到账记录？删除后将回减已回款金额。', '删除确认', { type: 'warning' })
  await request.delete(`/crm/payments/records/${row.id}`)
  ElMessage.success('删除成功')
  loadRecords()
  if (tab.value === 'plans') loadPlans()
}

onMounted(() => { loadPlans(); loadContracts() })
</script>

<style scoped>
.payment-page { max-width: 1520px; margin: 0 auto; }
.payment-intro { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }
.payment-intro h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; letter-spacing:0; }
.payment-intro p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.payment-overview { display:grid; grid-template-columns:1.25fr repeat(3, 1fr); gap:12px; margin-bottom:20px; }
.overview-card { min-height:132px; padding:18px 20px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.overview-main { background:rgba(38,49,77,.56); border-color:rgba(160,178,218,.2); color:#fff; }
.overview-label { color:#7c899c; font-size:12px; font-weight:600; }
.overview-main .overview-label { color:#a7c6b4; }
.overview-value { margin-top:12px; color:var(--tr-text); font-size:25px; font-weight:750; letter-spacing:.2px; }
.overview-main .overview-value { color:#fff; }
.overview-value.green { color:#0f9f9a; }.overview-value.orange { color:#d97706; }.overview-value.red { color:#d94f4f; }
.overview-value small { font-size:12px; font-weight:600; }
.overview-foot { margin-top:13px; color:#8b95a7; font-size:11px; }.overview-main .overview-foot { color:#b8c4e5; }.red-text { color:#d94f4f; }
.overview-card :deep(.el-progress) { margin-top:16px; }
.risk-card { background:rgba(90,31,39,.42); border-color:rgba(240,111,121,.26); }
.list-toolbar { padding:14px 16px; margin-bottom:12px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.table-shell { padding:0 16px 16px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); overflow:hidden; backdrop-filter:blur(16px); }
.records-shell { margin-top:12px; }
.table-shell :deep(.el-table) { margin-top:0; }
.payment-table { min-width:1260px; }
.record-table { min-width:980px; }
.payment-table.is-compact, .record-table.is-compact { min-width:0; }

@media (max-width: 900px) {
  .payment-overview { grid-template-columns:repeat(2, minmax(0, 1fr)); }
  .overview-main { grid-column:span 2; }
}
@media (max-width: 768px) {
  .payment-intro { align-items:flex-start; flex-direction:column; margin-bottom:14px; }
  .payment-intro h2 { font-size:21px; }.payment-intro p { font-size:12px; }
  .payment-intro .el-button { align-self:stretch; }
  .payment-overview { gap:8px; margin-bottom:14px; }
  .overview-card { min-height:106px; padding:13px; }.overview-value { margin-top:8px; font-size:19px; }.overview-foot { margin-top:8px; }
  .list-toolbar { padding:10px; }.table-shell { padding:0 8px 10px; overflow-x:auto; }
}
</style>
