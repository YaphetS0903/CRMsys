<template>
  <section class="property-finance" aria-label="物业回款结果">
    <div class="panel-heading"><h3>物业回款结果</h3><el-button :loading="loading" @click="load">刷新同步状态</el-button></div>
    <p v-if="loading" role="status">正在核对收款入口与同步状态…</p>
    <el-alert v-if="error" type="error" :closable="false" title="暂时无法读取物业回款状态" description="请点击刷新同步状态重试。核对完成前暂停在 CRM 登记到账。" show-icon />
    <template v-else-if="status">
      <p v-if="!status.enabled">两系统尚未启用正式对接。现有回款记录继续保留。</p>
      <p v-else-if="status.finance_readonly">财务统一在物业系统确认到账，以下为物业回传结果；历史 CRM 到账记录仍保留。</p>
      <p v-else>成交信息交给物业核对；计划于 {{ status.cutover }} 切换收款登记。</p>
      <el-alert v-if="pendingCount" type="warning" :closable="false" :title="`${pendingCount} 位成交客户尚未完成同步`" description="系统会自动重试；尚未核对的合同不会自动转为正式账单。" show-icon />
      <el-table v-if="status.enabled" :data="items" size="small" :empty-text="status.finance_readonly ? '尚无已关联的物业回款结果，请核对合同关联和同步状态' : '合同关联并经物业核对后显示回款结果'">
        <el-table-column prop="customer_name" label="客户" min-width="160" />
        <el-table-column prop="contract_title" label="合同" min-width="180" />
        <el-table-column v-for="column in columns" :key="column.key" :label="column.label" min-width="140" align="right"><template #default="{ row }">{{ money(row.summary[column.key]) }}</template></el-table-column>
        <el-table-column prop="as_of" label="核对日期" width="120" />
      </el-table>
    </template>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import request from '../api'
const emit = defineEmits(['authority-change'])
const loading = ref(false), error = ref(false), status = ref(null), items = ref([]), pendingCount = ref(0)
const columns = [{ key: 'contract_total', label: '合同总额' }, { key: 'current_due', label: '本期应收' }, { key: 'cumulative_due', label: '累计应收' }, { key: 'received', label: '已收' }, { key: 'unpaid', label: '未收' }, { key: 'overdue', label: '逾期未收' }, { key: 'deposit_due', label: '押金应收' }, { key: 'deposit_received', label: '押金已收' }]
const money = value => Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
async function load() {
  if (loading.value) return
  loading.value = true; error.value = false
  try {
    const current = await request.get('/crm/property/status')
    status.value = current
    pendingCount.value = current.items.filter(i => i.status !== 'DELIVERED').length
    emit('authority-change', current.finance_readonly)
    items.value = current.enabled ? await request.get('/crm/property/finance') : []
  } catch { error.value = true; emit('authority-change', true) }
  finally { loading.value = false }
}
onMounted(load)
</script>

<style scoped>
.property-finance { margin-bottom: 24px; padding: 18px; border: 1px solid #dce5e0; border-radius: 8px; background: white; }
.panel-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.panel-heading h3 { margin: 0; }
.property-finance p { color: #52635b; line-height: 1.65; }
</style>
