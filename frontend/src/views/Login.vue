<template>
  <div class="login-card">
    <div class="login-brand">
      <svg class="login-logo-mark" viewBox="0 0 24 25" aria-hidden="true">
        <rect width="24" height="25" rx="7" fill="#E61736" />
        <path fill="#fff" d="M10.4057 16.5H11.5262C13.2696 16.5 14.7414 15.2908 15.2111 13.6341C15.2614 13.4564 15.4164 13.3334 15.5943 13.3334H19.1278C19.3244 13.3334 19.4736 13.5162 19.445 13.7188C18.8785 17.7434 15.549 20.8334 11.5262 20.8334H10.0054C9.78437 20.8334 9.6051 20.6468 9.6051 20.4167V17.3334C9.6051 16.8731 9.24675 16.5 8.80469 16.5H5.84312C5.62209 16.5 5.44282 16.3134 5.44282 16.0833V8.91651C5.44282 8.68639 5.62209 8.49975 5.84312 8.49975H8.80469C9.24675 8.49975 9.6051 8.12667 9.6051 7.66644V4.58312C9.6051 4.353 9.78418 4.16636 10.0054 4.16636H11.5262C15.5492 4.16636 18.8785 7.25636 19.445 11.281C19.4736 11.4836 19.3244 11.6664 19.1278 11.6664H15.5943C15.4164 11.6664 15.2614 11.5434 15.2111 11.3657C14.7414 9.70898 13.2696 8.49975 11.5262 8.49975H10.4055C9.96345 8.49975 9.6051 8.87283 9.6051 9.33307V15.6665C9.6051 16.1268 9.96345 16.4998 10.4057 16.4998V16.5Z" />
      </svg>
      <div class="login-wordmark"><span>戴盟</span><span>机器人</span></div>
    </div>
    <h1 class="login-title">戴盟生产管理平台</h1>
    <p class="login-subtitle">请使用系统分配的账号登录</p>
    <div class="auth-tabs">
      <button type="button" :class="{ active: mode === 'qr' }" @click="switchMode('qr')">扫码登录</button>
      <button type="button" :class="{ active: mode === 'password' }" @click="switchMode('password')">账号登录</button>
    </div>
    <QrLoginPanel v-if="mode === 'qr'" :qr-data-url="qrDataUrl" :message="qrMessage" @refresh="createQr" />
    <PasswordLoginForm
      v-else
      v-model:username="username"
      v-model:password="password"
      :loading="loading"
      :error="msg"
      @submit="submit"
    />
    <p class="login-footnote">单账号登录 · 仅限授权人员</p>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import QRCode from 'qrcode'
import { api, clearToken, getToken, setToken, setUser, setPermissions } from '../api'
import PasswordLoginForm from '../components/PasswordLoginForm.vue'
import QrLoginPanel from '../components/QrLoginPanel.vue'

const router = useRouter()
const route = useRoute()
const username = ref('admin')
const password = ref('')
const msg = ref('')
const loading = ref(false)
const mode = ref<'qr' | 'password'>('password')
const qrDataUrl = ref('')
const qrMessage = ref('')
let finishing = false
let qrSid = ''
let qrTimer: ReturnType<typeof setInterval> | null = null

async function finishLogin(payload: any) {
  if (finishing) return
  const token = String(payload?.token || '').trim()
  if (!token) {
    msg.value = '登录响应缺少有效令牌，请重新登录'
    return
  }
  finishing = true
  try {
    setToken(token)
    const u = {
      username: String(payload?.username || payload?.user?.username || username.value || ''),
      name: String(payload?.name || payload?.user?.name || '用户'),
      role: String(payload?.role || payload?.user?.role || ''),
      avatar: String(payload?.avatar || payload?.user?.avatar || ''),
    }
    setUser(u)
    let perms: string[] = []
    try {
      const me = await api.myPermissions()
      perms = me.permissions || []
      setUser({ username: me.username || u.username, name: me.name || u.name, role: me.role || u.role })
      setPermissions(perms)
    } catch (e: any) {
      clearToken()
      throw new Error(e?.message || '登录身份校验失败，请重新登录')
    }
    const redirect = String(route.query.redirect || '')
    router.push(redirect.startsWith('/') && !redirect.startsWith('/login') ? redirect : '/')
  } finally {
    finishing = false
  }
}

async function submit() {
  if (loading.value) return
  loading.value = true; msg.value = ''
  clearToken()
  try {
    const r: any = await api.login(username.value.trim(), password.value)
    if (!r.ok) { msg.value = r.msg || '账号或密码错误'; return }
    await finishLogin(r)
  } catch (e: any) { msg.value = e.message || '登录失败，请稍后重试' }
  finally { loading.value = false }
}

function stopQrPoll() {
  if (qrTimer) { clearInterval(qrTimer); qrTimer = null }
}
async function createQr() {
  stopQrPoll()
  qrDataUrl.value = ''
  qrMessage.value = '生成二维码…'
  try {
    const session = await api.qrCreate()
    qrSid = session.sid
    let origin = window.location.origin
    try {
      const info = await api.lanInfo()
      if (info.secureBase) origin = info.secureBase
      else if (info.ips?.length) origin = `http://${info.ips[0]}:${window.location.port || 8007}`
    } catch { /* 局域网信息不可用时退回当前域名 */ }
    const url = `${origin}/scan-approve?sid=${encodeURIComponent(qrSid)}`
    qrDataUrl.value = await QRCode.toDataURL(url, { width: 220, margin: 1, color: { dark: '#1E2126', light: '#FFFFFF' } })
    qrMessage.value = ''
    qrTimer = setInterval(() => { void pollQr() }, 1500)
  } catch (e: any) {
    qrMessage.value = e.message || '二维码生成失败，请点击刷新'
  }
}
async function pollQr() {
  if (!qrSid) return
  try {
    const status = await api.qrStatus(qrSid)
    if (status.status === 'confirmed' && status.user?.token) {
      stopQrPoll()
      await finishLogin(status.user)
    } else if (status.status === 'expired') {
      stopQrPoll()
      qrMessage.value = '二维码已过期，请刷新'
    }
  } catch { /* 轮询期间网络抖动不打断登录 */ }
}
function switchMode(next: 'qr' | 'password') {
  stopQrPoll()
  mode.value = next
  msg.value = ''
  if (next === 'qr') void createQr()
}

onMounted(() => {
  if (route.query.force === '1') clearToken()
  if (route.query.mode === 'qr') switchMode('qr')
  if (String(route.query.auto || '') === '1' && !getToken()) {
    username.value = 'admin'
    password.value = '123456'
    void submit()
  }
})
onUnmounted(stopQrPoll)

</script>

<style scoped>
.auth-tabs { display: flex; gap: 6px; margin-bottom: 20px; background: #F3F4F6; padding: 4px; border-radius: 8px; }
.auth-tabs button { flex: 1; border: 0; border-radius: 6px; padding: 8px; background: transparent; color: #8B8F94; font-size: 14px; font-weight: 600; cursor: pointer; font-family: inherit; }
.auth-tabs button.active { background: #fff; color: var(--red); box-shadow: 0 1px 4px rgba(20,24,31,.08); }
</style>
