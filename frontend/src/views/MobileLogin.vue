<template>
  <div class="m-login">
    <div class="m-brand">
      <svg viewBox="0 0 24 25" aria-hidden="true">
        <rect width="24" height="25" rx="7" fill="#E61736" />
        <path fill="#fff" d="M10.4057 16.5H11.5262C13.2696 16.5 14.7414 15.2908 15.2111 13.6341C15.2614 13.4564 15.4164 13.3334 15.5943 13.3334H19.1278C19.3244 13.3334 19.4736 13.5162 19.445 13.7188C18.8785 17.7434 15.549 20.8334 11.5262 20.8334H10.0054C9.78437 20.8334 9.6051 20.6468 9.6051 20.4167V17.3334C9.6051 16.8731 9.24675 16.5 8.80469 16.5H5.84312C5.62209 16.5 5.44282 16.3134 5.44282 16.0833V8.91651C5.44282 8.68639 5.62209 8.49975 5.84312 8.49975H8.80469C9.24675 8.49975 9.6051 8.12667 9.6051 7.66644V4.58312C9.6051 4.353 9.78418 4.16636 10.0054 4.16636H11.5262C15.5492 4.16636 18.8785 7.25636 19.445 11.281C19.4736 11.4836 19.3244 11.6664 19.1278 11.6664H15.5943C15.4164 11.6664 15.2614 11.5434 15.2111 11.3657C14.7414 9.70898 13.2696 8.49975 11.5262 8.49975H10.4055C9.96345 8.49975 9.6051 8.87283 9.6051 9.33307V15.6665C9.6051 16.1268 9.96345 16.4998 10.4057 16.4998V16.5Z" />
      </svg>
      <div><b>DAIMON</b><b>ROBOTICS</b></div>
    </div>
    <h1>戴盟 MES 生产管理平台</h1>
    <p class="m-sub">{{ scannedUser ? '操作员端 · 扫码快捷登录' : '操作员端 · 站点过站' }}</p>

    <template v-if="!scannedUser">
      <div class="m-card">
        <h2>扫码快捷登录</h2>
        <div class="m-qr"><img :src="qrDataUrl" alt="账户二维码" /></div>
        <p class="m-tip">使用手机扫描账户二维码，<br />快捷登录</p>
        <button class="m-btn primary" type="button" @click="scanner?.open()">
          <span class="m-scan-icon">⌗</span>扫码登录
        </button>
        <div class="m-divider"></div>
        <h2>账号登录</h2>
        <form @submit.prevent="submit">
          <label>账号</label>
          <input v-model="username" autocomplete="username" placeholder="请输入账号" />
          <label>密码</label>
          <div class="m-pwd">
            <input v-model="password" :type="showPwd ? 'text' : 'password'" autocomplete="current-password" placeholder="请输入密码" />
            <button type="button" @click="showPwd = !showPwd">{{ showPwd ? '◉' : '◉̸' }}</button>
          </div>
          <p v-if="msg" class="m-err">{{ msg }}</p>
          <button class="m-btn primary" type="submit" :disabled="loading">{{ loading ? '登录中…' : '登录' }}</button>
        </form>
      </div>
      <p class="m-foot">单账号登录 · 仅限授权人员</p>
    </template>

    <template v-else>
      <div class="m-card m-confirm">
        <div class="m-check">✓</div>
        <h2 class="m-confirm-title">已识别账户</h2>
        <p class="m-confirm-name">{{ scannedUser.name }}</p>
        <p class="m-confirm-account">{{ scannedUser.username }}</p>
        <span class="m-role-chip">{{ scannedUser.roleName }}（{{ scannedUser.role }}）</span>
        <div class="m-divider"></div>
        <p class="m-confirm-ask">确认以该账号登录操作员端？</p>
        <p v-if="msg" class="m-err">{{ msg }}</p>
      </div>
      <button class="m-btn primary m-confirm-btn" type="button" :disabled="loading" @click="confirmQr">
        {{ loading ? '登录中…' : '确认登录' }}
      </button>
      <button class="m-btn cancel" type="button" @click="scannedUser = null">取消</button>
      <p class="m-foot">扫码登录 · 仅限授权人员 · 凭证失效需重新获取</p>
    </template>
    <InAppScanner ref="scanner" @result="onScan" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import QRCode from 'qrcode'
import { api, clearToken, setToken, setUser, setPermissions } from '../api'
import InAppScanner from '../components/InAppScanner.vue'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const showPwd = ref(false)
const loading = ref(false)
const msg = ref('')
const qrDataUrl = ref('')
const scanner = ref<any>(null)
const scannedUser = ref<{ username: string; name: string; role: string; roleName: string } | null>(null)

onMounted(async () => {
  const account = String(route.query.account || '')
  if (account) {
    const role = String(route.query.role || '')
    scannedUser.value = {
      username: account,
      name: String(route.query.name || account),
      role,
      roleName: role === 'operator' ? '操作员' : (role === 'viewer' ? '质检员' : '管理员'),
    }
  }
  try {
    qrDataUrl.value = await QRCode.toDataURL(`${window.location.origin}/m/login`, { width: 240, margin: 1 })
  } catch { qrDataUrl.value = '' }
})

async function finish(token: string, user: any) {
  setToken(token)
  setUser({ username: user.username || '', name: user.name || '用户', role: user.role || '', avatar: user.avatar || '' })
  try {
    const me = await api.myPermissions()
    setUser({ username: me.username || user.username || '', name: me.name || user.name || '用户', role: me.role || user.role || '' })
    setPermissions(me.permissions || [])
  } catch { clearToken(); throw new Error('身份校验失败') }
  router.push('/m/stations')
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
async function confirmQr() {
  if (!scannedUser.value) return
  loading.value = true; msg.value = ''
  try {
    const r: any = await api.accountQrLogin(scannedUser.value.username)
    if (!r.ok) { msg.value = r.msg || '二维码凭证无效'; return }
    await finish(r.token, r)
  } catch (e: any) { msg.value = e.message || '确认登录失败' }
  finally { loading.value = false }
}
async function onScan(payload: { text: string }) {
  const text = payload.text || ''
  const params = new URLSearchParams(text.includes('?') ? text.split('?')[1] : '')
  const account = params.get('account')
  if (account) {
    scannedUser.value = {
      username: account,
      name: params.get('name') || account,
      role: params.get('role') || '',
      roleName: params.get('role') === 'operator' ? '操作员' : (params.get('role') === 'viewer' ? '质检员' : '管理员'),
    }
    msg.value = ''
    return
  }
  const sid = params.get('sid')
  if (!sid) { msg.value = '未识别到可用的登录二维码'; return }
  if (!localStorage.getItem('mes_token')) { msg.value = '请先用账号登录后再确认扫码'; return }
  try {
    await api.qrConfirm(sid)
    router.push('/m/stations')
  } catch (e: any) { msg.value = e.message || '扫码确认失败' }
}
</script>

<style scoped>
.m-login { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding: 40px 22px 28px; }
.m-brand { display: flex; align-items: center; justify-content: center; gap: 10px; }
.m-brand svg { width: 42px; height: 44px; }
.m-brand div { display: flex; flex-direction: column; line-height: 1.05; }
.m-brand b { font-family: Arial, sans-serif; font-size: 17px; font-weight: 800; color: #3A3D40; }
.m-login h1 { text-align: center; font-size: 24px; color: #242629; margin-top: 20px; }
.m-sub { text-align: center; font-size: 14px; color: #9A9EA3; margin-top: 8px; }
.m-card { background: #fff; border-radius: 16px; padding: 22px 20px; margin-top: 26px; box-shadow: 0 8px 24px rgba(20,24,31,.06); }
.m-card h2 { font-size: 17px; color: #242629; margin-bottom: 14px; }
.m-qr { width: 156px; height: 156px; margin: 0 auto; border: 1px solid #E8EAED; border-radius: 12px; padding: 8px; background: #fff; }
.m-qr img { width: 100%; height: 100%; display: block; }
.m-tip { text-align: center; font-size: 13px; color: #8B8F94; line-height: 1.6; margin: 12px 0 16px; }
.m-btn { width: 100%; height: 48px; border: 0; border-radius: 10px; font-size: 16px; font-weight: 700; cursor: pointer; }
.m-btn.primary { background: #D81E2E; color: #fff; }
.m-btn:disabled { opacity: .6; }
.m-scan-icon { font-size: 18px; margin-right: 6px; }
.m-divider { height: 1px; background: #ECEEF0; margin: 22px 0; }
.m-card label { display: block; font-size: 14px; color: #33373A; font-weight: 600; margin: 14px 0 8px; }
.m-card input { width: 100%; height: 46px; border: 1px solid #DCDFE3; border-radius: 9px; padding: 0 14px; font-size: 15px; }
.m-pwd { position: relative; }
.m-pwd input { padding-right: 48px; }
.m-pwd button { position: absolute; right: 8px; top: 8px; width: 32px; height: 30px; border: 0; background: transparent; color: #8B8F94; font-size: 18px; cursor: pointer; }
.m-err { color: #D81E2E; font-size: 13px; margin-top: 10px; }
.m-foot { text-align: center; font-size: 12px; color: #9A9EA3; margin-top: 20px; }
.m-confirm { text-align: center; padding: 30px 20px; }
.m-check { width: 60px; height: 60px; border-radius: 50%; background: #1A7A4C; color: #fff; font-size: 30px; display: grid; place-items: center; margin: 0 auto 16px; }
.m-confirm-title { color: #1A7A4C !important; font-size: 18px !important; margin-bottom: 12px !important; }
.m-confirm-name { font-size: 26px; font-weight: 700; color: #242629; }
.m-confirm-account { font-size: 14px; color: #8B8F94; margin-top: 4px; }
.m-role-chip { display: inline-block; margin-top: 12px; padding: 4px 12px; border-radius: 999px; background: #F0F2F5; color: #6B7076; font-size: 12px; }
.m-confirm .m-divider { margin: 24px 0 18px; }
.m-confirm-ask { font-size: 15px; color: #4A4E52; }
.m-confirm-btn { margin-top: 24px; }
.m-btn.cancel { background: #fff; border: 1px solid #DDE0E4; color: #4A4E52; margin-top: 12px; }
</style>
