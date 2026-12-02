<template>
  <div class="login-page">
    <div class="login-left">
      <div class="brand-content">
        <div class="brand-icon">
          <el-icon :size="48"><OfficeBuilding /></el-icon>
        </div>
        <h1>天瑞客户管理系统</h1>
        <p>西安天瑞汽车内饰件有限公司</p>
        <div class="brand-features">
          <div class="feature-item"><el-icon :size="18"><Check /></el-icon> 客户全生命周期管理</div>
          <div class="feature-item"><el-icon :size="18"><Check /></el-icon> 合同审批与回款追踪</div>
          <div class="feature-item"><el-icon :size="18"><Check /></el-icon> 数据权限安全隔离</div>
          <div class="feature-item"><el-icon :size="18"><Check /></el-icon> 工作台实时看板</div>
        </div>
      </div>
    </div>
    <div class="login-right">
      <div class="login-form-wrap">
        <h2>欢迎回来</h2>
        <p class="form-subtitle">请使用管理员分配的账号登录</p>

        <el-form @submit.prevent class="login-form">
          <el-form-item>
            <el-input v-model="loginForm.username" placeholder="请输入账号" prefix-icon="User" size="large" />
          </el-form-item>
          <el-form-item>
            <el-input v-model="loginForm.password" type="password" placeholder="请输入密码" prefix-icon="Lock" size="large" show-password @keyup.enter="onLogin" />
          </el-form-item>
          <el-button type="primary" class="full" size="large" :loading="loading" @click="onLogin">登 录</el-button>
          <p class="tip">忘记密码请联系系统管理员</p>
        </el-form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../api'
import { useUserStore } from '../store/user'

const router = useRouter()
const store = useUserStore()
const loading = ref(false)
const loginForm = ref({ username: '', password: '' })

async function onLogin() {
  if (!loginForm.value.username || !loginForm.value.password) return ElMessage.warning('请输入账号和密码')
  loading.value = true
  try {
    const res = await request.post('/auth/login', loginForm.value)
    store.setLogin(res.token, res.user)
    ElMessage.success('登录成功')
    router.push('/dashboard')
  } finally { loading.value = false }
}

</script>

<style scoped>
.login-page { min-height: 100vh; display: flex; background: transparent; }

.login-left {
  flex: 1;
  max-width: 58%;
  background: linear-gradient(135deg, rgba(15,118,110,.78), rgba(25,92,88,.54));
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 56px clamp(36px, 7vw, 100px);
  position: relative;
  overflow: hidden;
}
.login-left::after {
  content: '';
  position: absolute;
  right: 10%;
  bottom: 12%;
  width: 180px;
  height: 1px;
  background: rgba(255, 255, 255, .76);
  box-shadow: 0 12px 0 rgba(255, 255, 255, .24), 0 24px 0 rgba(255, 208, 137, .2);
}
.brand-content { position: relative; z-index: 1; color: #fff; max-width: 540px; }
.brand-icon {
  width: 72px; height: 72px;
  background: var(--tr-primary);
  border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 24px;
}
.brand-content h1 { font-size: clamp(28px, 3vw, 36px); font-weight: 700; margin: 0 0 10px; letter-spacing: .5px; }
.brand-content > p { font-size: 14px; color: rgba(255, 255, 255, .62); margin: 0 0 42px; }
.brand-features { display: flex; flex-direction: column; gap: 16px; }
.feature-item { display: flex; align-items: center; gap: 10px; font-size: 14px; color: rgba(255, 255, 255, .72); }
.feature-item .el-icon { color: #baf4e8; }

.login-right {
  width: min(42%, 560px);
  min-width: 420px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, .9);
  border-left: 1px solid var(--tr-border);
  backdrop-filter: blur(20px) saturate(120%);
  padding: 48px clamp(28px, 5vw, 72px);
}
.login-form-wrap { width: 100%; max-width: 360px; }
.login-form-wrap h2 { font-size: 26px; font-weight: 700; margin: 0 0 7px; color: var(--tr-text); }
.form-subtitle { color: var(--tr-text-secondary); font-size: 14px; margin: 0 0 20px; }
.login-form .el-form-item { margin-bottom: 20px; }
.full { width: 100%; height: 46px; font-size: 15px; border-radius: 6px; }
.tip { text-align: center; color: #94a3b8; font-size: 12px; margin-top: 16px; }

@media (max-width: 800px) {
  .login-page { display: block; min-height: 100dvh; }
  .login-left { max-width: none; min-height: 210px; padding: 28px 26px; align-items: flex-start; }
  .brand-icon { width: 48px; height: 48px; margin-bottom: 14px; }
  .brand-icon .el-icon { font-size: 28px !important; }
  .brand-content h1 { font-size: 24px; }
  .brand-content > p { margin-bottom: 0; font-size: 12px; }
  .brand-features { display: none; }
  .login-right { width: 100%; min-width: 0; padding: 34px 26px 40px; min-height: calc(100dvh - 210px); align-items: flex-start; }
  .login-form-wrap h2 { font-size: 23px; }
}
</style>
