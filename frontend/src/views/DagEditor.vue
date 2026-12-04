<template>
  <div class="dag-page">
    <div class="dag-head">
      <div>
        <h2>{{ dagTitle }}</h2>
        <p class="sub">系统管理 / 工艺管理 / 网状流程设计</p>
      </div>
      <div class="row">
        <router-link class="btn" to="/method">返回工艺管理</router-link>
        <button class="btn" type="button" :disabled="saving" @click="applyFlowTemplate">套用流程图</button>
      <button class="btn" type="button" :disabled="saving" @click="validateDag">校验流程</button>
        <button class="btn primary" type="button" :disabled="saving || !dirty" @click="saveDag">{{ saving ? '保存中…' : '保存流程' }}</button>
      </div>
    </div>

    <div v-if="error" class="msg err">{{ error }}</div>
    <div v-if="notice" class="msg ok">{{ notice }}</div>
    <div v-if="checkResult" :class="['msg', checkResult.ok ? 'ok' : 'err']">
      {{ checkResult.ok ? '流程校验通过' : '流程校验未通过' }}
      <span v-if="checkResult.hasCycle"> · 存在环</span>
      <span v-if="checkResult.isolated?.length"> · 孤立节点：{{ checkResult.isolated.join('、') }}</span>
    </div>

    <template v-if="config">
      <div class="dag-toolbar">
        <div class="seg">
          <button v-for="level in ['flow','station','product']" :key="level" type="button"
            :class="{ active: scopeLevel === level }" @click="scopeLevel = level">
            {{ level === 'flow' ? '流程级' : level === 'station' ? '站点级' : '产品级' }}
          </button>
        </div>
        <label v-if="scopeLevel === 'product'" class="product-pick">适用产品：
          <select v-model="productCode">
            <option value="">全部</option>
            <option v-for="p in products" :key="p.code" :value="p.code">{{ p.code }} {{ p.name }}</option>
          </select>
        </label>
        <span class="mini">节点 {{ stations.length }} · 连线 {{ edges.length }}</span>
      </div>

      <div class="dag-layout">
        <aside class="dag-palette">
          <div class="panel-head"><b>主线流程（{{ mainStations.length }}）</b></div>
          <button v-for="s in mainStations" :key="s.code" type="button" class="palette-node"
            :class="{ active: selectedId === s.id, [s.type || 'quality']: true }" @click="selectNode(s)">
            <b class="mono">{{ s.code }}</b><span>{{ s.name }}</span>
          </button>
          <div class="panel-head"><b>维修处理（{{ repairStations.length }}）</b></div>
          <button v-for="s in repairStations" :key="s.code" type="button" class="palette-node repair"
            :class="{ active: selectedId === s.id }" @click="selectNode(s)">
            <b class="mono">{{ s.code }}</b><span>{{ s.name }}</span>
          </button>
          <router-link class="btn sm full" to="/method">站点库</router-link>
        </aside>

        <main class="dag-canvas">
          <div class="canvas-grid">
            <div v-for="s in orderedStations" :key="s.id" class="canvas-node"
              :class="[s.type || 'quality', { active: selectedId === s.id }]"
              :style="{ left: nodeX(s) + 'px', top: nodeY(s) + 'px' }"
              @click="selectNode(s)">
              <b class="mono">{{ s.code }}</b>
              <strong>{{ s.name }}</strong>
              <span>{{ typeLabel(s.type) }}</span>
              <small>{{ nodeSummary(s) }}</small>
            </div>
            <svg class="canvas-lines" aria-hidden="true">
              <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L8,3 L0,6 Z" fill="#8C9199" /></marker></defs>
              <g v-for="edge in visibleEdges" :key="edge.id">
                <path :d="edgePath(edge)" fill="none" stroke="#8C9199" stroke-width="1.5" marker-end="url(#arrow)" />
                <text :x="edgeLabelX(edge)" :y="edgeLabelY(edge)" class="edge-label">{{ edgeLabel(edge) }}</text>
              </g>
            </svg>
          </div>
        </main>

        <aside class="dag-inspector" v-if="selected">
          <div class="panel-head"><b>选中节点：{{ selected.code }}</b></div>
          <h4>基础属性</h4>
          <div class="field"><label>站点编码</label><input class="mono" :value="selected.code" disabled /></div>
          <div class="field"><label>站点名称</label><input v-model="selected.name" @input="dirty = true" /></div>
          <div class="field"><label>站点类型</label>
            <select v-model="selected.type" @change="dirty = true">
              <option v-for="t in stationTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
            </select>
          </div>
          <div class="field"><label>状态</label>
            <select v-model="selected.enabled" @change="dirty = true"><option :value="true">启用</option><option :value="false">停用</option></select>
          </div>

          <h4>出站分支（按条件路由）</h4>
          <div v-for="(edge, index) in outEdges" :key="edge.id" class="edge-card">
            <div class="edge-row">
              <select v-model="edge.condition.type" @change="dirty = true">
                <option value="result">过站结果</option><option value="product">产品</option><option value="manual">人工选择</option><option value="param">参数区间</option>
              </select>
              <template v-if="edge.condition.type === 'result'">
                <div class="expr-chips">
                  <button v-for="opt in [{v:'OK',t:'合格'}, {v:'NG',t:'不良'}]" :key="opt.v" type="button"
                    class="expr-chip" :class="{active: edge.condition.expr === opt.v}"
                    @click="edge.condition.expr = opt.v; dirty = true">{{ opt.t }}</button>
                  <select :value="resultOptions.includes(edge.condition.expr) ? '' : edge.condition.expr"
                    @change="onResultExpr(edge, $event)">
                    <option value="">不良码（可选）</option>
                    <option v-for="d in defectOptions" :key="d.code" :value="d.code">{{ d.code }} · {{ d.name }}</option>
                  </select>
                  <input v-if="!resultOptions.includes(edge.condition.expr)" v-model="edge.condition.expr"
                    class="mono expr-other" placeholder="其他（自定义）" @input="dirty = true" />
                  <button v-else class="link" type="button" @click="edge.condition.expr=''; dirty=true">其他…</button>
                </div>
              </template>
              <select v-else-if="edge.condition.type === 'product'" :value="edge.condition.expr"
                @change="edge.condition.expr = ($event.target as HTMLSelectElement).value; dirty = true">
                <option value="">选择产品</option>
                <option v-for="pr in productOptions" :key="pr.code" :value="pr.code">{{ pr.code }} · {{ pr.name }}</option>
              </select>
              <span v-else-if="edge.condition.type === 'manual'" class="mini">人工分派</span>
              <input v-else v-model="edge.condition.expr" class="mono" placeholder="阈值/参数" @input="dirty = true" />
              <button class="link danger" type="button" @click="removeEdge(edge)">删除</button>
            </div>
            <div class="edge-row">
              <span>→</span>
              <select :value="edge.target" @change="updateEdgeTarget(edge, $event)">
                <option v-for="s in stations" :key="s.code" :value="s.code">{{ s.code }} {{ s.name }}</option>
              </select>
              <select v-model="edge.scope.level" @change="dirty = true">
                <option value="flow">流程级</option><option value="station">站点级</option><option value="product">产品级</option>
              </select>
            </div>
            <div class="edge-row">
              <label class="mini">汇合规则</label>
              <select v-model="edge.joinRule" @change="dirty = true"><option value="any">任一完成</option><option value="all">全部完成</option></select>
            </div>
          </div>
          <button class="btn sm full" type="button" @click="addEdge">＋ 添加分支</button>

          <h4>入站来源</h4>
          <p class="mini">{{ inEdges.length ? inEdges.map(e => '来自 ' + e.source).join('、') : '无入站连线' }}</p>
          <div class="modal-foot"><button class="btn" type="button" @click="dirty = false; clearDraft()">取消</button><button class="btn primary sm" type="button" :disabled="!dirty" @click="saveDag">保存分支配置</button></div>
        </aside>
        <aside class="dag-inspector empty-inspector" v-else>点击节点查看属性与分支</aside>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
const route = useRoute()
const dagTitle = computed(() => String(route.path || '').startsWith('/quality/') ? '质量基础数据 · 流程编排' : '工艺管理 · 站点流程编排')
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'

const config = ref<any>(null)
const selectedId = ref('')
const scopeLevel = ref('flow')
const productCode = ref('')
const products = ref<any[]>([])
const dirty = ref(false)
const defectOptions = ref<any[]>([])
const productOptions = ref<any[]>([])
const resultOptions = computed(() => ['OK', 'NG', ...defectOptions.value.map(d => d.code)])
function onResultExpr(edge: any, e: Event) {
  const v = (e.target as HTMLSelectElement).value
  if (v) { edge.condition.expr = v; dirty.value = true }
}
const DRAFT_KEY = 'mes_flow_dag_draft'
function saveDraft() {
  if (config.value) localStorage.setItem(DRAFT_KEY, JSON.stringify(config.value))
}
function clearDraft() { localStorage.removeItem(DRAFT_KEY) }
function onBeforeUnload(e: BeforeUnloadEvent) {
  if (!dirty.value) return
  saveDraft()
  e.preventDefault()
  e.returnValue = ''
}
const saving = ref(false)
const error = ref('')
const notice = ref('')
const checkResult = ref<any>(null)

const stations = computed<any[]>(() => config.value?.stations || [])
const edges = computed<any[]>(() => config.value?.edges || [])
const stationTypes = computed<any[]>(() => config.value?.options?.stationTypes || [])
const mainStations = computed(() => stations.value.filter(s => s.type !== 'repair'))
const repairStations = computed(() => stations.value.filter(s => s.type === 'repair'))
const orderedStations = computed(() => [...stations.value].sort((a, b) => (a.order || 0) - (b.order || 0)))
const selected = computed(() => stations.value.find(s => s.id === selectedId.value) || null)
const visibleEdges = computed(() => edges.value.filter(e => scopeLevel.value !== 'product' || !e.scope?.productCode || e.scope.productCode === productCode.value))
const outEdges = computed(() => edges.value.filter(e => e.source === selected.value?.code))
const inEdges = computed(() => edges.value.filter(e => e.target === selected.value?.code))
const NODE_W = 150, NODE_H = 92, GAP_X = 70

function typeLabel(v?: string) { return stationTypes.value.find(t => t.value === v)?.label || v || '质量检验' }
function nodeSummary(s: any) {
  const bits = []
  if ((s.params || []).length) bits.push(`${s.params.length} 参数`)
  if ((s.failCodes || []).length) bits.push(`${s.failCodes.length} 不良码`)
  if ((s.relatedEquipment || []).length) bits.push(`${s.relatedEquipment.length} 设备`)
  if ((s.relatedPersons || []).length) bits.push(`${s.relatedPersons.length} 人员`)
  return bits.join(' · ') || '无参数'
}
function nodeX(s: any) { return 30 + (s.order || 1) * (NODE_W + GAP_X) }
function nodeY(s: any) { const list = s.type === 'repair' ? repairStations.value : mainStations.value; return 40 + list.findIndex(x => x.id === s.id) * (NODE_H + 34) }
function edgePath(e: any) {
  const src = stations.value.find(s => s.code === e.source); const dst = stations.value.find(s => s.code === e.target)
  if (!src || !dst) return ''
  const x1 = nodeX(src) + NODE_W, y1 = nodeY(src) + NODE_H / 2
  const x2 = nodeX(dst), y2 = nodeY(dst) + NODE_H / 2
  return `M${x1},${y1} C${x1 + 30},${y1} ${x2 - 30},${y2} ${x2},${y2}`
}
function edgeLabelX(e: any) { const s = stations.value.find(x => x.code === e.source); return s ? nodeX(s) + NODE_W + 8 : 0 }
function edgeLabelY(e: any) { const s = stations.value.find(x => x.code === e.source); return s ? nodeY(s) + NODE_H / 2 - 8 : 0 }
function edgeLabel(e: any) { const c = e.condition || {}; return c.label || (c.expr ? `${c.type}:${c.expr}` : c.type || '无条件') }
function selectNode(s: any) { selectedId.value = s.id; checkResult.value = null }
function updateEdgeTarget(edge: any, event: Event) { edge.target = (event.target as HTMLSelectElement).value; dirty.value = true }
function removeEdge(edge: any) { config.value.edges = edges.value.filter(e => e.id !== edge.id); dirty.value = true }
function addEdge() {
  if (!selected.value) return
  const id = `edge_${Date.now()}`
  config.value.edges = [...edges.value, { id, source: selected.value.code || selected.value.id, target: '', condition: { type: 'result', expr: 'OK', label: '' }, scope: { level: scopeLevel.value, productCode: productCode.value }, joinRule: 'any' }]
  dirty.value = true
}
async function applyFlowTemplate() {
  if (!window.confirm('套用 DOCX 工艺流程图？将替换当前所有流程边（站点不变），确认？')) return
  saving.value = true
  try {
    const r: any = await api.dagFlowTemplate(true)
    if (config.value) config.value.edges = r.edges || []
    dirty.value = true
    notice.value = `已套用 ${r.count} 条工艺分支`
    error.value = ''
  } catch (e: any) { error.value = e.message || "套用失败" }
  finally { saving.value = false }
}
async function validateDag() {
  try { checkResult.value = await api.dagValidate(); notice.value = '' } catch (e: any) { error.value = e.message }
}
async function saveDag() {
  saving.value = true; error.value = ''; notice.value = ''
  try {
    await api.saveProcessDesign(config.value)
    dirty.value = false
  clearDraft()
    notice.value = '流程已保存'
  } catch (e: any) { error.value = e.message || '保存失败' }
  finally { saving.value = false }
}
window.addEventListener('beforeunload', onBeforeUnload)
onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))

onMounted(async () => {
  try {
    const draft = localStorage.getItem(DRAFT_KEY)
  if (draft) {
    try {
      config.value = JSON.parse(draft)
      dirty.value = true
      notice.value = '已恢复上次未保存的编排草稿'
      return
    } catch { clearDraft() }
  }
  config.value = await api.processDesign()
  try {
    const codes: any = await api.defectCodes()
    defectOptions.value = (codes.items || []).filter((d: any) => d.enabled !== false)
    productOptions.value = (config.value?.products || [])
  } catch { defectOptions.value = [] }
    if (!config.value.edges) config.value.edges = []
    selectedId.value = orderedStations.value[0]?.id || ''
    products.value = await api.productProfiles()
  } catch (e: any) { error.value = e.message || '加载失败' }
})
</script>

<style scoped>
.dag-page { max-width: 1600px; margin: 0 auto; }
.dag-head, .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.dag-toolbar { display: flex; align-items: center; gap: 16px; margin-bottom: 12px; flex-wrap: wrap; }
.seg { display: inline-flex; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; overflow: hidden; }
.seg button { border: 0; background: #fff; padding: 8px 14px; cursor: pointer; font-family: inherit; font-size: 13px; }
.seg button.active { background: var(--dm-red-50, #FDECEA); color: var(--dm-red-500, #E61736); font-weight: 500; }
.product-pick { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.product-pick select { width: 200px; }
.dag-layout { display: grid; grid-template-columns: 190px minmax(0, 1fr) 340px; gap: 12px; align-items: start; }
.dag-palette, .dag-inspector { background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 10px; padding: 12px; }
.palette-node { width: 100%; display: grid; gap: 2px; text-align: left; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; background: #fff; padding: 8px 10px; margin-bottom: 6px; cursor: pointer; font-family: inherit; }
.palette-node b { font-size: 12px; }
.palette-node span { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.palette-node.active { border-color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.palette-node.repair { border-left: 3px solid var(--dm-warning, #C77700); }
.dag-canvas { background: #fff; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 10px; min-height: 420px; overflow: auto; }
.canvas-grid { position: relative; min-width: 1200px; min-height: 400px; }
.canvas-lines { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.edge-label { font-size: 10px; fill: var(--dm-text-3, #8C9199); }
.canvas-node { position: absolute; width: 150px; min-height: 92px; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 10px; background: #fff; padding: 10px; cursor: pointer; display: grid; gap: 2px; align-content: start; }
.canvas-node b { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.canvas-node strong { font-size: 13px; }
.canvas-node span { color: var(--dm-text-2, #484B4E); font-size: 11px; }
.canvas-node small { color: var(--dm-text-3, #8C9199); font-size: 10px; }
.canvas-node.repair { border-left: 3px solid var(--dm-warning, #C77700); }
.canvas-node.warehouse { border-left: 3px solid var(--dm-success, #1A7A4C); }
.canvas-node.quality { border-left: 3px solid var(--dm-info, #2B6CB0); }
.canvas-node.active { border-color: var(--dm-red-500, #E61736); box-shadow: 0 0 0 3px rgba(230,23,54,.10); }
.dag-inspector h4 { margin: 14px 0 8px; font-size: 13px; }
.edge-card { border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; padding: 8px; margin-bottom: 8px; }
.edge-row { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }
.edge-row select, .edge-row input { min-width: 0; font-size: 12px; padding: 0 6px; height: 32px; }
.edge-row .danger { color: var(--dm-danger, #E61736); }
.empty-inspector { color: var(--dm-text-3, #8C9199); font-size: 13px; text-align: center; padding: 40px 12px; }
.full { width: 100%; }
@media (max-width: 1180px) { .dag-layout { grid-template-columns: 1fr; } }
</style>
