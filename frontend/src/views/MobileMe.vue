<template>
  <div class="mm-page">
    <header class="mm-head">
      <button class="mm-back" type="button" aria-label="返回" @click="router.back()">‹</button>
      <h1>个人中心</h1>
      <span class="mm-dot"></span>
    </header>

    <section class="mm-profile">
      <div class="mm-avatar">{{ initial }}</div>
      <div>
        <b>{{ user?.name || user?.username || '操作员' }}</b>
        <small>@{{ user?.username || '—' }} · {{ roleLabel }}</small>
      </div>
    </section>

    <div class="mm-card">
      <h3>我的授权</h3>
      <div class="mm-row"><span>授权站点</span><b>{{ stations.length }} 个</b></div>
      <div class="mm-row"><span>授权产品</span><b>{{ products.length }} 个</b></div>
      <div class="mm-chips">
        <span v-for="s in stations" :key="s.code" class="mm-chip">{{ s.code }}</span>
        <span v-if="!stations.length" class="mini">暂无授权站点</span>
      </div>
    </div>

    <div class="mm-card">
      <h3>账户操作</h3>
      <router-link class="mm-link" to="/m/scope"><span>切换站点 / 产品</span><span>›</span></router-link>
      <button class="mm-link" type="button" @click="showQr = !showQr"><span>登录二维码</span><span>{{ showQr ? '收起' : '展开' }}</span></button>
      <div v-if="showQr" class="mm-qr">
        <p class="mini">当前账号：{{ user?.username }}</p>
        <p class="mini">二维码仅用于授权终端扫码取证，请勿截图外发。</p>
      </div>
      <button class="mm-link danger" type="button" @click="logout"><span>退出登录</span><span>›</span></button>
    </div>

    <nav class="mm-tabbar">
      <router-link class="mm-tab" to="/m/home"><span class="mm-tab-ico">🔧</span>站点</router-link>
      <router-link class="mm-tab" to="/m/scope"><span class="mm-tab-ico">📦</span>产品</router-link>
      <router-link class="mm-tab active" to="/m/me"><span class="mm-tab-ico">👤</span>人员</router-link>
      <router-link class="mm-tab" to="/m/more"><span class="mm-tab-ico">⋯</span>其他</router-link>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, getUser, clearToken } from '../api'

const router = useRouter()
const user = getUser()
const scope = ref<any>({ stations: [], products: [] })
const showQr = ref(false)
const initial = computed(() => (user?.name || user?.username || '操').slice(0, 1))
const roleLabel = computed(() => user?.role === 'admin' ? '管理员' : user?.role || '操作员')
const stations = computed(() => scope.value?.stations || [])
const products = computed(() => scope.value?.products || [])

function logout() {
  clearToken()
  router.push('/m/login')
}
onMounted(async () => {
  try { scope.value = await api.accountScope() } catch { scope.value = { stations: [], products: [] } }
})
</script>

<style scoped>
.mm-page { min-height: 100vh; background: var(--dm-bg, #F5F6F8); color: var(--dm-text-1, #2B2E31); padding-bottom: 76px; }
.mm-head { display: flex; align-items: center; gap: 10px; padding: 16px; }
.mm-head h1 { flex: 1; text-align: center; font-size: 17px; }
.mm-back { width: 34px; height: 34px; border: 1px solid var(--dm-border); background: #fff; border-radius: 10px; font-size: 20px; cursor: pointer; }
.mm-dot { width: 34px; }
.mm-profile { display: flex; align-items: center; gap: 14px; margin: 0 16px 14px; padding: 18px; background: var(--dm-card, #fff); border: 1px solid var(--dm-border); border-radius: 14px; }
.mm-avatar { width: 52px; height: 52px; border-radius: 50%; background: var(--dm-red-50, #FDECEA); color: var(--dm-red-500, #E61736); display: grid; place-items: center; font-size: 20px; font-weight: 700; }
.mm-profile b { display: block; font-size: 16px; }
.mm-profile small { color: var(--dm-text-3, #8C9199); font-size: 12px; }
.mm-card { margin: 0 16px 14px; background: var(--dm-card, #fff); border: 1px solid var(--dm-border); border-radius: 14px; padding: 14px 16px; }
.mm-card h3 { margin: 0 0 10px; font-size: 14px; }
.mm-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid var(--dm-border); font-size: 13px; }
.mm-row span { color: var(--dm-text-3, #8C9199); }
.mm-chips { display: flex; flex-wrap: wrap; gap: 6px; padding-top: 10px; }
.mm-chip { font-size: 11px; border-radius: 999px; padding: 2px 8px; background: var(--dm-red-50, #FDECEA); color: var(--dm-red-500, #E61736); }
.mm-link { display: flex; justify-content: space-between; width: 100%; padding: 13px 0; border: 0; border-bottom: 1px solid var(--dm-border); background: transparent; color: inherit; font: inherit; font-size: 13px; text-decoration: none; cursor: pointer; }
.mm-link.danger { color: var(--dm-danger, #E61736); border-bottom: 0; }
.mm-qr { padding: 10px 0; }
.mm-tabbar { position: fixed; left: 0; right: 0; bottom: 0; display: flex; border-top: 1px solid var(--dm-border); background: #fff; padding: 8px 0 14px; }
.mm-tab { flex: 1; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 11px; text-decoration: none; }
.mm-tab-ico { display: block; font-size: 20px; }
.mm-tab.active { color: var(--dm-red-500, #E61736); font-weight: 600; }
</style>
