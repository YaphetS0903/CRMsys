<template>
  <div>
    <el-card shadow="never" class="search-bar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-input v-model="search" placeholder="搜索内容/地址" clearable prefix-icon="Search" @keyup.enter="loadData" />
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button type="primary" @click="openForm()">新增拜访</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="customer_name" label="客户" :min-width="compactTable ? 130 : 120" show-overflow-tooltip />
        <el-table-column prop="visit_type" label="类型" :width="compactTable ? 68 : 90">
          <template #default="{ row }">
            <el-tag size="small">{{ row.visit_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="sign_time" label="时间" :width="compactTable ? 128 : 150" />
        <el-table-column v-if="!compactTable" prop="sign_address" label="签到地址" min-width="180" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="content" label="拜访内容" min-width="200" show-overflow-tooltip />
        <el-table-column v-if="!compactTable" prop="owner_name" label="拜访人" width="80" />
        <el-table-column label="操作" :width="compactTable ? 94 : 140">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button type="danger" link size="small" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑拜访' : '新增拜访'" width="560px" destroy-on-close>
      <el-form :model="form" label-width="90px">
        <el-form-item label="客户" required>
          <el-select v-model="form.customer_id" filterable placeholder="选择客户" style="width: 100%">
            <el-option v-for="c in customers" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="拜访类型">
              <el-select v-model="form.visit_type" style="width: 100%">
                <el-option v-for="t in ['客户','供应商','其他']" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="签到时间">
              <el-date-picker v-model="form.sign_time" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择时间" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="签到地址">
          <el-input v-model="form.sign_address" placeholder="签到地址" />
        </el-form-item>
        <el-form-item label="拜访内容">
          <el-input v-model="form.content" type="textarea" :rows="4" placeholder="请输入拜访内容" />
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

const { compactTable } = useCompactTable()

const list = ref([])
const search = ref('')
const loading = ref(false)
const customers = ref([])

const formVisible = ref(false)
const saving = ref(false)
const form = ref({})

async function loadData() {
  loading.value = true
  try { list.value = await request.get('/crm/visits', { params: { search: search.value } }) }
  finally { loading.value = false }
}

async function loadCustomers() {
  const res = await request.get('/crm/customers', { params: { pool: 0, size: 999 } })
  customers.value = res.list || []
}

function openForm(row) {
  if (row) {
    form.value = { ...row }
  } else {
    form.value = { customer_id: null, visit_type: '客户', sign_time: '', sign_address: '', content: '' }
  }
  formVisible.value = true
}

async function saveForm() {
  if (!form.value.customer_id) return ElMessage.warning('请选择客户')
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/crm/visits/${form.value.id}`, form.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/crm/visits', form.value)
      ElMessage.success('新增成功')
    }
    formVisible.value = false
    loadData()
  } finally { saving.value = false }
}

async function doDelete(row) {
  await ElMessageBox.confirm('确定删除该拜访记录？', '删除确认', { type: 'warning' })
  await request.delete(`/crm/visits/${row.id}`)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(() => { loadData(); loadCustomers() })
</script>

<style scoped>
.search-bar { margin-bottom: 12px; }
</style>
