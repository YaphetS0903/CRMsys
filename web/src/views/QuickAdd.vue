<template>
  <div class="quick-add">
    <h3 class="section-title">快捷新增</h3>
    <p class="section-desc">选择要新增的类型，快速录入信息</p>

    <!-- 三个入口卡片 -->
    <el-row :gutter="isMobile ? 0 : 16" class="entry-cards">
      <el-col :xs="24" :sm="8">
        <div class="entry-card" :class="{ active: activeType === 'customer' }" @click="toggleType('customer')">
          <div class="entry-icon customer-icon">
            <el-icon :size="28"><User /></el-icon>
          </div>
          <div class="entry-info">
            <div class="entry-title">新增客户</div>
            <div class="entry-desc">录入客户基本信息</div>
          </div>
          <el-icon class="entry-arrow"><ArrowRight /></el-icon>
        </div>
      </el-col>
      <el-col :xs="24" :sm="8">
        <div class="entry-card" :class="{ active: activeType === 'contact' }" @click="toggleType('contact')">
          <div class="entry-icon contact-icon">
            <el-icon :size="28"><Phone /></el-icon>
          </div>
          <div class="entry-info">
            <div class="entry-title">新增联系人</div>
            <div class="entry-desc">录入联系人信息</div>
          </div>
          <el-icon class="entry-arrow"><ArrowRight /></el-icon>
        </div>
      </el-col>
      <el-col :xs="24" :sm="8">
        <div class="entry-card" :class="{ active: activeType === 'contract' }" @click="toggleType('contract')">
          <div class="entry-icon contract-icon">
            <el-icon :size="28"><Document /></el-icon>
          </div>
          <div class="entry-info">
            <div class="entry-title">新增合同</div>
            <div class="entry-desc">录入合同信息</div>
          </div>
          <el-icon class="entry-arrow"><ArrowRight /></el-icon>
        </div>
      </el-col>
    </el-row>

    <!-- 客户表单 -->
    <el-card v-if="activeType === 'customer'" shadow="never" class="form-card">
      <template #header>
        <div class="form-header">
          <el-icon><User /></el-icon> 新增客户
        </div>
      </template>
      <el-form :model="customerForm" label-width="90px" class="quick-form" :label-position="isMobile ? 'top' : 'right'">
        <el-form-item label="客户名称" required>
          <el-input v-model="customerForm.name" placeholder="请输入客户名称" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="客户类型">
              <el-select v-model="customerForm.type" style="width: 100%">
                <el-option label="A-重点客户" value="A" />
                <el-option label="B-意向客户" value="B" />
                <el-option label="C-待确认" value="C" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="跟进状态">
              <el-select v-model="customerForm.follow_status" style="width: 100%">
                <el-option v-for="s in ['初访','面谈','方案','成交']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="客户来源">
              <el-select v-model="customerForm.source" clearable style="width: 100%">
                <el-option v-for="s in ['独立开发','中介渠道介绍','展会获客','线上咨询']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="所属行业">
              <el-input v-model="customerForm.industry" placeholder="请输入行业" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="面积(m²)">
          <el-input-number v-model="customerForm.area" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="最新跟进">
          <el-input v-model="customerForm.latest_follow" type="textarea" :rows="2" placeholder="跟进内容" />
        </el-form-item>
        <el-divider content-position="left">主要联系人</el-divider>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="联系人" required>
              <el-input v-model="customerForm.primary_contact.name" placeholder="联系人姓名" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="职务">
              <el-input v-model="customerForm.primary_contact.title" placeholder="如：采购经理" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="公司法人">
              <el-input v-model="customerForm.legal_representative" placeholder="法人姓名（选填）" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="统一社会信用代码">
              <el-input v-model="customerForm.credit_code" maxlength="18" style="text-transform:uppercase" placeholder="18位代码（选填）" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="手机号" required>
              <el-input v-model="customerForm.primary_contact.mobile" maxlength="11" inputmode="tel" placeholder="11位手机号" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="固定电话">
              <el-input v-model="customerForm.primary_contact.phone" inputmode="tel" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item>
          <el-button type="primary" size="large" :loading="saving" @click="saveCustomer" style="width: 100%">
            <el-icon><Check /></el-icon> 提交客户
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 联系人表单 -->
    <el-card v-if="activeType === 'contact'" shadow="never" class="form-card">
      <template #header>
        <div class="form-header">
          <el-icon><Phone /></el-icon> 新增联系人
        </div>
      </template>
      <el-form :model="contactForm" label-width="90px" class="quick-form" :label-position="isMobile ? 'top' : 'right'">
        <el-form-item label="所属客户" required>
          <el-select v-model="contactForm.customer_id" filterable placeholder="搜索选择客户" style="width: 100%">
            <el-option v-for="c in customerOptions" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="姓名" required>
          <el-input v-model="contactForm.name" placeholder="请输入联系人姓名" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="职位">
              <el-input v-model="contactForm.title" placeholder="职位" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="主要联系人">
              <el-switch v-model="contactForm.is_primary" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="电话">
              <el-input v-model="contactForm.phone" placeholder="办公电话" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="手机">
              <el-input v-model="contactForm.mobile" placeholder="手机号码" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="邮箱">
          <el-input v-model="contactForm.email" placeholder="邮箱地址" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="saving" @click="saveContact" style="width: 100%">
            <el-icon><Check /></el-icon> 提交联系人
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 合同表单 -->
    <el-card v-if="activeType === 'contract'" shadow="never" class="form-card">
      <template #header>
        <div class="form-header">
          <el-icon><Document /></el-icon> 新增合同
        </div>
      </template>
      <el-form :model="contractForm" label-width="90px" class="quick-form" :label-position="isMobile ? 'top' : 'right'">
        <el-form-item label="所属客户" required>
          <el-select v-model="contractForm.customer_id" filterable placeholder="搜索选择客户" style="width: 100%">
            <el-option v-for="c in customerOptions" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="合同标题" required>
          <el-input v-model="contractForm.title" placeholder="请输入合同标题" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="合同金额">
              <el-input-number v-model="contractForm.amount" :min="0" :precision="2" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="合同状态" required>
              <el-select v-model="contractForm.status" style="width: 100%">
                <el-option v-for="s in ['未开始','执行中','已完成','已终止']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="contractForm.start_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="结束日期">
              <el-date-picker v-model="contractForm.end_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注">
          <el-input v-model="contractForm.latest" type="textarea" :rows="2" placeholder="合同备注" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="saving" @click="saveContract" style="width: 100%">
            <el-icon><Check /></el-icon> 保存并自动通过
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'

const isMobile = ref(window.innerWidth < 768)

function handleResize() {
  isMobile.value = window.innerWidth < 768
}
const activeType = ref('')
const saving = ref(false)
const customerOptions = ref([])

const customerForm = ref({
  name: '', type: 'B', follow_status: '初访', source: '', industry: '', legal_representative: '', credit_code: '', area: 0, latest_follow: '',
  primary_contact: { name: '', title: '', mobile: '', phone: '', email: '' },
})
const contactForm = ref({ customer_id: null, name: '', title: '', phone: '', mobile: '', email: '', is_primary: 0 })
const contractForm = ref({ customer_id: null, title: '', amount: 0, start_date: '', end_date: '', status: '未开始', latest: '' })

function toggleType(type) {
  activeType.value = activeType.value === type ? '' : type
}

async function loadCustomers() {
  const res = await request.get('/crm/customers', { params: { pool: 0, page: 1, size: 500 } })
  customerOptions.value = res.list || []
}

async function saveCustomer() {
  const contact = customerForm.value.primary_contact || {}
  const missing = []
  if (!customerForm.value.name?.trim()) missing.push('客户名称')
  if (!contact.name?.trim()) missing.push('主要联系人')
  if (!contact.mobile?.trim()) missing.push('手机号')
  if (missing.length) {
    return ElMessageBox.alert(`请填写：${missing.join('、')}`, '请完善必填信息', { type: 'warning', confirmButtonText: '我知道了' })
  }
  if (!/^1[3-9]\d{9}$/.test(contact.mobile.trim())) {
    return ElMessageBox.alert('主要联系人手机号必须为 11 位中国大陆手机号。', '手机号格式不正确', { type: 'warning', confirmButtonText: '我知道了' })
  }
  customerForm.value.credit_code = (customerForm.value.credit_code || '').trim().toUpperCase()
  if (customerForm.value.credit_code && !/^[0-9A-Z]{18}$/.test(customerForm.value.credit_code)) {
    return ElMessageBox.alert('统一社会信用代码应为 18 位数字或大写字母。', '信用代码格式不正确', { type: 'warning', confirmButtonText: '我知道了' })
  }
  saving.value = true
  try {
    await request.post('/crm/customers', customerForm.value)
    ElMessage.success('客户创建成功')
    customerForm.value = {
      name: '', type: 'B', follow_status: '初访', source: '', industry: '', legal_representative: '', credit_code: '', area: 0, latest_follow: '',
      primary_contact: { name: '', title: '', mobile: '', phone: '', email: '' },
    }
    loadCustomers()
  } finally { saving.value = false }
}

async function saveContact() {
  if (!contactForm.value.customer_id) return ElMessage.warning('请选择所属客户')
  if (!contactForm.value.name) return ElMessage.warning('请输入联系人姓名')
  saving.value = true
  try {
    await request.post('/crm/contacts', contactForm.value)
    ElMessage.success('联系人创建成功')
    contactForm.value = { customer_id: null, name: '', title: '', phone: '', mobile: '', email: '', is_primary: 0 }
  } finally { saving.value = false }
}

async function saveContract() {
  const missing = []
  if (!contractForm.value.customer_id) missing.push('客户')
  if (!contractForm.value.title?.trim()) missing.push('合同标题')
  if (!contractForm.value.status) missing.push('合同状态')
  if (!contractForm.value.start_date) missing.push('开始日期')
  if (missing.length) {
    return ElMessageBox.alert(`请填写：${missing.join('、')}`, '请完善必填信息', { type: 'warning', confirmButtonText: '我知道了' })
  }
  saving.value = true
  try {
    const result = await request.post('/crm/contracts', contractForm.value)
    ElMessage.success(result.payment_plans_created ? `合同已自动通过，已生成 ${result.payment_plans_created} 期回款计划` : '合同已自动通过')
    contractForm.value = { customer_id: null, title: '', amount: 0, start_date: '', end_date: '', status: '未开始', latest: '' }
  } finally { saving.value = false }
}

onMounted(() => {
  loadCustomers()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.section-title {
  font-size: 20px;
  font-weight: 700;
  margin: 0 0 4px;
  color: var(--tr-text);
}
.section-desc {
  font-size: 14px;
  color: var(--tr-text-secondary);
  margin: 0 0 20px;
}

/* 入口卡片 */
.entry-cards { margin-bottom: 20px; }
.entry-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px 20px;
  background: var(--tr-surface);
  border: 1px solid var(--tr-border);
  backdrop-filter: blur(16px);
  border-radius: var(--tr-card-radius);
  cursor: pointer;
  transition: all 0.25s;
  box-shadow: var(--tr-shadow);
  margin-bottom: 12px;
}
.entry-card:hover { box-shadow: var(--tr-shadow-hover); transform: translateY(-2px); }
.entry-card.active { border: 2px solid var(--tr-primary); box-shadow: 0 4px 16px rgba(15, 118, 110, .16); }

.entry-icon {
  width: 52px; height: 52px;
  border-radius: 14px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; flex-shrink: 0;
}
.customer-icon { background: var(--tr-primary); }
.contact-icon { background: #176f72; }
.contract-icon { background: #845d32; }

.entry-info { flex: 1; }
.entry-title { font-size: 16px; font-weight: 600; color: var(--tr-text); }
.entry-desc { font-size: 13px; color: var(--tr-text-secondary); margin-top: 2px; }
.entry-arrow { color: var(--tr-text-secondary); font-size: 16px; }

/* 表单卡片 */
.form-card { margin-top: 4px; }
.form-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--tr-primary);
}

.quick-form :deep(.el-form-item__label) {
  font-weight: 500;
}

/* 手机端适配 */
@media (max-width: 768px) {
  .entry-card { padding: 14px 16px; margin-bottom: 10px; }
  .entry-icon { width: 44px; height: 44px; border-radius: 12px; }
  .entry-icon .el-icon { font-size: 22px; }
  .entry-title { font-size: 15px; }
  .section-title { font-size: 18px; }
}
</style>
