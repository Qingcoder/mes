<template>
  <div class="ms-page">
    <header class="ms-topbar">
      <button class="ms-back" type="button" aria-label="返回" @click="router.back()">‹</button>
      <h1>选择站点与产品</h1>
      <span class="ms-spacer" />
    </header>

    <p class="ms-lead">本账户已授权 <b>{{ scope.stations.length }}</b> 个站点 · <b>{{ scope.products.length }}</b> 款产品；未授权的站点 / 产品不可见。</p>

    <section class="ms-block">
      <div class="ms-block-head">
        <b>选择站点</b>
        <small>作业中可从顶部随时切换</small>
      </div>
      <div class="ms-list">
        <button
          v-for="s in scope.stations" :key="s.code"
          type="button" class="ms-item" :class="{ active: station === s.code }"
          @click="pickStation(s.code)"
        >
          <span class="ms-ico">📍</span>
          <span class="ms-main"><b>{{ s.code }}</b><small>{{ s.name }} · {{ s.type || '作业站' }}</small></span>
          <span class="ms-badge">待办 {{ s.todoCount }}</span>
        </button>
        <div v-if="!scope.stations.length" class="ms-empty">当前账号暂无授权站点</div>
      </div>
    </section>

    <section class="ms-block">
      <div class="ms-block-head">
        <b>选择产品</b>
        <small>随所选站点联动过滤</small>
      </div>
      <div class="ms-list">
        <button
          v-for="p in availableProducts" :key="p.code"
          type="button" class="ms-item" :class="{ active: product === p.code }"
          @click="product = p.code"
        >
          <span class="ms-ico">📦</span>
          <span class="ms-main"><b>{{ p.code }}</b><small>{{ p.name }}</small></span>
          <span class="ms-badge">待办 {{ p.todoCount }}</span>
        </button>
        <div v-if="!availableProducts.length" class="ms-empty">该站点暂无授权产品</div>
      </div>
    </section>

    <button class="ms-submit" type="button" :disabled="!station || !product" @click="confirm">进入作业</button>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const scope = ref<any>({ stations: [], products: [] })
const station = ref(localStorage.getItem('mes_m_station') || '')
const product = ref(localStorage.getItem('mes_m_product') || '')
const availableProducts = computed(() => {
  const all = scope.value?.products || []
  if (!station.value) return all
  const codes = new Set<string>()
  const woScope = scope.value?.workOrders || []
  woScope.filter((w: any) => w.station === station.value).forEach((w: any) => codes.add(String(w.product || '').toUpperCase()))
  if (!codes.size) return all
  return all.filter((p: any) => codes.has(String(p.code || '').toUpperCase()))
})
function pickStation(code: string) {
  station.value = code
  if (!availableProducts.value.some((p: any) => p.code === product.value)) product.value = ''
}
function confirm() {
  localStorage.setItem('mes_m_station', station.value)
  localStorage.setItem('mes_m_product', product.value)
  router.push(`/m/station/${encodeURIComponent(station.value)}`)
}
onMounted(async () => {
  try { scope.value = await api.accountScope() } catch { scope.value = { stations: [], products: [] } }
})
</script>

<style scoped>
.ms-page { min-height: 100vh; background: var(--dm-bg, #F5F6F8); color: var(--dm-text-1, #2B2E31); padding-bottom: 90px; }
.ms-topbar { display: flex; align-items: center; gap: 10px; padding: 16px; }
.ms-topbar h1 { flex: 1; text-align: center; font-size: 17px; font-weight: 700; }
.ms-back { width: 34px; height: 34px; border: 1px solid var(--dm-border, #E6E8EB); background: #fff; border-radius: 10px; font-size: 18px; cursor: pointer; }
.ms-spacer { width: 34px; }
.ms-lead { margin: 0 16px 14px; font-size: 12px; color: var(--dm-text-3, #8C9199); }
.ms-lead b { color: var(--dm-red-500, #E61736); }
.ms-block { margin: 0 16px 14px; background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 14px; padding: 14px; }
.ms-block-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
.ms-block-head b { font-size: 14px; }
.ms-block-head small { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.ms-list { display: grid; gap: 10px; }
.ms-item { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 56px; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 12px; background: #fff; padding: 10px 12px; cursor: pointer; text-align: left; font-family: inherit; }
.ms-item.active { border-color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.ms-ico { font-size: 18px; }
.ms-main { flex: 1; min-width: 0; }
.ms-main b { display: block; font-size: 14px; }
.ms-main small { display: block; color: var(--dm-text-3, #8C9199); font-size: 11px; margin-top: 2px; }
.ms-badge { font-size: 11px; color: var(--dm-text-3, #8C9199); }
.ms-empty { padding: 18px; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 12px; }
.ms-submit { position: fixed; left: 16px; right: 16px; bottom: 20px; height: 48px; border: 0; border-radius: 12px; background: var(--dm-red-500, #E61736); color: #fff; font-size: 15px; font-weight: 600; cursor: pointer; }
.ms-submit:disabled { background: #D9DEE5; cursor: not-allowed; }
</style>
