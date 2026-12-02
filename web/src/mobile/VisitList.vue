<template>
  <div>
    <div class="m-search">
      <el-input v-model="kw" placeholder="搜索拜访内容/地点" clearable @keyup.enter="reload" @clear="reload">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button @click="reload">搜索</el-button>
    </div>

    <div v-if="list.length === 0 && !loading" class="m-empty">暂无拜访记录</div>

    <div v-for="v in list" :key="v.id" class="m-card">
      <div class="m-row">
        <span class="m-name">{{ v.customer_name }}</span>
        <el-tag size="small" effect="plain">{{ v.visit_type }}</el-tag>
      </div>
      <div class="m-sub">{{ v.sign_address || '未填地点' }}</div>
      <div class="m-sub" style="margin-top:4px;color:#a9aeb5;">{{ v.sign_time }} · {{ v.content || '' }}</div>
    </div>

    <div class="m-fab">
      <el-button type="primary" circle @click="openForm()"><el-icon><Plus /></el-icon></el-button>
    </div>

    <el-dialog v-model="visible" title="拜访签到" class="m-form">
      <el-form :model="form" label-width="84px">
        <el-form-item label="客户">
          <el-select v-model="form.customer_id" filterable remote :remote-method="searchCust" placeholder="搜索客户" style="width:100%">
            <el-option v-for="o in custOptions" :key="o.id" :label="o.name" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.visit_type" style="width:100%">
            <el-option v-for="t in ['客户','供应商','其他']" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="地点">
          <el-input v-model="form.sign_address" placeholder="自动定位或手工填写">
            <template #append><el-button :loading="locating" @click="locate"><el-icon><Location /></el-icon></el-button></template>
          </el-input>
        </el-form-item>
        <el-form-item label="内容"><el-input v-model="form.content" type="textarea" :rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">签到</el-button>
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
const locating = ref(false)

const form = ref(blank())
function blank() { return { customer_id: null, visit_type: '客户', sign_address: '', content: '' } }

function openForm(customerId = null, customerName = '') {
  form.value = blank()
  if (customerId) {
    form.value.customer_id = Number(customerId)
    custOptions.value = [{ id: Number(customerId), name: customerName }]
  }
  visible.value = true
  locate()
}

async function locate() {
  if (!window.isSecureContext) {
    ElMessage.warning('手机自动定位需要 HTTPS，当前可先手工填写地点')
    return
  }
  if (!navigator.geolocation) return ElMessage.warning('当前浏览器不支持定位')
  locating.value = true
  navigator.geolocation.getCurrentPosition(async (position) => {
    try {
      const res = await request.get('/crm/visits/reverse-geocode', { params: {
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
      } })
      form.value.sign_address = res.address
      ElMessage.success(res.resolved ? '已获取当前位置' : '已记录 GPS 坐标')
    } finally { locating.value = false }
  }, () => {
    locating.value = false
    ElMessage.warning('定位失败，请允许位置权限或手工填写')
  }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 })
}

async function reload() {
  loading.value = true
  try { const res = await request.get('/crm/visits', { params: { search: kw.value } }); list.value = res || [] }
  finally { loading.value = false }
}
async function searchCust(q) {
  try { const res = await request.get('/crm/customers', { params: { search: q, size: 20, pool: 0 } }); custOptions.value = res?.list || [] } catch (e) {}
}
async function save() {
  if (!form.value.customer_id) return ElMessage.warning('请选择客户')
  saving.value = true
  try { await request.post('/crm/visits', form.value); ElMessage.success('签到成功'); visible.value = false; form.value = blank(); await reload() }
  finally { saving.value = false }
}

onMounted(async () => {
  await reload()
  if (route.query.customerId) openForm(route.query.customerId, route.query.customerName || '')
})
</script>
