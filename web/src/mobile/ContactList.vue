<template>
  <div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索联系人/手机号" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">暂无联系人</div>

    <div v-for="c in list" :key="c.id" class="m-card" @click="canManage(c) && openForm(c)">
      <div class="m-row">
        <span class="m-name">{{ c.name }} <small v-if="c.is_primary" style="color:#2f54eb;">主要</small></span>
        <el-tag size="small" effect="plain">{{ c.customer_name }}</el-tag>
      </div>
      <div class="m-sub">{{ c.title || '无职位' }} · {{ c.mobile || c.phone || '无电话' }} <span v-if="!canManage(c)">· 仅查看</span></div>
    </div>

    <div class="m-fab">
      <el-button type="primary" circle @click="openForm()"><el-icon><Plus /></el-icon></el-button>
    </div>

    <el-dialog v-model="visible" :title="editing ? '编辑联系人' : '新增联系人'" class="m-form">
      <el-form :model="form" label-width="84px">
        <el-form-item label="所属客户">
          <el-select v-model="form.customer_id" filterable remote :remote-method="searchCust" placeholder="搜索并选择客户" style="width:100%" :disabled="editing">
            <el-option v-for="o in custOptions" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="姓名"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="职位"><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="手机"><el-input v-model="form.mobile" /></el-form-item>
        <el-form-item label="电话"><el-input v-model="form.phone" /></el-form-item>
        <el-form-item label="邮箱"><el-input v-model="form.email" /></el-form-item>
        <el-form-item label="主要联系人">
          <el-switch v-model="form.is_primary" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button v-if="editing && canManage(form)" type="danger" plain @click="remove">删除</el-button>
        <el-button v-if="!editing || canManage(form)" type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'

const kw = ref('')
const list = ref([])
const loading = ref(false)
const visible = ref(false)
const editing = ref(false)
const saving = ref(false)
const custOptions = ref([])
const store = useUserStore()

const form = ref(blank())
function blank() { return { id: null, customer_id: null, name: '', title: '', phone: '', mobile: '', email: '', is_primary: 0 } }
function canManage(row) { return store.isAdmin || row.owner_id === store.user?.id }

async function reload() {
  loading.value = true
  try {
    const res = await request.get('/crm/contacts', { params: { search: kw.value } })
    list.value = res || []
  } finally { loading.value = false }
}

async function searchCust(q) {
  try {
    const res = await request.get('/crm/customers', { params: { search: q, size: 20, pool: 0 } })
    custOptions.value = res?.list || []
  } catch (e) {}
}

function openForm(c) {
  if (c) {
    editing.value = true
    form.value = { ...blank(), ...c }
    custOptions.value = c.customer_id ? [{ id: c.customer_id, name: c.customer_name }] : []
  } else {
    editing.value = false
    form.value = blank()
    custOptions.value = []
  }
  visible.value = true
}

async function save() {
  if (!form.value.customer_id) return ElMessage.warning('请选择所属客户')
  if (!form.value.name) return ElMessage.warning('请填写姓名')
  saving.value = true
  try {
    if (editing.value) await request.put('/crm/contacts/' + form.value.id, form.value)
    else await request.post('/crm/contacts', form.value)
    ElMessage.success('已保存')
    visible.value = false
    await reload()
  } finally { saving.value = false }
}

async function remove() {
  await ElMessageBox.confirm('确定删除该联系人？', '提示', { type: 'warning' })
  await request.delete('/crm/contacts/' + form.value.id)
  ElMessage.success('已删除')
  visible.value = false
  await reload()
}

onMounted(reload)
</script>
