<template>
  <div class="mh-page">
    <header class="mh-topbar">
      <button class="mh-back" type="button" aria-label="返回" @click="goBack">‹</button>
      <h1>戴盟作业台</h1>
      <button class="mh-avatar" type="button" aria-label="个人资料" @click="router.push('/m/me')">{{ initial }}</button>
    </header>

    <section class="mh-ctx">
      <div class="mh-ctx-main">
        <b>{{ user?.name || user?.username || '操作员' }}</b>
        <small>{{ stationLabel }} · {{ productLabel }}</small>
      </div>
      <router-link class="mh-switch" to="/m/scope">切换 ›</router-link>
    </section>

    <button class="mh-quick" type="button" @click="goScan">
      <span class="mh-quick-ico">📷</span>
      <span><b>扫码 / 相册识别 SN</b><small>扫描 16 位序列号后回车</small></span>
      <span class="mh-quick-arrow">›</span>
    </button>

    <div class="mh-grid">
      <router-link class="mh-entry" to="/m/stations">
        <span class="mh-badge" v-if="stationCount">{{ stationCount }}</span>
        <span class="mh-entry-ico">🔧</span><b>过站作业</b><small>本站当前工单的过站、返修与装箱</small><div class="mh-subs"><router-link to="/station-op">站点作业</router-link><router-link to="/station-op/R100">返修回站</router-link><router-link to="/station-op/pack">装箱出库</router-link></div>
      </router-link>
      <router-link class="mh-entry" to="/wo">
        <span class="mh-entry-ico">📋</span><b>工单与 SN</b><small>接单、建档、换标与在制查询</small><div class="mh-subs"><router-link to="/wo">工单列表</router-link><router-link to="/sn-batch">SN 建档</router-link><router-link to="/station">换标</router-link></div>
      </router-link>
      <router-link class="mh-entry" to="/ncr">
        <span class="mh-entry-ico">⚠️</span><b>质量不良</b><small>不良上报、代码选择与返修队列</small><div class="mh-subs"><router-link to="/station">不良上报</router-link><router-link to="/sn-ops">返修队列</router-link><router-link to="/ncr">NCR</router-link></div>
      </router-link>
      <router-link class="mh-entry" to="/query">
        <span class="mh-entry-ico">🔍</span><b>扫码追溯</b><small>按 SN / 箱号查询过站履历</small><div class="mh-subs"><router-link to="/query">SN 查询</router-link><router-link to="/query">箱号查询</router-link><router-link to="/sn-detail">履历</router-link></div>
      </router-link>
      <router-link class="mh-entry" to="/m/me">
        <span class="mh-entry-ico">👤</span><b>个人中心</b><small>我的资料、登录二维码、切换账号与站点</small>
      </router-link>
    </div>


    <nav class="mh-tabbar">
      <router-link class="mh-tab active" to="/m/home"><span class="mh-tab-ico">🔧</span>站点</router-link>
      <router-link class="mh-tab" to="/m/scope"><span class="mh-tab-ico">📦</span>产品</router-link>
      <router-link class="mh-tab" to="/m/me"><span class="mh-tab-ico">👤</span>人员</router-link>
      <router-link class="mh-tab" to="/m/more"><span class="mh-tab-ico">⋯</span>其他</router-link>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, getUser } from '../api'

const router = useRouter()
const user = getUser()
const ctx = ref<any>(null)
const scope = ref<any>({ stations: [], products: [] })
const initial = computed(() => (user?.avatar || user?.name || user?.username || '操').slice(0, 1))
const stationCount = computed(() => (scope.value?.stations || []).length)
const stationLabel = computed(() => {
  const first = (scope.value?.stations || [])[0]
  return first ? `${first.code || ''} ${first.name || ''}`.trim() : '未选择站点'
})
const productLabel = computed(() => {
  const first = (scope.value?.products || [])[0]
  return first ? `${first.code || ''} ${first.name || ''}`.trim() : '未绑定产品'
})
const selectedStation = computed(() => localStorage.getItem('mes_m_station') || (scope.value?.stations || [])[0]?.code || '')
const selectedProduct = computed(() => localStorage.getItem('mes_m_product') || (scope.value?.products || [])[0]?.code || '')
function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/m/login')
}
function goScan() {
  if (selectedStation.value) router.push(`/m/station/${encodeURIComponent(selectedStation.value)}`)
  else router.push('/m/scope')
}
onMounted(async () => {
  try { scope.value = await api.accountScope() } catch { scope.value = { stations: [], products: [] } }
})
</script>

<style scoped>
.mh-page { min-height: 100vh; background: var(--dm-bg, #F5F6F8); color: var(--dm-text-1, #2B2E31); padding-bottom: 76px; }
.mh-topbar { display: flex; align-items: center; gap: 10px; padding: 16px 16px 10px; }
.mh-topbar h1 { flex: 1; text-align: center; font-size: 17px; font-weight: 700; }
.mh-back, .mh-avatar { width: 34px; height: 34px; border: 1px solid var(--dm-border, #E6E8EB); background: #fff; border-radius: 10px; display: grid; place-items: center; font-size: 18px; cursor: pointer; }
.mh-avatar { border-radius: 50%; background: #D9DEE5; color: #fff; font-size: 13px; }
.mh-ctx { margin: 0 16px; background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 14px; padding: 12px 14px; display: flex; align-items: center; gap: 10px; }
.mh-ctx-main { flex: 1; min-width: 0; }
.mh-ctx-main b { display: block; font-size: 13px; font-weight: 600; }
.mh-ctx-main small { display: block; color: var(--dm-text-3, #8C9199); font-size: 11px; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mh-switch { font-size: 12px; color: var(--dm-red-500, #E61736); white-space: nowrap; text-decoration: none; }
.mh-quick { width: calc(100% - 32px); margin: 12px 16px 0; display: flex; align-items: center; gap: 10px; border: 1.5px solid #F7B9C4; background: #fff; border-radius: 14px; padding: 13px 15px; color: var(--dm-red-500, #E61736); cursor: pointer; text-align: left; font-family: inherit; }
.mh-quick-ico { font-size: 20px; }
.mh-quick b { display: block; font-size: 14px; }
.mh-quick small { display: block; color: var(--dm-text-3, #8C9199); font-size: 11px; margin-top: 2px; }
.mh-quick-arrow { margin-left: auto; color: var(--dm-text-3, #8C9199); }
.mh-grid { padding: 14px 16px 0; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.mh-entry { position: relative; background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 16px; padding: 15px; text-decoration: none; color: inherit; min-height: 108px; }
.mh-entry-ico { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 12px; background: var(--dm-red-50, #FDECEA); font-size: 20px; }
.mh-entry b { display: block; margin-top: 10px; font-size: 14px; }
.mh-entry small { display: block; color: var(--dm-text-3, #8C9199); font-size: 11px; margin-top: 4px; }
.mh-badge { position: absolute; right: 12px; top: 12px; background: var(--dm-red-500, #E61736); color: #fff; font-size: 11px; border-radius: 9px; padding: 1px 7px; }
.mh-more { margin: 14px 16px 0; background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 16px; overflow: hidden; }
.mh-more summary { list-style: none; display: flex; align-items: center; gap: 8px; padding: 15px 16px; cursor: pointer; font-weight: 700; }
.mh-more summary::-webkit-details-marker { display: none; }
.mh-count { font-size: 11px; color: var(--dm-text-3, #8C9199); font-weight: 400; }
.mh-arrow { margin-left: auto; color: var(--dm-text-3, #8C9199); transition: transform .2s; }
.mh-more[open] .mh-arrow { transform: rotate(180deg); }
.mh-more-list { padding: 0 16px 12px; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.mh-more-item { border: 1px solid var(--dm-border, #E6E8EB); border-radius: 12px; padding: 12px; text-decoration: none; color: inherit; min-height: 56px; }
.mh-more-item b { display: block; font-size: 13px; }
.mh-more-item small { display: block; color: var(--dm-text-3, #8C9199); font-size: 11px; margin-top: 3px; }
.mh-tabbar { position: fixed; left: 0; right: 0; bottom: 0; display: flex; border-top: 1px solid var(--dm-border, #E6E8EB); background: #fff; padding: 8px 0 14px; }
.mh-tab { flex: 1; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 11px; text-decoration: none; background: transparent; border: 0; cursor: pointer; font-family: inherit; }
.mh-tab-ico { display: block; font-size: 20px; }
.mh-tab.active { color: var(--dm-red-500, #E61736); font-weight: 600; }
</style>

<style scoped>
.mh-subs { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.mh-subs a { font-size: 10px; color: var(--dm-text-2, #484B4E); text-decoration: none; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 999px; padding: 2px 7px; }
</style>
