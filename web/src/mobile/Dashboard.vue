<template>
  <div>
    <div class="m-welcome">
      <div>
        <div class="m-eyebrow">今日工作</div>
        <div class="m-welcome-title">欢迎回来，{{ d.user_name || '同事' }}</div>
      </div>
      <el-icon class="m-welcome-icon"><Odometer /></el-icon>
    </div>
    <div class="m-relation-card">
      <div class="m-relation-head"><div><span>RELATION MAP</span><strong>客户推进链</strong></div><small>业务闭环</small></div>
      <div class="m-relation-list">
        <div v-for="node in lifecycleNodes" :key="node.key" class="m-relation-node" :class="node.tone" @click="go(node.path)">
          <div class="m-relation-icon"><el-icon><component :is="node.icon" /></el-icon></div>
          <div class="m-relation-copy"><span>{{ node.label }}</span><strong>{{ node.value }}</strong><small>{{ node.note }}</small></div>
          <el-icon class="m-relation-arrow"><ArrowRight /></el-icon>
        </div>
      </div>
    </div>
    <div class="m-section-title" style="margin-top:16px;">今日概览 <span class="m-section-link" @click="go('report')">查看日报 <el-icon><ArrowRight /></el-icon></span></div>
    <div class="m-grid">
      <div class="m-stat" @click="go('customer')">
        <div class="m-num">{{ d.customer_count }}</div><div class="m-label">我的客户</div>
      </div>
      <div class="m-stat green" @click="go('customer')">
        <div class="m-num">{{ d.deal_count }}</div><div class="m-label">成交客户</div>
      </div>
      <div class="m-stat" @click="go('contract')">
        <div class="m-num">{{ fmt(d.contract_amount) }}</div><div class="m-label">合同总额(元)</div>
      </div>
      <div class="m-stat green" @click="go('payment')">
        <div class="m-num">{{ fmt(d.paid_amount) }}</div><div class="m-label">已回款(元)</div>
      </div>
      <div class="m-stat warn" @click="go('payment')">
        <div class="m-num">{{ fmt(d.unpaid_amount) }}</div><div class="m-label">待回款(元)</div>
      </div>
      <div class="m-stat danger" @click="go('payment')">
        <div class="m-num">{{ d.overdue_count }}</div><div class="m-label">逾期期次</div>
      </div>
      <div class="m-stat warn" @click="go('contract')">
        <div class="m-num">{{ d.pending_count }}</div><div class="m-label">待处理合同</div>
      </div>
      <div class="m-stat" @click="go('pool')">
        <div class="m-num">{{ d.pool_count }}</div><div class="m-label">公海客户</div>
      </div>
    </div>

    <div class="m-section-title">销售趋势（近 6 个月）</div>
    <div class="m-card m-chart-card" style="padding:8px 10px;">
      <div ref="chartRef" style="height:220px;"></div>
    </div>

    <div class="m-section-title">马上处理</div>
    <div class="m-quick">
      <div class="m-q primary-q" @click="go('customer')"><el-icon><User /></el-icon><span>新增客户</span></div>
      <div class="m-q" @click="go('visit')"><el-icon><LocationFilled /></el-icon><span>拜访签到</span></div>
      <div class="m-q" @click="go('followup')"><el-icon><ChatLineSquare /></el-icon><span>写跟进</span></div>
      <div class="m-q" @click="go('contract')"><el-icon><Document /></el-icon><span>新建合同</span></div>
    </div>

    <div class="m-section-title">待处理事项</div>
    <div v-if="d.pending_contracts && d.pending_contracts.length">
      <div v-for="c in d.pending_contracts" :key="c.id" class="m-card" @click="go('contract')">
        <div class="m-row"><span class="m-name">{{ c.title }}</span></div>
        <div class="m-sub">客户：{{ c.customer }}</div>
      </div>
    </div>
    <div v-else class="m-empty">今天没有待处理合同</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import request from '../api'

const router = useRouter()
const d = ref({
  customer_count: 0, pool_count: 0, deal_count: 0, contract_count: 0,
  contract_amount: 0, paid_amount: 0, unpaid_amount: 0, followup_count: 0,
  visit_count: 0, pending_count: 0, overdue_count: 0, pending_contracts: []
})
const chartRef = ref(null)
let chart = null

const lifecycleNodes = computed(() => [
  { key: 'customer', label: '客户资产', value: d.value.customer_count || 0, note: '在管客户', icon: 'User', tone: 'primary', path: 'customer' },
  { key: 'activity', label: '互动触点', value: (d.value.followup_count || 0) + (d.value.visit_count || 0), note: '跟进与拜访', icon: 'ChatLineSquare', tone: 'cyan', path: 'followup' },
  { key: 'contract', label: '合同推进', value: d.value.contract_count || 0, note: `${d.value.pending_count || 0} 项待处理`, icon: 'Document', tone: 'amber', path: 'contract' },
  { key: 'payment', label: '回款闭环', value: `¥${compact(d.value.paid_amount || 0)}`, note: `${d.value.overdue_count || 0} 项逾期`, icon: 'Wallet', tone: 'rose', path: 'payment' },
])

function fmt(n) {
  return (Number(n) || 0).toLocaleString('zh-CN', { maximumFractionDigits: 0 })
}
function compact(n) {
  const amount = Number(n) || 0
  return amount >= 10000 ? `${(amount / 10000).toFixed(amount >= 100000 ? 0 : 1)}万` : amount.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
}
function go(name) { router.push('/m/' + name) }

function renderChart(trend) {
  if (!chartRef.value) return
  chart = echarts.init(chartRef.value)
  chart.setOption({
    tooltip: { trigger: 'axis', valueFormatter: (v) => Number(v || 0).toLocaleString('zh-CN') + ' 元' },
    legend: { data: ['签约额', '回款额'], bottom: 0, textStyle: { color: '#526174', fontSize: 11 } },
    grid: { left: 6, right: 14, top: 16, bottom: 28, containLabel: true },
    xAxis: {
      type: 'category', data: trend.months, boundaryGap: false,
      axisLabel: { fontSize: 10, color: '#7a8798' },
      axisLine: { lineStyle: { color: '#c5d0d5' } }
    },
    yAxis: {
      type: 'value',
      axisLabel: { fontSize: 10, color: '#7a8798', formatter: (v) => v >= 10000 ? (v / 10000) + '万' : v },
      splitLine: { lineStyle: { color: '#e1e8ea' } }
    },
    series: [
      {
        name: '签约额', type: 'line', smooth: true, data: trend.contract,
        symbol: 'circle', symbolSize: 6, lineStyle: { width: 2, color: '#0f766e' },
        itemStyle: { color: '#0f766e' },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(15,118,110,.2)' }, { offset: 1, color: 'rgba(15,118,110,0)' }]) }
      },
      {
        name: '回款额', type: 'line', smooth: true, data: trend.paid,
        symbol: 'circle', symbolSize: 6, lineStyle: { width: 2, color: '#c87a28' },
        itemStyle: { color: '#c87a28' }
      }
    ]
  })
}

function handleResize() { chart?.resize() }

onMounted(async () => {
  try { const res = await request.get('/crm/dashboard'); if (res) d.value = res } catch (e) {}
  try {
    const trend = await request.get('/crm/dashboard/trend')
    if (trend && trend.months && trend.months.length) renderChart(trend)
  } catch (e) {}
  window.addEventListener('resize', handleResize)
})
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<style scoped>
.m-welcome {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 16px;
  color: var(--tr-text);
  background: rgba(255,255,255,.9);
  backdrop-filter: blur(14px);
  border-radius: 8px;
}
.m-eyebrow { font-size: 11px; color: var(--tr-primary); margin-bottom: 5px; }
.m-welcome-title { font-size: 17px; font-weight: 650; }
.m-welcome-icon { font-size: 30px; color: var(--tr-primary); }
.m-chart-card { overflow: hidden; }
.m-section-link { display:flex; align-items:center; gap:2px; color:var(--tr-primary); font-size:11px; font-weight:500; }
.m-section-link .el-icon { font-size:12px; }
.primary-q { background:var(--tr-primary-bg) !important; border-color:var(--tr-border-strong) !important; }
.m-relation-card { margin-top:14px; padding:14px; border:1px solid var(--tr-border); border-radius:8px; background:rgba(255,255,255,.9); box-shadow:0 8px 18px rgba(71,85,105,.1); backdrop-filter:blur(15px); }
.m-relation-head { display:flex; align-items:flex-end; justify-content:space-between; margin-bottom:10px; }.m-relation-head div { display:flex; flex-direction:column; gap:3px; }.m-relation-head span { color:var(--tr-primary); font-size:9px; letter-spacing:1.3px; font-weight:700; }.m-relation-head strong { color:var(--tr-text); font-size:14px; }.m-relation-head small { color:var(--tr-text-muted); font-size:10px; }
.m-relation-list { display:grid; gap:7px; }.m-relation-node { display:flex; align-items:center; gap:10px; min-width:0; padding:10px; border:1px solid var(--tr-border); border-radius:6px; background:rgba(248,250,252,.86); }.m-relation-icon { width:30px; height:30px; display:flex; align-items:center; justify-content:center; border-radius:5px; flex-shrink:0; }.m-relation-node.primary .m-relation-icon { color:var(--tr-primary); background:var(--tr-primary-light); }.m-relation-node.cyan .m-relation-icon { color:#178f72; background:rgba(23,143,114,.12); }.m-relation-node.amber .m-relation-icon { color:#c87a28; background:rgba(200,122,40,.12); }.m-relation-node.rose .m-relation-icon { color:#d14d5d; background:rgba(209,77,93,.1); }.m-relation-copy { min-width:0; display:flex; flex-direction:column; }.m-relation-copy span { color:var(--tr-text-muted); font-size:10px; }.m-relation-copy strong { color:var(--tr-text); font-size:15px; line-height:1.2; margin-top:2px; }.m-relation-copy small { color:var(--tr-text-muted); font-size:9px; margin-top:2px; }.m-relation-arrow { margin-left:auto; color:#91a0a7; }
</style>
