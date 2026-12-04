<template>
  <div class="tpl-page">
    <div class="tpl-head">
      <div>
        <h2>流程模板管理</h2>
        <p class="sub">系统管理 / 流程模板 · 维护可复用的工艺路线模板</p>
      </div>
      <div class="row">
        <router-link class="btn" to="/method">返回工艺管理</router-link>
        <button class="btn primary" type="button" @click="newTemplate">＋ 新建模板</button>
      </div>
    </div>

    <div class="msg">模板复用与版本规则：改模板递增版本，已套用旧版本的产品不受影响。</div>
    <div v-if="error" class="msg err">{{ error }}</div>
    <div v-if="notice" class="msg ok">{{ notice }}</div>

    <div class="tpl-grid">
      <section class="card tpl-list">
        <div class="panel-head"><b>模板列表</b><span class="mini">{{ filtered.length }} 个</span></div>
        <input v-model="keyword" class="search" placeholder="搜索模板名称或适用系列" />
        <button v-for="t in filtered" :key="t.id" type="button" class="tpl-row" :class="{ active: current?.id === t.id }" @click="current = t">
          <span class="tpl-main">
            <b>{{ t.name }}</b>
            <small>V{{ t.version }} · {{ t.enabled ? '启用' : '停用' }} · 适用 {{ t.family || '全部' }}</small>
            <small>{{ (t.stations || []).length }} 个站点 · {{ t.updatedBy || '—' }} · {{ fmt(t.updatedAt) }}</small>
          </span>
        </button>
        <div v-if="!filtered.length" class="empty">暂无流程模板</div>
      </section>

      <section class="card tpl-detail">
        <template v-if="form">
          <div class="panel-head">
            <b>{{ editing ? (form.id ? form.name : '新建模板') : form.name + ' · V' + form.version }}</b>
            <span v-if="!editing" class="status" :class="{ on: form.enabled }">{{ form.enabled ? '启用中' : '已停用' }}</span>
          </div>
          <div class="form-grid">
            <label>模板名称<input v-model="form.name" :disabled="!editing" /></label>
            <label>适用产品系列<select v-model="form.family" :disabled="!editing"><option value="">全部</option><option>夹爪模组</option><option>数采背包</option><option>通用</option></select></label>
            <label>版本号<input :value="'V' + (form.version || 1)" disabled /></label>
            <label>状态<select v-model="form.enabled" :disabled="!editing"><option :value="true">启用</option><option :value="false">停用</option></select></label>
            <label class="full">来源<input v-model="form.source" :disabled="!editing" placeholder="由哪条工艺主线另存" /></label>
          </div>

          <h4>模板站点序列</h4>
          <div class="station-seq">
            <div v-for="(s, i) in form.stations || []" :key="s.code || i" class="station-card">
              <span class="handle">⋮⋮</span>
              <small>{{ i + 1 }}</small>
              <b class="mono">{{ s.code }}</b>
              <span>{{ s.name || s.code }}</span>
              <button v-if="editing" class="link danger" type="button" @click="form.stations.splice(i, 1)">移除</button>
            </div>
            <div v-if="!(form.stations || []).length" class="empty-mini">暂无站点，从工艺管理另存或手动添加</div>
          </div>
          <div v-if="editing" class="row"><input v-model="newStation" class="mono" placeholder="站点编码" style="width:160px" /><button class="btn sm" type="button" @click="addStation">＋ 添加站点</button></div>

          <div class="stats-row">
            <div><b>{{ (form.failCodes || []).length }}</b><span>不良代码</span></div>
            <div><b>{{ (form.params || []).length }}</b><span>工艺参数</span></div>
            <div><b>{{ ((form.relatedEquipment || []).length + (form.relatedPersons || []).length) }}</b><span>关联资源</span></div>
          </div>
          <h4>模板内含不良代码</h4>
          <div class="chips"><span v-for="c in form.failCodes || []" :key="c.code || c" class="chip">{{ c.code || c }} {{ c.name || '' }}</span><span v-if="!(form.failCodes || []).length" class="mini">无</span></div>

          <div class="detail-foot">
            <button v-if="!editing" class="btn" type="button" @click="editing = true">编辑模板</button>
            <button v-if="!editing && form.id" class="btn" type="button" @click="newVersion">另存为新版本</button>
            <button v-if="editing" class="btn" type="button" @click="cancelEdit">返回列表</button>
            <button v-if="editing" class="btn primary" type="button" :disabled="saving || !form.name" @click="save">保存模板</button>
          </div>
        </template>
        <div v-else class="empty">点击左侧模板查看细节，或新建模板</div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'

const templates = ref<any[]>([])
const keyword = ref('')
const current = ref<any>(null)
const form = ref<any>(null)
const editing = ref(false)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const newStation = ref('')
const filtered = computed(() => templates.value.filter(t => !keyword.value || (t.name + (t.family || '')).toLowerCase().includes(keyword.value.toLowerCase())))
function fmt(ts: string) { return ts ? new Date(ts).toLocaleString('zh-CN', { hour12: false }) : '—' }
function newTemplate() {
  form.value = { id: '', name: '', family: '', version: 1, enabled: true, source: '', stations: [], failCodes: [], params: [], relatedEquipment: [], relatedPersons: [] }
  editing.value = true; notice.value = ''; error.value = ''
}
function cancelEdit() { editing.value = false; form.value = current.value ? { ...current.value } : null }
function addStation() {
  const code = newStation.value.trim()
  if (!code) return
  form.value.stations = [...(form.value.stations || []), { code, name: code }]
  newStation.value = ''
}
async function load() {
  try { const res: any = await api.flowTemplates(); templates.value = res.items || []; if (templates.value.length && !current.value) { current.value = templates.value[0]; form.value = { ...templates.value[0] } } }
  catch (e: any) { error.value = e.message || '加载失败' }
}
async function save() {
  saving.value = true; error.value = ''; notice.value = ''
  try {
    const row: any = await api.saveFlowTemplate(form.value)
    notice.value = '模板已保存'; editing.value = false
    await load(); current.value = templates.value.find(t => t.id === row.id) || row; form.value = { ...current.value }
  } catch (e: any) { error.value = e.message || '保存失败' }
  finally { saving.value = false }
}
async function newVersion() {
  if (!current.value?.id) return
  if (!window.confirm('确认基于当前模板创建新版本？旧版本将停用。')) return
  try {
    const row: any = await api.newFlowTemplateVersion(current.value.id)
    notice.value = `已创建新版本 V${row.version}`
    await load(); current.value = templates.value.find(t => t.id === row.id) || row; form.value = { ...current.value }
  } catch (e: any) { error.value = e.message || '创建失败' }
}
onMounted(load)
</script>

<style scoped>
.tpl-page { max-width: 1400px; margin: 0 auto; }
.tpl-head, .panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.tpl-grid { display: grid; grid-template-columns: minmax(300px, .8fr) minmax(0, 1.6fr); gap: 14px; align-items: start; }
.search { margin-bottom: 10px; }
.tpl-row { display: block; width: 100%; text-align: left; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; background: #fff; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; font-family: inherit; }
.tpl-row.active { border-color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.tpl-main { display: grid; gap: 2px; }
.tpl-main b { font-size: 13px; }
.tpl-main small { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.status { font-size: 12px; color: var(--dm-text-3, #8C9199); }
.status.on { color: var(--dm-success, #1A7A4C); }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.form-grid .full { grid-column: 1 / -1; }
.tpl-detail h4 { margin: 16px 0 8px; font-size: 13px; }
.station-seq { display: flex; flex-wrap: wrap; gap: 8px; }
.station-card { display: grid; gap: 2px; min-width: 120px; border: 1px solid var(--dm-border, #E6E8EB); border-radius: 8px; padding: 8px 10px; font-size: 12px; }
.station-card small { color: var(--dm-text-3, #8C9199); }
.handle { color: var(--dm-text-3, #8C9199); cursor: grab; }
.empty-mini { color: var(--dm-text-3, #8C9199); font-size: 12px; padding: 10px; }
.stats-row { display: flex; gap: 24px; margin-top: 14px; }
.stats-row div { display: grid; gap: 2px; }
.stats-row b { font-size: 18px; }
.stats-row span { color: var(--dm-text-3, #8C9199); font-size: 11px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { border-radius: 999px; padding: 3px 9px; background: var(--dm-info-soft, rgba(37,99,235,.1)); color: var(--dm-info, #2B6CB0); font-size: 11px; }
.detail-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }
.danger { color: var(--dm-danger, #E61736); }
.empty { padding: 30px; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 13px; }
@media (max-width: 1000px) { .tpl-grid { grid-template-columns: 1fr; } }
</style>
