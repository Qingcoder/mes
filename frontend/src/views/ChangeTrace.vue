<template>
  <div class="trace-page">
    <div class="trace-head">
      <div>
        <h2>变更追溯 · 版本历史</h2>
        <p class="sub">数据追溯 / 变更历史 · 按对象查询配置变更并对比版本</p>
      </div>
      <div class="row">
        <router-link class="btn" to="/query">返回数据追溯</router-link>
        <button class="btn" type="button" @click="exportCsv">导出对比</button>
      </div>
    </div>

    <div class="filter-bar">
      <select v-model="filters.action" @change="load"><option value="">全部动作</option><option v-for="a in actionOptions" :key="a.value" :value="a.value">{{ a.label }}</option></select>
      <input v-model="filters.target" placeholder="对象编码 / 名称" @keyup.enter="load" />
      <input v-model="filters.operator" placeholder="操作人" @keyup.enter="load" />
      <select v-model.number="filters.days" @change="load"><option :value="7">近 7 天</option><option :value="30">近 30 天</option><option :value="90">近 90 天</option><option :value="365">近一年</option></select>
      <button class="btn" type="button" @click="reset">重置</button>
      <button class="btn primary" type="button" @click="load">查询</button>
    </div>

    <div v-if="error" class="msg err">{{ error }}</div>

    <div class="trace-grid">
      <section class="card timeline">
        <div class="panel-head"><b>变更版本时间线</b><span class="mini">共 {{ rows.length }} 条，按时间倒序</span></div>
        <button v-for="row in rows" :key="row.id" type="button" class="timeline-row" :class="{ active: current?.id === row.id }" @click="current = row">
          <span class="action-tag" :class="actionClass(row.action)">{{ row.actionLabel }}</span>
          <span class="timeline-main">
            <b>{{ row.target || '—' }}</b>
            <small>{{ row.operator }} · {{ fmt(row.ts) }}</small>
            <em>{{ row.detail }}</em>
          </span>
          <span v-if="row.version" class="version-chip">V{{ row.version }}</span>
        </button>
        <div v-if="!rows.length" class="empty">暂无变更记录</div>
      </section>

      <section class="card compare">
        <div class="panel-head">
          <b>{{ current?.target || '请选择变更记录' }}</b>
          <span v-if="current" class="mini">{{ current.actionLabel }} · {{ current.operator }} · {{ fmt(current.ts) }}</span>
        </div>
        <template v-if="current">
          <div class="version-bar">
            <span>版本对比</span>
            <span class="v-chip old">V{{ previousVersion }}</span>
            <span class="arrow">→</span>
            <span class="v-chip new">V{{ current.version || '当前' }}</span>
          </div>
          <div class="legend"><span class="add">新增</span><span class="del">删除</span><span class="mod">修改</span><span class="same">无变化</span></div>
          <h4>变更摘要</h4>
          <p class="detail-box">{{ current.detail || '无摘要' }}</p>
          <h4>字段明细</h4>
          <div v-if="diffRows.length" class="table-scroll">
            <table><thead><tr><th>字段</th><th>旧值</th><th>新值</th></tr></thead>
              <tbody><tr v-for="d in diffRows" :key="d.field"><td>{{ d.field }}</td><td :class="d.tone">{{ d.old }}</td><td :class="d.tone">{{ d.new }}</td></tr></tbody>
            </table>
          </div>
          <p v-else class="mini">该记录未包含字段级前后快照。</p>
          <div class="compare-foot">
            <button class="btn" type="button" @click="exportCsv">导出本次对比</button>
            <button class="btn danger" type="button" @click="rollback">回滚到此版本</button>
          </div>
        </template>
        <div v-else class="empty">点击左侧记录查看版本对比</div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'

const filters = ref<any>({ action: '', target: '', operator: '', days: 30 })
const rows = ref<any[]>([])
const current = ref<any>(null)
const error = ref('')
const actionOptions = [
  { value: 'process.design.save', label: '流程站点保存' },
  { value: 'product', label: '产品变更' },
  { value: 'relation', label: '关联关系' },
  { value: 'wo.flow', label: '工单流程变更' },
  { value: 'flow.template', label: '流程模板' },
]
function actionClass(action: string) {
  if (action.includes('save') || action.includes('version')) return 'add'
  if (action.includes('delete') || action.includes('unbind')) return 'del'
  if (action.includes('rename') || action.includes('change')) return 'mod'
  return 'same'
}
function fmt(ts: string) { return ts ? new Date(ts).toLocaleString('zh-CN', { hour12: false }) : '—' }
const previousVersion = computed(() => {
  if (!current.value) return '—'
  const idx = rows.value.findIndex(r => r.id === current.value.id)
  const prev = rows.value[idx + 1]
  return prev?.version ? Number(prev.version) - 1 : '—'
})
const diffRows = computed(() => {
  const detail = String(current.value?.detail || '')
  if (!detail.includes('→')) return []
  const parts = detail.split(';').map(x => x.trim()).filter(Boolean)
  return parts.map((p, i) => {
    const [field, rest] = p.split(':')
    const [oldV, newV] = String(rest || '').split('→')
    return { field: field || `字段${i + 1}`, old: (oldV || '—').trim(), new: (newV || '—').trim(), tone: oldV && newV ? 'mod' : newV ? 'add' : 'del' }
  })
})
function reset() { filters.value = { action: '', target: '', operator: '', days: 30 }; void load() }
async function load() {
  error.value = ''
  try {
    const q = new URLSearchParams({ action: filters.value.action, target: filters.value.target, operator: filters.value.operator, days: String(filters.value.days) })
    const res: any = await api.changeTrace(q.toString())
    rows.value = res.items || []
    current.value = rows.value[0] || null
  } catch (e: any) { error.value = e.message || '加载失败' }
}
function exportCsv() {
  const rowsText = [['动作', '对象', '操作人', '时间', '摘要'], ...rows.value.map(r => [r.actionLabel, r.target, r.operator, fmt(r.ts), r.detail])]
  const csv = '\uFEFF' + rowsText.map(r => r.map(x => `"${String(x).replace(/"/g, '""')}"`).join(',')).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = '变更追溯.csv'; a.click(); URL.revokeObjectURL(a.href)
}
function rollback() {
  if (!current.value) return
  if (!window.confirm(`确认回滚到 ${current.value.target} 的这次变更？原记录会保留。`)) return
  error.value = '回滚需要后端快照支持，当前版本仅展示变更历史，未执行实际回滚。'
}
onMounted(load)
</script>

<style scoped>
.trace-page { max-width: 1400px; margin: 0 auto; }
.trace-head, .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.filter-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.filter-bar input, .filter-bar select { width: auto; min-width: 140px; }
.trace-grid { display: grid; grid-template-columns: minmax(340px, .9fr) minmax(0, 1.4fr); gap: 14px; align-items: start; }
.timeline-row { display: flex; align-items: flex-start; gap: 10px; width: 100%; text-align: left; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; background: #fff; padding: 10px; margin-bottom: 8px; cursor: pointer; font-family: inherit; }
.timeline-row.active { border-color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.action-tag { flex: none; border-radius: 999px; padding: 3px 8px; font-size: 11px; background: #F1F3F7; color: var(--dm-text-2, #484B4E); }
.action-tag.add { background: var(--dm-success-50, #E8F4EE); color: var(--dm-success, #1A7A4C); }
.action-tag.del { background: var(--dm-danger-soft, rgba(230,23,54,.1)); color: var(--dm-danger, #E61736); }
.action-tag.mod { background: var(--dm-warning-50, #FFF3E2); color: var(--dm-warning, #C77700); }
.timeline-main { flex: 1; min-width: 0; display: grid; gap: 2px; }
.timeline-main b { font-size: 13px; }
.timeline-main small { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.timeline-main em { color: var(--dm-text-2, #484B4E); font-size: 11px; font-style: normal; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.version-chip { flex: none; font-size: 11px; color: var(--dm-text-3, #8C9199); }
.version-bar { display: flex; align-items: center; gap: 8px; margin: 12px 0; font-size: 13px; }
.v-chip { border-radius: 999px; padding: 4px 10px; font-size: 12px; }
.v-chip.old { background: #F1F3F7; color: var(--dm-text-2, #484B4E); }
.v-chip.new { background: var(--dm-red-50, #FDECEA); color: var(--dm-red-500, #E61736); }
.arrow { color: var(--dm-text-3, #8C9199); }
.legend { display: flex; gap: 14px; font-size: 11px; margin-bottom: 10px; }
.legend .add { color: var(--dm-success); } .legend .del { color: var(--dm-danger); } .legend .mod { color: var(--dm-warning); } .legend .same { color: var(--dm-text-3); }
.compare h4 { margin: 14px 0 6px; font-size: 13px; }
.detail-box { border: 1px dashed var(--dm-border, #E6E8EB); border-radius: 8px; padding: 10px; font-size: 12px; color: var(--dm-text-2, #484B4E); overflow-wrap: anywhere; }
.compare td.mod { background: var(--dm-warning-50, #FFF3E2); }
.compare td.add { color: var(--dm-success); } .compare td.del { color: var(--dm-danger); }
.compare-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.empty { padding: 30px; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 13px; }
@media (max-width: 1000px) { .trace-grid { grid-template-columns: 1fr; } }
</style>
