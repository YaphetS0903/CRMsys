<template>
  <div>
    <PropertyFinancePanel @authority-change="financeReadonly = $event" />
    <template v-if="!financeReadonly">
    <el-tabs v-model="tab">
      <el-tab-pane label="回款计划" name="plan">
        <div v-if="plans.length === 0 && !loading" class="m-empty">暂无回款计划</div>
        <div v-for="p in plans" :key="p.id" class="m-card">
          <div class="m-row">
            <span class="m-name">{{ p.phase || p.plan_no }}</span>
            <el-tag size="small" :type="statusTag(p.status)">{{ p.status }}</el-tag>
          </div>
          <div class="m-sub">{{ p.customer_name }} · {{ p.contract_title }}</div>
          <div class="m-sub" style="margin-top:4px;">
            计划 {{ fmt(p.plan_amount) }} 元 · 已收 {{ fmt(p.paid_amount) }} 元 · 剩 {{ fmt(p.unpaid) }} 元
          </div>
          <div class="m-tags">
            <el-tag size="small" effect="plain">计划日 {{ p.plan_date || '—' }}</el-tag>
            <el-tag v-if="p.overdue_days > 0" size="small" type="danger" effect="plain">逾期 {{ p.overdue_days }} 天</el-tag>
          </div>
        </div>
        <div class="m-fab">
          <el-button type="primary" circle @click="planVisible = true"><el-icon><Plus /></el-icon></el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane label="到账记录" name="record">
        <div v-if="records.length === 0 && !loading" class="m-empty">暂无到账记录</div>
        <div v-for="r in records" :key="r.id" class="m-card">
          <div class="m-row">
            <span class="m-name">{{ fmt(r.amount) }} 元</span>
            <el-tag size="small" effect="plain">{{ r.method }}</el-tag>
          </div>
          <div class="m-sub">{{ r.phase }} · 经办 {{ r.handler_name }}</div>
          <div class="m-sub" style="margin-top:4px;color:#a9aeb5;">{{ r.received_at }} · {{ r.reference || '' }}</div>
        </div>
        <div class="m-fab">
          <el-button type="primary" circle @click="recVisible = true"><el-icon><Plus /></el-icon></el-button>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 新建计划 -->
    <el-dialog v-model="planVisible" title="新建回款计划" class="m-form">
      <el-form :model="planForm" label-width="84px">
        <el-form-item label="合同">
          <el-select v-model="planForm.contract_id" filterable remote :remote-method="searchContract" placeholder="搜索合同(需已通过)" style="width:100%">
            <el-option v-for="o in contractOptions" :key="o.id" :label="o.title" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="期次"><el-input v-model="planForm.phase" placeholder="如：首付款" /></el-form-item>
        <el-form-item label="计划日"><el-date-picker v-model="planForm.plan_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="计划金额"><el-input v-model.number="planForm.plan_amount" type="number" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="planForm.note" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="planVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="savePlan">保存</el-button>
      </template>
    </el-dialog>

    <!-- 登记到账 -->
    <el-dialog v-model="recVisible" title="登记到账" class="m-form">
      <el-form :model="recForm" label-width="84px">
        <el-form-item label="回款计划">
          <el-select v-model="recForm.plan_id" placeholder="选择计划" style="width:100%">
            <el-option v-for="p in plans" :key="p.id" :label="(p.phase||p.plan_no)+' ('+fmt(p.unpaid)+'元待收)'" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="到账金额"><el-input v-model.number="recForm.amount" type="number" /></el-form-item>
        <el-form-item label="到账日"><el-date-picker v-model="recForm.received_at" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="收款方式">
          <el-select v-model="recForm.method" style="width:100%">
            <el-option v-for="m in ['银行转账','现金','支票','其他']" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="凭证号"><el-input v-model="recForm.reference" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="recVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveRecord">登记</el-button>
      </template>
    </el-dialog>
    </template>
</div>
</template>

<script setup>
import PropertyFinancePanel from '../components/PropertyFinancePanel.vue'
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../api'
const financeReadonly = ref(true)

const route = useRoute()

const tab = ref('plan')
const plans = ref([])
const records = ref([])
const loading = ref(false)
const saving = ref(false)
const contractOptions = ref([])

const planVisible = ref(false)
const planForm = ref(blankPlan())
const recVisible = ref(false)
const recForm = ref(blankRec())

function blankPlan() { return { contract_id: null, phase: '', plan_date: '', plan_amount: 0, note: '' } }
function blankRec() { return { plan_id: null, amount: 0, received_at: '', method: '银行转账', reference: '' } }
function fmt(n) { return (Number(n) || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 }) }
function statusTag(s) { return { 未回款: 'info', 部分回款: 'warning', 已回款: 'success', 逾期: 'danger' }[s] || 'info' }

async function reload() {
  loading.value = true
  try {
    const [p, r] = await Promise.all([
      request.get('/crm/payments/plans'),
      request.get('/crm/payments/records')
    ])
    const customerId = Number(route.query.customerId || 0)
    plans.value = customerId ? (p || []).filter(x => Number(x.customer_id) === customerId) : (p || [])
    records.value = customerId ? (r || []).filter(x => Number(x.customer_id) === customerId) : (r || [])
  } finally { loading.value = false }
}
async function searchContract(q) {
  try { const res = await request.get('/crm/contracts', { params: { search: q } }); contractOptions.value = res || [] } catch (e) {}
}
async function savePlan() {
  if (!planForm.value.contract_id) return ElMessage.warning('请选择合同')
  saving.value = true
  try { await request.post('/crm/payments/plans', planForm.value); ElMessage.success('已创建'); planVisible.value = false; planForm.value = blankPlan(); await reload() }
  finally { saving.value = false }
}
async function saveRecord() {
  if (!recForm.value.plan_id) return ElMessage.warning('请选择回款计划')
  if (!recForm.value.amount || recForm.value.amount <= 0) return ElMessage.warning('请填写到账金额')
  saving.value = true
  try { await request.post('/crm/payments/records', recForm.value); ElMessage.success('已登记'); recVisible.value = false; recForm.value = blankRec(); await reload() }
  finally { saving.value = false }
}

onMounted(reload)
</script>
