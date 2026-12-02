<template>
  <div class="m-app">
    <div class="m-login-panel">
      <div style="text-align:center;margin-bottom:28px;">
        <div class="m-login-mark">TR</div>
        <h2 style="margin:10px 0 4px;color:var(--tr-primary);">天瑞 CRM</h2>
        <p class="m-login-subtitle">招商客户协同 · 移动工作台</p>
      </div>

      <el-form :model="form" label-position="top" @submit.prevent>
            <el-form-item label="账号">
              <el-input v-model="form.username" placeholder="请输入账号" size="large" clearable />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" placeholder="请输入密码" size="large" show-password @keyup.enter="doLogin" />
            </el-form-item>
        <el-button type="primary" size="large" style="width:100%;" :loading="loading" @click="doLogin">登 录</el-button>
      </el-form>
      <p class="m-login-tip">账号由系统管理员统一创建</p>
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

const form = ref({ username: '', password: '' })

async function doLogin() {
  if (!form.value.username || !form.value.password) return ElMessage.warning('请输入账号和密码')
  loading.value = true
  try {
    const res = await request.post('/auth/login', form.value)
    store.setLogin(res.token, res.user)
    ElMessage.success('登录成功')
    router.replace('/m/dashboard')
  } finally { loading.value = false }
}

</script>

<style scoped>
.m-app {
  min-height: 100dvh;
  border: 0;
  background: linear-gradient(180deg, rgba(239, 248, 246, .72), rgba(248, 250, 252, .92));
}
.m-login-panel {
  flex: 1;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 34px 28px;
  background: rgba(255, 255, 255, .76);
  backdrop-filter: blur(14px) saturate(115%);
}
.m-login-mark {
  width: 56px;
  height: 56px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: var(--tr-primary);
  color: #fff;
  font-size: 21px;
  font-weight: 700;
}
.m-login-mark + h2 { color: var(--tr-text) !important; font-size: 25px; font-weight: 700; }
.m-login-subtitle { color: var(--tr-text-secondary); font-size: 13px; margin: 0; }
.m-login-tip { color: var(--tr-text-muted); font-size: 12px; text-align: center; margin-top: 16px; }
:deep(.el-form-item__label) { color: var(--tr-text-secondary); font-weight: 600; }
:deep(.el-input__wrapper) {
  min-height: 46px;
  background: rgba(255, 255, 255, .94) !important;
  box-shadow: 0 0 0 1px rgba(71, 85, 105, .2) inset !important;
}
:deep(.el-button) { height: 46px; border-radius: 6px; font-weight: 600; }
</style>
