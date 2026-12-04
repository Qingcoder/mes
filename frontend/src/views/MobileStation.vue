<template>
  <div class="m-station">
    <header class="m-head">
      <button class="m-back" type="button" aria-label="返回站点选择" @click="router.push('/m/stations')">←</button>
      <b>{{ stationLabel }}</b>
      <button class="m-user" type="button" aria-label="个人资料" @click="profileOpen = true">{{ user?.avatar || (user?.name || user?.username || '操')[0] }}</button>
    </header>
    <div class="m-meta">
      {{ displayName }} · {{ woLabel || '未分配工单' }} · {{ productLabel || '未分配产品' }}
    </div>

    <div class="m-body">
      <section class="m-card">
        <h2>扫码录入序列号</h2>
        <p class="m-sub">支持扫码枪、相机扫码或手动输入，空格 / 横杠自动去除</p>
        <div class="m-sn-row">
          <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5v14M8 5v14M12 5v14M16 5v14M20 5v14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M2 8h2M2 12h2M2 16h2M20 8h2M20 12h2M20 16h2" stroke="currentColor" stroke-width="1.5"/></svg>
          <input ref="snInput" v-model="sn" placeholder="请输入或扫码序列号" @keyup.enter="validate" />
          <button type="button" class="m-sn-btn" aria-label="扫描序列号" @click="scanTarget = 'main'; scanner?.open()">
            <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M8 12h8" stroke="currentColor" stroke-width="2"/></svg>
          </button>
        </div>
        <div class="m-scan-btns">
          <button type="button" @click="scanTarget = 'main'; scanner?.open(true)">相册识别</button>
          <button type="button" @click="manualEntry">手动输入</button>
        </div>
        <p v-if="errorMsg" class="m-input-hint bad">{{ errorMsg }}</p>
        <p v-else-if="successMsg" class="m-input-hint ok">✓ {{ successMsg }}</p>
        <p v-else class="m-input-hint">回车或扫码后自动查询，请核对录入内容</p>
      </section>

      <section v-if="branch === 'new'" class="m-card m-create">
        <p class="m-notice">未建档新件，请核对型号与批次后建档</p>
        <h2>新件建档</h2>
        <label>序列号</label>
        <div class="m-new-row">
          <input class="m-readonly" :value="sn" readonly />
          <button type="button" @click="generateSn('main')">↻</button>
        </div>
        <label>产品型号</label>
        <select v-model="createProduct">
          <option v-for="p in products" :key="p.code" :value="p.code">{{ p.name }}</option>
        </select>
        <small class="m-hint">前缀建议，可改选</small>
        <label>批次</label>
        <input v-model="createBatch" placeholder="第一批" />
        <label>备注（选填）</label>
        <textarea v-model="createRemark" maxlength="200" placeholder="补充说明，选填"></textarea>
        <div class="m-card-actions">
          <button class="m-btn cancel" type="button" @click="clearBranch">取消</button>
          <button class="m-btn primary" type="button" :disabled="!createProduct || saving" @click="createUnit">确认建档</button>
        </div>
      </section>

      <section v-else-if="branch === 'replace'" class="m-card m-current">
        <p class="m-notice">旧标命中，请确认换标信息</p>
        <h2 class="m-current-title"><i></i>旧序列号（原标，只读）</h2>
        <p class="m-sn-value">{{ current?.sn }}</p>
        <p class="m-hint">{{ current?.product }} · {{ current?.batch }} · 历史履历 {{ (current?.history || []).length }} 条</p>
        <button class="m-btn primary full" type="button" @click="replaceOpen = true">开始换标</button>
      </section>

      <section v-else-if="current" class="m-card m-current">
        <p class="m-ok silent">✓ 序列号校验通过，档案匹配</p>
        <h2 class="m-current-title"><i></i>当前序列号</h2>
        <p class="m-sn-value">{{ current.sn }}</p>
        <div class="m-kv">
          <div><label>状态</label><b class="m-tag">{{ current.stateText }}</b></div>
          <div><label>批次</label><b>{{ current.batch || '未分批' }}</b></div>
          <div><label>产品型号</label><b>{{ current.product || '—' }}</b></div>
          <div><label>当前站</label><b>{{ current.station || 'OP10' }}</b></div>
          <div><label>建档方式</label><b>{{ (current.history || []).some((h: any) => h.kind === 'replace') ? '换标接续' : '扫码建档' }}</b></div>
          <div><label>建档时间</label><b>{{ shortTime(current.createdAt) }}</b></div>
        </div>
        <details class="m-history">
          <summary>过站记录（{{ (current.history || []).length }}）</summary>
          <div v-for="(h, i) in current.history" :key="i" class="m-history-row">
            <div class="m-history-title">
              <b>{{ historyStation(h) }}</b>
              <span class="m-result" :class="h.result">{{ resultText(h.result) }}</span>
            </div>
            <div class="m-history-sub">{{ shortTime(h.createdAt) }} · {{ historyOperator(h) }}</div>
            <div v-if="h.failCode" class="m-history-sub">不良：{{ historyFail(h) }}</div>
            <div v-if="h.kind === 'replace'" class="m-history-sub">换标：{{ h.oldSn }} → {{ h.newSn }} · {{ h.reason || '—' }}</div>
          </div>
          <p v-if="!(current.history || []).length">暂无履历</p>
        </details>
      </section>

      <section v-else class="m-card m-current">
        <h2 class="m-current-title"><i></i>当前序列号</h2>
        <div class="m-empty-sn">
          <span>序列号</span>
          <p>尚未扫描序列号</p>
          <small>扫码或输入序列号后，将在此展示产品详情</small>
        </div>
      </section>

      <section class="m-card">
        <h2>工序流程</h2>
        <div class="m-flow-timeline">
          <div
            v-for="(step, index) in flow"
            :key="step.code"
            class="m-flow-node"
            :class="{ current: step.code === stationCode, done: index < currentIndex }"
          >
            <i></i>
            <div>
              <b>{{ step.name }} {{ step.code }}</b>
              <small>{{ step.code === stationCode ? '当前站点' : (index < currentIndex ? '已通过' : '待过站') }}</small>
            </div>
          </div>
          <div class="m-flow-node repair">
            <i>工</i>
            <div><b>{{ repair?.name || '维修站' }} {{ repair?.code || 'R100' }}</b><small>维修处理</small></div>
          </div>
        </div>
      </section>
    </div>

    <div class="m-actions">
      <button class="m-btn pass" type="button" :disabled="!current || branch !== 'existing' || saving" @click="pass">✓ 通过</button>
      <button class="m-btn fail" type="button" :disabled="!current || branch !== 'existing' || saving" @click="ncrOpen = true">⚠ 不良</button>
    </div>

    <div v-if="replaceOpen" class="m-mask">
      <div class="m-sheet">
        <div class="m-sheet-head"><b>序列号换标</b><button type="button" @click="replaceOpen = false">✕</button></div>
        <div class="m-old-card">
          <small>旧序列号（原标，只读）</small>
          <b>{{ current?.sn }}</b>
          <small>原标 · 历史履历 {{ (current?.history || []).length }} 条</small>
        </div>
        <label>新序列号</label>
        <div class="m-new-row">
          <input v-model="replaceNewSn" placeholder="16 位序列号" @keyup.enter="submitReplace" />
          <button type="button" @click="generateSn('replace')">↻</button>
          <button type="button" @click="scanTarget = 'replace'; scanner?.open()">⌗</button>
        </div>
        <label>替换原因</label>
        <label v-for="reason in replaceReasons" :key="reason" class="m-radio" :class="{ active: replaceReason === reason }">
          <input v-model="replaceReason" type="radio" name="replace-reason" :value="reason" /> {{ reason }}
        </label>
        <label>备注（选填）</label>
        <textarea v-model="replaceRemark" maxlength="200" placeholder="补充说明，选填"></textarea>
        <span class="m-counter">{{ replaceRemark.length }} / 200</span>
        <div class="m-sheet-actions">
          <button class="m-btn cancel" type="button" @click="replaceOpen = false">取消</button>
          <button class="m-btn primary" type="button" :disabled="!replaceNewSn || !replaceReason || saving" @click="submitReplace">确认换标</button>
        </div>
      </div>
    </div>

    <div v-if="ncrOpen" class="m-mask">
      <div class="m-sheet">
        <div class="m-sheet-head"><b>不良上报</b><button type="button" @click="ncrOpen = false">✕</button></div>
        <p class="m-sheet-sn">当前序列号 <b>{{ current?.sn }}</b> <span>不良</span></p>
        <label>不良代码</label>
        <label v-for="code in failCodes" :key="code.code" class="m-code" :class="{ active: selectedCode === code.code }">
          <input v-model="selectedCode" type="radio" name="fail-code" :value="code.code" />
          {{ code.name }}
          <span v-if="selectedCode === code.code">✓</span>
        </label>
        <label>备注（选填）</label>
        <textarea v-model="remark" maxlength="200" placeholder="请填写不良现象说明"></textarea>
        <div class="m-sheet-actions">
          <button class="m-btn cancel" type="button" @click="ncrOpen = false">取消</button>
          <button class="m-btn primary" type="button" :disabled="!selectedCode || saving" @click="submitNcr">提交不良</button>
        </div>
      </div>
    </div>

    <InAppScanner ref="scanner" normalize="sn" @result="onScan" />
    <MobileAccountProfile :visible="profileOpen" @close="profileOpen = false" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getUser } from '../api'
import InAppScanner from '../components/InAppScanner.vue'
import MobileAccountProfile from '../components/MobileAccountProfile.vue'

const route = useRoute()
const router = useRouter()
const user = getUser()
const stationCode = String(route.params.code || 'OP10')
const operator = ref('')
const operatorName = ref('')
const woInfo = ref<any>(null)
const snInput = ref<HTMLInputElement | null>(null)
const profileOpen = ref(false)
const flow = ref<{ code: string; name: string }[]>([])
const products = ref<{ code: string; name: string }[]>([])
const repair = ref<{ code: string; name: string } | null>(null)
const stats = ref({ received: 0, pending: 0, passed: 0, failed: 0 })
const sn = ref('')
const branch = ref<'new' | 'existing' | 'replace' | ''>('')
const current = ref<any>(null)
const createProduct = ref('')
const createBatch = ref('第一批')
const createRemark = ref('')
const replaceOpen = ref(false)
const replaceNewSn = ref('')
const replaceReason = ref('')
const replaceRemark = ref('')
const replaceReasons = ['标签损坏重打', '来料标错', '规格变更换标', '其他']
const ncrOpen = ref(false)
const failCodes = ref<{ code: string; name: string }[]>([])
const selectedCode = ref('')
const remark = ref('')
const successMsg = ref('')
const errorMsg = ref('')
const saving = ref(false)
const scanTarget = ref<'main' | 'replace'>('main')
const scanner = ref<any>(null)

const stationLabel = computed(() => {
  const hit = flow.value.find(item => item.code === stationCode)
  return hit ? `${hit.code} ${hit.name}` : stationCode
})
const currentIndex = computed(() => Math.max(0, flow.value.findIndex(item => item.code === stationCode)))
const displayName = computed(() => operatorName.value || user?.name || operator.value || user?.username || '—')
const woLabel = computed(() => String(woInfo.value?.wo_no || ''))
const productLabel = computed(() => String(woInfo.value?.product || ''))
const normalizedSn = computed(() => String(sn.value || '').normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase())
const snValid = computed(() => /^[A-Z0-9]{16}$/.test(normalizedSn.value))

const RESULT_LABELS: Record<string, string> = {
  receive: '收货建档', pass: '通过', fail: '不良', rework: '返修', replace: '换标', skip: '跳过',
}
const STATE_LABELS: Record<string, string> = {
  pending: '待过站', passed: '已通过', station_done: '已通过', completed: '已完工',
  failed: '不良', fail: '不良', rework: '维修中', hold: '待处理', packed: '已装箱',
}
function resultText(value: string) { return RESULT_LABELS[value] || value || '—' }
function stateText(value: string) { return STATE_LABELS[value] || value || '—' }
function historyStation(item: any) { return item?.stationName || item?.station || '' }
function historyOperator(item: any) { return item?.operatorName || item?.operator || '' }
function historyFail(item: any) { return item?.failName || item?.failCode || '' }
function manualEntry() {
  snInput.value?.focus()
  successMsg.value = '请直接输入序列号，回车查询'
}

function shortTime(value?: string) {
  if (!value) return '—'
  return value.slice(5, 16).replace('T', ' ')
}
function generateSn(target: 'main' | 'replace') {
  const prefix = 'DAP'
  const tail = String(Date.now()).slice(-13)
  const code = (prefix + tail).slice(0, 16).toUpperCase()
  if (target === 'replace') replaceNewSn.value = code
  else sn.value = code
}
function clearBranch() {
  branch.value = ''; current.value = null; errorMsg.value = ''; successMsg.value = ''
  createRemark.value = ''; replaceNewSn.value = ''; replaceReason.value = ''; replaceRemark.value = ''
}
function setError(e: any, fallback: string) {
  errorMsg.value = e?.message || fallback; successMsg.value = ''
}
async function loadContext() {
  try {
    const ctx: any = await api.firstStationContext()
    operator.value = ctx.operator || ''
    operatorName.value = ctx.operator_name || user?.name || ctx.operator || ''
    woInfo.value = ctx.wo || null
    flow.value = ctx.flow || []
    products.value = ctx.products || []
    repair.value = ctx.repair || null
    stats.value = { ...stats.value, ...(ctx.stats || {}) }
    if (!createProduct.value && products.value.length) createProduct.value = products.value[0].code
    const rows: any[] = await api.defectCodes({ stationCode })
    failCodes.value = rows.filter(row => row.code && row.enabled !== false).map(row => ({ code: row.code, name: row.name || row.code }))
  } catch (e: any) { setError(e, '站点信息加载失败') }
}
async function validate() {
  const raw = String(sn.value || '').trim()
  const code = raw.normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase()
  errorMsg.value = ''; successMsg.value = ''
  if (!raw) return
  if (!/^[A-Z0-9]{16}$/.test(code)) {
    branch.value = ''; current.value = null
    errorMsg.value = `序列号格式不正确：应为 16 位字母或数字，当前 ${code.length} 位。请核对后修改或重新扫码。`
    return
  }
  saving.value = true
  try {
    const result: any = await api.firstStationResolve(code)
    branch.value = result.branch
    createProduct.value = result.suggestedProduct || createProduct.value
    current.value = result.unit || null
    if (result.branch === 'new') successMsg.value = '未建档新件，请核对型号与批次'
    if (result.branch === 'existing') successMsg.value = '序列号校验通过，档案匹配'
    if (result.branch === 'replace') successMsg.value = '命中旧标，请换标后继续'
  } catch (e: any) {
    branch.value = ''; current.value = null
    setError(e, '序列号校验失败')
  } finally { saving.value = false }
}
async function createUnit() {
  saving.value = true
  try {
    const unit: any = await api.firstStationCreate({ sn: sn.value.trim().toUpperCase(), productCode: createProduct.value, batch: createBatch.value, remark: createRemark.value })
    current.value = unit; branch.value = 'existing'
    successMsg.value = '建档成功，请进行首检判定'
    errorMsg.value = ''
  } catch (e: any) { setError(e, '建档失败') }
  finally { saving.value = false }
}
async function submitReplace() {
  saving.value = true
  try {
    const newSn = String(replaceNewSn.value || '').normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase()
    if (!/^[A-Z0-9]{16}$/.test(newSn)) { errorMsg.value = '新序列号应为 16 位字母或数字，请去掉空格、横杠后重试'; return }
    const unit: any = await api.firstStationReplace({ oldSn: current.value?.sn, newSn, reason: replaceReason.value, remark: replaceRemark.value })
    current.value = unit; branch.value = 'existing'; replaceOpen.value = false
    sn.value = unit.sn; successMsg.value = '换标成功，新标已接续原记录'; errorMsg.value = ''
  } catch (e: any) { setError(e, '换标失败') }
  finally { saving.value = false }
}
async function pass() {
  if (!current.value) return
  saving.value = true
  try {
    await api.firstStationJudge({ sn: current.value.sn, result: 'pass' })
    clearBranch(); sn.value = ''; successMsg.value = '通过，已流转下一站'
  } catch (e: any) { setError(e, '过站失败') }
  finally { saving.value = false }
}
async function submitNcr() {
  if (!current.value || !selectedCode.value) return
  saving.value = true
  try {
    await api.firstStationJudge({ sn: current.value.sn, result: 'fail', failCode: selectedCode.value, remark: remark.value })
    ncrOpen.value = false; clearBranch(); sn.value = ''; successMsg.value = '不良已上报，转入维修站'
  } catch (e: any) { setError(e, '不良上报失败') }
  finally { saving.value = false }
}
async function onScan(payload: { text: string }) {
  const raw = String(payload.text || '').trim()
  if (!raw) return
  const upper = raw.toUpperCase()
  if (scanTarget.value === 'replace') {
    replaceNewSn.value = raw
    return
  }
  if (upper === 'PASS' || upper.startsWith('PASS:')) {
    if (branch.value === 'existing') await pass()
    else errorMsg.value = '请先扫描序列号，再扫通过码'
    return
  }
  sn.value = raw
  errorMsg.value = ''
  successMsg.value = '已识别条码，请核对后点击查询'
  await validate()
}
onMounted(loadContext)
</script>

<style scoped>
.m-station { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding-bottom: 96px; }
.m-head { height: 58px; display: flex; align-items: center; justify-content: space-between; padding: 0 18px; background: #fff; border-bottom: 1px solid #ECEEF0; position: sticky; top: 0; z-index: 5; }
.m-head b { font-size: 17px; color: #2B2E31; font-weight: 600; }
.m-back { border: 0; background: transparent; font-size: 26px; color: #2B2E31; cursor: pointer; line-height: 1; }
.m-user { width: 32px; height: 32px; border: 0; border-radius: 50%; background: #E8EAED; color: #484B4E; display: grid; place-items: center; font-weight: 700; font-size: 13px; cursor: pointer; }
.m-meta { font-size: 12px; color: #8C9199; padding: 10px 18px 2px; line-height: 1.6; }
.m-body { padding: 0 18px; display: grid; gap: 14px; }
.m-sub { font-size: 12px; color: #8C9199; margin: -8px 0 14px; }
.m-card { background: #fff; border-radius: 16px; padding: 18px; box-shadow: 0 2px 10px rgba(20,24,31,.05); }
.m-card h2 { font-size: 16px; color: #2B2E31; margin-bottom: 14px; font-weight: 600; }
.m-sn-row { display: flex; align-items: center; gap: 8px; border: 1px solid #E6E8EB; border-radius: 10px; padding: 4px 5px 4px 12px; background: #fff; height: 48px; }
.m-sn-row:focus-within { border-color: #E61736; background: rgba(253,236,234,.5); }
.m-icon { width: 20px; height: 20px; flex: none; color: #8C9199; }
.m-sn-row input { flex: 1; min-width: 0; border: 0; outline: none; font-size: 17px; background: transparent; font-family: Consolas, Menlo, monospace; color: #2B2E31; }
.m-input-hint { margin-top: 8px; font-size: 11px; color: #8C9199; line-height: 1.6; }
.m-input-hint.ok { color: #1A7A4C; }
.m-input-hint.bad { color: #E61736; }
.m-sn-btn { width: 40px; height: 40px; border: 0; border-radius: 10px; background: #E61736; color: #fff; display: grid; place-items: center; cursor: pointer; }
.m-sn-btn .m-icon { color: #fff; }
.m-scan-btns { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.m-scan-btns button { height: 42px; border: 1px solid #E61736; border-radius: 10px; background: #fff; color: #E61736; font-size: 13px; font-weight: 600; cursor: pointer; font-family: inherit; }
.m-ok { margin-top: 12px; padding: 10px; border-radius: 8px; background: #E8F4EE; color: #1A7A4C; font-size: 13px; }
.m-ok.silent { margin-top: 0; }
.m-fail { margin-top: 12px; padding: 10px 12px; border-radius: 8px; background: #FDECEA; color: #E61736; font-size: 14px; font-weight: 700; line-height: 1.6; }
.m-fail small { font-weight: 400; font-size: 12px; }
.m-notice { background: #FFF3E2; color: #C77700; border-radius: 8px; padding: 10px 12px; font-size: 13px; margin-bottom: 16px; }
.m-create label:not(.m-radio) { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 12px 0 6px; }
.m-create input, .m-create select, .m-create textarea { width: 100%; border: 1px solid #DCDFE3; border-radius: 8px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
.m-create textarea { min-height: 72px; }
.m-readonly { background: #F4F5F7; color: #6B7076; }
.m-hint { display: block; font-size: 11px; color: #8C9199; margin-top: 4px; }
.m-card-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.m-btn { height: 48px; border-radius: 10px; font-size: 15px; font-weight: 700; cursor: pointer; border: 0; }
.m-btn.primary { background: #E61736; color: #fff; }
.m-btn.cancel { background: #fff; border: 1px solid #DDE0E4; color: #4A4E52; }
.m-btn.full { width: 100%; }
.m-btn:disabled { opacity: .45; cursor: not-allowed; }
.m-current-title { display: flex; align-items: center; gap: 8px; }
.m-current-title i { width: 8px; height: 8px; border-radius: 50%; background: #E61736; }
.m-sn-value { font-size: 24px; font-weight: 700; color: #2B2E31; margin: 8px 0 16px; word-break: break-all; }
.m-kv { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; padding-bottom: 14px; border-bottom: 1px solid #ECEEF0; }
.m-kv label { display: block; font-size: 12px; color: #8C9199; margin-bottom: 4px; }
.m-kv b { font-size: 13px; color: #2B2E31; }
.m-tag { display: inline-block; padding: 2px 8px; border-radius: 10px; background: #FFF3E2; color: #C77700; font-size: 12px; }
.m-history { margin-top: 12px; }
.m-history summary { cursor: pointer; font-size: 13px; color: #6B7076; }
.m-history p { font-size: 12px; color: #8B8F94; padding: 6px 0; border-bottom: 1px solid #F3F4F6; }
.m-history-row { padding: 9px 0 9px 10px; border-left: 3px solid #E6E8EB; border-bottom: 1px solid #F3F4F6; }
.m-history-title { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.m-history-title b { font-size: 13px; color: #2B2E31; font-weight: 600; }
.m-result { padding: 2px 8px; border-radius: 10px; background: #F0F2F5; color: #484B4E; font-size: 11px; }
.m-result.pass { background: #E8F4EE; color: #1A7A4C; }
.m-result.receive { background: #EAF1FA; color: #2B6CB0; }
.m-result.fail { background: #FDECEA; color: #E61736; }
.m-result.rework { background: #FFF3E2; color: #C77700; }
.m-history-sub { margin-top: 4px; font-size: 11px; color: #8C9199; line-height: 1.5; }
.m-empty-sn { text-align: center; padding: 26px 0 18px; }
.m-empty-sn > span { display: inline-grid; place-items: center; width: 64px; height: 48px; border-radius: 8px; background: #E8EAED; color: #B7BBC0; font-weight: 700; }
.m-empty-sn p { margin-top: 12px; font-size: 14px; color: #6B7076; }
.m-empty-sn small { font-size: 12px; color: #8C9199; }
.m-flow-timeline { display: grid; }
.m-flow-node { position: relative; display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 8px 10px; border-radius: 10px; }
.m-flow-node::before { content: ''; position: absolute; left: 20px; top: 0; bottom: 0; width: 2px; background: #E6E8EB; }
.m-flow-node:first-child::before { top: 50%; }
.m-flow-node:last-child::before { bottom: 50%; }
.m-flow-node > i { position: relative; z-index: 1; width: 22px; height: 22px; flex: none; border-radius: 50%; background: #fff; border: 3px solid #E6E8EB; display: grid; place-items: center; font-style: normal; font-size: 10px; color: #8C9199; }
.m-flow-node > div { display: flex; flex-direction: column; gap: 3px; }
.m-flow-node b { font-size: 13px; color: #484B4E; font-weight: 600; }
.m-flow-node small { font-size: 11px; color: #8C9199; }
.m-flow-node.done > i { border-color: #1A7A4C; background: #1A7A4C; }
.m-flow-node.current { background: #FFF3E2; }
.m-flow-node.current > i { border-color: #C77700; }
.m-flow-node.current b, .m-flow-node.current small { color: #C77700; }
.m-flow-node.repair > i { border-color: #8C9199; }
.m-actions { position: fixed; left: 50%; transform: translateX(-50%); bottom: 0; width: min(430px, 100%); display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 12px 18px 20px; background: #fff; border-top: 1px solid #ECEEF0; }
.m-btn.pass { background: #E61736; color: #fff; }
.m-btn.fail { background: #fff; border: 1px solid #E61736; color: #E61736; }
.m-mask { position: fixed; inset: 0; background: rgba(20,24,31,.45); display: flex; align-items: flex-end; justify-content: center; z-index: 20; }
.m-sheet { width: min(430px, 100%); background: #fff; border-radius: 18px 18px 0 0; padding: 20px 18px 24px; max-height: 88vh; overflow: auto; }
.m-sheet-head { display: flex; align-items: center; justify-content: space-between; }
.m-sheet-head b { font-size: 18px; color: #2B2E31; }
.m-sheet-head button { border: 0; background: transparent; color: #8B8F94; font-size: 17px; cursor: pointer; }
.m-sheet > label:not(.m-code):not(.m-radio) { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 14px 0 8px; }
.m-old-card { border: 1px solid #E8EAED; border-radius: 10px; padding: 12px; display: grid; gap: 4px; margin-top: 12px; }
.m-old-card b { font-size: 18px; color: #2B2E31; }
.m-new-row { display: flex; gap: 8px; }
.m-new-row input { flex: 1; border: 1px solid #DCDFE3; border-radius: 8px; padding: 10px 12px; font-size: 14px; }
.m-new-row button { width: 44px; border: 0; border-radius: 8px; background: #E61736; color: #fff; font-size: 18px; cursor: pointer; }
.m-radio, .m-code { display: flex; align-items: center; gap: 10px; border: 1px solid #E3E5E8; border-radius: 9px; padding: 10px 12px; margin-bottom: 8px; font-size: 13px; color: #4A4E52; cursor: pointer; }
.m-radio.active, .m-code.active { border-color: #E61736; background: #FFF7F6; color: #E61736; }
.m-radio input, .m-code input { accent-color: #E61736; }
.m-code span { margin-left: auto; color: #E61736; font-weight: 700; }
.m-sheet textarea { width: 100%; min-height: 82px; border: 1px solid #DCDFE3; border-radius: 9px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
.m-counter { display: block; text-align: right; font-size: 11px; color: #8C9199; }
.m-sheet-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.m-sheet-sn { font-size: 13px; color: #6B7076; margin-top: 12px; }
.m-sheet-sn b { color: #2B2E31; }
.m-sheet-sn span { margin-left: 8px; padding: 2px 7px; border-radius: 8px; background: #FDECEA; color: #E61736; font-size: 11px; }
</style>
