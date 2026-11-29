<template>
  <div>
    <div class="grid g2">
      <div v-if="canCreate" class="card">
        <h2>新建工单</h2>
        <div class="field">
          <label>工单号（自动生成）</label>
          <input v-model="form.wo_no" class="mono" readonly placeholder="按日期编号当天流水自动编号" />
        </div>
        <div class="field"><label>产品</label>
          <div class="row">
            <select v-model="form.productCode" style="flex:1" :disabled="!profileProducts.length">
              <option v-for="p in profileProducts" :key="p.code" :value="p.code">{{ p.name }}（{{ p.code }}）</option>
            </select>
            <router-link v-if="hasProductProfile" class="btn" :to="{ path: '/product-info', query: { product: form.product } }">资料</router-link>
          </div>
          <p v-if="!profileProducts.length" class="mini">还没有带产品档案的产品，请先到「产品资料」创建档案后再建单（建单后产品要关联站点）。</p>
        </div>
        <div class="field"><label>批次</label><input v-model="form.batch" placeholder="第一批" /></div>
        <div class="field">
          <label>过站流程/站点序列</label>
          <div class="flow-summary">
            <div class="flow-summary-text">
              <b>{{ selectedStations.length ? selectedStations.map(stationLabel).join(' → ') : '请选择过站流程 / 站点序列' }}</b>
              <small v-if="selectedFlows.length">已选 {{ selectedFlows.length }} 条流程 · {{ selectedStations.length }} 个站点</small>
              <small v-else>按工艺流程选择，系统自动合并站点顺序</small>
            </div>
            <button class="btn" type="button" @click="openFlowModal">{{ selectedFlows.length ? '重新选择' : '选择流程' }}</button>
          </div>
        </div>
        <div class="field"><label>产品地点</label><select v-model="form.location"><option>戴盟公司</option><option>联想智造</option></select></div>
        <div class="grid2">
          <div class="field">
            <label>关联设备</label>
            <select :value="form.relatedEquipment[0] || ''" @change="setRelated('equipment', ($event.target as HTMLSelectElement).value)">
              <option value="">请选择</option>
              <option v-for="item in relationOptions.equipment" :key="'e-' + item.code" :value="item.code">{{ item.name }}</option>
            </select>
          </div>
          <div class="field">
            <label>关联人员</label>
            <select :value="form.relatedPersons[0] || ''" @change="setRelated('persons', ($event.target as HTMLSelectElement).value)">
              <option value="">请选择</option>
              <option v-for="item in relationOptions.persons" :key="'u-' + item.code" :value="item.code">{{ item.name }}</option>
            </select>
          </div>
        </div>
        <button class="btn primary" @click="create">建单</button>
      </div>

      <div v-if="canImport" class="card">
        <h2>导入序列号清单</h2>
        <p class="sub">支持单条录入、批量粘贴或上传表格；重复序列号自动跳过</p>
        <div class="field"><label>选择工单</label><select v-model="importWO"><option value="">请选择</option><option v-for="w in wos" :key="w.id" :value="w.id">{{ w.wo_no }} · {{ w.product }}</option></select></div>
        <div class="import-tabs">
          <button :class="{ active: importMode === 'single' }" @click="importMode = 'single'">单条导入</button>
          <button :class="{ active: importMode === 'batch' }" @click="importMode = 'batch'">批量导入</button>
        </div>
        <div v-if="importMode === 'single'">
          <div class="field"><label>序列号</label><input v-model="singleSn" class="mono" placeholder="16 位序列号" @keyup.enter="importSingle" /></div>
          <button class="btn primary" :disabled="!importWO || !singleSn.trim()" @click="importSingle">导入单条</button>
        </div>
        <div v-else>
          <div class="field">
            <label>序列号清单（每行一个，或逗号分隔）</label>
            <textarea v-model="snText" rows="7" class="mono" placeholder="DAP93226AS00019D&#10;DAP93226AS000294"></textarea>
            <p class="sn-counter">{{ snCount }} / 1000</p>
          </div>
          <div class="toolbar">
            <button class="btn" @click="downloadSnTemplate">下载导入模板</button>
            <label class="btn file-btn">选择表格文件<input type="file" accept=".xlsx,.xls,.csv,.txt" @change="onSnFile" /></label>
            <button class="btn primary" :disabled="!importWO || !snText.trim()" @click="importSNs">批量导入</button>
          </div>
          <div v-if="fileName" class="mini">已读取：{{ fileName }}（{{ parsedCount }} 条）</div>
        </div>
        <div v-if="importError" class="msg err">{{ importError }}</div>
      </div>
    </div>

    <div v-if="msg" :class="['msg', msgOk ? 'ok' : 'err']">{{ msg }}</div>

    <div class="card">
      <h2>工单列表</h2>
      <div class="field" style="max-width:320px"><input v-model="productFilter" placeholder="按工单号 / 产品筛选" /></div>
      <div class="table-scroll">
      <table class="wo-table">
        <thead><tr><th>工单号</th><th>产品</th><th>批次</th><th>序列号数</th><th>站点序列</th><th>配比</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="w in filteredWos" :key="w.id">
            <td class="mono">{{ w.wo_no }}</td><td>{{ w.product }}</td><td>{{ w.batch }}</td>
            <td>{{ w.plan_qty }}</td>
            <td>
              <div>{{ (w.stations || []).join(' → ') }}</div>
              <div v-if="(w.flows || []).length > 1" class="mini">组合 {{ w.flows.length }} 条流程</div>
            </td>
            <td>{{ w.pack_qty }}</td>
            <td><span :class="['tag', 'wo-tag-' + w.status]">{{ statusLabel(w.status) }}</span></td>
            <td><button class="btn" @click="viewWO(w.id)">查看序列号</button></td>
          </tr>
          <tr v-if="!wos.length"><td colspan="8" style="text-align:center;color:var(--muted)">暂无工单</td></tr>
        </tbody>
      </table>
      </div>
    </div>

    <div v-if="detail" class="card">
      <h2>{{ detail.wo.wo_no }} · 序列号清单</h2>
      <div class="table-scroll">
      <table><thead><tr><th>序列号</th><th>当前站</th><th>状态</th><th>不良码</th><th>箱号</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="u in detail.sns" :key="u.id">
            <td class="mono">{{ u.sn }}</td><td>{{ u.current_station || '—' }}</td>
            <td><span :class="['tag', u.state]">{{ unitStateText(u.state) }}</span></td>
            <td>{{ u.fail_code || '—' }}</td><td class="mono">{{ u.box_no || '—' }}</td>
            <td><button v-if="u.state === 'failed'" class="btn" @click="rework(u)">返修回当前站</button></td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <div v-if="flowModalOpen" class="flow-modal-mask" @click.self="flowModalOpen = false">
      <div class="flow-modal" role="dialog" aria-modal="true">
        <div class="flow-modal-head">
          <b>选择过站流程 / 站点序列</b>
          <button type="button" aria-label="关闭" @click="flowModalOpen = false">✕</button>
        </div>
        <WoFlowCombo
          v-model="draftFlowKeys"
          v-model:stations="draftStations"
          v-model:flows="draftFlows"
          :options="flowOptions"
        />
        <div class="flow-modal-foot">
          <button class="btn" type="button" @click="flowModalOpen = false">取消</button>
          <button class="btn primary" type="button" @click="confirmFlowSelection">确认选择</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, onMounted, onUnmounted, watch } from 'vue'
import { sharedPerms } from '../stores/permStore'
import { useRoute } from 'vue-router'
import { api, getUser } from '../api'
import WoFlowCombo from '../components/WoFlowCombo.vue'
import type { FlowOption, WoFlowSelection } from '../types/flow'
import { dedupe, downloadSnTemplate, normalizeSns, parseSnFile, validateSns } from '../utils/import'

const route = useRoute()

const products = ref<any[]>([])
const productProfiles = ref<any[]>([])
// 只有带档案的产品才能建单：产品↔站点的关联写在产品档案里
const profileProducts = computed(() => productProfiles.value.filter((p: any) => p.hasProfile !== false))
const isAdmin = computed(() => getUser()?.role === 'admin')
const canCreate = computed(() => isAdmin.value || sharedPerms.value.includes('wo:create'))
const canImport = computed(() => isAdmin.value || sharedPerms.value.includes('sn:import'))
const wos = ref<any[]>([])
const detail = ref<any>(null)
const msg = ref(''); const msgOk = ref(true)
const configuredFlows = ref<FlowOption[]>([])
// 已选流程 key（顺序即组合顺序）与合并后的站点序列
const selectedFlowKeys = ref<string[]>([])
const selectedFlows = ref<WoFlowSelection[]>([])
const selectedStations = ref<string[]>([])
const flowModalOpen = ref(false)
const draftFlowKeys = ref<string[]>([])
const draftFlows = ref<WoFlowSelection[]>([])
const draftStations = ref<string[]>([])
function openFlowModal() {
  draftFlowKeys.value = [...selectedFlowKeys.value]
  draftFlows.value = selectedFlows.value.map(item => ({ ...item, stations: [...(item.stations || [])] }))
  draftStations.value = [...selectedStations.value]
  flowModalOpen.value = true
}
function confirmFlowSelection() {
  selectedFlowKeys.value = [...draftFlowKeys.value]
  selectedFlows.value = draftFlows.value.map(item => ({ ...item, stations: [...(item.stations || [])] }))
  selectedStations.value = [...draftStations.value]
  flowModalOpen.value = false
}
const form = ref({ wo_no: '', product: '', productCode: '', batch: '', plan_qty: 0, pack_qty: 1, location: '戴盟公司', relatedEquipment: [] as string[], relatedPersons: [] as string[] })
const relationOptions = reactive<any>({ equipment: [], persons: [] })
const woNoLoading = ref(false)
let woNoTimer: ReturnType<typeof setTimeout> | null = null
let woNoSeq = 0
const importWO = ref<number | ''>('')
const snText = ref('')
const importMode = ref<'single' | 'batch'>('batch')
const singleSn = ref('')
const fileName = ref('')
const parsedCount = ref(0)
const importError = ref('')
const productFilter = ref('')
const filteredWos = computed(() => {
  const k = productFilter.value.trim().toLowerCase()
  return k ? wos.value.filter(w => `${w.wo_no} ${w.product}`.toLowerCase().includes(k)) : wos.value
})
const hasProductProfile = computed(() => {
  const value = form.value.product
  return productProfiles.value.some(p => [p.code, p.name, p.family].includes(value))
})
/** 产品编码 → 名称（工单上记名称，关联按编码）。 */
function syncProductName() {
  const hit = profileProducts.value.find(p => p.code === form.value.productCode)
  if (hit) form.value.product = hit.name
}
const historyFlows = computed<FlowOption[]>(() => {
  const seen = new Set<string>()
  const result: FlowOption[] = []
  wos.value.forEach((wo: any, index: number) => {
    const stations = (wo.stations || []).map((s: any) => String(s || '').trim()).filter(Boolean)
    if (!stations.length) return
    const signature = stations.join('|')
    if (seen.has(signature)) return
    seen.add(signature)
    const name = `历史流程 ${wo.wo_no || index + 1}`
    result.push({ key: `history:${wo.id ?? index}`, label: `${name}：${stations.join(' → ')}`, name, stations, source: 'history' })
  })
  return result
})
const flowOptions = computed<FlowOption[]>(() => {
  const seen = new Set<string>()
  return [...configuredFlows.value, ...historyFlows.value].filter(flow => {
    const signature = flow.stations.join('|')
    if (seen.has(signature)) return false
    seen.add(signature)
    return true
  })
})
const allStations = computed<string[]>(() => {
  const seen = new Set<string>()
  const list: string[] = []
  flowOptions.value.forEach(flow => flow.stations.forEach(station => {
    const code = String(station || '').trim()
    if (!code || seen.has(code)) return
    seen.add(code)
    list.push(code)
  }))
  return list
})
function stationLabel(code: string) {
  const hit = flowOptions.value.find(flow => flow.stations.includes(code))
  const idx = hit?.stations.indexOf(code) ?? -1
  const name = hit?.name && hit.name !== code ? hit.name : ''
  return name && idx === 0 ? `${code} ${name}` : code
}
function toggleStation(code: string, checked: boolean) {
  const next = checked
    ? [...selectedStations.value, code]
    : selectedStations.value.filter(item => item !== code)
  selectedStations.value = allStations.value.filter(item => next.includes(item))
  selectedFlows.value = selectedStations.value.length
    ? [{ key: 'manual', name: '手动站点序列', stations: [...selectedStations.value] }]
    : []
  selectedFlowKeys.value = []
}
const snCount = computed(() => normalizeSns(snText.value).length)
function statusLabel(status: string) {
  const map: Record<string, string> = {
    draft: '草稿', issued: '已下发', running: '生产中', finished: '已完工', closed: '已关闭',
  }
  return map[status] || status || '—'
}
function unitStateText(state: string) {
  const map: Record<string, string> = {
    pending: '待过站', passed: '已通过', station_done: '已通过', completed: '已完工',
    failed: '不良', fail: '不良', rework: '维修中', hold: '待处理', packed: '已装箱',
  }
  return map[state] || state || '—'
}
function setRelated(kind: 'equipment' | 'persons', value: string) {
  const key = kind === 'equipment' ? 'relatedEquipment' : 'relatedPersons'
  form.value[key] = value ? [value] : []
}
const woNoReady = computed(() => !!form.value.product && selectedStations.value.length > 0)

async function refreshWoNo() {
  if (!woNoReady.value) {
    form.value.wo_no = ''
    woNoLoading.value = false
    return
  }
  const seq = ++woNoSeq
  woNoLoading.value = true
  try {
    const result = await api.nextWoNo()
    if (seq === woNoSeq && woNoReady.value) form.value.wo_no = result.wo_no
  } catch {
    if (seq === woNoSeq) form.value.wo_no = ''
  } finally {
    if (seq === woNoSeq) woNoLoading.value = false
  }
}

watch(
  [() => form.value.productCode, () => selectedStations.value.join('|')],
  () => {
    syncProductName()
    if (woNoTimer) clearTimeout(woNoTimer)
    woNoTimer = setTimeout(() => void refreshWoNo(), 200)
  },
  { immediate: true },
)

onUnmounted(() => {
  if (woNoTimer) clearTimeout(woNoTimer)
})

async function loadConfiguredFlows() {
  try {
    const data: any = await api.woFlowOptions()
    configuredFlows.value = (data.templates || [])
      .map((item: any) => {
        const stations = (item.stations || []).map((station: any) => String(station || '').trim()).filter(Boolean)
        const name = String(item.name || '工艺流程')
        return {
          key: String(item.key || `config:${item.name || ''}`),
          label: `${name}：${stations.join(' → ')}`,
          name,
          stations,
          source: 'config' as const,
        }
      })
      .filter((item: FlowOption) => item.stations.length)
  } catch {
    configuredFlows.value = []
  }
}

function notify(m: string, ok = true) { msg.value = m; msgOk.value = ok; importError.value = '' }
function setImportError(text: string) { importError.value = text; msg.value = '' }
function checkSns(values: string[]): string[] | null {
  const unique = dedupe(values)
  const { valid, invalid } = validateSns(unique)
  if (invalid.length) {
    const preview = invalid.slice(0, 5).join('、')
    const more = invalid.length > 5 ? ` 等 ${invalid.length} 条` : ''
    setImportError(`序列号格式错误：${preview}${more}；要求 16 位大写字母或数字`)
    return null
  }
  return valid
}

async function load() {
  try { productProfiles.value = await api.productProfiles() } catch { productProfiles.value = [] }
  // 产品用编码选中、名称展示：同名产品也能区分开
  if (profileProducts.value.length && !form.value.productCode) form.value.productCode = profileProducts.value[0].code
  syncProductName()
  wos.value = await api.listWO()
  if (!importWO.value && wos.value.length) importWO.value = wos.value[0].id
  try {
    const data: any = await api.relationOptions()
    relationOptions.equipment = data.equipment || []
    relationOptions.persons = data.persons || []
  } catch { /* 关联选项加载失败不阻塞建单 */ }
  await loadConfiguredFlows()
  // 流程选项刷新后，已选 key 若已失效则清空选择，避免残留脏组合。
  const validKeys = new Set(flowOptions.value.map(flow => flow.key))
  const kept = selectedFlowKeys.value.filter(key => validKeys.has(key))
  if (kept.length !== selectedFlowKeys.value.length) {
    selectedFlowKeys.value = kept
    selectedStations.value = []
    selectedFlows.value = []
  }
}
onMounted(async () => {
  await load()
  if (route.query.product) productFilter.value = String(route.query.product)
  if (route.query.wo) await viewWO(Number(route.query.wo))
})

async function create() {
  if (!selectedStations.value.length) { notify('请至少勾选一个站点', false); return }
  try {
    const created: any = await api.createWO({
      ...form.value,
      stations: selectedStations.value,
      flows: selectedFlows.value,
    })
    notify(`工单创建成功：${created.wo_no || form.value.wo_no}`)
    form.value.wo_no = ''
    form.value.relatedEquipment = []
    form.value.relatedPersons = []
    selectedFlowKeys.value = []
    selectedFlows.value = []
    selectedStations.value = []
    await load()
  } catch (e: any) { notify(e.message, false) }
}

async function importSingle() {
  const sns = checkSns([singleSn.value])
  if (!sns?.length) return
  try {
    const r = await api.importSN(Number(importWO.value), sns)
    notify(`导入 ${r.added} 条，跳过重复 ${r.skipped.length} 条；计划数已更新为 ${r.planQty || 0}`); singleSn.value = ''
    await load(); await viewWO(Number(importWO.value))
  } catch (e: any) { notify(e.message, false) }
}

async function onSnFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const result = await parseSnFile(file)
  if (result.errorMessage) { setImportError(result.errorMessage); input.value = ''; return }
  const checked = checkSns(result.values)
  if (!checked) { input.value = ''; return }
  snText.value = checked.join('\n'); fileName.value = file.name; parsedCount.value = checked.length
  notify(`已从文件解析 ${checked.length} 条 SN，请确认后点击“批量导入”`)
  input.value = ''
}

async function importSNs() {
  const sns = checkSns(normalizeSns(snText.value))
  if (!sns?.length) return
  try {
    const r = await api.importSN(Number(importWO.value), sns)
    notify(`导入 ${r.added} 条，跳过重复 ${r.skipped.length} 条；计划数已更新为 ${r.planQty || 0}`); fileName.value = ''; parsedCount.value = 0
    await load(); await viewWO(Number(importWO.value))
  } catch (e: any) { notify(e.message, false) }
}

async function viewWO(id: number) { detail.value = await api.getWO(id) }
async function rework(u: any) {
  try { await api.rework(detail.value.wo.id, u.sn); notify('已回到当前站重测'); detail.value = await api.getWO(detail.value.wo.id) }
  catch (e: any) { notify(e.message, false) }
}
</script>

<style scoped>
.btn.primary { background: var(--red); border-color: var(--red); color: #fff; }
.btn.primary:hover:not(:disabled) { background: #C41625; border-color: #C41625; }
.grid2 select { height: 38px; }
.flow-summary { display: flex; align-items: center; gap: 12px; border: 1px solid #DDE0E4; border-radius: 8px; padding: 10px 12px; background: #F8F9FA; }
.flow-summary-text { flex: 1; min-width: 0; }
.flow-summary-text b { display: block; font-size: 13px; color: #484B4E; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.flow-summary-text small { display: block; font-size: 11px; color: #8B8F94; margin-top: 4px; }
.flow-summary .btn { white-space: nowrap; }
.flow-modal-mask { position: fixed; inset: 0; z-index: 80; background: rgba(20,24,31,.45); display: flex; align-items: center; justify-content: center; padding: 20px; }
.flow-modal { width: min(900px, 96vw); max-height: 88vh; overflow: auto; background: #fff; border-radius: 12px; padding: 20px; box-shadow: 0 24px 60px rgba(20,24,31,.25); }
.flow-modal-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.flow-modal-head b { font-size: 17px; color: #242629; }
.flow-modal-head button { border: 0; background: transparent; color: #8B8F94; font-size: 16px; cursor: pointer; }
.flow-modal-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 16px; padding-top: 14px; border-top: 1px solid #ECEEF0; }
.station-checks { display: flex; flex-wrap: wrap; gap: 8px 12px; }
.station-check {
  display: inline-flex; align-items: center; gap: 6px;
  border: 1px solid #E3E5E8; border-radius: 6px; padding: 6px 10px;
  font-size: 13px; color: #4A4E52; cursor: pointer;
}
.station-check.active { border-color: var(--red); background: #FDECEA; color: var(--red); }
.station-check input { width: 14px; height: 14px; accent-color: var(--red); }

.import-tabs { display: flex; gap: 0; border: 1px solid #E3E5E8; border-radius: 8px; padding: 3px; background: #F6F7F9; margin-bottom: 14px; }
.import-tabs button { flex: 1; border: 0; background: transparent; padding: 7px 12px; cursor: pointer; color: var(--muted); font-size: 13px; border-radius: 6px; }
.import-tabs button.active { color: #fff; background: var(--red); font-weight: 600; }
.file-btn { position: relative; overflow: hidden; display: inline-flex; align-items: center; }
.file-btn input { position: absolute; inset: 0; opacity: 0; cursor: pointer; width: 100% }
.sn-counter { text-align: right; font-size: 11px; color: var(--muted); margin: 4px 0 0; }

.wo-table th { background: #F7F8FA; color: #6B7076; border-bottom: 1px solid #E8EAED; font-weight: 600; }
.wo-table td { border-bottom: 1px solid #F0F1F3; }
.tag.wo-tag-running { background: #E8F4EE; color: #1A7A4C; }
.tag.wo-tag-issued { background: #FFF3E2; color: #C77700; }
.tag.wo-tag-finished { background: #F0F2F5; color: #6B7076; }
.tag.wo-tag-draft, .tag.wo-tag-closed { background: #F0F2F5; color: #8B8F94; }
</style>
