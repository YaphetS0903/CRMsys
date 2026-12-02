<template>
  <div class="customer-page">
    <div class="customer-hero">
      <div>
        <div class="eyebrow">CUSTOMER HUB</div>
        <h2>客户资产</h2>
        <p>把客户、联系人和下一步动作放在同一个工作视图里。</p>
      </div>
      <div class="hero-metrics">
        <div><strong>{{ total }}</strong><span>客户总数</span></div>
        <div><strong>{{ hotCount }}</strong><span>本页重点客户</span></div>
      </div>
    </div>

    <div class="customer-toolbar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索客户名称/行业" clearable prefix-icon="Search" @keyup.enter="loadData" @clear="loadData" />
        </el-col>
        <el-col :span="18">
          <div class="page-actions">
            <el-button type="primary" @click="openForm()"><el-icon><Plus /></el-icon> 新增客户</el-button>
            <el-button @click="openNameCheck"><el-icon><CopyDocument /></el-icon> 查重</el-button>
            <el-button @click="doExport"><el-icon><Download /></el-icon> 导出</el-button>
            <el-upload :show-file-list="false" accept=".xlsx" :before-upload="doImport" style="display: inline-block">
              <el-button><el-icon><Upload /></el-icon> 导入</el-button>
            </el-upload>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 列表 -->
    <div class="customer-table-shell">
      <el-table :data="list" stripe v-loading="loading" @row-click="openDetail" style="cursor: pointer">
        <el-table-column v-if="!compactTable" prop="customer_no" label="编号" width="90" />
        <el-table-column prop="name" label="客户名称" :min-width="compactTable ? 130 : 180" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="customer-name-cell">
              <div class="customer-avatar">{{ (row.name || '?')[0] }}</div>
              <div><strong>{{ row.name }}</strong><span>{{ row.customer_no }}</span></div>
            </div>
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="type" label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="typeTag(row.type)" size="small" effect="light">{{ typeLabel(row.type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="follow_status" label="跟进状态" :width="compactTable ? 76 : 90">
          <template #default="{ row }">
            <span :class="'status-dot status-' + row.follow_status"></span>{{ row.follow_status }}
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="source" label="来源" width="100" />
        <el-table-column v-if="!compactTable" prop="industry" label="行业" width="100" />
        <el-table-column v-if="!compactTable" prop="area" label="面积(m²)" width="90" align="right" />
        <el-table-column prop="owner_name" label="负责人" :width="compactTable ? 72 : 80" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="dept_name" label="部门" width="80" />
        <el-table-column prop="contact" label="联系人" :width="compactTable ? 72 : 80" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="phone" label="电话" width="120" />
        <el-table-column v-if="!compactTable" prop="latest_follow" label="最新跟进" min-width="160" show-overflow-tooltip />
        <el-table-column prop="recall_status" label="回流" :width="compactTable ? 94 : 110">
          <template #default="{ row }">
            <el-tag v-if="row.recall_status === '已超时'" type="danger" size="small" effect="light">已超时 {{ row.recall_days_left !== null ? '(' + row.recall_days_left + '天)' : '' }}</el-tag>
            <el-tag v-else-if="row.recall_status === '即将超时'" type="warning" size="small" effect="light">即将超时 (剩{{ row.recall_days_left }}天)</el-tag>
            <el-tag v-else-if="row.recall_status === '正常'" type="success" size="small" effect="light">正常 (剩{{ row.recall_days_left }}天)</el-tag>
            <el-tag v-else size="small" effect="light">{{ row.recall_status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="create_time" label="创建时间" width="140" />
        <el-table-column label="操作" :width="compactTable ? (store.isAdmin ? 178 : 142) : (store.isAdmin ? 258 : 218)">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click.stop="goFollowup(row)">跟进</el-button>
            <el-button type="primary" link size="small" @click.stop="openForm(row)">编辑</el-button>
            <el-button v-if="store.isAdmin" type="success" link size="small" @click.stop="openAssign(row)">分配</el-button>
            <el-button type="warning" link size="small" @click.stop="toPool(row)">公海</el-button>
            <el-button type="danger" link size="small" @click.stop="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total > 0" layout="total, sizes, prev, pager, next" :total="total" :page-sizes="[20, 50, 100]"
        :page-size="size" v-model:current-page="page" @current-change="loadData" @size-change="loadData"
        style="margin-top: 16px; justify-content: flex-end" />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑客户' : '新增客户'" width="620px" destroy-on-close>
      <el-form :model="form" label-width="90px" class="dialog-form">
        <div v-if="!form.id" style="display:flex;justify-content:flex-end;margin-bottom:12px;">
          <el-upload :show-file-list="false" accept="image/*" :before-upload="recognizeCard">
            <el-button :loading="ocrLoading"><el-icon><Camera /></el-icon>上传名片自动填写</el-button>
          </el-upload>
        </div>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="客户名称" required>
              <el-input v-model="form.name" placeholder="请输入客户名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="客户类型">
              <el-select v-model="form.type" style="width: 100%">
                <el-option label="A-重点客户" value="A" />
                <el-option label="B-意向客户" value="B" />
                <el-option label="C-待确认" value="C" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="跟进状态">
              <el-select v-model="form.follow_status" style="width: 100%">
                <el-option v-for="s in ['初访','面谈','方案','成交']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="客户来源">
              <el-select v-model="form.source" clearable style="width: 100%">
                <el-option v-for="s in ['独立开发','中介渠道介绍','展会获客','线上咨询']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="所属行业">
              <el-input v-model="form.industry" placeholder="请输入行业" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="面积(m²)">
              <el-input-number v-model="form.area" :min="0" :precision="2" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="公司法人">
              <el-input v-model="form.legal_representative" placeholder="法人姓名（选填）" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="统一社会信用代码">
              <el-input v-model="form.credit_code" maxlength="18" style="text-transform:uppercase" placeholder="18位代码（选填）" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="最新跟进">
          <el-input v-model="form.latest_follow" type="textarea" :rows="2" placeholder="跟进内容" />
        </el-form-item>
        <el-divider content-position="left">主要联系人</el-divider>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="联系人" required><el-input v-model="form.primary_contact.name" placeholder="姓名" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="职务"><el-input v-model="form.primary_contact.title" placeholder="如：采购经理" /></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="手机号" required><el-input v-model="form.primary_contact.mobile" maxlength="11" inputmode="tel" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="固定电话"><el-input v-model="form.primary_contact.phone" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="邮箱"><el-input v-model="form.primary_contact.email" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="assignVisible" title="重新分配客户" width="440px" destroy-on-close>
      <el-alert type="info" :closable="false" show-icon>
        <template #title>客户「{{ assignTarget.name }}」将转交给新的负责人。</template>
      </el-alert>
      <el-form label-width="88px" style="margin-top:18px">
        <el-form-item label="接收人员" required>
          <el-select v-model="assignUserId" filterable placeholder="请选择启用中的人员" style="width:100%">
            <el-option v-for="user in activeUsers" :key="user.id" :value="user.id" :label="`${user.display_name}（${user.dept_name || '未分配部门'}）`" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="assignVisible = false">取消</el-button>
        <el-button type="primary" :loading="assigning" @click="submitAssign">确认分配</el-button>
      </template>
    </el-dialog>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="'客户详情 - ' + (detail.name || '')" size="640px" destroy-on-close>
      <el-descriptions :column="2" border size="small" style="margin-bottom: 20px">
        <el-descriptions-item label="编号">{{ detail.customer_no }}</el-descriptions-item>
        <el-descriptions-item label="名称">{{ detail.name }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ typeLabel(detail.type) }}</el-descriptions-item>
        <el-descriptions-item label="跟进状态">{{ detail.follow_status }}</el-descriptions-item>
        <el-descriptions-item label="来源">{{ detail.source }}</el-descriptions-item>
        <el-descriptions-item label="行业">{{ detail.industry }}</el-descriptions-item>
        <el-descriptions-item label="公司法人">{{ detail.legal_representative || '—' }}</el-descriptions-item>
        <el-descriptions-item label="统一社会信用代码">{{ detail.credit_code || '—' }}</el-descriptions-item>
        <el-descriptions-item label="面积">{{ detail.area }} m²</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ detail.owner_name }}</el-descriptions-item>
        <el-descriptions-item label="部门">{{ detail.dept_name }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ detail.create_time }}</el-descriptions-item>
        <el-descriptions-item label="回流状态">
          <el-tag v-if="detail.recall_status === '已超时'" type="danger" size="small">已超时</el-tag>
          <el-tag v-else-if="detail.recall_status === '即将超时'" type="warning" size="small">即将超时 (剩{{ detail.recall_days_left }}天)</el-tag>
          <el-tag v-else-if="detail.recall_status === '正常'" type="success" size="small">正常 (剩{{ detail.recall_days_left }}天)</el-tag>
          <el-tag v-else size="small">{{ detail.recall_status }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="最新跟进" :span="2">{{ detail.latest_follow }}</el-descriptions-item>
      </el-descriptions>

      <el-tabs class="detail-tabs">
        <el-tab-pane label="联系人">
          <el-table :data="detail.contacts || []" size="small" stripe>
            <el-table-column prop="name" label="姓名" width="80" />
            <el-table-column prop="title" label="职位" width="80" />
            <el-table-column prop="mobile" label="手机" width="120" />
            <el-table-column prop="email" label="邮箱" min-width="140" />
            <el-table-column label="主要" width="50" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_primary" type="success" size="small" effect="light">是</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="合同">
          <el-table :data="detail.contracts || []" size="small" stripe>
            <el-table-column prop="contract_no" label="编号" width="90" />
            <el-table-column prop="title" label="标题" min-width="120" />
            <el-table-column prop="amount" label="金额" width="100" align="right" />
            <el-table-column prop="approval_status" label="审批" width="80" />
            <el-table-column prop="status" label="状态" width="80" />
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="回款">
          <el-table :data="detail.payments || []" size="small" stripe>
            <el-table-column prop="phase" label="期次" width="80" />
            <el-table-column prop="plan_amount" label="计划金额" width="100" align="right" />
            <el-table-column prop="paid_amount" label="已回款" width="100" align="right" />
            <el-table-column prop="status" label="状态" width="80" />
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="跟进">
          <el-table :data="detail.followups || []" size="small" stripe>
            <el-table-column prop="type" label="类型" width="70" />
            <el-table-column prop="content" label="内容" min-width="200" />
            <el-table-column prop="follow_time" label="时间" width="140" />
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-drawer>

    <el-dialog v-model="nameCheckVisible" title="客户名称查重" width="440px" destroy-on-close>
      <p class="name-check-hint">输入客户公司名称，系统将检查是否已被其他人员录入。</p>
      <el-input
        v-model="nameCheckName"
        placeholder="请输入客户公司名称"
        clearable
        @keyup.enter="runNameCheck"
      />
      <el-alert
        v-if="nameCheckResult"
        :title="nameCheckResult.exists ? '全系统已有该公司记录，可能由其他人员或您本人录入，请勿重复新增。' : '全系统暂未发现该公司名称，可以继续新增。'"
        :type="nameCheckResult.exists ? 'warning' : 'success'"
        :closable="false"
        show-icon
        style="margin-top: 16px"
      />
      <template #footer>
        <el-button @click="nameCheckVisible = false">关闭</el-button>
        <el-button type="primary" :loading="nameChecking" @click="runNameCheck">查重</el-button>
      </template>
    </el-dialog>

  </div>
</template>

<script setup>
import { onMounted, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'
import { useCompactTable } from '../composables/useCompactTable'

const store = useUserStore()
const router = useRouter()
const { compactTable } = useCompactTable()
const list = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const search = ref('')
const loading = ref(false)

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})
const ocrLoading = ref(false)

const detailVisible = ref(false)
const detail = ref({})

const nameCheckVisible = ref(false)
const nameCheckName = ref('')
const nameCheckResult = ref(null)
const nameChecking = ref(false)
const hotCount = computed(() => list.value.filter(item => item.type === 'A').length)
const assignVisible = ref(false)
const assigning = ref(false)
const assignTarget = ref({})
const assignUserId = ref(null)
const users = ref([])
const activeUsers = computed(() => users.value.filter(user => user.status === 1))

function typeLabel(t) { return { A: '重点', B: '意向', C: '待确认' }[t] || t }
function typeTag(t) { return { A: 'danger', B: 'warning', C: 'info' }[t] || '' }

async function loadData() {
  loading.value = true
  try {
    const res = await request.get('/crm/customers', { params: { pool: 0, search: search.value, page: page.value, size: size.value } })
    list.value = res.list || []
    total.value = res.total || 0
  } finally { loading.value = false }
}

async function checkCustomerName(name, excludeId = null) {
  const cleaned = (name || '').trim()
  if (!cleaned) return false
  const result = await request.get('/crm/customers/name-check', {
    params: { name: cleaned, exclude_id: excludeId || undefined }
  })
  return Boolean(result.exists)
}

function openNameCheck() {
  nameCheckName.value = ''
  nameCheckResult.value = null
  nameCheckVisible.value = true
}

async function runNameCheck() {
  const cleaned = nameCheckName.value.trim()
  if (!cleaned) {
    return ElMessage.warning('请输入客户公司名称')
  }
  nameChecking.value = true
  try {
    const result = await request.get('/crm/customers/name-check', { params: { name: cleaned } })
    nameCheckResult.value = { exists: Boolean(result.exists) }
  } finally { nameChecking.value = false }
}

function blankForm() {
  return {
    name: '', type: 'B', follow_status: '初访', source: '', industry: '', legal_representative: '', credit_code: '', area: 0,
    latest_follow: '',
    primary_contact: { name: '', title: '', mobile: '', phone: '', email: '' }
  }
}

async function openForm(row) {
  if (row) {
    const data = await request.get(`/crm/customers/${row.id}`)
    const primary = (data.contacts || []).find(x => x.is_primary === 1) || (data.contacts || [])[0] || {}
    form.value = {
      ...blankForm(), ...data,
      next_follow_at: null,
      primary_contact: {
        name: primary.name || '', title: primary.title || '', mobile: primary.mobile || '',
        phone: primary.phone || '', email: primary.email || ''
      }
    }
  } else { form.value = blankForm() }
  formVisible.value = true
}

async function recognizeCard(file) {
  const fd = new FormData()
  fd.append('file', file)
  ocrLoading.value = true
  try {
    const data = await request.post('/crm/customers/business-card-ocr', fd)
    form.value.name = data.customer_name || form.value.name
    form.value.primary_contact = {
      name: data.contact_name || form.value.primary_contact.name,
      title: data.title || form.value.primary_contact.title,
      mobile: data.mobile || form.value.primary_contact.mobile,
      phone: data.phone || form.value.primary_contact.phone,
      email: data.email || form.value.primary_contact.email,
    }
    ElMessage.success('名片已识别，请核对后保存')
  } finally { ocrLoading.value = false }
  return false
}

async function saveForm() {
  const contact = form.value.primary_contact || {}
  const missing = []
  if (!form.value.name?.trim()) missing.push('客户名称')
  if (!contact.name?.trim()) missing.push('主要联系人')
  if (!contact.mobile?.trim()) missing.push('手机号')
  if (missing.length) {
    return ElMessageBox.alert(`请填写：${missing.join('、')}`, '请完善必填信息', { type: 'warning', confirmButtonText: '我知道了' })
  }
  if (!/^1[3-9]\d{9}$/.test(contact.mobile.trim())) {
    return ElMessageBox.alert('主要联系人手机号必须为 11 位中国大陆手机号。', '手机号格式不正确', { type: 'warning', confirmButtonText: '我知道了' })
  }
  form.value.credit_code = (form.value.credit_code || '').trim().toUpperCase()
  if (form.value.credit_code && !/^[0-9A-Z]{18}$/.test(form.value.credit_code)) {
    return ElMessageBox.alert('统一社会信用代码应为 18 位数字或大写字母。', '信用代码格式不正确', { type: 'warning', confirmButtonText: '我知道了' })
  }
  if (form.value.follow_status !== '成交' && await checkCustomerName(form.value.name, form.value.id)) {
    return ElMessageBox.alert(
      `系统中已存在名称为「${form.value.name.trim()}」的客户，请勿重复保存。`,
      '发现重复客户',
      { type: 'warning', confirmButtonText: '我知道了' }
    )
  }
  saving.value = true
  try {
    if (form.value.id) { await request.put(`/crm/customers/${form.value.id}`, form.value); ElMessage.success('编辑成功') }
    else { await request.post('/crm/customers', form.value); ElMessage.success('新增成功') }
    formVisible.value = false; loadData()
  } finally { saving.value = false }
}

async function doDelete(row) {
  await ElMessageBox.confirm(`确定删除客户「${row.name}」？相关联系人、跟进、合同、回款将一并删除。`, '删除确认', { type: 'warning' })
  await request.delete(`/crm/customers/${row.id}`); ElMessage.success('删除成功'); loadData()
}

async function toPool(row) {
  await ElMessageBox.confirm(`确定将客户「${row.name}」放入公海？`, '放入公海', { type: 'warning' })
  await request.post(`/crm/customers/${row.id}/to-pool`); ElMessage.success('已放入公海'); loadData()
}

function goFollowup(row) {
  router.push({ path: '/followup', query: { customerId: row.id, customerName: row.name } })
}

async function loadUsers() {
  if (store.isAdmin) users.value = await request.get('/system/users')
}

function openAssign(row) {
  assignTarget.value = row
  assignUserId.value = row.owner_id || null
  assignVisible.value = true
}

async function submitAssign() {
  if (!assignUserId.value) {
    return ElMessageBox.alert('请选择接收人员。', '请完善必填信息', { type: 'warning', confirmButtonText: '我知道了' })
  }
  await ElMessageBox.confirm(`确定将客户「${assignTarget.value.name}」分配给新负责人？联系人、合同和回款计划也会同步转交。`, '确认重新分配', { type: 'warning' })
  assigning.value = true
  try {
    await request.post(`/crm/customers/${assignTarget.value.id}/assign`, { user_id: assignUserId.value })
    ElMessage.success('客户已重新分配')
    assignVisible.value = false
    loadData()
  } finally { assigning.value = false }
}

async function openDetail(row) {
  detail.value = await request.get(`/crm/customers/${row.id}`)
  detailVisible.value = true
}

async function doExport() {
  const res = await request.get('/crm/customers/export', { responseType: 'blob' })
  const url = URL.createObjectURL(res); const a = document.createElement('a')
  a.href = url; a.download = 'customers.xlsx'; a.click(); URL.revokeObjectURL(url)
}

async function doImport(file) {
  const fd = new FormData(); fd.append('file', file)
  const res = await request.post('/crm/customers/import', fd)
  ElMessage.success(`导入完成：新增 ${res.added} 条，跳过 ${res.skipped} 条`); loadData(); return false
}

onMounted(() => { loadData(); loadUsers() })
</script>

<style scoped>
.customer-page { max-width: 1540px; margin: 0 auto; }
.customer-hero { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.eyebrow { color:#3157d5; font-size:10px; font-weight:750; letter-spacing:1.5px; }
.customer-hero h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }.customer-hero p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.hero-metrics { display:flex; gap:24px; padding:7px 0; }.hero-metrics div { display:flex; flex-direction:column; align-items:flex-end; }.hero-metrics strong { font-size:23px; color:var(--tr-text); }.hero-metrics span { margin-top:3px; color:var(--tr-text-muted); font-size:11px; }
.customer-toolbar { padding:14px 16px; margin-bottom:12px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.customer-table-shell { padding:0 16px 16px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); overflow:hidden; backdrop-filter:blur(16px); }
.customer-name-cell { display:flex; align-items:center; gap:10px; }.customer-name-cell strong { display:block; color:#243047; font-size:13px; }.customer-name-cell span { display:block; color:#9aa5b5; font-size:10px; margin-top:2px; }
.customer-avatar { width:30px; height:30px; border-radius:5px; background:var(--tr-primary-light); color:var(--tr-primary); display:flex; align-items:center; justify-content:center; font-weight:700; flex-shrink:0; }
.name-check-hint { margin:0 0 14px; color:var(--tr-text-secondary); font-size:13px; line-height:1.6; }

/* 状态小圆点 */
.status-dot {
  display: inline-block;
  width: 7px; height: 7px;
  border-radius: 50%;
  margin-right: 6px;
  vertical-align: middle;
}
.status-初访 { background: #8c8c8c; }
.status-面谈 { background: #f0a85b; }
.status-方案 { background: #69b7ff; }
.status-成交 { background: #38c9bd; }

.detail-tabs :deep(.el-tabs__item) { font-size: 14px; }

@media (max-width: 768px) {
  .customer-hero { align-items:flex-start; flex-direction:column; margin-bottom:14px; }.customer-hero h2 { font-size:21px; }.customer-hero p { font-size:12px; }
  .hero-metrics { width:100%; justify-content:flex-start; gap:28px; }.hero-metrics div { align-items:flex-start; }.hero-metrics strong { font-size:20px; }
  .customer-toolbar { padding:10px; }.customer-table-shell { padding:0 8px 10px; overflow-x:auto; }
}
</style>
