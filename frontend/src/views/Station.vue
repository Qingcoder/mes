<template>
  <div class="station-page">
    <!-- ========== 顶栏：品牌 / 工单产品 / 操作员站点 ========== -->
    <header class="st-topbar">
      <div class="st-brand">
        <svg class="st-logo" viewBox="0 0 24 25" aria-hidden="true">
          <rect width="24" height="25" rx="6" fill="#E61736" />
          <path fill="#fff" d="M10.4057 16.5H11.5262C13.2696 16.5 14.7414 15.2908 15.2111 13.6341C15.2614 13.4564 15.4164 13.3334 15.5943 13.3334H19.1278C19.3244 13.3334 19.4736 13.5162 19.445 13.7188C18.8785 17.7434 15.549 20.8334 11.5262 20.8334H10.0054C9.78437 20.8334 9.6051 20.6468 9.6051 20.4167V17.3334C9.6051 16.8731 9.24675 16.5 8.80469 16.5H5.84312C5.62209 16.5 5.44282 16.3134 5.44282 16.0833V8.91651C5.44282 8.68639 5.62209 8.49975 5.84312 8.49975H8.80469C9.24675 8.49975 9.6051 8.12667 9.6051 7.66644V4.58312C9.6051 4.353 9.78418 4.16636 10.0054 4.16636H11.5262C15.5492 4.16636 18.8785 7.25636 19.445 11.281C19.4736 11.4836 19.3244 11.6664 19.1278 11.6664H15.5943C15.4164 11.6664 15.2614 11.5434 15.2111 11.3657C14.7414 9.70898 13.2696 8.49975 11.5262 8.49975H10.4055C9.96345 8.49975 9.6051 8.87283 9.6051 9.33307V15.6665C9.6051 16.1268 9.96345 16.4998 10.4057 16.4998V16.5Z" />
        </svg>
        <span class="st-brand-words"><b>戴盟</b><b>机器人</b></span>
        <span class="st-title">戴盟生产管理平台</span>
      </div>

      <div class="st-wo-pill">
        <AppIcon name="clipboard" :size="15" decorative />
        <span class="st-k">工单</span>
        <b class="mono">{{ woNoLabel }}</b>
        <i class="st-divider" />
        <span class="st-k">产品</span>
        <b class="mono">{{ assignedWo?.product || '—' }}</b>
      </div>

      <div v-if="stationWos.length > 1" class="st-wo-tabs">
        <button v-for="w in stationWos" :key="w.id" type="button" class="st-wo-tab"
          :class="{ active: w.id === assignedWo?.id }" @click="switchWo(w)">
          <b class="mono">{{ w.wo_no }}</b><small>{{ w.product }} · 待办 {{ w.todoCount }}</small>
        </button>
      </div>

      <div class="st-meta">
        <span class="st-meta-item">
          <AppIcon name="operator" :size="16" decorative />
          <b>{{ operator || '—' }}</b>
        </span>
        <i class="st-divider" />
        <span class="st-meta-item">
          <AppIcon name="station" :size="16" decorative />
          <select class="st-station-select" :value="station" @change="onStationChange">
            <option v-for="opt in stationOptions" :key="opt.id" :value="opt.id">{{ opt.label }}</option>
          </select>
        </span>
        <router-link v-if="isAdmin" class="st-backend" to="/dashboard">管理后台</router-link>
      </div>
    </header>

    <main class="st-main">
      <div v-if="error" class="msg err st-msg">{{ error }}</div>
      <div v-if="msg" :class="['msg', ok ? 'ok' : 'err', 'st-msg']">{{ msg }}</div>

      <div class="st-grid">
        <div class="st-col-action">
        <!-- ========== 左：扫码 ========== -->
        <section class="st-card st-scan">
          <h3 class="st-scan-title">扫描或输入 16 位序列号后回车</h3>
          <form class="st-scan-row" @submit.prevent="handleEnter">
            <AppIcon name="barcode" :size="18" decorative />
            <input
              id="st-sn-input"
              ref="snInput"
              v-model="sn"
              class="mono"
              autocomplete="off"
              autocapitalize="none"
              spellcheck="false"
              placeholder="A1B2C3D4E5F6G7H8"
              :disabled="submitting"
            />
            <button type="submit" class="st-scan-btn" :disabled="submitting || !sn.trim()" aria-label="查询序列号">
              <AppIcon name="search" :size="18" decorative />
            </button>
          </form>
          <div class="st-scan-extra">
            <button class="st-scan-camera" type="button" @click="openStationScanner">
              <AppIcon name="scan" :size="16" decorative />扫码 / 拍照识别
            </button>
            <button class="st-scan-camera" type="button" @click="stationScanner?.open(true)">相册识别</button>
          </div>

          <p class="st-today">
            <span>今日本站：通过 <b class="ok">{{ stats.passed }}</b> · 不良 <b class="bad">{{ stats.failed }}</b></span>
            <span v-if="stats.date" class="st-today-date">{{ stats.date }}</span>
          </p>

          <div class="st-actions">
            <button class="st-action primary" type="button" :disabled="!canJudge || submitting" @click="runStation('pass')">
              <AppIcon name="check" :size="18" decorative />通过
            </button>
            <button class="st-action ghost" type="button" :disabled="!canJudge || submitting" @click="focusNcr">
              <AppIcon name="alert" :size="18" decorative />不良
            </button>
          </div>
        </section>

          <section class="st-card st-ncr" :class="{ focus: ncrFocused }">
            <h3 class="st-card-title">
              <span class="st-dot"></span>不良上报
              <button class="st-close" type="button" aria-label="清空不良上报" @click="resetNcr">✕</button>
            </h3>

            <label>不良代码</label>
            <select v-model="failCode" :disabled="!failCodes.length">
              <option value="">{{ failCodes.length ? '请选择不良代码' : '当前站未配置不良代码' }}</option>
              <option v-for="c in failCodes" :key="c.code" :value="c.code">{{ c.code }}{{ c.name ? ' · ' + c.name : '' }}</option>
            </select>

            <label>备注</label>
            <textarea v-model="remark" maxlength="200" placeholder="请输入备注（选填）" />
            <div class="st-counter">{{ remark.length }} / 200</div>

            <button class="st-submit" type="button" :disabled="!canJudge || submitting || !failCode" @click="runStation('fail')">
              {{ submitting ? '提交中…' : '提交' }}
            </button>
          </section>

        <section v-if="stationWos.length > 1" class="st-card st-queue">
          <h3 class="st-card-title">跨工单待办队列</h3>
          <div class="st-queue-list">
            <button v-for="item in queueItems" :key="item.sn" type="button" class="st-queue-row" @click="pickQueueSn(item)">
              <span class="mono">{{ item.sn }}</span>
              <span class="st-queue-wo">{{ item.wo_no }}</span>
              <span class="st-tagmini">{{ stateLabelOf(item.state) }}</span>
            </button>
            <div v-if="!queueItems.length" class="st-empty">本站暂无待过站 SN</div>
          </div>
        </section>

        </div>
        <div class="st-col-info">
        <!-- ========== 中：当前序列号 ========== -->
        <section class="st-card st-current">
          <div class="st-card-head">
            <h3 class="st-card-title current-title">
              <span class="st-dot"></span>当前序列号
              <span class="st-check-badge"><AppIcon name="check" :size="12" decorative /></span>
            </h3>
            <div class="st-head-tools">
              <button class="st-tool" type="button" :class="{ on: voiceEnabled }" :aria-pressed="voiceEnabled" @click="toggleVoice">
                {{ voiceEnabled ? '语音开' : '语音关' }}
              </button>
              <button class="st-tool" type="button" :disabled="!snStatus" @click="openReplace">替换序列号</button>
            </div>
          </div>

          <div class="st-sn-display mono">{{ snStatus?.sn || '—' }}</div>

          <div class="st-hr" />

          <div class="st-field">
            <label>状态</label>
            <span class="st-badge" :class="stateClass">
              <AppIcon v-if="stateClass === 'ok'" name="check" :size="12" decorative />
              <AppIcon v-else-if="stateClass === 'bad'" name="alert" :size="12" decorative />
              {{ stateLabel }}
            </span>
          </div>

          <div class="st-station-box">
            <AppIcon name="station" :size="22" decorative />
            <div>
              <label>当前站</label>
              <b>{{ currentStationLabel }}</b>
            </div>
          </div>

          <div class="st-progress">
            <div class="st-progress-head"><span>{{ doneCount }} / {{ totalCount }} 站</span></div>
            <div class="st-progress-track"><i :style="{ width: progressPercent + '%' }" /></div>
          </div>

          <div class="st-order">订单 {{ woNoLabel }}</div>

          <details v-if="snDetail && (snDetail.records || []).length" class="st-log">
            <summary>过站记录（{{ (snDetail.records || []).length }}）</summary>
            <ul>
              <li v-for="(row, index) in snDetail.records.slice(0, 5)" :key="row.id || index">
                <b>{{ row.station }}</b>
                <span :class="row.result === 'pass' ? 'ok' : 'bad'">{{ row.result === 'pass' ? '通过' : '不良' }}</span>
                <span class="mono">{{ row.fail_code || '' }}</span>
                <small>{{ fmtTime(row.created_at) }}</small>
              </li>
            </ul>
            <router-link class="link" :to="{ path: '/sn-detail', query: { sn: snStatus?.sn } }">查看完整详情</router-link>
          </details>
        </section>

        <!-- ========== 右：工序流程 + 不良上报 ========== -->
        <div class="st-right">
          <section class="st-card st-flow">
            <h3 class="st-card-title">
              <span class="st-dot"></span>工序流程
            </h3>
            <ul class="st-steps">
              <li v-for="step in steps" :key="step.id" class="st-step" :class="step.state">
                <span class="st-step-icon">
                  <AppIcon v-if="step.state === 'done'" name="circleCheck" :size="20" decorative />
                  <AppIcon v-else-if="step.state === 'failed'" name="alert" :size="20" decorative />
                  <AppIcon v-else-if="step.state === 'repair'" name="wrench" :size="20" decorative />
                  <AppIcon v-else name="clock" :size="20" decorative />
                </span>
                <div class="st-step-main">
                  <b>{{ step.code }}</b>
                  <small>{{ step.hint }}</small>
                </div>
                <AppIcon name="chevronRight" :size="16" decorative />
              </li>
              <li v-if="!steps.length" class="st-empty">当前没有可作业站点</li>
            </ul>
          </section>

        </div>
        </div>
      </div>
    </main>

    <InAppScanner v-if="!isDesktop" ref="stationScanner" normalize="sn" @result="onStationScanResult" />

    <div v-if="replaceOpen" class="modal-mask" @click.self="replaceOpen = false">
      <div class="modal replace-modal" role="dialog" aria-modal="true">
        <h3>替换序列号</h3>
        <p class="mini">同一台设备换新标：数量不变，过站记录接续到新序列号，旧序列号与新序列号形成替换链可追溯。</p>
        <div class="field"><label>当前序列号</label><input :value="sn" class="mono" readonly /></div>
        <div class="field"><label>新序列号（16 位大写字母或数字）</label><input v-model="replaceNewSn" class="mono" placeholder="如：DAGY31269Q00012D" @keyup.enter="submitReplace" /></div>
        <div class="field"><label>替换原因</label><input v-model="replaceReason" placeholder="如：外壳更换后重新赋码" @keyup.enter="submitReplace" /></div>
        <div v-if="replaceError" class="msg err">{{ replaceError }}</div>
        <div class="modal-foot">
          <button class="btn" type="button" @click="replaceOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="replaceSaving" @click="submitReplace">{{ replaceSaving ? '处理中…' : '确认替换' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, getUser } from '../api'
import { AppIcon } from '../components/icons'
import InAppScanner from '../components/InAppScanner.vue'
import { useDesktopMode } from '../utils/device'
import { getVoiceEnabled, setVoiceEnabled, speak, stopSpeak } from '../utils/voice'
import { stationConfigFor, STATION_ROUTE_CONFIG } from '../router/routeConfig'

const route = useRoute()
const { isDesktop } = useDesktopMode()
const stationRouteConfig = computed(() => stationConfigFor(route.path) || STATION_ROUTE_CONFIG)
// 管理员在工位界面也能回管理后台；作业员看不到该入口
const isAdmin = computed(() => getUser()?.role === 'admin')

const assignedWo = ref<any>(null)
const stationWos = ref<any[]>([])
const queueItems = ref<any[]>([])
const snPoolCount = ref(0)
const woId = ref<number | ''>('')
const stations = ref<string[]>([])
const station = ref(String(stationRouteConfig.value.flowStations?.[0] || ''))
const sn = ref('')
const failCode = ref('')
const remark = ref('')
const operator = ref('')
const msg = ref('')
const ok = ref(true)
const error = ref('')
const productDetail = ref<any>(null)
const stat = ref<any>({})
const latest = ref<any>(null)
const recent = ref<{ sn: string; station: string; result: string }[]>([])
const submitting = ref(false)
const sourceLabel = ref('检测中…')
const voiceEnabled = ref(getVoiceEnabled())
const replaceOpen = ref(false)
const replaceNewSn = ref('')
const replaceReason = ref('')
const replaceError = ref('')
const replaceSaving = ref(false)
const pendingStation = ref('')
const snInput = ref<HTMLInputElement | null>(null)
const flow = ref<any[]>([])
const repair = ref<any>(stationRouteConfig.value.repairStation)
const snStatus = ref<any>(null)
const snValidating = ref(false)
const snDetail = ref<any>(null)
const flowResult = ref('')
const flowResultOk = ref(true)
const ncrFocused = ref(false)
const stats = ref({ passed: 0, failed: 0, date: '', stationName: '' })
const stationScanner = ref<any>(null)
let audioCtx: AudioContext | null = null

const libraryFailCodes = ref<{ code: string; name: string }[]>([])
const failCodes = computed(() => {
  const configured = flow.value.find(s => s.id === station.value)?.failCodes || []
  const seen = new Set(configured.map((item: any) => String(item.code || item).trim()))
  return [
    ...configured,
    ...libraryFailCodes.value.filter(item => !seen.has(item.code)),
  ]
})
/** 工单号：老数据可能没编号，退回到 #ID，保证工位屏可追溯 */
function stateLabelOf(state: string) {
  const map: Record<string, string> = { pending: '待过站', passed: '已通过', rework: '返修', failed: '不良' }
  return map[state]; state; '—'
}
async function loadStationWos() {
  const code = station.value
  if (!code) return
  try {
    const res: any = await api.unifiedStationWos(code)
    stationWos.value = res.items; []
    const queue: any[] = []
    for (const w of stationWos.value) {
      try {
        const detail: any = await api.queryWO(Number(w.id))
        for (const unit of (detail.units || detail.sns || [])) {
          if (unit.current_station === code && ['pending', 'passed', 'rework'].includes(unit.state)) {
            queue.push({ sn: unit.sn, state: unit.state, wo_no: w.wo_no, wo_id: w.id })
          }
        }
      } catch { /* 单工单失败不影响其他 */ }
    }
    queueItems.value = queue.slice(0, 30)
  } catch { stationWos.value = []; queueItems.value = [] }
}
async function switchWo(w: any) {
  assignedWo.value = { id: w.id, wo_no: w.wo_no, product: w.product }
  woId.value = Number(w.id)
  await validateSnRealtime()
}
function pickQueueSn(item: any) {
  if (assignedWo.value?.id !== item.wo_id) {
    assignedWo.value = { id: item.wo_id, wo_no: item.wo_no }
    woId.value = Number(item.wo_id)
  }
  sn.value = item.sn
  void validateSnRealtime()
}
const woNoLabel = computed(() => {
  const wo = assignedWo.value
  if (!wo) return '—'
  const no = String(wo.wo_no || '').trim()
  return no || (wo.id ? `#${wo.id}` : '未编号')
})
const currentStationLabel = computed(() => {
  const step = flow.value.find(s => s.id === station.value)
  if (!step) return station.value || '未分配'
  return step.code && step.name && step.code !== step.name ? `${step.name} ${step.code}` : (step.name || step.id)
})
const stationOptions = computed(() => {
  const options = flow.value.map(item => ({
    id: String(item.id || ''),
    label: item.code && item.name && item.code !== item.name ? `${item.name} ${item.code}` : (item.name || item.id || ''),
  })).filter(item => item.id)
  if (station.value && !options.some(item => item.id === station.value)) {
    options.unshift({ id: station.value, label: station.value })
  }
  return options
})
const activeProduct = computed(() => snStatus.value?.productDetail || productDetail.value)
const canJudge = computed(() => !!snStatus.value && !!sn.value.trim() && !submitting.value)

/** 状态徽章：已通过=绿，待过站=橙，不良=红 */
const stateLabel = computed(() => stateText(snStatus.value?.state || ''))
const stateClass = computed(() => {
  const state = String(snStatus.value?.state || '')
  if (['passed', 'station_done', 'completed', 'packed'].includes(state)) return 'ok'
  if (['failed', 'fail', 'rework', 'hold'].includes(state)) return 'bad'
  return 'pending'
})

/** 工序流程：正常站位按 SN 过站记录判定状态，末尾追加维修站 */
const steps = computed(() => {
  const records: any[] = Array.isArray(snDetail.value?.records) ? snDetail.value.records : []
  const passed = new Set<string>(records.filter((r: any) => r.result === 'pass').map((r: any) => String(r.station)))
  const failed = new Set<string>(records.filter((r: any) => r.result === 'fail').map((r: any) => String(r.station)))
  const list = flow.value.map((item: any) => {
    const id = String(item.id || '')
    const code = String(item.code || id)
    const name = String(item.name || id)
    const hit = (set: Set<string>) => set.has(id) || set.has(code) || set.has(name)
    let state = 'pending'
    let hint = '待过站'
    if (hit(passed)) { state = 'done'; hint = '已通过' }
    else if (hit(failed)) { state = 'failed'; hint = '不良' }
    return { id, code, name, state, hint }
  })
  const repairId = String(repair.value?.id || '')
  if (repairId) {
    list.push({ id: repairId, code: repairId, name: String(repair.value?.name || '维修站'), state: 'repair', hint: '维修站' })
  }
  return list
})
const doneCount = computed(() => steps.value.filter(s => s.state === 'done').length)
const totalCount = computed(() => flow.value.length || steps.value.length)
const progressPercent = computed(() => {
  if (!totalCount.value) return 0
  return Math.round((doneCount.value / totalCount.value) * 100)
})

function focusSn() { nextTick(() => snInput.value?.focus()) }
function onStationChange(e: Event) {
  station.value = (e.target as HTMLSelectElement).value
  sn.value = ''; failCode.value = ''; snStatus.value = null; snDetail.value = null
  msg.value = `已切换到 ${currentStationLabel.value}，请重新扫描序列号`; ok.value = true
  try { localStorage.setItem('mes_station', station.value) } catch { /* 隐私模式忽略 */ }
  void loadDefectCodes()
  focusSn()
}
function beep(good: boolean) {
  try {
    if (!audioCtx) audioCtx = new AudioContext()
    const o = audioCtx.createOscillator(); const g = audioCtx.createGain()
    o.connect(g); g.connect(audioCtx.destination)
    o.type = 'sine'; o.frequency.value = good ? 880 : 220
    const t = audioCtx.currentTime
    g.gain.setValueAtTime(0.0001, t)
    g.gain.exponentialRampToValueAtTime(0.16, t + 0.01)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.18)
    o.start(t); o.stop(t + 0.2)
  } catch { /* 音频不可用时静默降级 */ }
}

async function loadDefectCodes() {
  try {
    const productCode = String(activeProduct.value?.code || productDetail.value?.code || '')
    const rows: any[] = await api.defectCodes({ productCode, stationCode: station.value })
    libraryFailCodes.value = rows
      .filter(row => row?.code && row?.enabled !== false)
      .map(row => ({ code: String(row.code), name: String(row.name || '') }))
  } catch { libraryFailCodes.value = [] }
}

async function loadStats() {
  try {
    const data: any = await api.unifiedStationStats(route.path)
    stats.value = {
      passed: Number(data?.passed || 0),
      failed: Number(data?.failed || 0),
      date: String(data?.date || ''),
      stationName: String(data?.stationName || ''),
    }
  } catch { /* 统计失败不阻塞作业 */ }
}

onMounted(async () => {
  void api.unifiedHealth().then((h: any) => {
    sourceLabel.value = h.effective_source === 'remote' ? `线上 ${h.remote.url}` : `本地 ${h.local.url}`
  }).catch(() => { sourceLabel.value = '未知' })
  try {
    const ctx: any = await api.unifiedStationContext(route.path)
    const routeCfg = stationRouteConfig.value
    assignedWo.value = ctx.wo
    snPoolCount.value = ctx.snPoolCount || 0
    productDetail.value = ctx.productDetail || null
    operator.value = ctx.operator || ''
    flow.value = (ctx.flow || []).map((item: any) => ({
      id: String(item.id || item.name || item.code || ''),
      code: String(item.code || ''),
      name: String(item.name || item.id || ''),
      failCodes: item.failCodes || [],
    }))
    repair.value = ctx.repair || routeCfg.repairStation
    stations.value = flow.value.map((item: any) => item.id)
    pendingStation.value = String(route.query.station || '')
    woId.value = Number(ctx.wo.id)
    void loadStationWos()
    const savedStation = (() => { try { return localStorage.getItem('mes_station') || '' } catch { return '' } })()
    station.value = pendingStation.value && stations.value.includes(pendingStation.value)
      ? pendingStation.value
      : (savedStation && stations.value.includes(savedStation) ? savedStation : (stations.value[0] || ''))
    if (!stations.value.length) {
      error.value = '当前人员或产品没有配置可用站点，请联系工艺/管理人员关联站点'
    }
    await loadStats()
    await loadDefectCodes()
  } catch (e: any) {
    error.value = e.message || '工单自动分配失败'
  }
  focusSn()
})
onUnmounted(() => {
  if (audioCtx) { audioCtx.close(); audioCtx = null }
  stopSpeak()
})

watch(woId, async (id) => {
  stat.value = {}; recent.value = []
  if (!id) { stations.value = []; return }
  const wanted = pendingStation.value
  station.value = wanted && stations.value.includes(wanted) ? wanted : (stations.value[0] || '')
  pendingStation.value = ''
  stat.value = await api.unifiedQueryWO(Number(id))
  focusSn()
})

function stateText(state: string): string {
  const map: Record<string, string> = {
    pending: '待过站', passed: '已通过', station_done: '本站完成', completed: '已完工',
    fail: '不良', failed: '不良', rework: '维修中', hold: '待维修', packed: '已装箱',
  }
  return map[state] || state || '待过站'
}

function openReplace() {
  replaceNewSn.value = ''
  replaceReason.value = ''
  replaceError.value = ''
  replaceOpen.value = true
}
async function submitReplace() {
  replaceError.value = ''
  const newSn = replaceNewSn.value.trim().toUpperCase()
  if (!newSn) { replaceError.value = '请输入新 SN'; return }
  replaceSaving.value = true
  try {
    const result: any = await api.replaceSn({
      sn: sn.value.trim().toUpperCase(),
      new_sn: newSn,
      station: station.value,
      reason: replaceReason.value,
      operator: operator.value,
    })
    replaceOpen.value = false
    sn.value = result.newSn
    msg.value = `${result.msg || 'SN 已替换'}（过站记录已接续）`
    ok.value = true
    snStatus.value = null
    await validateSnRealtime()
  } catch (e: any) {
    replaceError.value = e.message || '替换失败'
  } finally {
    replaceSaving.value = false
  }
}
function toggleVoice() {
  voiceEnabled.value = !voiceEnabled.value
  setVoiceEnabled(voiceEnabled.value)
  if (!voiceEnabled.value) stopSpeak()
}
function fmtTime(value: string) {
  return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'
}
/** 点底部「不良」→ 聚焦右侧不良上报表单 */
function focusNcr() {
  ncrFocused.value = true
  setTimeout(() => ncrFocused.value = false, 1600)
  nextTick(() => {
    const el = document.querySelector('.st-ncr select') as HTMLSelectElement | null
    el?.focus()
    el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  })
}
function resetNcr() {
  failCode.value = ''
  remark.value = ''
  ncrFocused.value = false
}

async function validateSnRealtime() {
  const code = sn.value.trim().toUpperCase()
  sn.value = code
  snStatus.value = null
  snDetail.value = null
  flowResult.value = ''
  if (!code || code.length < 16 || submitting.value) {
    msg.value = '序列号格式不正确：应为 16 位大写字母或数字'; ok.value = false; beep(false)
    return
  }
  snValidating.value = true
  try {
    const match: any = await api.unifiedResolveSn(code, route.path)
    station.value = match.station || station.value
    const step = flow.value.find(s => s.id === station.value)
    snStatus.value = {
      ...match,
      stateText: stateText(match.state),
      stationName: match.matched?.stationName || step?.name || match.stationName || station.value,
      productDetail: match.productDetail || productDetail.value,
    }
    try { snDetail.value = await api.unifiedQuerySn(code, match.source || '') } catch { snDetail.value = null }
    flowResult.value = '人员 / 站点 / 序列号匹配，待判定'; flowResultOk.value = true
    msg.value = `序列号 ${code} 校验通过：当前人员、站点与工单序列号池均匹配`; ok.value = true
    localStorage.setItem('mes_last_sn', code)
  } catch (e: any) {
    msg.value = `序列号校验未通过：${e.message || '当前人员、站点或工单序列号池不匹配'}`; ok.value = false; beep(false)
  } finally { snValidating.value = false }
}

async function handleEnter() {
  if (!sn.value.trim()) return
  await validateSnRealtime()
}

async function runStation(decision: 'pass' | 'fail', codeValue = '') {
  if (submitting.value || !snStatus.value || !sn.value.trim()) return
  if (decision === 'fail') {
    failCode.value = codeValue || failCode.value
    if (!failCode.value) {
      msg.value = '请选择不良代码后再提交'; ok.value = false
      focusNcr()
      return
    }
  }
  submitting.value = true
  const code = snStatus.value.sn
  try {
    const r: any = await api.unifiedStation({
      sn: code, station: station.value, result: decision,
      fail_code: decision === 'fail' ? failCode.value : undefined,
      remark: decision === 'fail' ? (remark.value || '').trim() : undefined,
      operator: operator.value,
    }, route.path)
    if (r.source) sourceLabel.value = r.source === 'remote' ? '线上接口' : '本地接口'
    flowResult.value = decision === 'pass' ? '合格 · 已流转至下一站' : '不合格 · 已转入维修站'
    flowResultOk.value = decision === 'pass'
    msg.value = (r.msg || '流转成功') + (r.source ? `（${r.source}）` : ''); ok.value = true
    const repairName = r.repairStation?.name || repair.value?.name || '维修站'
    if (isDesktop.value) speak(decision === 'pass' ? '通过' : '不合格')
    snStatus.value.state = r.state || snStatus.value.state
    snStatus.value.stateText = stateText(snStatus.value.state)
    if (decision === 'fail') {
      snStatus.value.stationName = repairName
      snStatus.value.currentStation = r.currentStation || repairName
    }
    latest.value = { sn: code, station: station.value, result: decision }
    recent.value.unshift({ sn: code, station: station.value, result: decision })
    if (recent.value.length > 6) recent.value.pop()
    beep(decision === 'pass')
    sn.value = ''; failCode.value = ''; remark.value = ''; snDetail.value = null
    await loadStats()
  } catch (e: any) {
    msg.value = e.message; ok.value = false; beep(false)
  }
  finally { submitting.value = false; focusSn() }
}

function openStationScanner() {
  stationScanner.value?.open()
}

async function onStationScanResult(payload: { text: string; format: string }) {
  const code = (payload?.text || '').trim()
  if (!code) return
  const upper = code.toUpperCase()
  if (upper === 'PASS' || upper.startsWith('PASS:')) {
    if (!snStatus.value) {
      msg.value = '请先扫描序列号，再扫通过码'; ok.value = false; beep(false); focusSn(); return
    }
    const embedded = upper.slice(5).trim()
    if (embedded && embedded !== String(snStatus.value.sn || '').toUpperCase()) {
      msg.value = `通过码中的序列号（${embedded}）与当前序列号不一致`; ok.value = false; beep(false); focusSn(); return
    }
    await runStation('pass')
    return
  }
  sn.value = code
  beep(true)
  focusSn()
  msg.value = `已识别 ${code}，正在自动匹配序列号池…`; ok.value = true
  await validateSnRealtime()
}
</script>

<style scoped>
/* ============ 设计变量（对齐参考图） ============ */
.station-page {
  --st-bg: #F6F7F9;
  --st-card: #fff;
  --st-radius: 12px;
  --st-top: #fff;
  --st-top-2: #fff;
  --st-red: var(--red);
  --st-green: #16a34a;
  --st-ink: #242629;
  --st-muted: #8B8F94;
  --st-line: #E8EAED;
  min-height: 100%;
  background: var(--st-bg);
}

/* ============ 顶栏 ============ */
.st-topbar {
  display: flex; align-items: center; gap: 16px;
  height: 56px; padding: 0 20px;
  background: #fff; color: var(--st-ink);
  border-bottom: 1px solid #ECEEF0; position: sticky; top: 0; z-index: 20;
  box-shadow: 0 1px 4px rgba(20,24,31,.04);
}
.st-brand { display: flex; align-items: center; gap: 10px; flex: none; }
.st-logo { width: 30px; height: 31px; flex: none; display: block; }
.st-brand-words { display: flex; flex-direction: column; line-height: 1.05; }
.st-brand-words b {
  font-family: Arial, "Helvetica Neue", sans-serif; font-size: 11px;
  font-weight: 800; letter-spacing: .02em; color: #3A3D40;
}
.st-title { margin-left: 8px; padding-left: 14px; border-left: 1px solid var(--st-line); font-size: 16px; font-weight: 700; color: #242629; white-space: nowrap; }
.st-wo-pill {
  display: flex; align-items: center; gap: 8px; flex: 0 1 auto; min-width: 0;
  margin: 0 auto; padding: 7px 16px; border-radius: 999px;
  background: #F3F4F6; border: 1px solid #E9EBEE;
  color: #6B7076; font-size: 13px; white-space: nowrap; overflow: hidden;
}
.st-wo-pill b { color: #242629; font-size: 13px; }
.st-k { color: #8B8F94; }
.st-divider { width: 1px; height: 16px; background: #DDE0E4; display: inline-block; }
.st-meta { display: flex; align-items: center; gap: 12px; flex: none; font-size: 13px; color: #4A4E52; }
.st-meta-item { display: flex; align-items: center; gap: 6px; color: #6B7076; }
.st-meta-item b { color: #242629; }
.st-backend {
  margin-left: 4px; border: 1px solid #D8DCE0; border-radius: 8px;
  padding: 6px 12px; font-size: 12px; color: #4A4E52;
  text-decoration: none; white-space: nowrap; background: #fff;
}
.st-backend:hover { background: #F6F7F9; border-color: var(--st-red); color: var(--st-red); }
.st-station-select {
  border: 1px solid #D8DCE0; border-radius: 6px; background: #fff;
  color: #242629; font-size: 13px; font-weight: 600; padding: 4px 8px;
  max-width: 180px; font-family: inherit; cursor: pointer;
}

/* ============ 主区 ============ */
.st-main { padding: 22px 24px 28px; }
.st-msg { margin-bottom: 12px; }
.st-grid {
  display: grid;
  grid-template-columns: minmax(420px, 1fr) minmax(360px, 460px);
  gap: var(--dm-space-4); align-items: start;
}
.st-col-action, .st-col-info { display: grid; gap: var(--dm-space-4); align-content: start; min-width: 0; }
.st-scan { position: relative; }
.st-current { min-width: 0; }
.st-ncr { margin: 0; }
.st-right { display: grid; gap: var(--dm-space-4); }

/* ============ 卡片 ============ */
.st-card {
  background: var(--st-card); border: 1px solid var(--st-line); border-radius: var(--st-radius);
  padding: 20px; box-shadow: 0 2px 10px rgba(20,24,31,.05);
}
.st-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.st-card-title {
  display: flex; align-items: center; gap: 8px; margin: 0 0 14px;
  font-size: 15px; font-weight: 700; color: var(--st-ink);
}
.st-card-title.red { color: var(--st-red); }
.st-card-head .st-card-title { margin-bottom: 10px; }
.st-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--st-red); flex: none; }
.current-title .st-check-badge {
  width: 20px; height: 20px; border-radius: 50%; margin-left: 2px;
  background: #E8F6EC; color: var(--st-green); display: grid; place-items: center;
}
.st-head-tools { display: flex; gap: 6px; }
.st-tool {
  border: 1px solid var(--st-line); background: #fff; color: var(--st-muted);
  border-radius: 6px; padding: 3px 9px; font-size: 11px; cursor: pointer; font-family: inherit;
}
.st-tool:hover { border-color: var(--st-red); color: var(--st-red); }
.st-tool.on { background: var(--red-soft); border-color: var(--red); color: var(--st-red); }
.st-tool:disabled { opacity: .45; cursor: not-allowed; }

/* ============ 左：扫码 ============ */
.st-scan { position: relative; display: flex; flex-direction: column; min-height: 0; }
.st-scan-title { margin: 0 0 18px; text-align: center; font-size: 15px; font-weight: 600; color: var(--st-ink); }
.st-scan-row {
  display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 10px;
  height: 46px; padding: 0 6px 0 12px;
  border: 1px solid #DDE0E4; border-radius: 8px; background: #fff;
  transition: border-color .15s, box-shadow .15s;
}
.st-scan-row:focus-within { border-color: var(--st-red); box-shadow: 0 0 0 3px rgba(230,23,54,.08); }
.st-scan-row > .app-icon { color: #8B8F94; }
.st-scan-row input {
  width: 100%; min-width: 0; height: 100%; border: 0 !important; padding: 0; background: transparent !important;
  box-shadow: none !important; outline: none; font-size: 16px; letter-spacing: .01em; color: var(--st-ink);
}
.st-scan-btn {
  width: 36px; height: 34px; border: 0; border-radius: 6px; background: var(--st-red); color: #fff;
  display: grid; place-items: center; cursor: pointer; transition: background .15s, transform .1s;
}
.st-scan-btn:hover:not(:disabled) { background: #C41625; }
.st-scan-btn:active:not(:disabled) { transform: scale(.94); }
.st-scan-btn:disabled { opacity: .5; cursor: not-allowed; }
.st-scan-extra { display: flex; gap: 8px; flex-wrap: wrap; }
.st-scan-camera {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  margin-top: 10px; padding: 6px 12px; border: 1px solid #DDE0E4;
  border-radius: 6px; background: #fff; color: #4A4E52;
  font-size: 13px; cursor: pointer; font-family: inherit;
}
.st-scan-camera:hover { border-color: var(--st-red); color: var(--st-red); }
.st-today { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 14px 0 0; font-size: 12px; color: var(--st-muted); }
.st-today b.ok { color: var(--st-green); font-weight: 700; }
.st-today b.bad { color: var(--st-red); font-weight: 700; }
.st-today-date { font-size: 12px; white-space: nowrap; }
.st-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: var(--dm-space-4); }

/* ============ 中：当前序列号 ============ */
.st-current { display: flex; flex-direction: column; }
.st-sn-display {
  font-size: 24px; font-weight: 700; letter-spacing: .02em; color: var(--st-ink);
  text-align: left; padding: 4px 0 14px; word-break: break-all;
}
.st-hr { height: 1px; background: var(--st-line); margin-bottom: 14px; }
.st-field { margin-bottom: 12px; }
.st-field label { display: block; font-size: 12px; color: var(--st-muted); margin-bottom: 6px; }
.st-ncr label { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin-bottom: 8px; }
.st-badge {
  display: inline-flex; align-items: center; gap: 5px; border-radius: 999px; padding: 4px 12px;
  font-size: 12px; font-weight: 600; background: #f0f2f5; color: var(--gray);
}
.st-badge.ok { background: #e7f7ed; color: var(--st-green); }
.st-badge.pending { background: #FFF3E2; color: #C77700; }
.st-badge.bad { background: var(--red-soft); color: var(--st-red); }
.st-station-box {
  display: flex; align-items: center; gap: 12px; border: 1px solid #ECEEF0; border-radius: 8px;
  padding: 14px; margin-bottom: 14px; background: #F8F9FA;
}
.st-station-box .app-icon { color: #6B7076; }
.st-station-box label { display: block; font-size: 11px; color: var(--st-muted); }
.st-station-box b { font-size: 17px; color: var(--st-ink); }
.st-progress { margin-bottom: 12px; }
.st-progress-head { text-align: right; font-size: 12px; color: var(--st-muted); margin-bottom: 6px; }
.st-progress-track { height: 6px; border-radius: 999px; background: #eceef1; overflow: hidden; }
.st-progress-track i {
  display: block; height: 100%; border-radius: 999px;
  background: linear-gradient(90deg, #ff5a72, var(--st-red)); transition: width .3s;
}
.st-order { text-align: center; font-size: 12px; color: var(--st-muted); margin-top: 12px; }
.st-log { margin-top: 12px; border-top: 1px dashed var(--st-line); padding-top: 10px; }
.st-log summary { font-size: 12px; color: var(--st-muted); cursor: pointer; }
.st-log ul { list-style: none; margin: 8px 0; padding: 0; display: grid; gap: 5px; }
.st-log li { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--gray); }
.st-log li b { color: var(--st-ink); }
.st-log li .ok { color: var(--st-green); }
.st-log li .bad { color: var(--st-red); }
.st-log li small { margin-left: auto; color: var(--st-muted); font-size: 11px; }

/* ============ 右：工序流程 ============ */
.st-steps { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.st-step {
  display: flex; align-items: center; gap: 12px; border: 1px solid var(--st-line);
  border-radius: 8px; padding: 12px; transition: border-color .15s, background .15s;
}
.st-step.done { border-color: #D6EFDE; background: #F1FBF4; }
.st-step.failed { border-color: #f5c2c9; background: #fef6f7; }
.st-step-icon { display: inline-flex; flex: none; color: var(--st-muted); }
.st-step.done .st-step-icon { color: var(--st-green); }
.st-step.failed .st-step-icon { color: var(--st-red); }
.st-step-main { flex: 1; min-width: 0; }
.st-step-main b { display: block; font-size: 14px; color: var(--st-ink); }
.st-step-main small { font-size: 11px; color: var(--st-muted); }
.st-step.done .st-step-main small { color: var(--st-green); }
.st-step > .app-icon:last-child { color: #c3c8ce; }
.st-empty { font-size: 12px; color: var(--st-muted); padding: 10px 0; }

/* ============ 右：不良上报 ============ */
.st-ncr { transition: box-shadow .2s, border-color .2s; }
.st-ncr.focus { border-color: var(--st-red); box-shadow: 0 0 0 4px rgba(230,23,54,.12); }
.st-ncr .st-card-title { margin-bottom: 12px; }
.st-close {
  margin-left: auto; border: 0; background: transparent; color: var(--st-muted);
  font-size: 15px; cursor: pointer; line-height: 1; padding: 2px 4px; border-radius: 4px;
}
.st-close:hover { color: var(--st-ink); background: #f0f2f5; }
.st-ncr select {
  width: 100%; height: 40px; border: 1px solid #DDE0E4; border-radius: 8px; padding: 0 10px;
  background: #fff; font-size: 13px; color: var(--st-ink); margin-bottom: 14px;
}
.st-ncr select:focus { outline: none; border-color: var(--st-red); box-shadow: 0 0 0 3px rgba(230,23,54,.1); }
.st-ncr textarea {
  width: 100%; min-height: 82px; resize: vertical; border: 1px solid #DDE0E4; border-radius: 8px;
  padding: 10px; font-size: 13px; font-family: inherit; color: var(--st-ink);
}
.st-ncr textarea:focus { outline: none; border-color: var(--st-red); box-shadow: 0 0 0 3px rgba(230,23,54,.1); }
.st-counter { text-align: right; font-size: 11px; color: var(--st-muted); margin: 4px 0 12px; }
.st-submit {
  width: 100%; height: 44px; border: 0; border-radius: 10px; background: var(--st-red); color: #fff;
  font-size: 15px; font-weight: 600; cursor: pointer; transition: background .15s, transform .1s;
}
.st-submit:hover:not(:disabled) { background: var(--red-hover); }
.st-submit:active:not(:disabled) { transform: translateY(1px); }
.st-submit:disabled { opacity: .5; cursor: not-allowed; }

/* ============ 底部动作 ============ */
.st-action {
  height: 48px; border-radius: 8px; font-size: 15px; font-weight: 700; cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  transition: background .15s, transform .1s, box-shadow .15s;
}
.st-action.primary {
  border: 0; background: var(--st-red); color: #fff;
  box-shadow: 0 6px 14px rgba(230,23,54,.18);
}
.st-action.primary:hover:not(:disabled) { background: #C41625; box-shadow: 0 8px 18px rgba(230,23,54,.24); }
.st-action.primary:active:not(:disabled) { transform: translateY(1px); }
.st-action.ghost {
  border: 1px solid #DDE0E4; background: #fff; color: var(--st-ink);
  box-shadow: 0 2px 8px rgba(20,24,31,.04);
}
.st-action.ghost:hover:not(:disabled) { border-color: var(--st-red); color: var(--st-red); }
.st-action:disabled { opacity: .55; cursor: not-allowed; box-shadow: none; }

/* ============ 响应式 ============ */
@media (max-width: 1180px) {
  .st-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .st-right { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: auto; }
}
@media (max-width: 860px) {
  .st-topbar { height: auto; flex-wrap: wrap; gap: 8px 12px; padding: 10px 14px; }
  .st-brand { width: 100%; }
  .st-wo-pill { order: 3; width: 100%; margin: 0; justify-content: center; }
  .st-meta { margin-left: auto; }
  .st-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .st-right { grid-template-columns: minmax(0, 1fr); }
  .st-action { height: 50px; }
  .st-main { padding: 14px 12px 20px; }
  .st-sn-display { font-size: 21px; }
}
</style>  

<style scoped>
.st-wo-tabs { display: flex; gap: 6px; flex: 1; min-width: 0; overflow-x: auto; }
.st-wo-tab { flex: none; display: grid; gap: 2px; text-align: left; border: 1px solid var(--dm-border, #E6E8EB); background: var(--dm-card, #fff); border-radius: 8px; padding: 6px 10px; cursor: pointer; font-family: inherit; }
.st-wo-tab b { font-size: 12px; }
.st-wo-tab small { color: var(--dm-text-3, #8C9199); font-size: 10px; white-space: nowrap; }
.st-wo-tab.active { border-color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.st-queue-list { display: grid; gap: 6px; max-height: 180px; overflow-y: auto; }
.st-queue-row { display: flex; align-items: center; gap: 10px; width: 100%; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; background: #fff; padding: 8px 10px; cursor: pointer; font-family: inherit; font-size: 12px; text-align: left; }
.st-queue-wo { margin-left: auto; color: var(--dm-text-3, #8C9199); }
.st-tagmini { border-radius: 999px; padding: 2px 8px; background: #F1F3F7; color: var(--dm-text-2, #484B4E); font-size: 11px; }
</style>
