<template>
  <div class="batch-page">
    <div class="batch-grid">
      <section class="card">
        <h2>建档条件</h2>
        <label>产品型号</label>
        <select v-model="productCode">
          <option value="">请选择产品型号</option>
          <option v-for="p in products" :key="p.code" :value="p.code">{{ p.code }} · {{ p.name }}</option>
        </select>
        <label>批次</label>
        <input v-model="batch" placeholder="第一批" />
        <label>建档方式</label>
        <input value="批量导入" readonly class="readonly" />
        <p class="hint">无工单建档，建成可过站在制件，初始站点 OP10 夹爪测试。</p>
      </section>

      <section class="card">
        <h2>录入序列号清单</h2>
        <p class="sub">每行一个，支持逗号 / 空格 / 换行分隔；重复与无效格式将在预览中标出</p>
        <textarea v-model="snText" rows="10" placeholder="DAP93226AS000019D&#10;DAP93226AS000027K"></textarea>
        <div class="toolbar">
          <button class="btn" type="button" @click="downloadTemplate">下载导入模板</button>
          <button class="btn" type="button" @click="generateSamples">生成示例序列号</button>
          <label class="btn file-btn">选择表格文件<input type="file" accept=".csv,.txt,.xlsx,.xls" @change="onFile" /></label>
          <button class="btn primary" type="button" @click="parse">解析校验</button>
        </div>
        <p class="summary">共解析 <b>{{ rows.length }}</b> 条 · 有效 <b class="ok">{{ validCount }}</b> 条 · 问题 <b class="bad">{{ problemCount }}</b> 条</p>
      </section>
    </div>

    <section class="card">
      <h2>解析预览与已建档列表</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>序列号</th><th>产品型号</th><th>批次</th><th>校验结果</th><th>建档方式</th><th>建档时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(row, index) in rows" :key="row.sn + index">
              <td class="mono">{{ row.sn }}</td>
              <td>{{ row.status === '型号待确认' ? '待确认' : productLabel }}</td>
              <td>{{ batch || '未分批' }}</td>
              <td><span class="tag" :class="row.status === '有效' ? 'passed' : 'failed'">{{ row.status }}</span></td>
              <td>{{ row.created ? '导入' : '—' }}</td>
              <td>{{ row.created || '—' }}</td>
              <td><button v-if="row.status === '有效' && !row.created" class="link" type="button" @click="removeRow(index)">移除</button><span v-else class="mini">—</span></td>
            </tr>
            <tr v-if="!rows.length"><td colspan="7" class="empty">请先录入序列号并解析校验</td></tr>
          </tbody>
        </table>
      </div>
      <div class="foot">
        <button class="btn" type="button" @click="exportProblems">导出问题清单</button>
        <button class="btn primary" type="button" :disabled="!canConfirm" @click="confirmBatch">确认批量建档</button>
      </div>
      <p v-if="msg" class="msg" :class="ok ? 'ok' : 'err'">{{ msg }}</p>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as XLSX from 'xlsx'
import { api } from '../api'

type Row = { sn: string; status: string; created?: string }

const products = ref<{ code: string; name: string }[]>([])
const fullProducts = ref<any[]>([])
const productCode = ref('')
const batch = ref('第一批')
const snText = ref('')
const rows = ref<Row[]>([])
const msg = ref('')
const ok = ref(true)
const validCount = computed(() => rows.value.filter(row => row.status === '有效').length)
const problemCount = computed(() => rows.value.length - validCount.value)
const productLabel = computed(() => products.value.find(p => p.code === productCode.value)?.name || productCode.value || '—')
const canConfirm = computed(() => !!productCode.value && validCount.value > 0)

onMounted(async () => {
  try {
    const list: any[] = await api.productProfiles()
    fullProducts.value = list.filter(p => p.code)
    products.value = fullProducts.value.map(p => ({ code: p.code, name: p.name || p.code }))
    if (products.value.length) productCode.value = products.value[0].code
  } catch { msg.value = '产品型号加载失败'; ok.value = false }
})

function normalizeList(text: string) {
  return text.split(/[\s,，;；]+/).map(item => item.trim().toUpperCase()).filter(Boolean)
}
function parse() {
  msg.value = ''
  const seen = new Set<string>()
  rows.value = normalizeList(snText.value).map(sn => {
    if (!/^[A-Z0-9]{16}$/.test(sn)) return { sn, status: '无效格式' }
    if (seen.has(sn)) return { sn, status: '清单内重复' }
    seen.add(sn)
    return { sn, status: '有效' }
  })
}
async function onFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  const name = file.name.toLowerCase()
  if (name.endsWith('.xlsx') || name.endsWith('.xls')) {
    try {
      const buffer = await file.arrayBuffer()
      const book = XLSX.read(buffer, { type: 'array' })
      const sheet = book.Sheets[book.SheetNames[0]]
      const json = XLSX.utils.sheet_to_json<any[]>(sheet, { header: 1 })
      snText.value = json.map(row => String(row?.[0] || '')).filter(Boolean).join('\n')
    } catch { msg.value = '表格解析失败，请检查文件'; ok.value = false }
  } else {
    snText.value = await file.text()
  }
  parse()
  ;(event.target as HTMLInputElement).value = ''
}
function downloadText(content: string, filename: string) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url)
}
function generateSamples() {
  const product = fullProducts.value.find(p => p.code === productCode.value)
  const prefix = String(product?.snRule?.leftPrefix || product?.code || 'DAP').toUpperCase().slice(0, 4)
  const rest = Math.max(4, 16 - prefix.length)
  const now = Date.now()
  snText.value = Array.from({ length: 8 }, (_, i) => {
    const tail = String((now + i) % Math.pow(10, rest)).padStart(rest, '0')
    return (prefix + tail).slice(0, 16).toUpperCase()
  }).join('\n')
  parse()
}
function downloadTemplate() { downloadText('\uFEFF序列号\nDAP93226AS000019D\n', '序列号批量建档模板.csv') }
function exportProblems() {
  const problems = rows.value.filter(row => row.status !== '有效')
  downloadText('\uFEFF序列号,问题\n' + problems.map(row => `${row.sn},${row.status}`).join('\n'), '问题清单.csv')
}
function removeRow(index: number) { rows.value.splice(index, 1); snText.value = rows.value.map(row => row.sn).join('\n') }
async function confirmBatch() {
  if (!canConfirm.value) return
  msg.value = ''
  try {
    const result: any = await api.firstStationBatchCreate({
      productCode: productCode.value,
      batch: batch.value,
      sns: rows.value.filter(row => row.status === '有效').map(row => row.sn),
    })
    const createdMap = new Map((result.rows || []).map((row: any) => [row.sn, row]))
    rows.value = rows.value.map(row => createdMap.has(row.sn)
      ? { ...row, status: String(createdMap.get(row.sn).status), created: new Date().toLocaleString('zh-CN', { hour12: false }) }
      : row)
    ok.value = true; msg.value = `已建档 ${result.created || 0} 条`
  } catch (e: any) { ok.value = false; msg.value = e.message || '批量建档失败' }
}
</script>

<style scoped>
.batch-page { display: grid; gap: 16px; }
.batch-grid { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 16px; align-items: start; }
.card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 20px; }
.card h2 { font-size: 16px; margin-bottom: 14px; }
label { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 12px 0 6px; }
input, select, textarea { width: 100%; border: 1px solid #DCDFE3; border-radius: 8px; padding: 10px 12px; font-size: 14px; font-family: inherit; }
textarea { resize: vertical; }
.readonly { background: #F4F5F7; color: #6B7076; }
.sub, .hint { font-size: 12px; color: #8B8F94; line-height: 1.6; margin-bottom: 12px; }
.toolbar { display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap; }
.btn { border: 1px solid #D8DCE0; background: #fff; color: #4A4E52; border-radius: 8px; padding: 9px 14px; cursor: pointer; font-family: inherit; }
.btn.primary { background: var(--red); border-color: var(--red); color: #fff; }
.file-btn { position: relative; overflow: hidden; display: inline-flex; align-items: center; }
.file-btn input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.summary { margin-top: 12px; font-size: 12px; color: #6B7076; }
.summary .ok { color: #1A7A4C; }
.summary .bad { color: var(--red); }
.wo-table, table { width: 100%; border-collapse: collapse; }
th { background: #F7F8FA; color: #6B7076; font-size: 12px; border-bottom: 1px solid #E8EAED; padding: 9px 10px; text-align: left; }
td { padding: 10px; border-bottom: 1px solid #F0F1F3; font-size: 13px; }
.tag { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; }
.tag.passed { background: #E8F4EE; color: #1A7A4C; }
.tag.failed { background: #FDECEA; color: var(--red); }
.foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 16px; }
.link { border: 0; background: transparent; color: var(--red); cursor: pointer; }
.msg { margin-top: 12px; padding: 10px 12px; border-radius: 6px; font-size: 13px; }
.msg.ok { background: #E8F4EE; color: #1A7A4C; }
.msg.err { background: #FDECEA; color: var(--red); }
@media (max-width: 900px) { .batch-grid { grid-template-columns: 1fr; } }
</style>
