<template>
  <div>
    <div class="m-page-actions">
      <el-button type="primary" size="small" @click="openForm()"><el-icon><Plus /></el-icon>新增客户</el-button>
    </div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索客户名称/行业" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div class="m-toolbar customer-tools">
      <el-upload :show-file-list="false" accept=".xlsx" :before-upload="doImport" style="display:inline-block">
        <el-button size="small"><el-icon><Upload /></el-icon>导入</el-button>
      </el-upload>
      <el-button size="small" @click="downloadTemplate"><el-icon><Download /></el-icon>模板</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">暂无客户</div>

    <div v-for="c in list" :key="c.id" class="m-card customer-card" @click="openDetail(c)">
      <div class="m-row">
        <div class="m-customer-title">
          <span class="m-customer-avatar">{{ (c.name || '?')[0] }}</span>
          <div><span class="m-name">{{ c.name }}</span><small>{{ c.customer_no }}</small></div>
        </div>
        <el-tag size="small" :type="typeTag(c.type)">{{ typeText(c.type) }}</el-tag>
      </div>
      <div class="m-customer-meta">
        <div><span>负责人</span><strong>{{ c.owner_name || '待分配' }}</strong></div>
        <div><span>联系人</span><strong>{{ c.contact || '未填写' }}</strong></div>
        <div><span>当前阶段</span><strong>{{ c.follow_status || '初访' }}</strong></div>
        <div><span>回流状态</span><strong>{{ c.recall_status || '正常' }}</strong></div>
      </div>
      <div class="m-card-note">{{ c.latest_follow || '暂无跟进摘要，点击客户开始记录。' }}</div>
      <div class="m-card-actions">
        <a v-if="c.phone" :href="'tel:' + c.phone" @click.stop><el-icon><Phone /></el-icon><span>拨号</span></a>
        <button type="button" @click.stop="quickAction(c, 'followup')"><el-icon><ChatLineSquare /></el-icon><span>跟进</span></button>
        <button type="button" @click.stop="quickAction(c, 'visit')"><el-icon><LocationFilled /></el-icon><span>拜访</span></button>
        <button type="button" @click.stop="openDetail(c)"><el-icon><ArrowRight /></el-icon><span>详情</span></button>
      </div>
    </div>

    <div v-if="hasMore" style="text-align:center;margin:10px 0 4px;">
      <el-button text @click="loadMore">加载更多</el-button>
    </div>

    <el-backtop target=".m-body" :visibility-height="200" />

    <el-dialog v-model="formVisible" :title="editing ? '编辑客户' : '新增客户'" class="m-form">
      <el-form :model="form" label-width="84px">
        <div v-if="!editing" class="m-ocr-row">
          <input ref="cardInput" class="m-hidden-input" type="file" accept="image/*" capture="environment" @change="recognizeCard" />
          <el-button :loading="ocrLoading" @click="cardInput?.click()"><el-icon><Camera /></el-icon>拍摄名片自动填写</el-button>
        </div>
        <el-form-item label="客户名称" required><el-input v-model="form.name" placeholder="必填" /></el-form-item>
        <el-form-item label="客户类型">
          <el-select v-model="form.type" style="width:100%">
            <el-option label="A 重点客户" value="A" />
            <el-option label="B 意向客户" value="B" />
            <el-option label="C 待确认" value="C" />
          </el-select>
        </el-form-item>
        <el-form-item label="跟进状态">
          <el-select v-model="form.follow_status" style="width:100%">
            <el-option v-for="s in ['初访','面谈','方案','成交']" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户来源">
          <el-select v-model="form.source" placeholder="可选" clearable style="width:100%">
            <el-option v-for="s in sources" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="所属行业"><el-input v-model="form.industry" placeholder="如：汽车内饰" /></el-form-item>
        <el-form-item label="公司法人"><el-input v-model="form.legal_representative" placeholder="法人姓名（选填）" /></el-form-item>
        <el-form-item label="统一社会信用代码"><el-input v-model="form.credit_code" maxlength="18" style="text-transform:uppercase" placeholder="18位代码（选填）" /></el-form-item>
        <el-form-item label="面积(㎡)"><el-input v-model.number="form.area" type="number" /></el-form-item>
        <el-form-item label="最新跟进"><el-input v-model="form.latest_follow" type="textarea" :rows="2" placeholder="备注" /></el-form-item>
        <div class="m-section-title">主要联系人</div>
        <el-form-item label="联系人" required><el-input v-model="form.primary_contact.name" placeholder="姓名" /></el-form-item>
        <el-form-item label="职务"><el-input v-model="form.primary_contact.title" placeholder="如：采购经理" /></el-form-item>
        <el-form-item label="手机号" required><el-input v-model="form.primary_contact.mobile" maxlength="11" inputmode="tel" /></el-form-item>
        <el-form-item label="固定电话"><el-input v-model="form.primary_contact.phone" inputmode="tel" /></el-form-item>
        <el-form-item label="邮箱"><el-input v-model="form.primary_contact.email" inputmode="email" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-dialog v-model="detailVisible" title="客户详情" class="m-form">
      <template v-if="detail">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="编号">{{ detail.customer_no }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ detail.name }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ typeText(detail.type) }}</el-descriptions-item>
          <el-descriptions-item label="行业">{{ detail.industry || '—' }}</el-descriptions-item>
          <el-descriptions-item label="公司法人">{{ detail.legal_representative || '—' }}</el-descriptions-item>
          <el-descriptions-item label="统一社会信用代码">{{ detail.credit_code || '—' }}</el-descriptions-item>
          <el-descriptions-item label="负责人">{{ detail.owner_name }} / {{ detail.dept_name }}</el-descriptions-item>
          <el-descriptions-item label="最新跟进">{{ detail.latest_follow }}</el-descriptions-item>
        </el-descriptions>
        <div class="m-section-title" style="margin:14px 0 6px;">联系人 ({{ detail.contacts.length }})</div>
        <div v-for="ct in detail.contacts" :key="ct.id" class="m-contact">
          <div class="m-contact-main">
            <span class="m-cname">{{ ct.name }}{{ ct.title ? '（' + ct.title + '）' : '' }}</span>
            <span class="m-cmobile">{{ ct.mobile || (ct.phone || '—') }}</span>
          </div>
          <div class="m-contact-actions">
            <a v-if="ct.mobile" :href="'tel:' + ct.mobile" class="m-dial">
              <el-button size="small" type="primary" plain><el-icon><Phone /></el-icon>拨号</el-button>
            </a>
            <el-button v-if="ct.mobile" size="small" @click="copyText(ct.mobile)"><el-icon><CopyDocument /></el-icon>复制</el-button>
          </div>
        </div>
        <div class="m-section-title" style="margin:14px 0 6px;">合同 ({{ detail.contracts.length }})</div>
        <div v-for="ct in detail.contracts" :key="ct.id" class="m-sub">· {{ ct.title }} {{ ct.amount }}元 [{{ ct.approval_status }}]</div>
        <div class="m-section-title" style="margin:14px 0 8px;">快捷操作</div>
        <div class="m-quick-actions">
          <el-button type="primary" plain @click="goAction('followup')"><el-icon><ChatLineSquare /></el-icon>写跟进</el-button>
          <el-button type="success" plain @click="goAction('visit')"><el-icon><LocationFilled /></el-icon>拜访签到</el-button>
          <el-button type="warning" plain @click="goAction('contract')"><el-icon><Document /></el-icon>创建合同</el-button>
          <el-button plain @click="goAction('payment')"><el-icon><Money /></el-icon>查看回款</el-button>
        </div>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button @click="toPool(detail.id)">放入公海</el-button>
        <el-button type="primary" @click="openForm(detail)">编辑</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'

const router = useRouter()
const route = useRoute()

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制：' + text)
  } catch {
    const ta = document.createElement('textarea')
    ta.value = text
    document.body.appendChild(ta)
    ta.select()
    try { document.execCommand('copy'); ElMessage.success('已复制：' + text) } catch { ElMessage.error('复制失败，请手动复制') }
    document.body.removeChild(ta)
  }
}

async function doImport(file) {
  const fd = new FormData()
  fd.append('file', file)
  try {
    const res = await request.post('/crm/customers/import', fd)
    ElMessage.success(`导入完成：新增 ${res.added} 条，跳过 ${res.skipped} 条`)
    await reload()
  } catch (e) {}
  return false
}

async function downloadTemplate() {
  try {
    const res = await request.get('/crm/customers/import-template', { responseType: 'blob' })
    const url = URL.createObjectURL(res)
    const a = document.createElement('a')
    a.href = url
    a.download = '客户导入模板.xlsx'
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {}
}

const kw = ref('')
const list = ref([])
const page = ref(1)
const hasMore = ref(false)
const loading = ref(false)

const formVisible = ref(false)
const editing = ref(false)
const saving = ref(false)
const form = ref(blank())
const cardInput = ref(null)
const ocrLoading = ref(false)

const detailVisible = ref(false)
const detail = ref(null)

const sources = ['独立开发', '中介渠道介绍', '展会获客', '线上咨询']

function blank() {
  return {
    id: null, name: '', type: 'B', follow_status: '初访', source: '', industry: '', legal_representative: '', credit_code: '', area: 0,
    latest_follow: '',
    primary_contact: { name: '', title: '', mobile: '', phone: '', email: '' }
  }
}
function typeText(t) { return { A: '重点客户', B: '意向客户', C: '待确认' }[t] || t }
function typeTag(t) { return { A: 'danger', B: 'warning', C: 'info' }[t] || 'info' }

async function reload() {
  page.value = 1
  list.value = []
  await fetchList()
}

async function checkCustomerName(name, excludeId = null) {
  const cleaned = (name || '').trim()
  if (!cleaned) return false
  const result = await request.get('/crm/customers/name-check', {
    params: { name: cleaned, exclude_id: excludeId || undefined }
  })
  return Boolean(result.exists)
}

async function fetchList() {
  loading.value = true
  try {
    const res = await request.get('/crm/customers', { params: { pool: 0, search: kw.value, page: page.value, size: 20 } })
    const arr = res?.list || []
    if (page.value === 1) list.value = arr; else list.value.push(...arr)
    hasMore.value = list.value.length < (res?.total || 0)
  } finally { loading.value = false }
}
function loadMore() { page.value++; fetchList() }

async function openDetail(c) {
  try {
    const res = await request.get('/crm/customers/' + c.id)
    detail.value = res
    detailVisible.value = true
  } catch (e) {}
}

function openForm(c) {
  if (c) {
    editing.value = true
    const primary = (c.contacts || []).find(x => x.is_primary === 1) || (c.contacts || [])[0] || {}
    form.value = {
      ...blank(), ...c, area: c.area || 0,
      next_follow_at: null,
      primary_contact: {
        name: primary.name || '', title: primary.title || '', mobile: primary.mobile || '',
        phone: primary.phone || '', email: primary.email || ''
      }
    }
  } else {
    editing.value = false
    form.value = blank()
  }
  formVisible.value = true
}

async function recognizeCard(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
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
}

function goAction(path) {
  const customer = detail.value
  if (!customer) return
  detailVisible.value = false
  router.push({ path: '/m/' + path, query: { customerId: customer.id, customerName: customer.name } })
}

function quickAction(customer, path) {
  router.push({ path: '/m/' + path, query: { customerId: customer.id, customerName: customer.name } })
}

async function save() {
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
    if (editing.value) {
      await request.put('/crm/customers/' + form.value.id, form.value)
      ElMessage.success('已保存')
    } else {
      await request.post('/crm/customers', form.value)
      ElMessage.success('已新增')
    }
    formVisible.value = false
    await reload()
  } finally { saving.value = false }
}

async function toPool(id) {
  await ElMessageBox.confirm('确定将该客户放入公海？', '提示', { type: 'warning' })
  await request.post('/crm/customers/' + id + '/to-pool')
  ElMessage.success('已放入公海')
  detailVisible.value = false
  await reload()
}

onMounted(async () => {
  await reload()
  if (route.query.add === '1') openForm()
})

watch(
  () => route.query.t,
  () => {
    if (route.query.add === '1') openForm()
  },
)
</script>

<style scoped>
.m-ocr-row { display:flex; justify-content:flex-end; margin-bottom:12px; }
.m-hidden-input { display:none; }
.m-quick-actions { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
.m-quick-actions .el-button { margin:0; width:100%; }
.customer-tools { justify-content:flex-start; }
.customer-card { padding:14px; }
.m-customer-title { min-width:0; display:flex; align-items:center; gap:10px; }
.m-customer-title > div { min-width:0; display:flex; flex-direction:column; }
.m-customer-title small { margin-top:2px; color:#9aa5b5; font-size:10px; }
.m-customer-avatar { width:34px; height:34px; border-radius:8px; background:var(--tr-primary-light); color:var(--tr-primary); display:flex; align-items:center; justify-content:center; font-weight:750; flex-shrink:0; }
.m-customer-meta { display:grid; grid-template-columns:1fr 1fr; gap:10px 14px; padding:13px 0 11px; margin-top:12px; border-top:1px solid var(--tr-border); border-bottom:1px solid var(--tr-border); }
.m-customer-meta div { min-width:0; display:flex; flex-direction:column; gap:3px; }.m-customer-meta span { color:var(--tr-text-muted); font-size:10px; }.m-customer-meta strong { color:var(--tr-text); font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.m-card-note { padding:10px 0; color:var(--tr-text-secondary); font-size:11px; line-height:1.55; }
.m-card-actions { display:grid; grid-template-columns:repeat(4,1fr); border-top:1px solid var(--tr-border); padding-top:10px; }
.m-card-actions a,.m-card-actions button { min-width:0; padding:3px 0; border:0; background:transparent; color:#8f9ab0; font:inherit; display:flex; flex-direction:column; align-items:center; gap:4px; font-size:10px; text-decoration:none; }
.m-card-actions .el-icon { color:#8f9cff; font-size:17px; }
</style>
