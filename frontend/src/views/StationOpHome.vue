<template>
  <div class="so-page">
    <header class="so-head">
      <button class="so-back" type="button" aria-label="返回" @click="router.back()">‹</button>
      <div><h2>站点过站</h2><p class="sub">按当前授权站点进入对应作业台</p></div>
      <span class="so-count">{{ stations.length }} 个授权站点</span>
    </header>

    <div v-if="loading" class="empty">加载站点中…</div>

    <div v-else-if="!stations.length" class="empty-state">
      <span class="empty-icon">⛔</span>
      <b>暂无站点权限，请联系主管开通</b>
      <p class="mini">授权站点由人员挂靠与角色权限共同决定。</p>
      <button class="btn" type="button" @click="load">重新加载</button>
    </div>

    <template v-else>
      <div v-if="stations.length === 1" class="so-single">
        <p>当前仅授权 1 个站点，直接进入作业台。</p>
        <button class="btn primary" type="button" @click="enter(stations[0])">进入 {{ stations[0].code }} {{ stations[0].name }}</button>
        <button class="btn" type="button" @click="showList = true">查看站点列表</button>
      </div>

      <div v-if="stations.length > 1 || showList" class="so-groups">
        <section v-for="group in grouped" :key="group.key" class="card so-group">
          <div class="panel-head">
            <b>{{ group.label }}</b>
            <span class="mini">{{ group.items.length }} 个授权站点</span>
          </div>
          <div class="so-grid">
            <button v-for="s in group.items" :key="s.code" type="button" class="so-card"
              :class="{ active: s.code === currentStation }" @click="enter(s)">
              <span class="so-type" :class="s.type">{{ typeLabel(s.type) }}</span>
              <b class="mono">{{ s.code }}</b>
              <span>{{ s.name }}</span>
              <small>待办 {{ s.todoCount || 0 }} 台</small>
              <div v-if="productsOf(s).length > 1" class="so-chips">
                <span v-for="p in productsOf(s)" :key="p.code || p" class="so-chip">{{ p.code || p }}</span>
              </div>
              <span v-if="s.code === currentStation" class="so-current">当前站点</span>
            </button>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const stations = ref<any[]>([])
const scopeData = ref<any>({})
const loading = ref(true)
const showList = ref(false)
const currentStation = ref(localStorage.getItem('mes_station') || '')

const grouped = computed(() => {
  if (stations.value.length <= 5) return [{ key: 'all', label: '全部授权站点', items: stations.value }]
  const map = new Map<string, any[]>()
  const labels: Record<string, string> = { quality: '过站作业', repair: '返修回站', warehouse: '装箱出库' }
  for (const s of stations.value) {
    const key = labels[s.type] || '其他站点'
    map.set(key, [...(map.get(key) || []), s])
  }
  return [...map.entries()].map(([key, items]) => ({ key, label: key, items }))
})

function typeLabel(t: string) { return ({ quality: '过站', repair: '维修', warehouse: '包装' } as Record<string, string>)[t] || '站点' }
function productsOf(s: any) {
  const direct = s.products || []
  if (direct.length) return direct
  return (scopeData.value?.workOrders || [])
    .filter((w: any) => String(w.station).toUpperCase() === String(s.code).toUpperCase())
    .map((w: any) => ({ code: w.product }))
    .filter((p: any, i: number, arr: any[]) => arr.findIndex(x => x.code === p.code) === i)
}
function enter(s: any) {
  localStorage.setItem('mes_station', s.code)
  localStorage.setItem('mes_station_type', s.type || '')
  if (s.type === 'warehouse') router.push('/station-op/pack')
  else router.push(`/station-op/${encodeURIComponent(s.code)}`)
}
async function load() {
  loading.value = true
  try {
    scopeData.value = await api.accountScope()
    stations.value = scopeData.value?.stations || []
    if (!currentStation.value && stations.value[0]) currentStation.value = stations.value[0].code
  } catch { stations.value = [] }
  finally { loading.value = false }
}
onMounted(load)
</script>

<style scoped>
.so-page { max-width: 1200px; margin: 0 auto; }
.so-head { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; }
.so-head > div { flex: 1; }
.so-count { color: var(--dm-text-3, #8C9199); font-size: 12px; }
.so-back { width: 34px; height: 34px; border: 1px solid var(--dm-border); background: var(--dm-card); border-radius: var(--dm-radius-control); font-size: 20px; cursor: pointer; }
.empty-state { display: grid; gap: 10px; justify-items: center; padding: 64px 20px; color: var(--dm-text-2); }
.empty-icon { font-size: 40px; }
.so-single { display: flex; align-items: center; gap: 12px; padding: 24px; background: var(--dm-card); border: 1px solid var(--dm-border); border-radius: var(--dm-radius-card); }
.so-single p { flex: 1; color: var(--dm-text-2); }
.so-groups { display: grid; gap: 16px; }
.so-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }
.so-card { position: relative; display: grid; gap: 4px; text-align: left; border: 1px solid var(--dm-border); background: var(--dm-card); border-radius: var(--dm-radius-card); padding: 14px; cursor: pointer; font-family: inherit; }
.so-card.active { border-color: var(--dm-red-500); background: var(--dm-red-50); }
.so-card b { font-size: 15px; }
.so-card > span:not(.so-type):not(.so-current) { color: var(--dm-text-2); font-size: 13px; }
.so-card small { color: var(--dm-text-3); font-size: 11px; }
.so-type { justify-self: start; border-radius: 999px; padding: 2px 8px; font-size: 10px; background: #F1F3F7; }
.so-type.repair { background: var(--dm-warning-50); color: var(--dm-warning); }
.so-type.warehouse { background: var(--dm-success-50); color: var(--dm-success); }
.so-chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.so-chip { font-size: 10px; border-radius: 999px; padding: 1px 7px; background: var(--dm-info-soft, #EAF1FF); color: var(--dm-info); }
.so-current { position: absolute; right: 10px; top: 10px; color: var(--dm-red-500); font-size: 10px; }
</style>
