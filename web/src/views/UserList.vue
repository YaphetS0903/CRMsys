<template>
  <div class="user-page">
    <div class="user-hero">
      <div>
        <div class="eyebrow">TEAM & ACCESS</div>
        <h2>用户与权限</h2>
        <p>按部门和角色管理招商团队，确保客户数据在正确的人手里流转。</p>
      </div>
      <div class="user-summary">
        <div><strong>{{ list.length }}</strong><span>团队成员</span></div>
        <div><strong>{{ activeCount }}</strong><span>当前启用</span></div>
      </div>
    </div>

    <div class="user-toolbar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索姓名/账号" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button @click="openAuditLogs">操作日志</el-button>
          <el-button type="primary" @click="openForm()">新增用户</el-button>
        </el-col>
      </el-row>
    </div>

    <el-alert v-if="missingEmailCount" class="email-warning" type="warning" :closable="false" show-icon>
      <template #title>有 {{ missingEmailCount }} 个账号尚未填写邮箱，请点击“编辑”补充。邮箱是后续邮件提醒与账号联系的重要信息。</template>
    </el-alert>

    <section class="recall-panel">
      <div class="recall-heading">
        <div class="recall-icon"><el-icon><RefreshLeft /></el-icon></div>
        <div>
          <h3>自动回流设置</h3>
          <p>客户超过设定天数未跟进时，系统会自动将客户放回公海；保存设置不会立即移动客户。</p>
        </div>
      </div>
      <div class="recall-controls">
        <span class="recall-label">未跟进</span>
        <el-input-number v-model="recallDays" :min="1" :max="365" :step="1" controls-position="right" />
        <span class="recall-label">天后回流</span>
        <el-button type="primary" :icon="Check" :loading="recallSaving" @click="saveRecallSetting">保存设置</el-button>
      </div>
      <div class="recall-presets">
        <span>常用设置</span>
        <el-button v-for="days in recallPresets" :key="days" size="small" :type="recallDays === days ? 'primary' : 'info'" plain @click="recallDays = days">{{ days }} 天</el-button>
        <span class="recall-hint">当前规则：连续 {{ recallDays }} 天没有新的跟进记录，下次定时检查时生效</span>
      </div>
      <div class="recall-email-row">
        <div>
          <strong>客户回流预警邮件</strong>
          <p>系统每小时检查，在客户回流公海前自动向负责人邮箱发送到期提醒。请先配置 SMTP 邮件服务。</p>
        </div>
        <div class="recall-email-controls">
          <el-switch v-model="recallEmailEnabled" active-text="开启" inactive-text="关闭" />
          <span>提前</span>
          <el-input-number v-model="recallReminderDays" :min="1" :max="30" :disabled="!recallEmailEnabled" controls-position="right" />
          <span>天提醒</span>
        </div>
        <el-input v-model="recallEmailRecipients" :disabled="!recallEmailEnabled" placeholder="抄送邮箱（选填，多个用逗号分隔）" />
        <el-button type="primary" :loading="recallEmailSaving" @click="saveRecallEmailSetting">保存预警</el-button>
      </div>
      <div class="smtp-row">
        <div>
          <strong>SMTP 邮件服务</strong>
          <p>{{ smtpSummary }}</p>
        </div>
        <el-button type="primary" @click="openSmtpSetting">配置邮件服务</el-button>
      </div>
    </section>

    <div class="user-table-shell">
      <el-table :data="filteredList" stripe v-loading="loading">
        <el-table-column v-if="!compactTable" prop="username" label="登录账号" width="120" />
        <el-table-column prop="display_name" label="姓名" :width="compactTable ? 110 : 100" />
        <el-table-column prop="email" label="邮箱" :min-width="compactTable ? 130 : 190" show-overflow-tooltip>
          <template #default="{ row }">
            <el-tag v-if="!row.email" type="warning" size="small">待补充邮箱</el-tag>
            <span v-else>{{ row.email }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="dept_name" label="部门" width="100" />
        <el-table-column prop="role" label="角色" :width="compactTable ? 100 : 100">
          <template #default="{ row }">
            <el-tag :type="roleTag(row.role)" size="small">{{ roleText(row.role) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">{{ row.status === 1 ? '启用' : '停用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" :width="compactTable ? 278 : 330">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button type="warning" link size="small" @click="resetPassword(row)">重置密码</el-button>
            <el-button :type="row.status === 1 ? 'danger' : 'success'" link size="small" @click="toggleStatus(row)">
              {{ row.status === 1 ? '停用' : '启用' }}
            </el-button>
            <el-button v-if="row.role === 'manager'" type="warning" link size="small" @click="openTransfer(row)">一键移交</el-button>
            <el-button type="danger" link size="small" @click="deleteUser(row)">删除账号</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑用户' : '新增用户'" width="520px" destroy-on-close>
      <el-form :model="form" label-width="90px">
        <el-form-item label="登录账号" required>
          <el-input v-model="form.username" placeholder="登录账号" :disabled="!!form.id" />
        </el-form-item>
        <el-form-item label="姓名" required>
          <el-input v-model="form.display_name" placeholder="姓名" />
        </el-form-item>
        <el-form-item label="邮箱" required>
          <el-input v-model="form.email" type="email" placeholder="name@company.com" />
        </el-form-item>
        <el-form-item label="部门">
          <el-select v-model="form.dept_id" placeholder="选择部门" style="width: 100%">
            <el-option v-for="d in depts" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="角色">
          <el-radio-group v-model="form.role">
            <el-radio-button value="manager">招商经理</el-radio-button>
            <el-radio-button value="admin">系统管理员</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="!form.id" label="初始密码" required>
          <el-input v-model="form.password" type="password" placeholder="设置初始密码" show-password />
        </el-form-item>
        <el-form-item v-else label="重置密码">
          <el-input v-model="form.password" type="password" placeholder="留空则不修改" show-password />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.status" :active-value="1" :inactive-value="0" active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="transferVisible" title="一键移交业务" width="500px" destroy-on-close>
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        :title="`将「${transferSource.display_name}」名下业务移交给另一名招商经理`"
        description="客户、联系人、跟进、合同、回款、拜访和工作报告将统一变更负责人；此操作不会删除原账号。"
      />
      <el-form label-width="88px" style="margin-top:20px">
        <el-form-item label="原负责人">
          <el-input :model-value="transferSource.display_name" disabled />
        </el-form-item>
        <el-form-item label="接收人员" required>
          <el-select v-model="transferTargetId" filterable placeholder="请选择招商经理" style="width:100%">
            <el-option v-for="user in activeManagers" :key="user.id" :label="`${user.display_name}（${user.dept_name || '未分配部门'}）`" :value="user.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="transferVisible = false">取消</el-button>
        <el-button type="primary" :loading="transferring" @click="submitTransfer">确认移交</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="smtpVisible" title="SMTP 邮件服务" width="600px" destroy-on-close>
      <el-form :model="smtpForm" label-width="112px" class="dialog-form">
        <el-form-item label="启用邮件服务">
          <el-switch v-model="smtpForm.enabled" active-text="开启" inactive-text="关闭" />
        </el-form-item>
        <el-form-item label="发送方名称"><el-input v-model="smtpForm.sender_name" placeholder="如：天瑞CRM" /></el-form-item>
        <el-form-item label="发件邮箱"><el-input v-model="smtpForm.from_email" placeholder="name@company.com" /></el-form-item>
        <el-form-item label="SMTP服务器"><el-input v-model="smtpForm.host" placeholder="如：smtp.exmail.qq.com" /></el-form-item>
        <el-form-item label="SMTP端口"><el-input-number v-model="smtpForm.port" :min="1" :max="65535" controls-position="right" style="width:100%" /></el-form-item>
        <el-form-item label="SMTP账号"><el-input v-model="smtpForm.username" placeholder="通常为完整邮箱地址" /></el-form-item>
        <el-form-item label="SMTP密码">
          <el-input v-model="smtpForm.password" type="password" show-password :placeholder="smtpForm.password_configured ? '已保存，留空则不修改' : '邮箱密码或授权码'" />
        </el-form-item>
        <el-form-item label="安全连接"><el-switch v-model="smtpForm.use_ssl" active-text="启用 SSL/TLS" inactive-text="不启用" /></el-form-item>
        <el-form-item label="测试收件邮箱">
          <el-input v-model="smtpTestRecipient" :placeholder="smtpForm.username || '留空则发送到 SMTP 账号邮箱'" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="smtpVisible = false">取消</el-button>
        <el-button :loading="smtpSaving" @click="saveSmtpSetting(false)">保存配置</el-button>
        <el-button type="primary" :loading="smtpSaving" @click="saveSmtpSetting(true)">保存并测试</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="auditVisible" title="操作日志" width="940px" destroy-on-close>
      <div class="audit-toolbar">
        <el-input v-model="auditKeyword" clearable placeholder="搜索人员、操作或对象" @keyup.enter="loadAuditLogs" />
        <el-select v-model="auditModule" clearable placeholder="全部模块" @change="loadAuditLogs">
          <el-option v-for="item in auditModules" :key="item" :label="item" :value="item" />
        </el-select>
        <el-button type="primary" @click="loadAuditLogs">查询</el-button>
      </div>
      <el-table :data="auditLogs" v-loading="auditLoading" stripe max-height="440">
        <el-table-column prop="create_time" label="操作时间" width="165" />
        <el-table-column label="操作人" width="130"><template #default="{ row }">{{ row.display_name }}<small class="audit-account">{{ row.username }}</small></template></el-table-column>
        <el-table-column prop="module" label="模块" width="110" />
        <el-table-column prop="action" label="操作" width="140" />
        <el-table-column prop="target" label="对象" min-width="150" show-overflow-tooltip />
        <el-table-column prop="detail" label="说明" min-width="170" show-overflow-tooltip />
      </el-table>
      <el-pagination v-if="auditTotal" layout="total, prev, pager, next" :total="auditTotal" :page-size="auditSize" v-model:current-page="auditPage" @current-change="loadAuditLogs" style="margin-top:16px;justify-content:flex-end" />
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, RefreshLeft } from '@element-plus/icons-vue'
import request from '../api'
import { useCompactTable } from '../composables/useCompactTable'

const { compactTable } = useCompactTable()

const list = ref([])
const depts = ref([])
const search = ref('')
const loading = ref(false)
const recallDays = ref(15)
const recallPresets = [7, 15, 30, 60]
const recallSaving = ref(false)
const recallEmailEnabled = ref(false)
const recallEmailRecipients = ref('')
const recallReminderDays = ref(3)
const recallEmailSaving = ref(false)
const smtpVisible = ref(false)
const smtpSaving = ref(false)
const smtpTestRecipient = ref('')
const smtpForm = ref(blankSmtpForm())
const auditVisible = ref(false)
const auditLoading = ref(false)
const auditKeyword = ref('')
const auditModule = ref('')
const auditLogs = ref([])
const auditTotal = ref(0)
const auditPage = ref(1)
const auditSize = 50
const auditModules = ['登录', '客户', '联系人', '跟进记录', '合同', '回款', '拜访签到', '工作报告', '用户管理', '系统设置']

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})
const transferVisible = ref(false)
const transferSource = ref({})
const transferTargetId = ref(null)
const transferring = ref(false)
const activeCount = computed(() => list.value.filter(user => user.status === 1).length)
const missingEmailCount = computed(() => list.value.filter(user => !user.email).length)
const activeManagers = computed(() => list.value.filter(user => user.role === 'manager' && user.status === 1 && user.id !== transferSource.value.id))
const smtpSummary = computed(() => {
  if (!smtpForm.value.enabled) return '未启用。配置完成并测试成功后，可用于客户回流提醒。'
  return smtpForm.value.host ? `已启用：${smtpForm.value.host}:${smtpForm.value.port}，密码不会在页面显示。` : '已开启但尚未完成 SMTP 参数配置。'
})

function roleText(role) { return { admin: '系统管理员', manager: '招商经理', staff: '招商经理', user: '招商经理' }[role] || role }
function roleTag(role) { return { admin: 'danger', manager: 'primary', staff: 'primary', user: 'primary' }[role] || 'info' }

const filteredList = computed(() => {
  if (!search.value) return list.value
  const s = search.value.toLowerCase()
  return list.value.filter(u => (u.username || '').toLowerCase().includes(s) || (u.display_name || '').toLowerCase().includes(s) || (u.email || '').toLowerCase().includes(s))
})

async function loadRecallSetting() {
  try {
    const result = await request.get('/crm/customers/recall-setting')
    recallDays.value = Number(result.days) || 15
  } catch (error) {
    recallDays.value = 15
  }
}

async function saveRecallSetting() {
  if (!Number.isInteger(recallDays.value) || recallDays.value < 1 || recallDays.value > 365) {
    return ElMessage.warning('回流天数请输入 1 到 365 之间的整数')
  }
  recallSaving.value = true
  try {
    const result = await request.put('/crm/customers/recall-setting', { days: recallDays.value })
    ElMessage.success(result.message)
  } finally {
    recallSaving.value = false
  }
}

async function loadRecallEmailSetting() {
  try {
    const result = await request.get('/crm/customers/recall-email-setting')
    recallEmailEnabled.value = !!result.enabled
    recallEmailRecipients.value = result.recipients || ''
    recallReminderDays.value = Number(result.reminder_days) || 3
  } catch (error) {
    recallEmailEnabled.value = false
    recallEmailRecipients.value = ''
    recallReminderDays.value = 3
  }
}

async function saveRecallEmailSetting() {
  if (!Number.isInteger(recallReminderDays.value) || recallReminderDays.value < 1 || recallReminderDays.value > 30) {
    return ElMessage.warning('提醒天数请输入 1 到 30 之间的整数')
  }
  recallEmailSaving.value = true
  try {
    const result = await request.put('/crm/customers/recall-email-setting', {
      enabled: recallEmailEnabled.value,
      recipients: recallEmailRecipients.value,
      reminder_days: recallReminderDays.value,
    })
    recallEmailRecipients.value = result.recipients || ''
    recallReminderDays.value = Number(result.reminder_days) || 3
    ElMessage.success(result.message)
  } finally {
    recallEmailSaving.value = false
  }
}

function blankSmtpForm() {
  return { enabled: false, sender_name: '', from_email: '', host: '', port: 465, username: '', password: '', password_configured: false, use_ssl: true }
}

async function loadSmtpSetting() {
  try {
    const result = await request.get('/system/smtp-setting')
    smtpForm.value = { ...blankSmtpForm(), ...result, password: '' }
  } catch (error) {
    smtpForm.value = blankSmtpForm()
  }
}

async function openSmtpSetting() {
  await loadSmtpSetting()
  smtpTestRecipient.value = ''
  smtpVisible.value = true
}

async function saveSmtpSetting(testAfterSave) {
  smtpSaving.value = true
  try {
    const result = await request.put('/system/smtp-setting', smtpForm.value)
    smtpForm.value = { ...smtpForm.value, ...result, password: '' }
    if (testAfterSave) {
      const test = await request.post('/system/smtp-setting/test', { recipient: smtpTestRecipient.value })
      ElMessage.success(test.message)
    } else {
      ElMessage.success('SMTP 邮件服务已保存')
    }
  } finally { smtpSaving.value = false }
}

async function openAuditLogs() {
  auditVisible.value = true
  auditPage.value = 1
  await loadAuditLogs()
}

async function loadAuditLogs() {
  auditLoading.value = true
  try {
    const result = await request.get('/system/audit-logs', { params: { keyword: auditKeyword.value, module: auditModule.value, page: auditPage.value, size: auditSize } })
    auditLogs.value = result.list || []
    auditTotal.value = result.total || 0
  } finally { auditLoading.value = false }
}

async function loadData() {
  loading.value = true
  try {
    list.value = await request.get('/system/users')
  } finally { loading.value = false }
}

async function loadDepts() {
  depts.value = await request.get('/system/depts')
}

function openForm(row) {
  if (row) {
    form.value = { ...row, password: '' }
  } else {
    form.value = { username: '', display_name: '', email: '', dept_id: null, role: 'manager', password: '', status: 1 }
  }
  formVisible.value = true
}

async function saveForm() {
  if (!form.value.username) return ElMessage.warning('请输入登录账号')
  if (!form.value.display_name) return ElMessage.warning('请输入姓名')
  if (!form.value.email?.trim()) return ElMessage.warning('请输入邮箱')
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.value.email.trim())) return ElMessage.warning('邮箱格式不正确')
  if (!form.value.id && !form.value.password) return ElMessage.warning('请设置初始密码')
  if (form.value.password && form.value.password.length < 8) return ElMessage.warning('密码至少需要 8 位')
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/system/users/${form.value.id}`, form.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/system/users', form.value)
      ElMessage.success('新增成功')
    }
    formVisible.value = false
    loadData()
  } finally { saving.value = false }
}

async function resetPassword(row) {
  const { value } = await ElMessageBox.prompt(
    `请输入用户「${row.display_name}」的新密码`,
    '重置密码',
    {
      inputType: 'password',
      inputPlaceholder: '至少 8 位',
      inputValidator: (v) => (v && v.length >= 8) || '密码至少需要 8 位',
    },
  )
  await request.put(`/system/users/${row.id}`, { ...row, password: value })
  ElMessage.success('密码已重置')
}

async function toggleStatus(row) {
  const action = row.status === 1 ? '停用' : '启用'
  await ElMessageBox.confirm(`确定${action}用户「${row.display_name}」？`, `${action}确认`)
  await request.put(`/system/users/${row.id}/status`)
  ElMessage.success(`已${action}`)
  loadData()
}

async function deleteUser(row) {
  await ElMessageBox.confirm(
    `确定删除账号「${row.display_name}」吗？删除后将无法恢复。仍有关联业务数据的账号不能直接删除。`,
    '删除账号确认',
    { type: 'warning', confirmButtonText: '删除账号', cancelButtonText: '取消' },
  )
  await request.delete(`/system/users/${row.id}`)
  ElMessage.success('账号已删除')
  loadData()
}

function openTransfer(row) {
  transferSource.value = row
  transferTargetId.value = null
  transferVisible.value = true
}

async function submitTransfer() {
  if (!transferTargetId.value) return ElMessage.warning('请选择接收业务的招商经理')
  const target = activeManagers.value.find(user => user.id === transferTargetId.value)
  await ElMessageBox.confirm(
    `确认将「${transferSource.value.display_name}」名下全部业务移交给「${target?.display_name || ''}」吗？`,
    '确认业务移交',
    { type: 'warning', confirmButtonText: '确认移交', cancelButtonText: '取消' },
  )
  transferring.value = true
  try {
    const result = await request.post(`/system/users/${transferSource.value.id}/transfer`, {
      target_user_id: transferTargetId.value,
    })
    ElMessage.success(result.message)
    transferVisible.value = false
    loadData()
  } finally { transferring.value = false }
}

onMounted(() => { loadData(); loadDepts(); loadRecallSetting(); loadRecallEmailSetting(); loadSmtpSetting() })
</script>

<style scoped>
.user-page { max-width: 1320px; margin: 0 auto; }
.user-hero { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }
.user-hero h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }.user-hero p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.user-summary { display:flex; gap:24px; }.user-summary div { display:flex; flex-direction:column; align-items:flex-end; }.user-summary strong { color:var(--tr-text); font-size:23px; }.user-summary span { margin-top:3px; color:var(--tr-text-muted); font-size:11px; }
.user-toolbar { padding:14px 16px; margin-bottom:12px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.email-warning { margin-bottom:12px; }
.recall-panel { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:16px 22px; padding:16px; margin-bottom:12px; background:var(--tr-surface); border:1px solid rgba(200,122,40,.26); border-radius:6px; box-shadow:var(--tr-shadow); backdrop-filter:blur(16px); }
.recall-heading { min-width:260px; display:flex; align-items:center; gap:12px; }
.recall-heading h3 { margin:0; color:var(--tr-text); font-size:15px; line-height:1.35; }
.recall-heading p { margin:4px 0 0; color:var(--tr-text-secondary); font-size:11px; line-height:1.5; }
.recall-icon { width:36px; height:36px; flex:0 0 36px; display:flex; align-items:center; justify-content:center; border-radius:6px; color:#f3b777; background:rgba(240,168,91,.14); border:1px solid rgba(240,168,91,.2); font-size:18px; }
.recall-controls { margin-left:auto; display:flex; align-items:center; gap:8px; }
.recall-controls :deep(.el-input-number) { width:132px; }
.recall-label { color:var(--tr-text-secondary); font-size:12px; white-space:nowrap; }
.recall-presets { width:100%; display:flex; align-items:center; flex-wrap:wrap; gap:7px; padding-top:12px; border-top:1px solid var(--tr-border); color:var(--tr-text-secondary); font-size:11px; }
.recall-hint { margin-left:auto; color:#7f8ba2; }
.recall-email-row { width:100%; display:grid; grid-template-columns:minmax(230px, 1fr) auto minmax(240px, 360px) auto; align-items:center; gap:10px; padding-top:12px; border-top:1px solid var(--tr-border); }
.recall-email-row strong { color:var(--tr-text); font-size:13px; }.recall-email-row p { margin:4px 0 0; color:var(--tr-text-secondary); font-size:11px; line-height:1.5; }
.recall-email-controls { display:flex; align-items:center; gap:7px; color:var(--tr-text-secondary); font-size:12px; white-space:nowrap; }.recall-email-controls :deep(.el-input-number) { width:92px; }
.smtp-row { width:100%; display:flex; align-items:center; justify-content:space-between; gap:14px; padding-top:12px; border-top:1px solid var(--tr-border); }
.smtp-row strong { color:var(--tr-text); font-size:13px; }.smtp-row p { margin:4px 0 0; color:var(--tr-text-secondary); font-size:11px; line-height:1.5; }
.audit-toolbar { display:grid; grid-template-columns:minmax(220px,1fr) 150px auto; gap:10px; margin-bottom:14px; }.audit-account { display:block; margin-top:2px; color:var(--tr-text-muted); font-size:10px; }
.user-table-shell { padding:0 16px 16px; background:var(--tr-surface); border:1px solid var(--tr-border); border-radius:6px; box-shadow:var(--tr-shadow); overflow:hidden; backdrop-filter:blur(16px); }
@media (max-width:768px) { .user-hero { align-items:flex-start; flex-direction:column; margin-bottom:14px; }.user-hero h2 { font-size:21px; }.user-hero p { font-size:12px; }.user-summary { gap:28px; }.user-summary div { align-items:flex-start; }.user-toolbar { padding:10px; }.recall-panel { align-items:stretch; padding:13px; }.recall-controls { width:100%; margin-left:0; display:grid; grid-template-columns:auto 1fr auto; }.recall-controls :deep(.el-input-number) { width:100%; }.recall-controls .el-button { grid-column:1 / -1; }.recall-hint { width:100%; margin-left:0; line-height:1.5; }.recall-email-row { grid-template-columns:1fr; }.recall-email-controls { flex-wrap:wrap; }.recall-email-row .el-input,.recall-email-row .el-button { width:100%; }.smtp-row { align-items:flex-start; flex-direction:column; }.audit-toolbar { grid-template-columns:1fr; }.user-table-shell { padding:0 8px 10px; overflow-x:auto; } }
</style>
