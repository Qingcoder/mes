<template>
  <div class="m-station">
    <header class="m-head">
      <button class="m-back" type="button" @click="router.push('/m/stations')">‹</button>
      <b>{{ stationLabel }}</b>
      <button class="m-user" type="button" aria-label="个人资料" @click="profileOpen = true">{{ user?.avatar || (user?.name || user?.username || '操')[0] }}</button>
    </header>
    <div class="m-meta">
      {{ displayName }} · 今日已收 {{ stats.received }} · 待测 {{ stats.pending }} · 通过 {{ stats.passed }} · 不良 {{ stats.failed }}
    </div>

    <div class="m-body">
      <div class="m-brand">
        <svg viewBox="0 0 24 25" aria-hidden="true">
          <rect width="24" height="25" rx="7" fill="#E61736" />
          <path fill="#fff" d="M10.4057 16.5H11.5262C13.2696 16.5 14.7414 15.2908 15.2111 13.6341C15.2614 13.4564 15.4164 13.3334 15.5943 13.3334H19.1278C19.3244 13.3334 19.4736 13.5162 19.445 13.7188C18.8785 17.7434 15.549 20.8334 11.5262 20.8334H10.0054C9.78437 20.8334 9.6051 20.6468 9.6051 20.4167V17.3334C9.6051 16.8731 9.24675 16.5 8.80469 16.5H5.84312C5.62209 16.5 5.44282 16.3134 5.44282 16.0833V8.91651C5.44282 8.68639 5.62209 8.49975 5.84312 8.49975H8.80469C9.24675 8.49975 9.6051 8.12667 9.6051 7.66644V4.58312C9.6051 4.353 9.78418 4.16636 10.0054 4.16636H11.5262C15.5492 4.16636 18.8785 7.25636 19.445 11.281C19.4736 11.4836 19.3244 11.6664 19.1278 11.6664H15.5943C15.4164 11.6664 15.2614 11.5434 15.2111 11.3657C14.7414 9.70898 13.2696 8.49975 11.5262 8.49975H10.4055C9.96345 8.49975 9.6051 8.87283 9.6051 9.33307V15.6665C9.6051 16.1268 9.96345 16.4998 10.4057 16.4998V16.5Z" />
        </svg>
        <div><b>戴盟</b><b>机器人</b></div>
      </div>

      <section class="m-card">
        <h2>扫描或输入序列号</h2>
        <div class="m-sn-row" :class="{ invalid: sn.length > 0 && !snValid }">
          <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5v14M8 5v14M12 5v14M16 5v14M20 5v14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M2 8h2M2 12h2M2 16h2M20 8h2M20 12h2M20 16h2" stroke="currentColor" stroke-width="1.5"/></svg>
          <input v-model="sn" placeholder="请输入或扫码序列号" @keyup.enter="validate" />
          <button type="button" class="m-sn-btn" aria-label="扫描序列号" @click="scanTarget = 'main'; scanner?.open()">
            <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M8 12h8" stroke="currentColor" stroke-width="2"/></svg>
          </button>
          <button type="button" class="m-sn-confirm" :disabled="!sn.trim() || saving" @click="validate">查询</button>
        </div>
        <p class="m-input-hint" :class="{ ok: snValid, bad: sn.length > 0 && !snValid }">
          {{ sn.length === 0 ? '支持扫码枪、相机扫码或手动输入；空格/横杠会自动去除' : (snValid ? '格式正确，可执行查询' : `序列号应为 16 位字母或数字，当前 ${sn.length} 位`) }}
        </p>
        <div class="m-scan-btns">
          <button type="button" class="primary" @click="scanTarget = 'main'; scanner?.open()">
            <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M8 12h8" stroke="currentColor" stroke-width="2"/></svg>扫码
          </button>
          <button type="button" @click="scanTarget = 'main'; scanner?.open(true)">
            <svg class="m-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12.5" r="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 6l1.5-2h5L16 6" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>相册识别
          </button>
        </div>
        <p v-if="successMsg" class="m-ok">✓ {{ successMsg }}</p>
        <p v-if="errorMsg" class="m-fail">! 序列号校验未通过<br /><small>{{ errorMsg }}</small></p>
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
          <div><label>建档方式</label><b>{{ (current.history || []).some(h => h.kind === 'replace') ? '换标接续' : '扫码建档' }}</b></div>
          <div><label>建档时间</label><b>{{ shortTime(current.createdAt) }}</b></div>
        </div>
        <details class="m-history">
          <summary>过站记录（{{ (current.history || []).length }}）</summary>
          <p v-for="(h, i) in current.history" :key="i">{{ h.station }} · {{ h.result }} · {{ shortTime(h.createdAt) }}</p>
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
        <div class="m-flow-line">
          <span v-for="(step, index) in flow" :key="step.code" :class="{ current: step.code === stationCode, done: index < currentIndex }">
            {{ step.code }} {{ step.name }}
          </span>
        </div>
        <p class="m-repair">↳ {{ repair?.code || 'R100' }} {{ repair?.name || '维修站' }}</p>
      </section>
    </div>

    <div class="m-actions">
      <button class="m-btn pass" type="button" :disabled="!current || branch !== 'existing' || saving" @click="pass">✓ 通过</button>
      <button class="m-btn fail" type="button" :disabled="!current || branch !== 'existing' || saving" @click="ncrOpen = true">⚠ 不良</button>
    </div>

    <div v-if="replaceOpen" class="m-mask" @click.self="replaceOpen = false">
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

    <div v-if="ncrOpen" class="m-mask" @click.self="ncrOpen = false">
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

    <InAppScanner ref="scanner" @result="onScan" />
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
const normalizedSn = computed(() => String(sn.value || '').normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase())
const snValid = computed(() => /^[A-Z0-9]{16}$/.test(normalizedSn.value))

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
  const code = normalizedSn.value
  sn.value = code
  errorMsg.value = ''; successMsg.value = ''
  if (!code) return
  if (!snValid.value) {
    errorMsg.value = `序列号格式不正确：应为 16 位字母或数字，当前 ${code.length} 位。请去掉空格、横杠后重试。`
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
  } catch (e: any) { clearBranch(); setError(e, '序列号校验失败') }
  finally { saving.value = false }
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
  const code = String(payload.text || '').normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase()
  if (!code) return
  if (scanTarget.value === 'replace') {
    replaceNewSn.value = code
    return
  }
  if (code === 'PASS' || code.startsWith('PASS:')) {
    if (branch.value === 'existing') await pass()
    else errorMsg.value = '请先扫描序列号，再扫通过码'
    return
  }
  sn.value = code
  await validate()
}
onMounted(loadContext)
</script>

<style scoped>
.m-station { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding-bottom: 96px; }
.m-head { height: 58px; display: flex; align-items: center; justify-content: space-between; padding: 0 18px; background: #fff; border-bottom: 1px solid #ECEEF0; position: sticky; top: 0; z-index: 5; }
.m-head b { font-size: 16px; color: #242629; }
.m-back { border: 0; background: transparent; font-size: 28px; color: #242629; cursor: pointer; line-height: 1; }
.m-user { width: 30px; height: 30px; border: 0; border-radius: 50%; background: #E8EAED; color: #4A4E52; display: grid; place-items: center; font-weight: 700; font-size: 13px; cursor: pointer; }
.m-meta { font-size: 12px; color: #6B7076; padding: 12px 18px; line-height: 1.6; }
.m-body { padding: 0 18px; display: grid; gap: 14px; }
.m-brand { display: flex; align-items: center; gap: 8px; margin: 0 0 2px; }
.m-brand svg { width: 34px; height: 36px; }
.m-brand div { display: flex; flex-direction: column; line-height: 1.05; }
.m-brand b { font-size: 14px; font-weight: 800; color: #3A3D40; }
.m-card { background: #fff; border-radius: 14px; padding: 18px; box-shadow: 0 2px 10px rgba(20,24,31,.05); }
.m-card h2 { font-size: 16px; color: #242629; margin-bottom: 14px; }
.m-sn-row { display: flex; align-items: center; gap: 8px; border: 1px solid #E6E8EB; border-radius: 10px; padding: 5px 6px 5px 10px; background: #F8F9FA; }
.m-sn-row.invalid { border-color: #E61736; background: #FFF7F6; }
.m-icon { width: 20px; height: 20px; flex: none; }
.m-barcode { color: #D81E2E; }
.m-sn-row input { flex: 1; min-width: 0; border: 0; outline: none; font-size: 16px; background: transparent; font-family: Consolas, Menlo, monospace; }
.m-sn-confirm { border: 0; border-radius: 7px; background: #242629; color: #fff; padding: 0 12px; height: 36px; font-size: 13px; cursor: pointer; }
.m-sn-confirm:disabled { opacity: .45; cursor: not-allowed; }
.m-input-hint { margin-top: 7px; font-size: 11px; color: #8C9199; }
.m-input-hint.ok { color: #1A7A4C; }
.m-input-hint.bad { color: #E61736; }
.m-sn-btn { width: 40px; height: 38px; border: 0; border-radius: 7px; background: #D81E2E; color: #fff; font-size: 18px; cursor: pointer; }
.m-scan-btns { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.m-scan-btns button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 40px; border: 1px solid #E61736; border-radius: 9px; background: #fff; color: #D81E2E; font-size: 14px; font-weight: 600; cursor: pointer; }
.m-scan-btns button.primary { background: #E61736; border-color: #E61736; color: #fff; }
.m-ok { margin-top: 12px; padding: 10px; border-radius: 8px; background: #E8F4EE; color: #1A7A4C; font-size: 13px; }
.m-ok.silent { margin-top: 0; }
.m-fail { margin-top: 12px; padding: 10px 12px; border-radius: 8px; background: #FDECEA; color: #D81E2E; font-size: 14px; font-weight: 700; line-height: 1.6; }
.m-fail small { font-weight: 400; font-size: 12px; }
.m-notice { background: #FFF3E2; color: #C77700; border-radius: 8px; padding: 10px 12px; font-size: 13px; margin-bottom: 16px; }
.m-create label:not(.m-radio) { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 12px 0 6px; }
.m-create input, .m-create select, .m-create textarea { width: 100%; border: 1px solid #DCDFE3; border-radius: 8px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
.m-create textarea { min-height: 72px; }
.m-readonly { background: #F4F5F7; color: #6B7076; }
.m-hint { display: block; font-size: 11px; color: #9A9EA3; margin-top: 4px; }
.m-card-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.m-btn { height: 48px; border-radius: 10px; font-size: 15px; font-weight: 700; cursor: pointer; border: 0; }
.m-btn.primary { background: #D81E2E; color: #fff; }
.m-btn.cancel { background: #fff; border: 1px solid #DDE0E4; color: #4A4E52; }
.m-btn.full { width: 100%; }
.m-btn:disabled { opacity: .45; cursor: not-allowed; }
.m-current-title { display: flex; align-items: center; gap: 8px; }
.m-current-title i { width: 8px; height: 8px; border-radius: 50%; background: #D81E2E; }
.m-sn-value { font-size: 24px; font-weight: 700; color: #242629; margin: 8px 0 16px; word-break: break-all; }
.m-kv { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; padding-bottom: 14px; border-bottom: 1px solid #ECEEF0; }
.m-kv label { display: block; font-size: 12px; color: #9A9EA3; margin-bottom: 4px; }
.m-kv b { font-size: 13px; color: #242629; }
.m-tag { display: inline-block; padding: 2px 8px; border-radius: 10px; background: #FFF3E2; color: #C77700; font-size: 12px; }
.m-history { margin-top: 12px; }
.m-history summary { cursor: pointer; font-size: 13px; color: #6B7076; }
.m-history p { font-size: 12px; color: #8B8F94; padding: 6px 0; border-bottom: 1px solid #F3F4F6; }
.m-empty-sn { text-align: center; padding: 26px 0 18px; }
.m-empty-sn > span { display: inline-grid; place-items: center; width: 64px; height: 48px; border-radius: 8px; background: #E8EAED; color: #B7BBC0; font-weight: 700; }
.m-empty-sn p { margin-top: 12px; font-size: 14px; color: #6B7076; }
.m-empty-sn small { font-size: 12px; color: #9A9EA3; }
.m-flow-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.m-flow-line span { padding: 6px 8px; border-radius: 7px; background: #F4F5F7; color: #8B8F94; font-size: 11px; }
.m-flow-line span.current { background: #FDECEA; color: #D81E2E; font-weight: 700; }
.m-flow-line span.done { background: #E8F4EE; color: #1A7A4C; }
.m-repair { margin-top: 12px; font-size: 12px; color: #9A9EA3; text-align: right; }
.m-actions { position: fixed; left: 50%; transform: translateX(-50%); bottom: 0; width: min(430px, 100%); display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 12px 18px 20px; background: #fff; border-top: 1px solid #ECEEF0; }
.m-btn.pass { background: #D81E2E; color: #fff; }
.m-btn.fail { background: #fff; border: 1px solid #D81E2E; color: #D81E2E; }
.m-mask { position: fixed; inset: 0; background: rgba(20,24,31,.45); display: flex; align-items: flex-end; justify-content: center; z-index: 20; }
.m-sheet { width: min(430px, 100%); background: #fff; border-radius: 18px 18px 0 0; padding: 20px 18px 24px; max-height: 88vh; overflow: auto; }
.m-sheet-head { display: flex; align-items: center; justify-content: space-between; }
.m-sheet-head b { font-size: 18px; color: #242629; }
.m-sheet-head button { border: 0; background: transparent; color: #8B8F94; font-size: 17px; cursor: pointer; }
.m-sheet > label:not(.m-code):not(.m-radio) { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 14px 0 8px; }
.m-old-card { border: 1px solid #E8EAED; border-radius: 10px; padding: 12px; display: grid; gap: 4px; margin-top: 12px; }
.m-old-card b { font-size: 18px; color: #242629; }
.m-new-row { display: flex; gap: 8px; }
.m-new-row input { flex: 1; border: 1px solid #DCDFE3; border-radius: 8px; padding: 10px 12px; font-size: 14px; }
.m-new-row button { width: 44px; border: 0; border-radius: 8px; background: #D81E2E; color: #fff; font-size: 18px; cursor: pointer; }
.m-radio, .m-code { display: flex; align-items: center; gap: 10px; border: 1px solid #E3E5E8; border-radius: 9px; padding: 10px 12px; margin-bottom: 8px; font-size: 13px; color: #4A4E52; cursor: pointer; }
.m-radio.active, .m-code.active { border-color: #D81E2E; background: #FFF7F6; color: #D81E2E; }
.m-radio input, .m-code input { accent-color: #D81E2E; }
.m-code span { margin-left: auto; color: #D81E2E; font-weight: 700; }
.m-sheet textarea { width: 100%; min-height: 82px; border: 1px solid #DCDFE3; border-radius: 9px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
.m-counter { display: block; text-align: right; font-size: 11px; color: #9A9EA3; }
.m-sheet-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.m-sheet-sn { font-size: 13px; color: #6B7076; margin-top: 12px; }
.m-sheet-sn b { color: #242629; }
.m-sheet-sn span { margin-left: 8px; padding: 2px 7px; border-radius: 8px; background: #FDECEA; color: #D81E2E; font-size: 11px; }
</style>
