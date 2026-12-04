<template>
  <div class="m-login">
    <div class="m-brand">
      <svg viewBox="0 0 24 25" aria-hidden="true">
        <rect width="24" height="25" rx="7" fill="#E61736" />
        <path fill="#fff" d="M10.4057 16.5H11.5262C13.2696 16.5 14.7414 15.2908 15.2111 13.6341C15.2614 13.4564 15.4164 13.3334 15.5943 13.3334H19.1278C19.3244 13.3334 19.4736 13.5162 19.445 13.7188C18.8785 17.7434 15.549 20.8334 11.5262 20.8334H10.0054C9.78437 20.8334 9.6051 20.6468 9.6051 20.4167V17.3334C9.6051 16.8731 9.24675 16.5 8.80469 16.5H5.84312C5.62209 16.5 5.44282 16.3134 5.44282 16.0833V8.91651C5.44282 8.68639 5.62209 8.49975 5.84312 8.49975H8.80469C9.24675 8.49975 9.6051 8.12667 9.6051 7.66644V4.58312C9.6051 4.353 9.78418 4.16636 10.0054 4.16636H11.5262C15.5492 4.16636 18.8785 7.25636 19.445 11.281C19.4736 11.4836 19.3244 11.6664 19.1278 11.6664H15.5943C15.4164 11.6664 15.2614 11.5434 15.2111 11.3657C14.7414 9.70898 13.2696 8.49975 11.5262 8.49975H10.4055C9.96345 8.49975 9.6051 8.87283 9.6051 9.33307V15.6665C9.6051 16.1268 9.96345 16.4998 10.4057 16.4998V16.5Z" />
      </svg>
      <div><b>戴盟</b><b>机器人</b></div>
    </div>
    <h1>戴盟生产管理平台</h1>
    <p class="m-sub">移动端 · 站点过站</p>

    <div class="m-card">
      <h2>账号登录</h2>
      <form @submit.prevent="submit">
        <input v-model="username" autocomplete="username" placeholder="请输入账号" />
        <div class="m-pwd">
          <input v-model="password" :type="showPwd ? 'text' : 'password'" autocomplete="current-password" placeholder="请输入密码" />
          <button type="button" aria-label="显示密码" @click="showPwd = !showPwd">
            <svg v-if="!showPwd" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M3 3l18 18"/><path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/><path d="M9.4 5.2A10.8 10.8 0 0 1 12 5c5 0 9 4.5 10 7-.5 1.2-1.5 2.8-3 4.1"/><path d="M6.2 6.7C4.3 8.1 3 10.2 2 12c1 2.5 5 7 10 7 1.5 0 2.9-.3 4.1-.9"/></svg>
            <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z"/><circle cx="12" cy="12" r="2.6"/></svg>
          </button>
        </div>
        <p v-if="msg" class="m-err">{{ msg }}</p>
        <button class="m-btn primary" type="submit" :disabled="loading">{{ loading ? '登录中…' : '登录' }}</button>
      </form>

      <div class="m-divider"><span>或</span></div>
      <button class="m-btn scan" type="button" :disabled="loading" @click="scanner?.open()">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3"/><path d="M8 12h8"/></svg>
        扫码登录
      </button>
      <p class="m-scan-tip">扫描后台人员账户二维码，直接登录</p>
    </div>

    <p class="m-foot">单账号登录 · 仅限授权人员</p>
    <InAppScanner ref="scanner" @result="onScan" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, clearToken, getToken, setToken, setUser, setPermissions } from '../api'
import InAppScanner from '../components/InAppScanner.vue'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const showPwd = ref(false)
const loading = ref(false)
const msg = ref('')
const scanner = ref<any>(null)

async function finish(token: string, user: any) {
  setToken(token)
  setUser({ username: user.username || '', name: user.name || '用户', role: user.role || '', avatar: user.avatar || '' })
  try {
    const me = await api.myPermissions()
    setUser({ username: me.username || user.username || '', name: me.name || user.name || '用户', role: me.role || user.role || '', avatar: user.avatar || '' })
    setPermissions(me.permissions || [])
  } catch { clearToken(); throw new Error('身份校验失败') }
  await routeAfterLogin()
}

/** 已选有效范围进作业台，否则先选站；无授权站点停在选站页空态 */
async function routeAfterLogin() {
  try {
    const scope: any = await api.accountScope()
    const stations = scope?.stations || []
    const products = scope?.products || []
    const savedStation = localStorage.getItem('mes_m_station') || ''
    const savedProduct = localStorage.getItem('mes_m_product') || ''
    const stationOk = stations.some((s: any) => String(s.code) === savedStation)
    const productOk = !savedProduct || products.some((p: any) => String(p.code) === savedProduct)
    if (stations.length && stationOk && productOk) router.push('/m/home')
    else router.push('/m/scope')
  } catch {
    router.push('/m/scope')
  }
}

async function submit() {
  loading.value = true; msg.value = ''
  try {
    const r: any = await api.login(username.value.trim(), password.value)
    if (!r.ok) { msg.value = r.msg || '账号或密码错误'; return }
    await finish(r.token, r)
  } catch (e: any) { msg.value = e.message || '登录失败' }
  finally { loading.value = false }
}

async function qrLogin(account: string) {
  if (!account || loading.value) return
  loading.value = true; msg.value = ''
  try {
    const r: any = await api.accountQrLogin(account)
    if (!r.ok) { msg.value = r.msg || '账户二维码无效'; return }
    await finish(r.token, r)
  } catch (e: any) { msg.value = e.message || '扫码登录失败' }
  finally { loading.value = false }
}

function accountFromText(text: string) {
  const query = text.includes('?') ? text.split('?')[1] : ''
  const params = new URLSearchParams(query)
  return params.get('account') || ''
}

async function onScan(payload: { text: string }) {
  const account = accountFromText(payload.text || '')
  if (account) await qrLogin(account)
  else msg.value = '未识别到账户二维码，请扫描后台人员账户码'
}

onMounted(() => {
  if (getToken()) { void routeAfterLogin(); return }
  const account = String(route.query.account || '')
  if (account) void qrLogin(account)
})
</script>

<style scoped>
.m-login { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding: 56px 22px 28px; }
.m-brand { display: flex; align-items: center; justify-content: center; gap: 10px; }
.m-brand svg { width: 42px; height: 44px; }
.m-brand div { display: flex; flex-direction: column; line-height: 1.05; }
.m-brand b { font-size: 17px; font-weight: 800; color: #3A3D40; }
.m-login h1 { text-align: center; font-size: 24px; color: #242629; margin-top: 20px; }
.m-sub { text-align: center; font-size: 14px; color: #9A9EA3; margin-top: 8px; }
.m-card { background: #fff; border-radius: 14px; padding: 22px 20px; margin-top: 36px; box-shadow: 0 8px 24px rgba(20,24,31,.06); }
.m-card h2 { text-align: center; font-size: 17px; color: #242629; margin-bottom: 18px; }
.m-card input { width: 100%; height: 46px; border: 1px solid #DCDFE3; border-radius: 8px; padding: 0 14px; font-size: 15px; margin-bottom: 14px; }
.m-pwd { position: relative; }
.m-pwd input { padding-right: 48px; }
.m-pwd button { position: absolute; right: 6px; top: 5px; width: 36px; height: 36px; border: 0; background: transparent; color: #8B8F94; cursor: pointer; }
.m-pwd svg { width: 20px; height: 20px; }
.m-btn { width: 100%; height: 48px; border-radius: 8px; font-size: 16px; font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
.m-btn.primary { border: 0; background: #E61736; color: #fff; }
.m-btn.scan { border: 1px solid #E61736; background: #fff; color: #E61736; }
.m-btn.scan svg { width: 20px; height: 20px; }
.m-btn:disabled { opacity: .6; }
.m-divider { position: relative; text-align: center; margin: 18px 0; color: #9A9EA3; font-size: 13px; }
.m-divider::before { content: ''; position: absolute; left: 0; right: 0; top: 50%; border-top: 1px solid #ECEEF0; }
.m-divider span { position: relative; background: #fff; padding: 0 12px; }
.m-scan-tip { text-align: center; font-size: 12px; color: #9A9EA3; margin: 10px 0 0; }
.m-err { color: #D81E2E; font-size: 13px; margin: -4px 0 12px; }
.m-foot { text-align: center; font-size: 12px; color: #9A9EA3; margin-top: 22px; }
</style>
