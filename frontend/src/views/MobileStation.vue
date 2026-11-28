<template>
  <div class="m-station">
    <header class="m-head">
      <button class="m-back" type="button" @click="router.push('/m/stations')">‹</button>
      <b>{{ stationLabel }}</b>
      <span class="m-user">◎</span>
    </header>
    <div class="m-meta">操作员 {{ operator || '—' }} · 工单 {{ wo?.wo_no || '—' }} · {{ wo?.product || '—' }}</div>

    <div class="m-body">
      <section class="m-card">
        <h2>扫描或输入 SN 后回车</h2>
        <div class="m-sn-row">
          <span class="m-barcode">▥</span>
          <input v-model="sn" placeholder="请输入或扫码 SN" @keyup.enter="validate" />
          <button type="button" class="m-sn-btn" @click="scanner?.open()">⌗</button>
        </div>
        <div class="m-scan-btns">
          <button type="button" @click="scanner?.open()">◉ 相机扫码</button>
          <button type="button" @click="scanner?.open()">▧ 照片识别</button>
        </div>
        <p v-if="successMsg" class="m-ok">✓ {{ successMsg }}</p>
        <p v-if="errorMsg" class="m-fail">! SN 校验未通过<br /><small>{{ errorMsg }}</small></p>
      </section>

      <section class="m-card">
        <h2 class="m-current-title"><i></i>当前 SN</h2>
        <template v-if="snStatus">
          <p class="m-sn-value">{{ snStatus.sn }}</p>
          <div class="m-kv">
            <div><label>状态</label><b class="m-tag">{{ stateLabel }}</b></div>
            <div><label>批次</label><b>{{ wo?.batch || '—' }}</b></div>
            <div><label>产品</label><b>{{ snStatus.productDetail?.name || wo?.product || '—' }}</b></div>
            <div><label>工单</label><b>{{ wo?.wo_no || '—' }}</b></div>
            <div><label>当前站</label><b>{{ stationLabel }}</b></div>
            <div><label>配比</label><b>{{ wo?.pack_qty || 6 }} / 箱</b></div>
          </div>
          <div class="m-progress-head">{{ doneCount }} / {{ flow.length }} 站</div>
          <div class="m-progress"><i :style="{ width: progress + '%' }"></i></div>
        </template>
        <div v-else class="m-empty-sn">
          <span>SN</span>
          <p>尚未扫描 SN</p>
          <small>{{ errorMsg ? '校验失败后已清空，请重新扫码或输入' : '扫码或输入 SN 后，将在此展示产品详情' }}</small>
        </div>
      </section>

      <section class="m-card">
        <h2>工序流程</h2>
        <div class="m-flow">
          <div v-for="(step, index) in steps" :key="step.code" class="m-step" :class="step.state">
            <span class="m-step-icon">{{ step.state === 'done' ? '✓' : (step.state === 'active' ? '◷' : '◴') }}</span>
            <b>{{ step.code }}</b>
            <small>{{ step.name }}</small>
            <small class="m-step-hint">{{ step.hint }}</small>
            <i v-if="index < steps.length - 1" class="m-line"></i>
          </div>
        </div>
      </section>
    </div>

    <div class="m-actions">
      <button class="m-btn pass" type="button" :disabled="!snStatus || submitting" @click="pass">✓ 通过</button>
      <button class="m-btn fail" type="button" :disabled="!snStatus || submitting" @click="ncrOpen = true">⚠ 不良</button>
    </div>

    <div v-if="ncrOpen" class="m-mask" @click.self="ncrOpen = false">
      <div class="m-sheet">
        <div class="m-sheet-head"><b>不良上报</b><button type="button" @click="ncrOpen = false">✕</button></div>
        <p class="m-sheet-sn">当前 SN <b>{{ snStatus?.sn || '—' }}</b> <span>不良</span></p>
        <label>不良代码</label>
        <p class="m-hint">来自本站 / 本产品不良代码库</p>
        <label v-for="code in failCodes" :key="code.code" class="m-code" :class="{ active: selectedCode === code.code }">
          <input v-model="selectedCode" type="radio" name="fail-code" :value="code.code" />
          {{ code.code }} {{ code.name }}
          <span v-if="selectedCode === code.code">✓</span>
        </label>
        <label>备注（选填）</label>
        <textarea v-model="remark" maxlength="200" placeholder="请填写不良现象说明"></textarea>
        <span class="m-counter">{{ remark.length }} / 200</span>
        <div class="m-sheet-actions">
          <button class="m-btn cancel" type="button" @click="ncrOpen = false">取消</button>
          <button class="m-btn submit" type="button" :disabled="!selectedCode || submitting" @click="submitNcr">提交不良</button>
        </div>
      </div>
    </div>

    <InAppScanner ref="scanner" @result="onScan" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getUser } from '../api'
import InAppScanner from '../components/InAppScanner.vue'

const route = useRoute()
const router = useRouter()
const user = getUser()
const stationCode = String(route.params.code || '')
const wo = ref<any>(null)
const flow = ref<any[]>([])
const operator = ref('')
const sn = ref('')
const snStatus = ref<any>(null)
const errorMsg = ref('')
const successMsg = ref('')
const submitting = ref(false)
const failCodes = ref<{ code: string; name: string }[]>([])
const ncrOpen = ref(false)
const selectedCode = ref('')
const remark = ref('')
const scanner = ref<any>(null)

const stationLabel = computed(() => {
  const hit = flow.value.find(item => String(item.id || item.code) === stationCode)
  return hit ? `${hit.name || hit.id} ${hit.code || ''}`.trim() : stationCode
})
const stateLabel = computed(() => {
  const map: Record<string, string> = { pending: '待过站', passed: '已通过', station_done: '已通过', failed: '不良', rework: '维修中' }
  return map[snStatus.value?.state] || '待过站'
})
const doneCount = computed(() => Math.max(0, flow.value.findIndex(item => String(item.id || item.code) === stationCode)))
const progress = computed(() => flow.value.length ? Math.round(doneCount.value / flow.value.length * 100) : 0)
const steps = computed(() => flow.value.map(item => {
  const code = String(item.id || item.code)
  const state = code === stationCode ? 'active' : (flow.value.findIndex(f => String(f.id || f.code) === code) < doneCount.value ? 'done' : 'pending')
  return { code: String(item.code || code), name: String(item.name || code), hint: state === 'done' ? '已通过' : (state === 'active' ? '当前' : '待过站'), state }
}))

onMounted(async () => {
  try {
    const ctx: any = await api.unifiedStationContext('/station')
    wo.value = ctx.wo || null
    operator.value = ctx.operator || user?.username || ''
    flow.value = (ctx.flow || []).map((item: any) => ({ ...item, id: String(item.id || item.code || '') }))
    await loadFailCodes()
  } catch (e: any) { errorMsg.value = e.message || '站点信息加载失败' }
})
async function loadFailCodes() {
  try {
    const rows: any[] = await api.defectCodes({
      productCode: String(wo.value?.productCode || ''),
      stationCode: stationCode,
    })
    failCodes.value = rows.filter(row => row.code && row.enabled !== false).map(row => ({ code: row.code, name: row.name || '' }))
  } catch { failCodes.value = [] }
}
function reset() { sn.value = ''; snStatus.value = null; errorMsg.value = ''; selectedCode.value = ''; remark.value = '' }
async function validate() {
  const code = sn.value.trim().toUpperCase()
  if (code.length < 16) { errorMsg.value = 'SN 应为 16 位大写字母或数字'; successMsg.value = ''; snStatus.value = null; return }
  submitting.value = true
  errorMsg.value = ''; successMsg.value = ''
  try {
    const match: any = await api.unifiedResolveSn(code, '/station')
    snStatus.value = match
    successMsg.value = 'SN 校验通过，人员 / 站点 / 工单 SN 池均匹配'
  } catch (e: any) {
    errorMsg.value = e.message || '该 SN 不在本站 SN 池 / 工单或站点顺序不匹配'
    snStatus.value = null; sn.value = ''
  } finally { submitting.value = false }
}
async function pass() {
  if (!snStatus.value) return
  submitting.value = true
  try {
    await api.unifiedStation({ sn: snStatus.value.sn, station: stationCode, result: 'pass', operator: operator.value }, '/station')
    successMsg.value = '通过，已流转下一站'; reset()
  } catch (e: any) { errorMsg.value = e.message || '过站失败' }
  finally { submitting.value = false }
}
async function submitNcr() {
  if (!snStatus.value || !selectedCode.value) return
  submitting.value = true
  try {
    await api.unifiedStation({ sn: snStatus.value.sn, station: stationCode, result: 'fail', fail_code: selectedCode.value, remark: remark.value, operator: operator.value }, '/station')
    ncrOpen.value = false; successMsg.value = '不良已上报，转入维修站'; reset()
  } catch (e: any) { errorMsg.value = e.message || '不良上报失败' }
  finally { submitting.value = false }
}
async function onScan(payload: { text: string }) {
  const code = (payload.text || '').trim()
  if (!code) return
  if (code.toUpperCase() === 'PASS' || code.toUpperCase().startsWith('PASS:')) {
    if (snStatus.value) await pass()
    else errorMsg.value = '请先扫描 SN 再扫 PASS 码'
    return
  }
  sn.value = code
  await validate()
}
</script>

<style scoped>
.m-station { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding-bottom: 96px; }
.m-head { height: 58px; display: flex; align-items: center; justify-content: space-between; padding: 0 18px; background: #fff; border-bottom: 1px solid #ECEEF0; position: sticky; top: 0; z-index: 5; }
.m-head b { font-size: 16px; color: #242629; }
.m-back { border: 0; background: transparent; font-size: 28px; color: #242629; cursor: pointer; line-height: 1; }
.m-user { font-size: 18px; color: #6B7076; }
.m-meta { font-size: 12px; color: #6B7076; padding: 12px 18px; line-height: 1.6; }
.m-body { padding: 0 18px; display: grid; gap: 14px; }
.m-card { background: #fff; border-radius: 14px; padding: 18px; box-shadow: 0 2px 10px rgba(20,24,31,.05); }
.m-card h2 { font-size: 16px; color: #242629; margin-bottom: 14px; }
.m-current-title { display: flex; align-items: center; gap: 8px; }
.m-current-title i { width: 8px; height: 8px; border-radius: 50%; background: #D81E2E; }
.m-sn-row { display: flex; align-items: center; gap: 8px; border: 1px solid #DCDFE3; border-radius: 9px; padding: 5px 6px 5px 12px; }
.m-barcode { color: #D81E2E; font-size: 18px; }
.m-sn-row input { flex: 1; min-width: 0; border: 0; outline: none; font-size: 15px; }
.m-sn-btn { width: 40px; height: 38px; border: 0; border-radius: 7px; background: #D81E2E; color: #fff; font-size: 18px; cursor: pointer; }
.m-scan-btns { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.m-scan-btns button { height: 38px; border: 1px solid #DDE0E4; border-radius: 8px; background: #fff; color: #4A4E52; font-size: 13px; cursor: pointer; }
.m-ok { margin-top: 12px; padding: 10px; border-radius: 8px; background: #E8F4EE; color: #1A7A4C; font-size: 13px; }
.m-fail { margin-top: 12px; padding: 10px 12px; border-radius: 8px; background: #FDECEA; color: #D81E2E; font-size: 14px; font-weight: 700; line-height: 1.6; }
.m-fail small { font-weight: 400; font-size: 12px; }
.m-sn-value { font-size: 25px; font-weight: 700; color: #242629; margin: 10px 0 16px; word-break: break-all; }
.m-kv { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; padding-bottom: 14px; border-bottom: 1px solid #ECEEF0; }
.m-kv label { display: block; font-size: 12px; color: #9A9EA3; margin-bottom: 4px; }
.m-kv b { font-size: 14px; color: #242629; }
.m-tag { display: inline-block; padding: 2px 8px; border-radius: 10px; background: #FFF3E2; color: #C77700; font-size: 12px; }
.m-progress-head { text-align: right; font-size: 12px; color: #8B8F94; margin: 14px 0 6px; }
.m-progress { height: 7px; border-radius: 999px; background: #ECEEF1; overflow: hidden; }
.m-progress i { display: block; height: 100%; background: #D81E2E; border-radius: 999px; }
.m-empty-sn { text-align: center; padding: 26px 0 18px; }
.m-empty-sn > span { display: inline-grid; place-items: center; width: 64px; height: 48px; border-radius: 8px; background: #E8EAED; color: #B7BBC0; font-weight: 700; }
.m-empty-sn p { margin-top: 12px; font-size: 14px; color: #6B7076; }
.m-empty-sn small { font-size: 12px; color: #9A9EA3; }
.m-flow { display: grid; gap: 2px; }
.m-step { display: grid; grid-template-columns: 28px 1fr auto; grid-template-rows: auto auto; column-gap: 8px; align-items: center; padding: 8px 0; position: relative; }
.m-step-icon { grid-row: 1 / 3; width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; background: #E8EAED; color: #8B8F94; font-size: 13px; }
.m-step.done .m-step-icon { background: #E8F4EE; color: #1A7A4C; }
.m-step.active .m-step-icon { background: #FFF3E2; color: #C77700; }
.m-step b { font-size: 14px; color: #242629; }
.m-step small { font-size: 13px; color: #4A4E52; }
.m-step .m-step-hint { grid-column: 3; grid-row: 1 / 3; font-size: 11px; color: #9A9EA3; }
.m-step.done .m-step-hint { color: #1A7A4C; }
.m-step.active .m-step-hint { color: #C77700; }
.m-line { position: absolute; left: 13px; top: 38px; bottom: -8px; border-left: 1px dashed #DDE0E4; }
.m-actions { position: fixed; left: 50%; transform: translateX(-50%); bottom: 0; width: min(430px, 100%); display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 12px 18px 20px; background: #fff; border-top: 1px solid #ECEEF0; }
.m-btn { height: 48px; border-radius: 10px; font-size: 16px; font-weight: 700; cursor: pointer; border: 0; }
.m-btn.pass { background: #D81E2E; color: #fff; }
.m-btn.fail { background: #fff; color: #D81E2E; border: 1px solid #D81E2E; }
.m-btn:disabled { opacity: .45; cursor: not-allowed; }
.m-mask { position: fixed; inset: 0; background: rgba(20,24,31,.45); display: flex; align-items: flex-end; justify-content: center; z-index: 20; }
.m-sheet { width: min(430px, 100%); background: #fff; border-radius: 18px 18px 0 0; padding: 20px 18px 22px; max-height: 88vh; overflow: auto; }
.m-sheet-head { display: flex; align-items: center; justify-content: space-between; }
.m-sheet-head b { font-size: 18px; color: #242629; }
.m-sheet-head button { border: 0; background: transparent; color: #8B8F94; font-size: 18px; cursor: pointer; }
.m-sheet-sn { font-size: 13px; color: #6B7076; margin: 12px 0 18px; }
.m-sheet-sn b { color: #242629; }
.m-sheet-sn span { margin-left: 8px; padding: 2px 7px; border-radius: 8px; background: #FDECEA; color: #D81E2E; font-size: 11px; }
.m-sheet > label:not(.m-code) { display: block; font-size: 14px; color: #33373A; font-weight: 600; margin: 14px 0 8px; }
.m-hint { font-size: 12px; color: #9A9EA3; margin-top: -4px; }
.m-code { display: flex; align-items: center; gap: 10px; border: 1px solid #E3E5E8; border-radius: 9px; padding: 11px 12px; margin-bottom: 8px; font-size: 14px; color: #4A4E52; cursor: pointer; }
.m-code.active { border-color: #D81E2E; background: #FDECEA; color: #D81E2E; }
.m-code input { accent-color: #D81E2E; }
.m-code span { margin-left: auto; color: #D81E2E; font-weight: 700; }
.m-sheet textarea { width: 100%; min-height: 92px; border: 1px solid #DCDFE3; border-radius: 9px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
.m-counter { display: block; text-align: right; font-size: 11px; color: #9A9EA3; margin-top: 4px; }
.m-sheet-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 18px; }
.m-btn.cancel { background: #fff; border: 1px solid #DDE0E4; color: #4A4E52; }
.m-btn.submit { background: #D81E2E; color: #fff; }
</style>
