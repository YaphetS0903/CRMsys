<template>
  <div class="property-selection">
    <p>选择合同所属园区、租售类型和房源，交给物业核对。个人／公司按签约主体选择。</p>
    <p v-if="!contractId">先保存合同，再补充物业关联。</p>
    <template v-else>
      <el-button v-if="!loaded" :loading="loading" @click="load">加载物业园区与房源</el-button>
      <p v-if="message" role="status">{{ message }}</p>
      <template v-if="loaded">
        <section v-if="profile" class="property-party" aria-label="物业签约主体档案">
          <h3>物业签约主体档案</h3><p>{{ profile.name }} · {{ profile.type === 'PERSON' ? '个人' : '公司' }}</p>
          <p>联系人：{{ profile.contact_name }} · {{ profile.phone }}</p>
          <p v-if="profile.document_no">{{ profile.type === 'PERSON' ? '证件号码' : '统一信用代码' }}：{{ profile.type === 'PERSON' ? '尾号 ' + profile.document_no.slice(-4) : profile.document_no }}</p>
          <p v-if="profile.legal_representative">法定代表人：{{ profile.legal_representative }}</p><p v-if="profile.address">联系地址：{{ profile.address }}</p>
          <p>本合同由物业核对后归档，园区与房源以物业合同为准。</p>
        </section>
        <label>签约主体</label>
        <el-select v-model="form.party_type" :disabled="!!profile" aria-label="签约主体"><el-option label="公司" value="COMPANY" /><el-option label="个人" value="PERSON" /></el-select>
        <label>业务类型</label>
        <el-select v-model="form.business_model" :disabled="!!profile" aria-label="业务类型"><el-option label="出租" value="LEASE" /><el-option label="出售" value="SALE" /></el-select>
        <label>园区</label>
        <el-select v-model="form.park_id" :disabled="!!profile" filterable aria-label="物业园区" @change="form.room_ids = []"><el-option v-for="p in parks" :key="p.id" :label="p.name" :value="String(p.id)" /></el-select>
        <label>相关房源</label>
        <el-select v-model="form.room_ids" :disabled="!!profile" multiple filterable aria-label="合同相关房源" placeholder="选择房源，可多选"><el-option v-for="r in rooms.filter(r => String(r.park_id) === form.park_id)" :key="r.id" :label="r.name" :value="String(r.id)" /></el-select>
        <p v-if="form.park_id && !form.room_ids.length">尚未选择房源，物业核对时仍需补齐。</p>
        <el-button v-if="!profile" :loading="saving" :disabled="!form.park_id || !form.party_type || !form.business_model" @click="save">保存物业关联</el-button>
      </template>
    </template>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import request from '../api'
const props = defineProps({ contractId: { type: [Number, String], default: undefined } })
const loading = ref(false), saving = ref(false), loaded = ref(false), parks = ref([]), rooms = ref([]), message = ref('')
const form = ref({ park_id: '', party_type: '', business_model: '', room_ids: [] })
const profile = ref(null)
let generation = 0
watch(() => props.contractId, () => { generation++; loaded.value = false; loading.value = false; profile.value = null; message.value = ''; form.value = { park_id: '', party_type: '', business_model: '', room_ids: [] } })
async function load() {
  const current = ++generation
  loading.value = true; message.value = ''
  try {
    const [catalog, selected, party] = await Promise.all([request.get('/crm/property/catalog'), request.get(`/crm/property/contracts/${props.contractId}/selection`), request.get(`/crm/property/contracts/${props.contractId}/party-profile`)])
    if (current !== generation) return
    parks.value = catalog.parks; rooms.value = catalog.rooms
    profile.value = party
    if (selected) form.value = selected
    loaded.value = true
  } catch { message.value = '物业关联未加载，请检查连接后重试。' }
  finally { if (current === generation) loading.value = false }
}
async function save() {
  const current = generation
  saving.value = true; message.value = ''
  try {
    await request.put(`/crm/property/contracts/${props.contractId}/selection`, form.value)
    if (current === generation) message.value = '已保存，成交后自动交给物业核对。'
  } catch { if (current === generation) message.value = '保存失败，填写内容已保留，可重试。' }
  finally { saving.value = false }
}
</script>

<style scoped>
.property-selection { width: 100%; display: grid; gap: 8px; }
.property-selection p { margin: 0 0 8px; color: #52635b; line-height: 1.6; }
.property-selection label { font-size: 13px; color: #37483f; }
.property-selection .el-select { width: 100%; }
.property-party { border-bottom: 1px solid #dce5e0; padding-bottom: 16px; margin-bottom: 12px; overflow-wrap: anywhere; }
.property-party h3 { margin: 0 0 12px; font-size: 15px; color: #18362f; }
</style>
