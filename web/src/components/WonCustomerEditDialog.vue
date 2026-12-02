<template>
  <el-dialog v-model="visible" title="编辑成交客户" width="680px" top="5vh" class="won-edit-dialog" :close-on-click-modal="false" :close-on-press-escape="!saving" :show-close="!saving" :before-close="beforeClose" destroy-on-close>
    <div v-loading="loading" class="won-edit-body">
      <el-form v-if="form" :model="form" label-position="top" @submit.prevent="save">
        <div class="won-edit-grid">
          <el-form-item label="客户名称" required><el-input v-model="form.name" maxlength="128" /></el-form-item>
          <el-form-item label="客户类型">
            <el-select v-model="form.type">
              <el-option label="A-重点客户" value="A" />
              <el-option label="B-意向客户" value="B" />
              <el-option label="C-待确认" value="C" />
            </el-select>
          </el-form-item>
          <el-form-item label="客户来源">
            <el-select v-model="form.source" clearable>
              <el-option v-for="source in sources" :key="source" :label="source" :value="source" />
            </el-select>
          </el-form-item>
          <el-form-item label="所属行业"><el-input v-model="form.industry" maxlength="64" /></el-form-item>
          <el-form-item label="公司法人"><el-input v-model="form.legal_representative" maxlength="64" /></el-form-item>
          <el-form-item label="统一社会信用代码"><el-input v-model="form.credit_code" maxlength="18" /></el-form-item>
          <el-form-item label="面积(m²)"><el-input-number v-model="form.area" :min="0" :controls="false" /></el-form-item>
          <el-form-item label="跟进状态"><el-tag type="success">已成交</el-tag></el-form-item>
          <el-form-item label="最新跟进" class="won-edit-wide"><el-input v-model="form.latest_follow" type="textarea" :rows="2" /></el-form-item>
        </div>
        <h3 class="won-edit-contact-title">主要联系人</h3>
        <div class="won-edit-grid">
          <el-form-item label="联系人" required><el-input v-model="form.primary_contact.name" maxlength="64" /></el-form-item>
          <el-form-item label="职务"><el-input v-model="form.primary_contact.title" maxlength="64" /></el-form-item>
          <el-form-item label="手机号" required><el-input v-model="form.primary_contact.mobile" inputmode="tel" /></el-form-item>
          <el-form-item label="固定电话"><el-input v-model="form.primary_contact.phone" maxlength="32" inputmode="tel" /></el-form-item>
          <el-form-item label="邮箱" class="won-edit-wide"><el-input v-model="form.primary_contact.email" maxlength="128" inputmode="email" /></el-form-item>
        </div>
      </el-form>
    </div>
    <template #footer>
      <el-button :disabled="saving" @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" :disabled="loading || !form" @click="save">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'

const emit = defineEmits(['saved'])
const store = useUserStore()
const visible = ref(false)
const loading = ref(false)
const saving = ref(false)
const form = ref(null)
const customerId = ref(null)
const sources = ['独立开发', '中介渠道介绍', '展会获客', '线上咨询']

async function open(id) {
  if (loading.value || saving.value) return
  customerId.value = id
  form.value = null
  visible.value = true
  loading.value = true
  try {
    const data = await request.get(`/crm/customers/${id}`)
    if (!store.isAdmin && data.owner_id !== store.user?.id) {
      ElMessage.warning('你没有编辑该客户的权限')
      visible.value = false
      return
    }
    if (data.follow_status !== '成交') {
      ElMessage.warning('该客户的成交状态已变更，请刷新列表')
      visible.value = false
      return
    }
    const contacts = data.contacts || []
    const primary = contacts.find(contact => contact.is_primary === 1) || contacts[0] || {}
    form.value = {
      name: data.name || '', type: data.type || 'B', source: data.source || '',
      industry: data.industry || '', legal_representative: data.legal_representative || '',
      credit_code: data.credit_code || '', area: Number(data.area) || 0,
      follow_status: '成交', next_follow_at: null, latest_follow: data.latest_follow || '',
      primary_contact: {
        name: primary.name || '', title: primary.title || '', mobile: primary.mobile || '',
        phone: primary.phone || '', email: primary.email || ''
      }
    }
  } catch {
    visible.value = false
  } finally { loading.value = false }
}

function beforeClose(done) { if (!saving.value) done() }

async function save() {
  if (!form.value || loading.value || saving.value) return
  const data = form.value
  const missing = []
  if (!data.name.trim()) missing.push('客户名称')
  if (!data.primary_contact.name.trim()) missing.push('主要联系人')
  if (!data.primary_contact.mobile.trim()) missing.push('手机号')
  let message = missing.length ? `请填写：${missing.join('、')}` : ''
  if (!message && !/^1[3-9]\d{9}$/.test(data.primary_contact.mobile.trim())) message = '主要联系人手机号必须为 11 位中国大陆手机号。'
  const creditCode = data.credit_code.trim().toUpperCase()
  if (!message && creditCode && !/^[0-9A-Z]{18}$/.test(creditCode)) message = '统一社会信用代码应为 18 位数字或大写字母。'
  if (!message && (data.area === null || !Number.isFinite(data.area) || data.area < 0)) message = '面积请填写大于或等于 0 的数字。'
  if (message) {
    await ElMessageBox.alert(message, '请检查填写内容', { type: 'warning', confirmButtonText: '我知道了' }).catch(() => {})
    return
  }
  saving.value = true
  try {
    await request.put(`/crm/customers/${customerId.value}`, {
      ...data, name: data.name.trim(), credit_code: creditCode, follow_status: '成交', next_follow_at: null,
      primary_contact: { ...data.primary_contact, name: data.primary_contact.name.trim(), mobile: data.primary_contact.mobile.trim() }
    })
    visible.value = false
    ElMessage.success('成交客户编辑成功')
    emit('saved', customerId.value)
  } catch {
    // 保留填写内容，接口错误由统一拦截器提示。
  } finally { saving.value = false }
}

defineExpose({ open })
</script>

<style>
.won-edit-dialog { display:flex; flex-direction:column; max-width:calc(100vw - 24px); max-height:90vh; }
.won-edit-dialog .el-dialog__body { min-height:0; overflow-y:auto; }
.won-edit-dialog .el-dialog__header, .won-edit-dialog .el-dialog__footer { flex-shrink:0; }
.won-edit-body { min-height:100px; }
.won-edit-grid { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:0 20px; }
.won-edit-grid .el-select, .won-edit-grid .el-input-number { width:100%; }
.won-edit-wide { grid-column:1 / -1; }
.won-edit-contact-title { margin:8px 0 16px; font-size:14px; color:var(--tr-text); }
@media (max-width:600px) { .won-edit-grid { grid-template-columns:minmax(0, 1fr); } }
</style>
