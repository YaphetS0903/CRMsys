import axios from 'axios'
import { ElMessage } from 'element-plus'
import { useUserStore } from '../store/user'
import router from '../router'

const request = axios.create({ baseURL: '/api', timeout: 20000 })

request.interceptors.request.use((cfg) => {
  const store = useUserStore()
  if (store.token) cfg.headers.Authorization = `Bearer ${store.token}`
  return cfg
})

request.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const data = err.response?.data
    let msg = data?.detail || err.message || '请求失败'
    if (Array.isArray(msg)) msg = msg.map((m) => m.msg).join('；')
    // 兜底：服务端、代理或浏览器返回英文技术错误时，不直接暴露给业务人员。
    if (typeof msg === 'string' && /[a-zA-Z]/.test(msg) && !/[\u4e00-\u9fff]/.test(msg)) {
      const status = err.response?.status
      if (status === 422) msg = '提交内容格式不正确，请检查后重试'
      else if (status === 400) msg = '提交内容不正确，请检查后重试'
      else if (status === 403) msg = '没有权限执行此操作'
      else if (status === 404) msg = '未找到相关数据'
      else if (status >= 500) msg = '系统服务暂时异常，请稍后重试'
      else msg = '请求失败，请检查网络后重试'
    }
    if (err.response?.status === 401) {
      const store = useUserStore()
      store.logout()
      router.push('/login')
    }
    ElMessage.error(typeof msg === 'string' ? msg : '请求失败')
    return Promise.reject(err)
  }
)

export default request
