<template>
  <div class="contract-attachments">
    <el-upload ref="picker" :auto-upload="false" :show-file-list="false" :on-change="addFile" :disabled="disabled || busy" accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.zip" multiple>
      <el-button :disabled="disabled || busy"><el-icon><Upload /></el-icon>上传附件</el-button>
    </el-upload>
    <p class="attachment-hint">支持 PDF、Word、Excel、图片、ZIP，单个文件不超过10MB</p>
    <ul v-if="existing.length || pending.length" class="attachment-list">
      <li v-for="file in existing" :key="'saved-' + file.id">
        <span class="attachment-name" :title="file.filename">{{ file.filename }}</span>
        <el-button type="primary" link :disabled="disabled || busy" @click="download(file)">下载</el-button>
        <el-button type="danger" link :disabled="disabled || busy" @click="removeSaved(file)">删除</el-button>
      </li>
      <li v-for="file in pending" :key="file.uid">
        <span class="attachment-name" :title="file.name">{{ file.name }}</span>
        <span class="attachment-pending">待保存</span>
        <el-button type="danger" link :disabled="disabled || busy" @click="pending = pending.filter(item => item.uid !== file.uid)">移除</el-button>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'

const props = defineProps({ contractId: Number, attachments: { type: Array, default: () => [] }, disabled: Boolean })
const picker = ref(null)
const existing = ref([])
const pending = ref([])
const removed = ref([])
const busy = ref(false)
watch(() => props.attachments, files => { existing.value = [...files] }, { immediate: true })

function addFile(file) {
  picker.value?.clearFiles()
  if (!/\.(pdf|docx?|xlsx?|jpe?g|png|zip)$/i.test(file.name)) return ElMessage.warning('请上传 PDF、Word、Excel、图片或 ZIP 文件')
  if (!file.size) return ElMessage.warning('不能上传空文件')
  if (file.size > 10 * 1024 * 1024) return ElMessage.warning('单个附件不能超过10MB')
  pending.value.push(file)
}

async function removeSaved(file) {
  const confirmed = await ElMessageBox.confirm(`保存合同后将删除附件「${file.filename}」，确定继续吗？`, '删除附件', {
    type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消'
  }).then(() => true, () => false)
  if (!confirmed) return
  removed.value.push(file.id)
  existing.value = existing.value.filter(item => item.id !== file.id)
}

async function download(file) {
  if (busy.value) return
  busy.value = true
  try {
    const blob = await request.get(`/crm/contracts/${props.contractId}/attachments/${file.id}`, { responseType: 'blob', timeout: 120000 })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = file.filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 10000)
  } catch { /* 请求拦截器提示下载错误。 */ }
  finally { busy.value = false }
}

async function save(id) {
  if (busy.value) throw new Error('附件正在处理，请稍后保存')
  busy.value = true
  try {
    for (const file of [...pending.value]) {
      const body = new FormData()
      body.append('file', file.raw)
      const saved = await request.post(`/crm/contracts/${id}/attachments`, body, { timeout: 120000 })
      existing.value.push(saved)
      pending.value = pending.value.filter(item => item.uid !== file.uid)
    }
    for (const aid of [...removed.value]) {
      await request.delete(`/crm/contracts/${id}/attachments/${aid}`)
      removed.value = removed.value.filter(value => value !== aid)
    }
  } catch (error) {
    ElMessage.warning('合同已保存，部分附件处理失败。请保留此窗口，重新点击保存以重试附件。')
    throw error
  } finally { busy.value = false }
}
defineExpose({ save, busy })
</script>

<style scoped>
.contract-attachments { width:100%; min-width:0; }
.attachment-hint { margin:6px 0 0; color:var(--tr-text-secondary); font-size:12px; line-height:1.5; overflow-wrap:anywhere; }
.attachment-list { margin:10px 0 0; padding:0; list-style:none; }
.attachment-list li { display:flex; align-items:center; gap:8px; min-width:0; padding:5px 0; border-bottom:1px solid var(--tr-border); }
.attachment-name { flex:1; min-width:0; overflow-wrap:anywhere; line-height:1.5; }
.attachment-list .el-button { flex-shrink:0; margin-left:0; }
.attachment-pending { flex-shrink:0; color:var(--tr-text-secondary); font-size:12px; }
</style>

<style>
.contract-form-dialog { display:flex; flex-direction:column; max-height:90vh; }
.contract-form-dialog .el-dialog__body { min-height:0; overflow-y:auto; }
.contract-form-dialog .el-dialog__header, .contract-form-dialog .el-dialog__footer { flex-shrink:0; }
</style>
