<template>
  <div>
    <div class="m-toolbar" style="justify-content:flex-end;">
      <el-button type="primary" plain :loading="drafting" @click="generateDraft"><el-icon><MagicStick /></el-icon>生成今日草稿</el-button>
    </div>
    <div v-if="list.length === 0 && !loading" class="m-empty">暂无工作报告</div>

    <div v-for="r in list" :key="r.id" class="m-card">
      <div class="m-row">
        <span class="m-name">{{ r.type }}</span>
        <el-tag size="small" effect="plain">{{ r.submit_time }}</el-tag>
      </div>
      <div class="m-sub" style="margin-top:6px;white-space:pre-wrap;">{{ r.content || '（无内容）' }}</div>
    </div>

    <div class="m-fab">
      <el-button type="primary" circle @click="openForm"><el-icon><Plus /></el-icon></el-button>
    </div>

    <el-dialog v-model="visible" title="写工作报告" class="m-form">
      <el-form :model="form" label-width="84px">
        <el-form-item label="类型">
          <el-select v-model="form.type" style="width:100%">
            <el-option v-for="t in ['日报','周报','月报']" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="内容"><el-input v-model="form.content" type="textarea" :rows="5" placeholder="今日/本周工作内容与计划" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../api'

const list = ref([])
const loading = ref(false)
const visible = ref(false)
const saving = ref(false)
const drafting = ref(false)
const form = ref({ type: '日报', content: '' })

function openForm() {
  form.value = { type: '日报', content: '' }
  visible.value = true
}

async function generateDraft() {
  drafting.value = true
  try {
    const res = await request.get('/crm/reports/daily-draft')
    form.value = { type: '日报', content: res.content || '' }
    visible.value = true
    ElMessage.success('今日工作已自动汇总，请补充后提交')
  } finally { drafting.value = false }
}

async function reload() {
  loading.value = true
  try { const res = await request.get('/crm/reports'); list.value = res || [] } finally { loading.value = false }
}
async function save() {
  if (!form.value.content) return ElMessage.warning('请填写内容')
  saving.value = true
  try { await request.post('/crm/reports', form.value); ElMessage.success('已提交'); visible.value = false; form.value = { type: '日报', content: '' }; await reload() }
  finally { saving.value = false }
}

onMounted(reload)
</script>
