<template>
  <div class="ss-wrap" ref="rootEl">
    <button class="ss-trigger" type="button" :aria-expanded="open" @click.stop="open = !open">
      <span class="ss-dot"></span>
      <span class="ss-current">{{ currentLabel }}</span>
      <span class="ss-arrow">▾</span>
    </button>

    <div v-if="open" class="ss-panel" @click.stop>
      <input v-model="keyword" class="ss-search" placeholder="搜索站点编码 / 名称" />
      <div v-if="!filtered.length" class="ss-empty">暂无授权站点</div>

      <div v-for="group in grouped" :key="group.key" class="ss-group">
        <div v-if="grouped.length > 1" class="ss-group-title">{{ group.label }} · {{ group.items.length }} 个授权站点</div>
        <button v-for="s in group.items" :key="s.code" type="button" class="ss-row"
          :class="{ active: currentStation === s.code }" @click="select(s)">
          <span class="ss-row-main">
            <b class="mono">{{ s.code }}</b>
            <span>{{ s.name }}</span>
          </span>
          <span class="ss-row-side">
            <span class="ss-type" :class="s.type">{{ typeLabel(s.type) }}</span>
            <small v-if="s.todoCount">待办 {{ s.todoCount }}</small>
          </span>
          <span v-if="currentStation === s.code" class="ss-check">当前站点</span>
        </button>
        <div v-if="stationProducts(selectedStationCode).length" class="ss-products">
          <span v-for="p in stationProducts(selectedStationCode)" :key="p.code" class="ss-product-chip">{{ p.code }}</span>
        </div>
      </div>
      <p class="ss-note">仅显示你有权限的站点；未授权 / 已停用站点不在列表中。</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, getToken } from '../api'
import { sharedPerms } from '../stores/permStore'
import { isAdminPerms } from '../utils/permission'

const open = ref(false)
const keyword = ref('')
const scope = ref<any>({ stations: [], products: [], workOrders: [] })
const rootEl = ref<HTMLElement | null>(null)

const currentStation = ref(localStorage.getItem('mes_station') || '')
const selectedStationCode = ref('')

const isAdmin = computed(() => isAdminPerms(sharedPerms.value || []))
const stations = computed(() => {
  const list = scope.value?.stations || []
  if (isAdmin.value) return list // 管理角色可见全部
  return list.filter((s: any) => s.enabled !== false)
})
const filtered = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return stations.value
  return stations.value.filter((s: any) =>
    String(s.code).toLowerCase().includes(k) || String(s.name).toLowerCase().includes(k))
})
const grouped = computed(() => {
  const TYPE: Record<string, string> = { quality: '质量检验', repair: '维修返修', warehouse: '包装出库' }
  if (filtered.value.length <= 5) return [{ key: 'all', label: '全部站点', items: filtered.value }]
  const map = new Map<string, any[]>()
  for (const s of filtered.value) {
    const key = TYPE[String(s.type)] || '其他站点'
    map.set(key, [...(map.get(key) || []), s])
  }
  return [...map.entries()].map(([key, items]) => ({ key, label: key, items }))
})
const currentLabel = computed(() => {
  if (!currentStation.value) return '选择站点'
  const s = stations.value.find((x: any) => x.code === currentStation.value)
  return s ? `${s.code} ${s.name}` : currentStation.value
})
function typeLabel(v: string) { return ({ quality: '质量', repair: '维修', warehouse: '仓库' } as Record<string, string>)[v] || v || '站点' }
function stationProducts(code: string) {
  if (!code) return []
  const productCodes = new Set(
    (scope.value?.workOrders || []).filter((w: any) => w.station === code).map((w: any) => String(w.product || '').toUpperCase())
  )
  return (scope.value?.products || []).filter((p: any) => productCodes.has(String(p.code || '').toUpperCase()))
}
function select(s: any) {
  currentStation.value = s.code
  localStorage.setItem('mes_station', s.code)
  selectedStationCode.value = s.code
  open.value = false
  window.dispatchEvent(new CustomEvent('mes-station-change', { detail: { station: s.code } }))
}
function onDocClick(e: Event) { if (rootEl.value && !rootEl.value.contains(e.target as Node)) open.value = false }

async function load() {
  // 未登录时不要预取范围：否则登录页会先发一个 401，可能在扫码登录刚写入令牌后
  // 触发 handleUnauthorized 清空令牌，表现为“扫码后没登进去”。
  if (!getToken()) return
  try { scope.value = await api.accountScope() } catch { scope.value = { stations: [], products: [], workOrders: [] } }
  if (!currentStation.value && stations.value[0]) currentStation.value = stations.value[0].code
}
onMounted(() => { document.addEventListener('click', onDocClick); void load() })
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))
</script>

<style scoped>
.ss-wrap { position: relative; }
.ss-trigger { display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 12px; border: 1px solid rgba(255,255,255,.22); background: rgba(255,255,255,.08); color: #fff; border-radius: var(--dm-radius-control); cursor: pointer; font-family: inherit; font-size: 13px; }
.ss-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--dm-red-500, #E61736); }
.ss-current { max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ss-arrow { color: rgba(255,255,255,.6); }
.ss-panel { position: absolute; right: 0; top: calc(100% + 8px); z-index: 40; width: min(360px, calc(100vw - 32px)); max-height: min(480px, calc(100vh - 96px)); overflow: auto; background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: var(--dm-radius-card); box-shadow: 0 12px 32px rgba(0,0,0,.14); padding: 12px; color: var(--dm-text-1, #2B2E31); }
.ss-search { margin-bottom: 10px; }
.ss-empty { padding: 24px; text-align: center; color: var(--dm-text-3); font-size: 13px; }
.ss-group-title { font-size: 11px; color: var(--dm-text-3); margin: 10px 0 6px; }
.ss-row { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 6px; width: 100%; text-align: left; border: 1px solid var(--dm-border); background: #fff; border-radius: var(--dm-radius-control); padding: 8px 10px; margin-bottom: 6px; cursor: pointer; font-family: inherit; position: relative; }
.ss-row.active { border-color: var(--dm-red-500); background: var(--dm-red-50); }
.ss-row-main { display: grid; gap: 2px; min-width: 0; }
.ss-row-main b { font-size: 13px; }
.ss-row-main span { color: var(--dm-text-3); font-size: 11px; }
.ss-row-side { display: grid; justify-items: end; gap: 2px; }
.ss-type { border-radius: 999px; padding: 2px 7px; font-size: 10px; background: #F1F3F7; color: var(--dm-text-2); }
.ss-type.repair { background: var(--dm-warning-soft); color: var(--dm-warning); }
.ss-type.warehouse { background: var(--dm-success-soft); color: var(--dm-success); }
.ss-check { font-size: 10px; color: var(--dm-red-500); }
.ss-products { display: flex; flex-wrap: wrap; gap: 6px; margin: -2px 0 8px; padding-left: 12px; }
.ss-product-chip { border-radius: 999px; padding: 2px 8px; background: var(--dm-info-soft); color: var(--dm-info); font-size: 10px; }
.ss-note { margin: 10px 0 0; font-size: 11px; color: var(--dm-text-3); }
</style>
