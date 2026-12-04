<template>
  <div class="ops-page">
    <div class="ops-head">
      <div>
        <h2>SN 状态标注与批量流程改派</h2>
        <p class="sub">数据追溯 / 批量作业 · 先预览命中清单，再二次确认执行</p>
      </div>
      <div class="row">
        <router-link class="btn" to="/sn-library">返回 SN 库</router-link>
      </div>
    </div>

    <div v-if="error" class="msg err">{{ error }}</div>
    <div v-if="notice" class="msg ok">{{ notice }}</div>

    <div class="card filter-card">
      <div class="filter-grid">
        <label>当前状态<select v-model="filters.state" @change="load"><option value="">全部状态</option><option v-for="s in states" :key="s.value" :value="s.value">{{ s.label }}</option></select></label>
        <label>工单<select v-model.number="filters.woId" @change="load"><option :value="0">全部工单</option><option v-for="w in wos" :key="w.id" :value="w.id">{{ w.wo_no }}</option></select></label>
        <label>当前站<input v-model="filters.station" placeholder="OP10" @keyup.enter="load" /></label>
        <label>SN 关键字<input v-model="filters.keyword" placeholder="16 位 SN" @keyup.enter="load" /></label>
        <button class="btn primary" type="button" @click="load">查询命中</button>
      </div>
    </div>

    <div class="ops-grid">
      <section class="card list-card">
        <div class="panel-head">
          <b>命中清单（{{ rows.length }}）</b>
          <span class="mini">已选 {{ selected.length }} 条</span>
        </div>
        <div class="table-scroll">
          <table>
            <thead><tr><th><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th><th>SN</th><th>状态</th><th>工单</th><th>当前站</th><th>标注</th></tr></thead>
            <tbody>
              <tr v-for="r in rows" :key="r.sn" :class="{ excluded: r.excluded }">
                <td><input type="checkbox" :disabled="r.excluded" :checked="selected.includes(r.sn)" @change="toggleOne(r.sn)" /></td>
                <td class="mono">{{ r.sn }}</td>
                <td><span class="tag" :class="r.state">{{ stateText(r.state) }}</span></td>
                <td class="mono">{{ r.woNo || '—' }}</td>
                <td>{{ r.station || '—' }}</td>
                <td><span v-if="r.frozen" class="tag failed">已冻结</span><span v-else class="mini">—</span></td>
              </tr>
              <tr v-if="!rows.length"><td colspan="6" class="empty">无命中 SN，请调整筛选条件</td></tr>
            </tbody>
          </table>
        </div>
        <p class="mini exclude-note">已装箱 SN 自动排除，不参与标注与改派。</p>
      </section>

      <section class="card action-card">
        <div class="panel-head"><b>批量操作</b></div>
        <h4>① 快速标注状态</h4>
        <label>标注类型<select v-model="markForm.mark"><option value="">请选择</option><option value="frozen">质量冻结</option><option value="pending_review">待判定（需 NCR）</option><option value="concession">让步接收（需 NCR）</option><option value="rework_assign">返工指定（需返工单）</option></select></label>
        <label>原因<input v-model="markForm.reason" placeholder="必填，写入审计" /></label>
        <button class="btn full" type="button" :disabled="!selected.length || !markForm.mark || !markForm.reason.trim() || busy" @click="doMark">批量标注（{{ selected.length }}）</button>

        <h4>② 批量切换流程 / 工单</h4>
        <label>目标工单<select v-model.number="reassignForm.newWoId"><option :value="0">请选择</option><option v-for="w in wos" :key="w.id" :value="w.id">{{ w.wo_no }} · {{ w.product }}</option></select></label>
        <label>接手站<select v-model="reassignForm.station"><option value="">新流程首站</option><option v-for="c in targetStations" :key="c" :value="c">{{ c }}</option></select></label>
        <label>原因<input v-model="reassignForm.reason" placeholder="必填，写入审计" /></label>
        <div class="warn">改派后 SN 归属切到新工单，原过站履历保留。已冻结 / 已装箱 SN 自动排除。</div>
        <button class="btn primary full" type="button" :disabled="!selected.length || !reassignForm.newWoId || !reassignForm.reason.trim() || busy" @click="doReassign">预览并改派（{{ selected.length }}）</button>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { unitStateText } from '../utils/stateText'

const states = [
  { value: 'pending', label: '待过站' }, { value: 'passed', label: '在制' }, { value: 'failed', label: '不良' },
  { value: 'rework', label: '返修中' }, { value: 'station_done', label: '待装箱' }, { value: 'packed', label: '已装箱' },
]
const filters = reactive<any>({ state: '', woId: 0, station: '', keyword: '' })
const rows = ref<any[]>([])
const wos = ref<any[]>([])
const selected = ref<string[]>([])
const markForm = reactive<any>({ mark: '', reason: '' })
const reassignForm = reactive<any>({ newWoId: 0, station: '', reason: '' })
const busy = ref(false)
const error = ref('')
const notice = ref('')
const allSelected = computed(() => rows.value.length > 0 && rows.value.filter(r => !r.excluded).every(r => selected.value.includes(r.sn)))
const targetStations = computed(() => wos.value.find(w => w.id === reassignForm.newWoId)?.stations || [])
function stateText(s: string) { return unitStateText(s) }
function toggleAll(e: Event) { selected.value = (e.target as HTMLInputElement).checked ? rows.value.filter(r => !r.excluded).map(r => r.sn) : [] }
function toggleOne(sn: string) { selected.value = selected.value.includes(sn) ? selected.value.filter(x => x !== sn) : [...selected.value, sn] }
async function load() {
  error.value = ''; notice.value = ''
  try {
    const q = new URLSearchParams({ state: filters.state, woId: String(filters.woId), station: filters.station, keyword: filters.keyword, limit: '200' })
    const res: any = await api.snOpsList(q.toString())
    rows.value = res.items || []
    selected.value = []
  } catch (e: any) { error.value = e.message || '加载失败' }
}
async function doMark() {
  if (!selected.value.length) return
  if (!window.confirm(`确认对 ${selected.value.length} 条 SN 执行「${markForm.mark}」标注？将写入审计。`)) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const r: any = await api.snOpsMark({ sns: selected.value, mark: markForm.mark, reason: markForm.reason })
    notice.value = `已标注 ${r.updated} 条${r.failed?.length ? `，失败 ${r.failed.length} 条` : ''}`
    markForm.reason = ''
    await load()
  } catch (e: any) { error.value = e.message || '标注失败' }
  finally { busy.value = false }
}
async function doReassign() {
  if (!selected.value.length || !reassignForm.newWoId) return
  const wo = wos.value.find(w => w.id === reassignForm.newWoId)
  if (!window.confirm(`确认预览对照：\n来源：当前筛选 ${selected.value.length} 条 SN\n目标：${wo?.wo_no} · 接手站 ${reassignForm.station || '新流程首站'}\n\n执行后 SN 归属切换、履历保留，确认执行？`)) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const r: any = await api.snOpsReassign({ sns: selected.value, newWoId: reassignForm.newWoId, station: reassignForm.station, reason: reassignForm.reason })
    notice.value = `已改派 ${r.updated} 条到 ${r.targetWo}${r.failed?.length ? `，失败 ${r.failed.length} 条` : ''}`
    reassignForm.reason = ''
    await load()
  } catch (e: any) { error.value = e.message || '改派失败' }
  finally { busy.value = false }
}
onMounted(async () => {
  try { wos.value = await api.listWO(); await load() } catch (e: any) { error.value = e.message }
})
</script>

<style scoped>
.ops-page { max-width: 1400px; margin: 0 auto; }
.ops-head, .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.filter-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)) auto; gap: 10px; align-items: end; }
.filter-grid label { display: grid; gap: 4px; font-size: 12px; color: var(--dm-text-2, #484B4E); }
.ops-grid { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(300px, .8fr); gap: 14px; align-items: start; }
.excluded { opacity: .5; }
.exclude-note { margin-top: 8px; }
.action-card h4 { margin: 14px 0 8px; font-size: 13px; }
.action-card label { display: grid; gap: 4px; margin-bottom: 10px; font-size: 12px; color: var(--dm-text-2, #484B4E); }
.full { width: 100%; }
.warn { border-radius: 8px; padding: 8px 10px; background: var(--dm-warning-50, #FFF3E2); color: var(--dm-warning, #C77700); font-size: 11px; margin: 10px 0; }
.empty { text-align: center; color: var(--dm-text-3, #8C9199); padding: 24px; }
@media (max-width: 1000px) { .ops-grid { grid-template-columns: 1fr; } .filter-grid { grid-template-columns: 1fr 1fr; } }
</style>
