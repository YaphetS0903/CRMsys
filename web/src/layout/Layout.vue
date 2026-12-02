<template>
  <el-container class="layout">
    <!-- PC端侧边栏 -->
    <el-aside v-if="!isMobile" width="232px" class="aside">
      <div class="logo-area">
        <div class="logo-icon">
          <el-icon :size="22"><OfficeBuilding /></el-icon>
        </div>
        <div class="logo-text">
          <span class="logo-title">天瑞 CRM</span>
          <span class="logo-sub">招商客户协同平台</span>
        </div>
      </div>
      <el-menu :default-active="$route.path" router class="menu">
        <el-menu-item index="/dashboard">
          <el-icon><Monitor /></el-icon><span>工作台</span>
        </el-menu-item>
        <el-menu-item index="/quick-add">
          <el-icon><Plus /></el-icon><span>快捷新增</span>
        </el-menu-item>
        <div class="menu-group">客户管理</div>
        <el-menu-item index="/customer"><el-icon><User /></el-icon><span>客户</span></el-menu-item>
        <el-menu-item index="/won"><el-icon><CircleCheck /></el-icon><span>成交客户</span></el-menu-item>
        <el-menu-item index="/pool"><el-icon><Box /></el-icon><span>客户公海</span></el-menu-item>
        <el-menu-item index="/contact"><el-icon><Phone /></el-icon><span>联系人</span></el-menu-item>
        <el-menu-item index="/contract"><el-icon><Document /></el-icon><span>合同</span></el-menu-item>
        <el-menu-item index="/payment"><el-icon><Money /></el-icon><span>回款</span></el-menu-item>
        <el-menu-item index="/followup"><el-icon><ChatDotRound /></el-icon><span>跟进记录</span></el-menu-item>
        <el-menu-item index="/visit"><el-icon><Location /></el-icon><span>拜访签到</span></el-menu-item>
        <div class="menu-group">协同办公</div>
        <el-menu-item index="/report"><el-icon><EditPen /></el-icon><span>工作报告</span></el-menu-item>
        <el-menu-item v-if="store.isAdmin" index="/system/user"><el-icon><Setting /></el-icon><span>用户与权限</span></el-menu-item>
      </el-menu>
      <div class="aside-footer">
        <div class="aside-user-avatar">{{ avatarLetter }}</div>
        <div class="aside-user-copy">
          <strong>{{ store.user?.display_name || store.user?.username }}</strong>
          <span>{{ store.user?.dept_name }} · {{ store.roleName }}</span>
        </div>
        <el-button text circle title="退出登录" @click="onLogout"><el-icon><SwitchButton /></el-icon></el-button>
      </div>
    </el-aside>

    <!-- 手机端侧边栏抽屉 -->
    <el-drawer v-model="drawerVisible" direction="ltr" size="260px" :show-close="false" :with-header="false" class="mobile-drawer">
      <div class="logo-area">
        <div class="logo-icon">
          <el-icon :size="22"><OfficeBuilding /></el-icon>
        </div>
        <div class="logo-text">
          <span class="logo-title">天瑞客户系统</span>
          <span class="logo-sub">西安天瑞汽车内饰件</span>
        </div>
      </div>
      <el-menu :default-active="$route.path" router class="menu" @select="onMenuSelect">
        <el-menu-item index="/dashboard">
          <el-icon><Monitor /></el-icon><span>工作台</span>
        </el-menu-item>
        <el-menu-item index="/quick-add">
          <el-icon><Plus /></el-icon><span>快捷新增</span>
        </el-menu-item>
        <div class="menu-group">客户管理</div>
        <el-menu-item index="/customer"><el-icon><User /></el-icon><span>客户</span></el-menu-item>
        <el-menu-item index="/won"><el-icon><CircleCheck /></el-icon><span>成交客户</span></el-menu-item>
        <el-menu-item index="/pool"><el-icon><Box /></el-icon><span>客户公海</span></el-menu-item>
        <el-menu-item index="/contact"><el-icon><Phone /></el-icon><span>联系人</span></el-menu-item>
        <el-menu-item index="/contract"><el-icon><Document /></el-icon><span>合同</span></el-menu-item>
        <el-menu-item index="/payment"><el-icon><Money /></el-icon><span>回款</span></el-menu-item>
        <el-menu-item index="/followup"><el-icon><ChatDotRound /></el-icon><span>跟进记录</span></el-menu-item>
        <el-menu-item index="/visit"><el-icon><Location /></el-icon><span>拜访签到</span></el-menu-item>
        <div class="menu-group">协同办公</div>
        <el-menu-item index="/report"><el-icon><EditPen /></el-icon><span>工作报告</span></el-menu-item>
        <el-menu-item v-if="store.isAdmin" index="/system/user"><el-icon><Setting /></el-icon><span>用户与权限</span></el-menu-item>
        <div class="menu-group">账号</div>
        <el-menu-item @click="onLogout"><el-icon><SwitchButton /></el-icon><span>退出登录</span></el-menu-item>
      </el-menu>
    </el-drawer>

    <el-container class="main-container">
      <el-header class="header">
        <div class="header-left">
          <el-button v-if="isMobile" text class="hamburger-btn" @click="drawerVisible = true">
            <el-icon :size="22"><Operation /></el-icon>
          </el-button>
          <div v-if="!isMobile" class="page-heading">
            <div class="page-heading-row">
              <h1>{{ $route.meta.title || '工作台' }}</h1>
              <span class="page-context">{{ pageContext }}</span>
            </div>
            <p>{{ pageDescription }}</p>
          </div>
          <span v-if="isMobile" class="mobile-title">{{ $route.meta.title || '工作台' }}</span>
        </div>
        <div class="header-right">
          <el-button v-if="!isMobile" class="header-quick" @click="$router.push('/quick-add')">
            <el-icon><Plus /></el-icon>快捷新增
          </el-button>
          <el-dropdown v-if="!isMobile" trigger="click">
            <div class="account-trigger">
              <div class="user-avatar">{{ avatarLetter }}</div>
              <div class="user-info">
                <span class="user-name">{{ store.user?.display_name || store.user?.username }}</span>
                <span class="user-dept">{{ accountSubtitle }}</span>
              </div>
              <el-icon class="account-arrow"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>{{ store.user?.dept_name || '未分配部门' }}</el-dropdown-item>
                <el-dropdown-item divided @click="onLogout"><el-icon><SwitchButton /></el-icon>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      <el-main class="main" :class="{ 'main-mobile': isMobile }">
        <router-view />
      </el-main>

      <!-- 手机端底部导航 -->
      <div v-if="isMobile" class="mobile-tabbar">
        <div class="tab-item" :class="{ active: $route.path === '/dashboard' }" @click="$router.push('/dashboard')">
          <el-icon :size="20"><Monitor /></el-icon>
          <span>工作台</span>
        </div>
        <div class="tab-item" :class="{ active: $route.path === '/customer' || $route.path === '/pool' }" @click="$router.push('/customer')">
          <el-icon :size="20"><User /></el-icon>
          <span>客户</span>
        </div>
        <div class="tab-item tab-add" @click="$router.push('/quick-add')">
          <div class="add-circle">
            <el-icon :size="24" color="#fff"><Plus /></el-icon>
          </div>
        </div>
        <div class="tab-item" :class="{ active: $route.path === '/contract' }" @click="$router.push('/contract')">
          <el-icon :size="20"><Document /></el-icon>
          <span>合同</span>
        </div>
        <div class="tab-item" :class="{ active: $route.path === '/report' || $route.path === '/visit' || $route.path === '/followup' }" @click="showMoreMenu = true">
          <el-icon :size="20"><Grid /></el-icon>
          <span>更多</span>
        </div>
      </div>

      <!-- 更多菜单弹出层 -->
      <el-drawer v-model="showMoreMenu" direction="btt" size="auto" :show-close="false" :with-header="false" class="more-drawer">
        <div class="more-menu">
          <div class="more-user">
            <div class="user-avatar" style="width:44px;height:44px;font-size:18px">{{ avatarLetter }}</div>
            <div>
              <div style="font-weight:600;font-size:15px">{{ store.user?.display_name }}</div>
              <div style="font-size:12px;color:var(--tr-text-secondary)">{{ store.user?.dept_name }} · {{ store.roleName }}</div>
            </div>
          </div>
          <div class="more-grid">
            <div class="more-item" @click="goTo('/pool')"><el-icon :size="22"><Box /></el-icon><span>客户公海</span></div>
            <div class="more-item" @click="goTo('/contact')"><el-icon :size="22"><Phone /></el-icon><span>联系人</span></div>
            <div class="more-item" @click="goTo('/payment')"><el-icon :size="22"><Money /></el-icon><span>回款</span></div>
            <div class="more-item" @click="goTo('/followup')"><el-icon :size="22"><ChatDotRound /></el-icon><span>跟进记录</span></div>
            <div class="more-item" @click="goTo('/visit')"><el-icon :size="22"><Location /></el-icon><span>拜访签到</span></div>
            <div class="more-item" @click="goTo('/report')"><el-icon :size="22"><EditPen /></el-icon><span>工作报告</span></div>
            <div v-if="store.isAdmin" class="more-item" @click="goTo('/system/user')"><el-icon :size="22"><Setting /></el-icon><span>用户权限</span></div>
            <div class="more-item more-logout" @click="onLogout"><el-icon :size="22"><SwitchButton /></el-icon><span>退出登录</span></div>
          </div>
        </div>
      </el-drawer>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../store/user'

const store = useUserStore()
const router = useRouter()

const isMobile = ref(false)
const drawerVisible = ref(false)
const showMoreMenu = ref(false)

const avatarLetter = computed(() => (store.user?.display_name || '?')[0])
const accountSubtitle = computed(() => {
  const name = store.user?.display_name || store.user?.username || ''
  const department = store.user?.dept_name || ''
  if (department && department !== name) return department
  if (store.roleName && store.roleName !== name) return store.roleName
  return '天瑞 CRM'
})
const pageDescriptions = {
  '/dashboard': '聚合客户、合同、回款与今日待办，快速判断业务进展',
  '/quick-add': '一次完成客户与联系人录入，减少重复操作',
  '/customer': '维护招商客户资料、联系人和跟进状态',
  '/won': '查看已成交客户资产，成交客户不会回流公海',
  '/pool': '查看待认领客户并完成分配与回收',
  '/contact': '集中管理客户联系人和沟通方式',
  '/contract': '管理合同执行、审批与回款规则',
  '/payment': '跟踪回款计划、到账进度和逾期风险',
  '/followup': '记录沟通过程并安排下一次跟进',
  '/visit': '完成客户拜访定位、签到和结果记录',
  '/report': '自动汇总每日业务活动并提交工作报告',
  '/system/user': '配置部门成员、角色和数据权限'
}
const pageDescription = computed(() => pageDescriptions[router.currentRoute.value.path] || '天瑞客户管理与招商协同工作空间')
const pageContext = computed(() => store.user?.dept_name || '天瑞汽车内饰件')

function checkMobile() {
  isMobile.value = window.innerWidth < 768
}

function onMenuSelect() {
  drawerVisible.value = false
}

function goTo(path) {
  showMoreMenu.value = false
  router.push(path)
}

function onLogout() {
  store.logout()
  router.push('/login')
}

onMounted(() => {
  checkMobile()
  window.addEventListener('resize', checkMobile)
})
onUnmounted(() => {
  window.removeEventListener('resize', checkMobile)
})
</script>

<style scoped>
.layout { height: 100vh; background: transparent; }

.aside {
  position: relative;
  display: flex;
  flex-direction: column;
  color: var(--tr-text-secondary);
  background: rgba(248, 250, 252, .9);
  backdrop-filter: blur(18px) saturate(120%);
  border-right: 1px solid var(--tr-border);
  box-shadow: 12px 0 40px rgba(71, 85, 105, .1);
  overflow: hidden;
}

.logo-area {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 22px 18px 18px;
  border-bottom: 1px solid var(--tr-border);
}
.logo-icon {
  width: 42px; height: 42px;
  background: var(--tr-primary);
  border: 1px solid #269b91;
  border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; flex-shrink: 0;
}
.logo-text { display: flex; flex-direction: column; }
.logo-title { color: var(--tr-text); font-size: 17px; font-weight: 750; letter-spacing: .2px; }
.logo-sub { color: var(--tr-text-muted); font-size: 10px; margin-top: 3px; letter-spacing: .8px; }

.menu {
  flex: 1;
  overflow-y: auto;
  border-right: none;
  background: transparent;
  padding: 12px 8px 18px;
}
.menu-group {
  color: #8995a4;
  font-size: 10px;
  font-weight: 650;
  padding: 18px 12px 7px;
  letter-spacing: .8px;
}

:deep(.el-menu-item) {
  color: #526174;
  margin: 2px 0;
  border-radius: 7px;
  height: 42px;
  line-height: 42px;
  font-size: 14px;
  transition: all 0.2s;
}
:deep(.el-menu-item .el-icon) { font-size: 18px; margin-right: 10px; }
:deep(.el-menu-item:hover) { background: var(--tr-primary-bg); color: var(--tr-primary); }
:deep(.el-menu-item.is-active) {
  background: rgba(15, 118, 110, .11);
  color: var(--tr-primary);
  box-shadow: inset 3px 0 0 var(--tr-primary);
  font-weight: 650;
}

.aside-footer {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 12px 14px;
  padding: 12px;
  border: 1px solid var(--tr-border);
  border-radius: 8px;
  background: rgba(255, 255, 255, .72);
  border-color: var(--tr-border);
}
.aside-user-avatar { width: 34px; height: 34px; border-radius: 6px; background: var(--tr-primary-light); color: var(--tr-primary); display:flex; align-items:center; justify-content:center; font-weight:700; }
.aside-user-copy { min-width: 0; flex: 1; display: flex; flex-direction: column; }
.aside-user-copy strong { color: var(--tr-text); font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.aside-user-copy span { color: var(--tr-text-muted); font-size: 10px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* 顶栏 */
.header {
  background: rgba(255, 255, 255, .82);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 28px;
  height: 80px;
  border-bottom: 1px solid var(--tr-border);
  box-shadow: 0 1px 2px rgba(71, 85, 105, .08);
  backdrop-filter: blur(18px) saturate(120%);
}
.header-left { display: flex; align-items: center; gap: 8px; }
.header-right { display: flex; align-items: center; gap: 10px; }
.page-heading h1 { margin: 0; font-size: 21px; line-height: 1.2; color: var(--tr-text); letter-spacing: 0; }
.page-heading p { margin: 5px 0 0; font-size: 12px; color: var(--tr-text-muted); }
.page-heading-row { display: flex; align-items: center; gap: 10px; }
.page-context { padding: 3px 7px; border-radius: 4px; background: var(--tr-primary-bg); border:1px solid rgba(15,118,110,.18); color: var(--tr-primary); font-size: 10px; font-weight: 600; }

.hamburger-btn { padding: 4px; }

.mobile-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--tr-text);
}

.user-avatar {
  width: 36px; height: 36px;
  flex: 0 0 36px;
  background: var(--tr-primary);
  border-radius: 6px;
  color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-size: 14px; font-weight: 600;
}
.user-info {
  min-width: 76px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  gap: 3px;
}
.user-name {
  display: block;
  font-size: 14px;
  line-height: 18px;
  font-weight: 600;
  color: var(--tr-text);
  white-space: nowrap;
}
.user-dept {
  display: block;
  font-size: 11px;
  line-height: 14px;
  color: #7f8ba2;
  white-space: nowrap;
}
.account-trigger {
  min-width: 150px;
  min-height: 48px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px 8px;
  border-radius: 8px;
  cursor: pointer;
  outline: none;
}
.account-trigger:hover { background: var(--tr-primary-bg); }
.account-arrow { margin-left: auto; flex: 0 0 auto; color: #8b95a7; font-size: 12px; }
.header-quick { height: 38px; border-color: rgba(15,118,110,.25); color: var(--tr-primary); background: rgba(15,118,110,.07); }

.main { padding: 24px 28px 36px; overflow: auto; background: transparent; }
.main-mobile { padding: 12px 12px 76px; }

/* 手机端侧边栏抽屉 */
:deep(.mobile-drawer .el-drawer__body) {
  background: #f8fafc;
  padding: 0;
}

/* 手机端底部导航 */
.mobile-tabbar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 60px;
  background: rgba(255, 255, 255, .9);
  display: flex;
  align-items: center;
  justify-content: space-around;
  box-shadow: 0 -1px 8px rgba(71, 85, 105, .14);
  backdrop-filter: blur(18px) saturate(120%);
  z-index: 100;
  padding-bottom: env(safe-area-inset-bottom);
}
.tab-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  font-size: 10px;
  color: var(--tr-text-secondary);
  cursor: pointer;
  transition: color 0.2s;
  min-width: 48px;
}
.tab-item.active { color: var(--tr-primary); font-weight: 600; }
.tab-item span { line-height: 1; }

.tab-add {
  margin-top: -20px;
}
.add-circle {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: var(--tr-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 16px rgba(37, 99, 235, .32);
}

/* 更多菜单 */
:deep(.more-drawer .el-drawer__body) {
  padding: 0;
  border-radius: 16px 16px 0 0;
}
.more-menu { padding: 20px 16px; }
.more-user {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--tr-border);
  margin-bottom: 16px;
}
.more-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}
.more-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 4px;
  border-radius: 10px;
  font-size: 12px;
  color: var(--tr-text);
  cursor: pointer;
  transition: background 0.2s;
}
.more-item:active { background: var(--tr-bg); }
.more-logout { color: var(--tr-danger); }
</style>
