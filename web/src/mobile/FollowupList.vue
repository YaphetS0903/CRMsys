<template>
  <div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索跟进内容" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">暂无跟进记录</div>

    <div v-for="f in list" :key="f.id" class="m-card">
      <div class="m-row">
        <span class="m-name">{{ f.customer_name }}</span>
        <el-tag size="small" :type="typeTag(f.type)">{{ f.type }}</el-tag>
      </div>
      <div class="m-sub">{{ f.content || '（无内容）' }}</div>
      <div class="m-sub" style="margin-top:4px;color:#a9aeb5;">{{ formatFollowTime(f.follow_time) }} · 负责人 {{ f.owner_name }}</div>
    </div>

    <div class="m-fab">
      <el-button type="primary" circle @click="openForm()"><el-icon><Plus /></el-icon></el-button>
    </div>

    <el-dialog v-model="visible" title="新增跟进" class="m-form">
      <el-form :model="form" label-width="84px">
        <el-form-item label="客户">
          <el-select v-model="form.customer_id" filterable remote :remote-method="searchCust" placeholder="搜索客户" style="width:100%">
            <el-option v-for="o in custOptions" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="方式">
          <el-select v-model="form.type" style="width:100%">
            <el-option v-for="t in types" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="跟进时间">
          <el-date-picker v-model="form.follow_time" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="默认当前时间" :disabled-date="disablePastDate" style="width:100%" />
        </el-form-item>
        <el-form-item label="内容"><el-input v-model="form.content" type="textarea" :rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../api'

const route = useRoute()

const kw = ref('')
const list = ref([])
const loading = ref(false)
const visible = ref(false)
const saving = ref(false)
const custOptions = ref([])
const types = ['电话', '微信', '面谈', '拜访', '邮件', '其他']
function typeTag(t) { return { 电话: 'info', 微信: 'success', 面谈: 'warning', 拜访: 'primary', 邮件: '', 其他: 'info' }[t] || 'info' }

const form = ref(blank())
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
function blank() { return { customer_id: null, type: '电话', content: '', follow_time: formatDateTime(new Date()) } }

function openForm(customerId = null, customerName = '') {
  form.value = blank()
  if (customerId) {
    form.value.customer_id = Number(customerId)
    custOptions.value = [{ id: Number(customerId), name: customerName }]
  }
  visible.value = true
}

async function reload() {
  loading.value = true
  try { const res = await request.get('/crm/followups', { params: { search: kw.value } }); list.value = res || [] }
  finally { loading.value = false }
}
async function searchCust(q) {
  try { const res = await request.get('/crm/customers', { params: { search: q, size: 20, pool: 0 } }); custOptions.value = res?.list || [] } catch (e) {}
}
async function save() {
  if (!form.value.customer_id) return ElMessage.warning('请选择客户')
  if (form.value.follow_time && new Date(form.value.follow_time.replace(' ', 'T')).getTime() < new Date().setHours(0, 0, 0, 0)) {
    return ElMessage.warning('跟进时间不能早于今天')
  }
  saving.value = true
  try { await request.post('/crm/followups', form.value); ElMessage.success('已记录'); visible.value = false; form.value = blank(); await reload() }
  finally { saving.value = false }
}

onMounted(async () => {
  await reload()
  if (route.query.customerId) openForm(route.query.customerId, route.query.customerName || '')
})
</script>
