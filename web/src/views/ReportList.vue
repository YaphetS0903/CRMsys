<template>
  <div>
    <el-card shadow="never" class="search-bar">
      <el-row :gutter="12" align="middle">
        <el-col :span="6">
          <el-select v-model="typeFilter" placeholder="报告类型" clearable @change="loadData" style="width: 100%">
            <el-option v-for="t in ['日报','周报','月报']" :key="t" :label="t" :value="t" />
          </el-select>
        </el-col>
        <el-col :span="18" style="text-align: right">
          <el-button :loading="drafting" @click="generateDraft"><el-icon><MagicStick /></el-icon>生成今日草稿</el-button>
          <el-button type="primary" @click="openForm()">新增报告</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never">
      <el-table :data="filteredList" stripe v-loading="loading">
        <el-table-column prop="type" label="类型" :width="compactTable ? 64 : 80">
          <template #default="{ row }">
            <el-tag :type="reportTypeTag(row.type)" size="small">{{ row.type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="content" label="报告内容" :min-width="compactTable ? 170 : 300" show-overflow-tooltip />
        <el-table-column prop="submit_time" label="提交时间" :width="compactTable ? 118 : 150" />
        <el-table-column v-if="!compactTable" prop="status" label="状态" width="80">
          <template #default="{ row }">
            <el-tag size="small" type="success">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="!compactTable" prop="owner_name" label="提交人" width="80" />
        <el-table-column label="操作" :width="compactTable ? 94 : 140">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openForm(row)">编辑</el-button>
            <el-button type="danger" link size="small" @click="doDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑报告' : '新增报告'" width="600px" destroy-on-close>
      <el-form :model="form" label-width="80px">
        <el-form-item label="报告类型" required>
          <el-radio-group v-model="form.type">
            <el-radio-button value="日报">日报</el-radio-button>
            <el-radio-button value="周报">周报</el-radio-button>
            <el-radio-button value="月报">月报</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="提交时间">
          <el-date-picker v-model="form.submit_time" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择时间" style="width: 100%" />
        </el-form-item>
        <el-form-item label="报告内容" required>
          <el-input v-model="form.content" type="textarea" :rows="8" placeholder="请输入工作报告内容" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useCompactTable } from '../composables/useCompactTable'

const { compactTable } = useCompactTable()

const list = ref([])
const typeFilter = ref('')
const loading = ref(false)

const formVisible = ref(false)
const saving = ref(false)
const drafting = ref(false)
const form = ref({})

const filteredList = computed(() => {
  if (!typeFilter.value) return list.value
  return list.value.filter(r => r.type === typeFilter.value)
})

function reportTypeTag(t) { return { '日报': '', '周报': 'warning', '月报': 'success' }[t] || '' }

async function loadData() {
  loading.value = true
  try { list.value = await request.get('/crm/reports') }
  finally { loading.value = false }
}

function openForm(row) {
  if (row) {
    form.value = { ...row }
  } else {
    form.value = { type: '日报', content: '', submit_time: '' }
  }
  formVisible.value = true
}

async function generateDraft() {
  drafting.value = true
  try {
    const res = await request.get('/crm/reports/daily-draft')
    form.value = { type: '日报', content: res.content || '', submit_time: '' }
    formVisible.value = true
    ElMessage.success('今日业务记录已生成草稿，请检查后提交')
  } finally { drafting.value = false }
}

async function saveForm() {
  if (!form.value.content) return ElMessage.warning('请输入报告内容')
  saving.value = true
  try {
    if (form.value.id) {
      await request.put(`/crm/reports/${form.value.id}`, form.value)
      ElMessage.success('编辑成功')
    } else {
      await request.post('/crm/reports', form.value)
      ElMessage.success('提交成功')
    }
    formVisible.value = false
    loadData()
  } finally { saving.value = false }
}

async function doDelete(row) {
  await ElMessageBox.confirm('确定删除该工作报告？', '删除确认', { type: 'warning' })
  await request.delete(`/crm/reports/${row.id}`)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(loadData)
</script>

<style scoped>
.search-bar { margin-bottom: 12px; }
</style>
