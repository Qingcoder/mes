<template>
  <div class="ncr-page">
    <div class="ncr-stats">
      <div v-for="card in statCards" :key="card.key" class="stat-card">
        <span>{{ card.label }}</span>
        <strong :class="card.tone">{{ stats[card.key] || 0 }}</strong>
      </div>
    </div>

    <div class="ncr-grid">
      <section class="card ncr-list">
        <h2>不良处置单列表</h2>
        <div class="ncr-filters">
          <select v-model="statusFilter" @change="load">
            <option value="all">全部状态</option>
            <option value="open">待评审</option>
            <option value="rework">返修中</option>
            <option value="scrap">已报废</option>
            <option value="closed">已闭环</option>
          </select>
          <div class="ncr-search">
            <input v-model="keyword" placeholder="搜单号 / 序列号 / 工单编号" @keyup.enter="load" />
            <button type="button" aria-label="搜索" @click="load">⌕</button>
          </div>
          <button class="btn" type="button" @click="exportCsv">导出</button>
        </div>

        <div class="table-scroll">
          <table class="ncr-table">
            <thead>
              <tr><th>处置单号</th><th>序列号</th><th>工单</th><th>站点</th><th>不良码</th><th>状态</th><th>登记人</th><th>时间</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.id" :class="{ active: current?.id === row.id }" @click="select(row)">
                <td class="mono">{{ row.ncr_no }}</td>
                <td class="mono">{{ row.sn }}</td>
                <td class="mono">{{ row.wo_no || '—' }}</td>
                <td>{{ row.station || '—' }}</td>
                <td>{{ row.fail_code || '—' }}</td>
                <td><span :class="['ncr-tag', statusClass(row.status)]">{{ statusLabel(row.status) }}</span></td>
                <td>{{ row.operator || '—' }}</td>
                <td>{{ shortTime(row.created_at) }}</td>
                <td><button class="link" type="button" @click.stop="select(row)">{{ canDisposeRow(row) ? '处置' : '查看' }}</button></td>
              </tr>
              <tr v-if="!rows.length"><td colspan="9" class="empty-row">暂无不良处置单</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="card ncr-detail">
        <div class="detail-head">
          <h2>处置详情 · {{ current?.ncr_no || '请选择处置单' }}</h2>
          <button v-if="!current" class="btn primary sm" type="button" @click="createOpen = true">新建处置单</button>
        </div>

        <template v-if="current">
          <div class="detail-grid">
            <div><label>序列号</label><b class="mono">{{ current.sn }}</b></div>
            <div><label>工单</label><b>{{ current.wo_no || '—' }}</b></div>
            <div><label>站点</label><b>{{ current.station || '—' }}</b></div>
            <div><label>不良码</label><b>{{ current.fail_code || '—' }}</b></div>
            <div><label>登记人</label><b>{{ current.operator || '—' }}</b></div>
            <div><label>登记时间</label><b>{{ formatTime(current.created_at) }}</b></div>
            <div><label>评审人</label><b>{{ current.reviewer || '待分配' }}</b></div>
          </div>

          <div class="detail-section">
            <label>不良备注</label>
            <p class="note">{{ current.note || '暂无不良备注' }}</p>
          </div>

          <div class="flow-wrap">
            <div class="flow-track">
              <i v-for="step in flowSteps" :key="step.key" :class="{ done: step.done, active: step.active }"></i>
            </div>
            <div class="flow-labels">
              <span v-for="step in flowSteps" :key="step.key" :class="{ active: step.active, done: step.done }">{{ step.label }}</span>
            </div>
          </div>

          <div v-if="canDispose" class="detail-section">
            <label>处置方式</label>
            <div class="dispositions">
              <label v-for="opt in dispositions" :key="opt.value" :class="{ active: disposition === opt.value }">
                <input v-model="disposition" type="radio" name="disposition" :value="opt.value" />
                {{ opt.label }}
              </label>
            </div>
          </div>

          <div class="detail-section">
            <label>处置意见 / 详细备注</label>
            <textarea v-model="disposeNote" maxlength="200" placeholder="请填写详细处置意见（选填）"></textarea>
          </div>

          <div class="detail-actions">
            <button class="btn" type="button" :disabled="saving" @click="saveDraft">保存草稿</button>
            <button class="btn primary" type="button" :disabled="!canDispose || !disposition || saving" @click="submitDispose">
              {{ saving ? '提交中…' : '提交处置' }}
            </button>
          </div>
        </template>
        <div v-else class="empty-detail">选择左侧处置单查看详情，或新建处置单</div>

        <div v-if="msg" :class="['msg', msgOk ? 'ok' : 'err']" class="ncr-msg">{{ msg }}</div>
      </section>
    </div>

    <div v-if="createOpen" class="modal-mask" @click.self="createOpen = false">
      <div class="modal" role="dialog" aria-modal="true">
        <h3>新建不良处置单</h3>
        <p class="sub">根据已判定不良的序列号创建处置单，系统自动带出工单、站点与不良码。</p>
        <div class="field">
          <label>序列号</label>
          <div class="ncr-sn-row">
            <input v-model="createSn" class="mono" placeholder="16 位序列号" />
            <button class="btn" type="button" @click="createSn = 'DAP' + String(Date.now()).slice(-13)">生成</button>
          </div>
        </div>
        <div class="field"><label>不良备注</label><textarea v-model="createNote" maxlength="200" placeholder="选填"></textarea></div>
        <div class="modal-foot">
          <button class="btn" type="button" @click="createOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="!createSn.trim() || saving" @click="createNcr">确认创建</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'

type Row = {
  id: number
  ncr_no: string
  sn: string
  wo_no?: string
  station?: string
  fail_code?: string
  status: string
  disposition?: string
  note?: string
  operator?: string
  reviewer?: string
  created_at?: string
}

const statCards = [
  { key: 'open', label: '待评审', tone: 'amber' },
  { key: 'rework', label: '返修中', tone: 'red' },
  { key: 'scrap', label: '已报废', tone: 'muted' },
  { key: 'closed', label: '已闭环', tone: 'green' },
]
const dispositions = [
  { value: 'rework', label: '返修（回当前站点）' },
  { value: 'scrap', label: '报废' },
  { value: 'concession', label: '让步放行' },
]
const statusMap: Record<string, string> = { open: '待评审', rework: '返修中', scrap: '已报废', closed: '已闭环' }

const rows = ref<Row[]>([])
const stats = ref<Record<string, number>>({ open: 0, rework: 0, scrap: 0, closed: 0 })
const statusFilter = ref('all')
const keyword = ref('')
const current = ref<Row | null>(null)
const disposition = ref('')
const disposeNote = ref('')
const saving = ref(false)
const msg = ref('')
const msgOk = ref(true)
const createOpen = ref(false)
const createSn = ref('')
const createNote = ref('')

const canDispose = computed(() => !!current.value && ['open', 'rework'].includes(current.value.status))
const flowSteps = computed(() => {
  const status = current.value?.status || ''
  const reviewDone = status !== 'open'
  const actionDone = ['rework', 'scrap', 'closed'].includes(status)
  return [
    { key: 'register', label: '登记', done: true, active: false },
    { key: 'review', label: '评审', done: reviewDone, active: status === 'open' },
    { key: 'action', label: '返修 / 报废 / 让步', done: actionDone, active: status === 'rework' || status === 'scrap' },
    { key: 'close', label: '闭环', done: status === 'closed', active: status === 'closed' },
  ]
})

function statusLabel(status: string) { return statusMap[status] || status }
function statusClass(status: string) { return `ncr-${status}` }
function canDisposeRow(row: Row) { return ['open', 'rework'].includes(row.status) }
function formatTime(value?: string) {
  if (!value) return '—'
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}
function shortTime(value?: string) {
  if (!value) return '—'
  return value.slice(5, 16).replace('T', ' ')
}
function notify(text: string, ok = true) { msg.value = text; msgOk.value = ok }

async function load() {
  try {
    rows.value = await api.ncrList({ status: statusFilter.value === 'all' ? '' : statusFilter.value, keyword: keyword.value })
    stats.value = await api.ncrStats()
    if (current.value) {
      const hit = rows.value.find(row => row.id === current.value!.id)
      if (hit) select(hit)
    } else if (rows.value.length) {
      select(rows.value[0])
    }
  } catch (e: any) { notify(e.message || '加载不良处置单失败', false) }
}
function select(row: Row) {
  current.value = row
  disposition.value = row.disposition || ''
  disposeNote.value = row.note || ''
  msg.value = ''
}
async function saveDraft() {
  if (!current.value) return
  saving.value = true
  try {
    await api.ncrNote(current.value.id, disposeNote.value)
    notify('草稿已保存')
    await load()
  } catch (e: any) { notify(e.message || '保存失败', false) }
  finally { saving.value = false }
}
async function submitDispose() {
  if (!current.value || !disposition.value) return
  saving.value = true
  try {
    const updated: Row = await api.ncrDispose(current.value.id, { disposition: disposition.value, note: disposeNote.value })
    notify('处置已提交')
    await load()
    current.value = updated
  } catch (e: any) { notify(e.message || '提交失败', false) }
  finally { saving.value = false }
}
async function createNcr() {
  saving.value = true
  try {
    const row: Row = await api.ncrCreate({ sn: createSn.value.trim().toUpperCase(), note: createNote.value })
    createOpen.value = false
    createSn.value = ''; createNote.value = ''
    notify('处置单已创建')
    await load()
    current.value = row
    select(row)
  } catch (e: any) { notify(e.message || '创建失败', false) }
  finally { saving.value = false }
}
function exportCsv() {
  const head = ['处置单号', '序列号', '工单', '站点', '不良码', '状态', '登记人', '时间']
  const lines = rows.value.map(r => [r.ncr_no, r.sn, r.wo_no || '', r.station || '', r.fail_code || '', statusLabel(r.status), r.operator || '', formatTime(r.created_at)])
  const csv = '\uFEFF' + [head, ...lines].map(cols => cols.map(c => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url; a.download = 'ncr_list.csv'; a.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<style scoped>
.ncr-page { display: grid; gap: 16px; }
.ncr-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.stat-card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 18px 20px; }
.stat-card span { display: block; font-size: 13px; color: var(--muted); margin-bottom: 8px; }
.stat-card strong { font-size: 28px; line-height: 1; }
.stat-card strong.amber { color: #C77700; }
.stat-card strong.red { color: var(--red); }
.stat-card strong.muted { color: #8B8F94; }
.stat-card strong.green { color: #1A7A4C; }

.ncr-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(320px, .9fr); gap: 16px; align-items: start; }
.ncr-filters { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.ncr-filters select { width: 130px; }
.ncr-search { display: flex; flex: 1; min-width: 0; }
.ncr-search input { border-radius: 6px 0 0 6px; }
.ncr-search button { width: 38px; border: 1px solid #D8DCE0; border-left: 0; border-radius: 0 6px 6px 0; background: #fff; color: var(--muted); cursor: pointer; font-size: 18px; }
.ncr-table th { background: #F7F8FA; color: #6B7076; border-bottom: 1px solid #E8EAED; font-weight: 600; font-size: 12px; }
.ncr-table th, .ncr-table td { white-space: nowrap; padding: 8px; font-size: 12px; }
.ncr-table tr { cursor: pointer; }
.ncr-table tr.active td { background: #FDECEA; }
.empty-row { text-align: center; color: var(--muted); padding: 24px 0 !important; }
.ncr-tag { display: inline-block; border-radius: 999px; padding: 3px 9px; font-size: 12px; font-weight: 600; }
.ncr-tag.ncr-open { background: #FFF3E2; color: #C77700; }
.ncr-tag.ncr-rework { background: #FDECEA; color: var(--red); }
.ncr-tag.ncr-scrap { background: #F0F2F5; color: #6B7076; }
.ncr-tag.ncr-closed { background: #E8F4EE; color: #1A7A4C; }

.detail-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.detail-head h2 { font-size: 16px; margin-bottom: 14px; }
.btn.sm { padding: 5px 10px; font-size: 12px; }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 16px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
.detail-grid label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.detail-grid b { font-size: 13px; color: var(--ink); font-weight: 600; }
.detail-section { margin-top: 14px; }
.detail-section > label { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin-bottom: 8px; }
.note { background: #F7F8FA; border-radius: 6px; padding: 10px 12px; font-size: 13px; color: #555A60; line-height: 1.6; }
.flow-wrap { margin: 18px 0; }
.flow-track { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
.flow-track i { height: 6px; border-radius: 999px; background: #E6E8EB; position: relative; }
.flow-track i.done { background: #1A7A4C; }
.flow-track i.active { background: #C77700; }
.flow-labels { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-top: 8px; }
.flow-labels span { font-size: 11px; color: #9A9EA3; text-align: center; }
.flow-labels span.done { color: #1A7A4C; }
.flow-labels span.active { color: #C77700; font-weight: 700; }
.dispositions { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.dispositions label { display: flex; align-items: center; gap: 6px; border: 1px solid #E3E5E8; border-radius: 6px; padding: 8px 9px; font-size: 12px; color: #555A60; cursor: pointer; }
.dispositions label.active { border-color: var(--red); background: #FDECEA; color: var(--red); }
.dispositions input { width: 14px; height: 14px; accent-color: var(--red); }
.detail-section textarea { min-height: 76px; }
.detail-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 16px; }
.detail-actions .btn.primary, .detail-head .btn.primary, .modal .btn.primary { background: var(--red); border-color: var(--red); }
.empty-detail { padding: 40px 0; text-align: center; color: var(--muted); font-size: 13px; }
.ncr-msg { margin-top: 12px; }
.modal { max-width: 460px; }
.ncr-sn-row { display: flex; gap: 8px; }
.ncr-sn-row input { flex: 1; min-width: 0; }
@media (max-width: 900px) { .ncr-grid { grid-template-columns: 1fr; } }
@media (max-width: 768px) {
  .ncr-stats { grid-template-columns: repeat(2, 1fr); }
  .detail-grid, .dispositions { grid-template-columns: 1fr; }
}
</style>
