<template>
  <div class="dashboard">
    <div class="dashboard-intro">
      <div>
        <div class="dashboard-eyebrow">TODAY'S WORKSPACE</div>
        <h2>欢迎回来，{{ userName }}</h2>
        <p>这里汇总了客户开发、合同推进和回款进度。</p>
      </div>
      <div class="dashboard-actions">
        <el-button @click="$router.push('/visit')"><el-icon><Location /></el-icon>拜访签到</el-button>
        <el-button type="primary" @click="$router.push('/quick-add')"><el-icon><Plus /></el-icon>快捷新增</el-button>
      </div>
    </div>

    <section class="relation-workbench">
      <div class="relation-heading">
        <div>
          <span class="relation-kicker">CRM RELATION MAP</span>
          <h3>客户推进关系链</h3>
        </div>
        <span class="relation-caption">从客户资产到回款闭环</span>
      </div>
      <div class="relation-track">
        <template v-for="(node, index) in lifecycleNodes" :key="node.key">
          <div class="relation-node" :class="node.tone" @click="$router.push(node.path)">
            <div class="relation-icon"><el-icon><component :is="node.icon" /></el-icon></div>
            <div class="relation-copy">
              <span>{{ node.label }}</span>
              <strong>{{ node.value }}</strong>
              <small>{{ node.note }}</small>
            </div>
          </div>
          <div v-if="index < lifecycleNodes.length - 1" class="relation-link">
            <span></span><el-icon><ArrowRight /></el-icon>
          </div>
        </template>
      </div>
    </section>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="4" :xs="12" v-for="item in statCards" :key="item.key">
        <div class="stat-card" :class="item.cls">
          <div class="stat-icon-wrap" :style="{ background: item.iconBg }">
            <el-icon :size="22" :color="item.iconColor"><component :is="item.icon" /></el-icon>
          </div>
          <div class="stat-body">
            <div class="stat-num" :style="{ color: item.numColor }">{{ item.value }}</div>
            <div class="stat-label">{{ item.label }}</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 金额统计 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="8" :xs="24" v-for="item in moneyCards" :key="item.key">
        <div class="money-card" :class="item.cls">
          <div class="money-header">
            <span class="money-label">{{ item.label }}</span>
            <el-icon :size="20" :color="item.iconColor"><component :is="item.icon" /></el-icon>
          </div>
          <div class="money-amount" :style="{ color: item.numColor }">¥{{ formatMoney(item.value) }}</div>
          <div class="money-bar-wrap">
            <div class="money-bar" :style="{ width: item.bar + '%', background: item.barColor }"></div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 图表与待处理合同 -->
    <el-row :gutter="16">
      <el-col :span="14" :xs="24">
        <el-card shadow="hover">
          <template #header>
            <div class="card-header"><el-icon :size="18" color="#38c9bd"><PieChart /></el-icon><span>回款进度</span></div>
          </template>
          <div ref="chartRef" style="height: 320px"></div>
        </el-card>
      </el-col>
      <el-col :span="10" :xs="24">
        <el-card shadow="hover" class="pending-card">
          <template #header>
            <div class="card-header">
              <el-icon :size="18" color="#f0a85b"><Bell /></el-icon><span>待处理合同</span>
              <el-tag v-if="data.pending_count" type="warning" size="small" round>{{ data.pending_count }}</el-tag>
            </div>
          </template>
          <div v-if="data.pending_contracts?.length" class="pending-list">
            <div v-for="c in data.pending_contracts" :key="c.id" class="pending-item" @click="$router.push('/contract')">
              <div class="pending-info">
                <div class="pending-title">{{ c.title }}</div>
                <div class="pending-customer">{{ c.customer }}</div>
              </div>
              <el-icon color="#c0c4cc"><ArrowRight /></el-icon>
            </div>
          </div>
          <el-empty v-else description="暂无待处理合同" :image-size="80" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 活动统计 -->
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :span="12" :xs="24">
        <el-card shadow="hover">
          <template #header>
            <div class="card-header"><el-icon :size="18" color="#0f766e"><DataLine /></el-icon><span>活动统计</span></div>
          </template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="跟进次数">{{ data.followup_count || 0 }}</el-descriptions-item>
            <el-descriptions-item label="拜访次数">{{ data.visit_count || 0 }}</el-descriptions-item>
            <el-descriptions-item label="目标金额">¥{{ formatMoney(data.target_amount || 0) }}</el-descriptions-item>
            <el-descriptions-item label="完成率">
              <span :style="{ color: completionRate >= 80 ? '#38c9bd' : completionRate >= 50 ? '#f0a85b' : '#f06f79' }">{{ completionRate }}%</span>
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref, computed } from 'vue'
import * as echarts from 'echarts'
import request from '../api'
import { useUserStore } from '../store/user'

const data = ref({})
const store = useUserStore()
const chartRef = ref(null)
let chart = null
const userName = computed(() => store.user?.display_name || store.user?.username || '同事')

const completionRate = computed(() => {
  const target = data.value.target_amount || 0
  const paid = data.value.paid_amount || 0
  if (!target) return 0
  return Math.min(100, Math.round((paid / target) * 100))
})

const lifecycleNodes = computed(() => [
  { key: 'customer', label: '客户资产', value: data.value.customer_count || 0, note: '在管客户', icon: 'User', tone: 'primary', path: '/customer' },
  { key: 'activity', label: '互动触点', value: (data.value.followup_count || 0) + (data.value.visit_count || 0), note: '跟进与拜访', icon: 'ChatLineSquare', tone: 'cyan', path: '/followup' },
  { key: 'contract', label: '合同推进', value: data.value.contract_count || 0, note: `${data.value.pending_count || 0} 项待处理`, icon: 'Document', tone: 'amber', path: '/contract' },
  { key: 'payment', label: '回款闭环', value: `¥${formatCompactMoney(data.value.paid_amount || 0)}`, note: `${data.value.overdue_count || 0} 项逾期`, icon: 'Wallet', tone: 'rose', path: '/payment' },
])

const statCards = computed(() => [
  { key: 'customer', label: '客户总数', value: data.value.customer_count || 0, icon: 'User', iconBg: 'rgba(15,118,110,.1)', iconColor: '#0f766e', numColor: '#172033', cls: '' },
  { key: 'deal', label: '成交客户', value: data.value.deal_count || 0, icon: 'SuccessFilled', iconBg: 'rgba(23,143,114,.1)', iconColor: '#178f72', numColor: '#116a57', cls: '' },
  { key: 'pool', label: '公海客户', value: data.value.pool_count || 0, icon: 'Box', iconBg: 'rgba(200,122,40,.1)', iconColor: '#c87a28', numColor: '#9a5c1c', cls: '' },
  { key: 'contract', label: '合同数量', value: data.value.contract_count || 0, icon: 'Document', iconBg: 'rgba(55,125,155,.1)', iconColor: '#377d9b', numColor: '#295e75', cls: '' },
  { key: 'pending', label: '待处理', value: data.value.pending_count || 0, icon: 'Bell', iconBg: 'rgba(200,122,40,.1)', iconColor: '#c87a28', numColor: '#9a5c1c', cls: 'warn' },
  { key: 'overdue', label: '逾期回款', value: data.value.overdue_count || 0, icon: 'WarningFilled', iconBg: 'rgba(209,77,93,.1)', iconColor: '#d14d5d', numColor: '#a83a48', cls: 'danger' },
])

const moneyCards = computed(() => {
  const total = data.value.contract_amount || 0
  const paid = data.value.paid_amount || 0
  const unpaid = data.value.unpaid_amount || 0
  return [
    { key: 'total', label: '合同总金额', value: total, icon: 'Wallet', iconColor: '#0f766e', numColor: '#172033', barColor: '#0f766e', bar: 100, cls: '' },
    { key: 'paid', label: '已回款金额', value: paid, icon: 'CircleCheck', iconColor: '#178f72', numColor: '#116a57', barColor: '#178f72', bar: total ? Math.round(paid / total * 100) : 0, cls: 'success' },
    { key: 'unpaid', label: '未回款金额', value: unpaid, icon: 'Clock', iconColor: '#d14d5d', numColor: '#a83a48', barColor: '#d14d5d', bar: total ? Math.round(unpaid / total * 100) : 0, cls: 'danger' },
  ]
})

function formatMoney(v) {
  return Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatCompactMoney(v) {
  const amount = Number(v) || 0
  if (amount >= 10000) return `${(amount / 10000).toFixed(amount >= 100000 ? 0 : 1)}万`
  return amount.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
}

function renderChart() {
  if (!chartRef.value) return
  chart = echarts.init(chartRef.value)
  const paid = data.value.paid_amount || 0
  const unpaid = data.value.unpaid_amount || 0
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: ¥{c} ({d}%)' },
    legend: { bottom: 0, textStyle: { color: '#526174' } },
    series: [{
      type: 'pie',
      radius: ['45%', '72%'],
      center: ['50%', '45%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 5, borderColor: '#ffffff', borderWidth: 3 },
      label: { show: true, formatter: '{b}\n¥{c}', color: '#526174', fontSize: 13 },
      emphasis: { label: { fontSize: 16, fontWeight: 'bold' } },
      data: [
        { value: paid, name: '已回款', itemStyle: { color: '#178f72' } },
        { value: unpaid, name: '未回款', itemStyle: { color: '#d14d5d' } },
      ]
    }]
  })
}

function handleResize() {
  chart?.resize()
}

onMounted(async () => {
  try { data.value = await request.get('/crm/dashboard') } catch {}
  renderChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  chart?.dispose()
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.dashboard { max-width: 1540px; margin: 0 auto; }
.dashboard-intro { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.dashboard-eyebrow { color:var(--tr-primary); font-size:10px; font-weight:750; letter-spacing:1.5px; }
.dashboard-intro h2 { margin:5px 0 6px; color:var(--tr-text); font-size:25px; }.dashboard-intro p { margin:0; color:var(--tr-text-secondary); font-size:13px; }
.dashboard-actions { display:flex; gap:8px; }.dashboard-actions .el-button { margin:0; }
.stat-row { margin-bottom: 16px; }
.relation-workbench { margin-bottom:16px; padding:17px 18px 18px; border:1px solid var(--tr-border); border-radius:6px; background:var(--tr-surface); box-shadow:var(--tr-shadow); backdrop-filter:blur(16px) saturate(118%); }
.relation-heading { display:flex; align-items:flex-end; justify-content:space-between; gap:16px; margin-bottom:16px; }
.relation-heading h3 { margin:4px 0 0; font-size:15px; color:var(--tr-text); }.relation-kicker { color:var(--tr-primary); font-size:9px; font-weight:700; letter-spacing:1.4px; }.relation-caption { color:var(--tr-text-muted); font-size:11px; }
.relation-track { display:grid; grid-template-columns:minmax(0,1fr) 44px minmax(0,1fr) 44px minmax(0,1fr) 44px minmax(0,1fr); align-items:center; }
.relation-node { min-width:0; display:flex; align-items:center; gap:11px; padding:13px; border:1px solid var(--tr-border); border-radius:6px; background:rgba(248,250,252,.82); cursor:pointer; transition:border-color .2s, background .2s; }
.relation-node:hover { border-color:var(--tr-border-strong); background:#fff; }.relation-icon { width:35px; height:35px; border-radius:5px; display:flex; align-items:center; justify-content:center; flex-shrink:0; font-size:17px; }.relation-node.primary .relation-icon { color:var(--tr-primary); background:var(--tr-primary-light); }.relation-node.cyan .relation-icon { color:#178f72; background:rgba(23,143,114,.12); }.relation-node.amber .relation-icon { color:#c87a28; background:rgba(200,122,40,.12); }.relation-node.rose .relation-icon { color:#d14d5d; background:rgba(209,77,93,.1); }
.relation-copy { min-width:0; display:flex; flex-direction:column; }.relation-copy span { color:var(--tr-text-muted); font-size:10px; }.relation-copy strong { margin-top:2px; color:var(--tr-text); font-size:18px; line-height:1.15; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }.relation-copy small { margin-top:3px; color:var(--tr-text-muted); font-size:9px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.relation-link { display:flex; align-items:center; color:#91a0a7; }.relation-link span { flex:1; height:1px; background:#cbd7dc; }.relation-link .el-icon { flex-shrink:0; margin-left:-1px; font-size:12px; }

.stat-card {
  background: var(--tr-surface);
  backdrop-filter: blur(15px) saturate(118%);
  border: 1px solid var(--tr-border);
  border-radius: var(--tr-card-radius);
  padding: 18px 16px;
  display: flex;
  align-items: center;
  gap: 14px;
  box-shadow: var(--tr-shadow);
  transition: all 0.25s;
}
.stat-card:hover { border-color: var(--tr-border-strong); box-shadow: var(--tr-shadow-hover); transform: translateY(-1px); }
.stat-icon-wrap {
  width: 46px; height: 46px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.stat-num { font-size: 24px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 13px; color: var(--tr-text-secondary); margin-top: 2px; }

.money-card {
  background: var(--tr-surface);
  backdrop-filter: blur(15px) saturate(118%);
  border: 1px solid var(--tr-border);
  border-radius: var(--tr-card-radius);
  padding: 20px;
  box-shadow: var(--tr-shadow);
  transition: all 0.25s;
}
.money-card:hover { border-color: var(--tr-border-strong); box-shadow: var(--tr-shadow-hover); transform: translateY(-1px); }
.money-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.money-label { font-size: 14px; color: var(--tr-text-secondary); }
.money-amount { font-size: 26px; font-weight: 700; margin-bottom: 12px; }
.money-bar-wrap { height: 5px; background: #dbe5e7; border-radius: 3px; overflow: hidden; }
.money-bar { height: 100%; border-radius: 3px; transition: width 0.6s ease; }

.card-header {
  display: flex; align-items: center; gap: 8px;
  font-weight: 600; font-size: 15px;
}
.card-header .el-tag { margin-left: auto; }

.pending-list { display: flex; flex-direction: column; gap: 2px; }
.pending-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 14px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.2s;
}
.pending-item:hover { background: var(--tr-primary-bg); }

:deep(.el-card) { height: 100%; }
:deep(.el-descriptions__label) { color: var(--tr-text-secondary); }
:deep(.el-descriptions__content) { color: var(--tr-text); font-weight: 600; }
.pending-title { font-size: 14px; font-weight: 500; color: var(--tr-text); }
.pending-customer { font-size: 12px; color: var(--tr-text-secondary); margin-top: 2px; }

@media (max-width: 768px) {
  .dashboard-intro { align-items:flex-start; flex-direction:column; margin-bottom:14px; }.dashboard-intro h2 { font-size:21px; }.dashboard-intro p { font-size:12px; }.dashboard-actions { width:100%; }.dashboard-actions .el-button { flex:1; }
  .stat-card { padding: 12px; gap: 10px; }
  .stat-icon-wrap { width: 38px; height: 38px; border-radius: 10px; }
  .stat-num { font-size: 20px; }
  .stat-label { font-size: 12px; }
  .money-card { padding: 14px; }
  .money-amount { font-size: 22px; }
  .stat-row { margin-bottom: 10px; }
  .relation-track { grid-template-columns:1fr; gap:8px; }.relation-link { display:none; }.relation-caption { display:none; }
}
</style>
