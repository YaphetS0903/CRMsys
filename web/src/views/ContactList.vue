<template>
  <div>
    <el-card shadow="never" class="search-bar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索联系人姓名/手机号" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button type="primary" @click="openForm()">新增联系人</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="name" label="姓名" :width="compactTable ? 78 : 100" show-overflow-tooltip />
        <el-table-column prop="customer_name" label="客户" :min-width="compactTable ? 130 : 140" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="title" label="职位" width="100" />
        <el-table-column v-if="!compactTable" prop="phone" label="电话" width="130" />
        <el-table-column prop="mobile" label="手机" :width="compactTable ? 112 : 130" />
        <el-table-column v-if="!compactTable" prop="email" label="邮箱" min-width="160" />
        <el-table-column label="主要" :width="compactTable ? 56 : 60" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.is_primary" type="success" size="small">是</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" :width="compactTable ? 140 : 200">
          <template #default="{ row }">
            <el-button v-if="canManage(row)" type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button v-if="canManage(row) && !row.is_primary" type="success" link size="small" @click="setPrimary(row)">设为主要</el-button>
            <el-button v-if="canManage(row)" type="danger" link size="small" @click="doDelete(row)">删除</el-button>
            <span v-if="!canManage(row)" class="readonly-text">仅查看</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑联系人' : '新增联系人'" width="520px" destroy-on-close>
      <el-form :model="form" label-width="80px">
        <el-form-item label="客户" required>
          <el-select v-model="form.customer_id" filterable placeholder="选择客户" style="width: 100%">
            <el-option v-for="c in customers" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="姓名" required>
          <el-input v-model="form.name" placeholder="联系人姓名" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="职位">
              <el-input v-model="form.title" placeholder="职位" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="主要联系人">
              <el-switch v-model="form.is_primary" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="电话">
              <el-input v-model="form.phone" placeholder="办公电话" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="手机">
              <el-input v-model="form.mobile" placeholder="手机号码" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" placeholder="电子邮箱" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm">确定</el-button>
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

const { compactTable } = useCompactTable()
const store = useUserStore()

const list = ref([])
const search = ref('')
const loading = ref(false)
const customers = ref([])

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})

function canManage(row) {
  return store.isAdmin || row.owner_id === store.user?.id
}

async function loadData() {
  loading.value = true
  try {
    list.value = await request.get('/crm/contacts', { params: { search: search.value } })
  } finally { loading.value = false }
}

async function loadCustomers() {
  const res = await request.get('/crm/customers', { params: { pool: 0, size: 999 } })
  customers.value = res.list || []
}

function openForm(row) {
  if (row) {
    form.value = { ...row }
  } else {
    form.value = { customer_id: null, name: '', title: '', phone: '', mobile: '', email: '', is_primary: 0 }
  }
  formVisible.value = true
}

async function saveForm() {
  if (!form.value.customer_id) return ElMessage.warning('请选择客户')
  if (!form.value.name) return ElMessage.warning('请输入姓名')
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/crm/contacts/${form.value.id}`, form.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/crm/contacts', form.value)
      ElMessage.success('新增成功')
    }
    formVisible.value = false
    loadData()
  } finally { saving.value = false }
}

async function setPrimary(row) {
  await request.put(`/crm/contacts/${row.id}/primary`)
  ElMessage.success('已设为主要联系人')
  loadData()
}

async function doDelete(row) {
  await ElMessageBox.confirm(`确定删除联系人「${row.name}」？`, '删除确认', { type: 'warning' })
  await request.delete(`/crm/contacts/${row.id}`)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(() => { loadData(); loadCustomers() })
</script>

<style scoped>
.search-bar { margin-bottom: 12px; }
.readonly-text { color: var(--tr-text-muted); font-size: 12px; }
</style>
