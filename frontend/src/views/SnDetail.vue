<template>
  <div class="detail-wrap">
    <div class="card detail-card">
      <div class="detail-head">
        <div>
          <h2>序列号详情</h2>
          <p class="sub">当前序列号的工单、状态与逐站过站记录</p>
        </div>
        <div class="row">
          <button class="btn" type="button" @click="reassignOpen = true">改派流程 / 转工单</button>
          <button class="btn" @click="router.push('/station')">返回过站</button>
        </div>
      </div>

      <div v-if="!sn" class="msg err">未获取到序列号，请从过站页点击详情。</div>

      <template v-else>
        <div v-if="loading" class="msg">加载中…</div>
        <div v-else-if="error" class="msg err">{{ error }}</div>
        <template v-else-if="detail">
          <div class="kv">
            <div><span>序列号</span><b class="mono">{{ detail.unit.sn }}</b></div>
            <div><span>工单</span><b class="mono">{{ detail.wo_no || '—' }}</b></div>
            <div><span>当前状态</span><b><span class="tag" :class="detail.unit.state">{{ stateText(detail.unit.state) }}</span></b></div>
            <div><span>当前站点</span><b>{{ detail.unit.current_station || '—' }}</b></div>
            <div><span>不良代码</span><b class="mono">{{ detail.unit.fail_code || '—' }}</b></div>
            <div><span>箱号</span><b class="mono">{{ detail.unit.box_no || '—' }}</b></div>
            <div><span>冻结状态</span><b>{{ detail.unit.frozen ? '已冻结' + (detail.unit.frozen_station ? ' · ' + detail.unit.frozen_station : '') : '未冻结' }}</b></div>
          </div>

          <div v-if="canFreeze" class="freeze-actions">
            <button v-if="!detail.unit.frozen" class="btn sm" type="button" :disabled="freezing" @click="setFreeze(true)">冻结在当前站</button>
            <button v-else class="btn sm primary" type="button" :disabled="freezing" @click="setFreeze(false)">解锁</button>
          </div>

          <div v-if="(detail.chain || []).length > 1" class="chain-block">
            <h3>序列号替换链</h3>
            <p class="sub">同一台设备多次换标：{{ detail.chain.length - 1 }} 次替换，查询任一序列号都能定位到当前设备。</p>
            <div class="table-scroll">
              <table>
                <thead><tr><th>顺序</th><th>序列号</th><th>状态</th><th>站点</th><th>操作人</th><th>原因</th><th>时间</th></tr></thead>
                <tbody>
                  <tr v-for="(item, index) in detail.chain" :key="item.sn + index">
                    <td>{{ index + 1 }}</td>
                    <td class="mono">{{ item.sn }}</td>
                    <td><span class="tag" :class="item.role === 'current' ? 'station_done' : 'failed'">{{ item.role === 'origin' ? '原始' : item.role === 'current' ? '当前' : '已替换' }}</span></td>
                    <td>{{ item.station || '—' }}</td>
                    <td>{{ item.operator || '—' }}</td>
                    <td class="mini">{{ item.reason || '—' }}</td>
                    <td class="mono mini">{{ fmt(item.createdAt) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <h3>过站记录</h3>
          <div class="table-scroll">
            <table>
              <thead><tr><th>站点</th><th>结果</th><th>不良代码</th><th>操作人</th><th>时间</th></tr></thead>
              <tbody>
                <tr v-for="r in detail.records || []" :key="r.id">
                  <td>{{ r.station }}</td>
                  <td><span class="tag" :class="r.result === 'pass' ? 'station_done' : 'failed'">{{ resultText(r.result) }}</span></td>
                  <td class="mono">{{ r.fail_code || '—' }}</td>
                  <td>{{ r.operator || '—' }}</td>
                  <td class="mono">{{ fmt(r.created_at) }}</td>
                </tr>
                <tr v-if="!(detail.records || []).length"><td colspan="5" class="empty">暂无过站记录</td></tr>
              </tbody>
            </table>
          </div>
              <div v-if="reassignOpen" class="modal-mask" @click.self="reassignOpen = false">
        <div class="modal">
          <h3>改派流程 / 转工单 · {{ sn }}</h3>
          <p class="sub">原过站履历保留不可删；改派后 SN 归属切换到新工单。</p>
          <div class="field"><label>目标工单</label><select v-model="reassignWo"><option value="">请选择</option><option v-for="w in wos" :key="w.id" :value="w.id">{{ w.wo_no }} · {{ w.product }}</option></select></div>
          <div class="field"><label>接手站（可选）</label><select v-model="reassignStation"><option value="">新流程首站</option><option v-for="code in targetStations" :key="code" :value="code">{{ code }}</option></select></div>
          <div class="field"><label>改派原因</label><textarea v-model="reassignReason" rows="3" placeholder="必填，写入审计留痕"></textarea></div>
          <div class="modal-foot">
            <button class="btn" type="button" @click="reassignOpen = false">取消</button>
            <button class="btn primary" type="button" :disabled="!reassignWo || !reassignReason.trim() || reassigning" @click="submitReassign">{{ reassigning ? "改派中…" : "确认改派" }}</button>
          </div>
        </div>
      </div>

</template>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getUser } from '../api'
import { sharedPerms } from '../stores/permStore'

const route = useRoute()
const router = useRouter()
const sn = ref(String(route.query.sn || localStorage.getItem('mes_last_sn') || ''))
const detail = ref<any>(null)
const wos = ref<any[]>([])
const reassignOpen = ref(false)
const reassignWo = ref<number | ''>('')
const reassignStation = ref('')
const reassignReason = ref('')
const reassigning = ref(false)
const notice = ref('')
const targetStations = computed(() => wos.value.find(w => w.id === reassignWo.value)?.stations || [])
const loading = ref(false)
const error = ref('')
const freezing = ref(false)
const canFreeze = computed(() => getUser()?.role === 'admin' || sharedPerms.value.includes('sn:freeze'))

function fmt(t: string) {
  return t ? new Date(t).toLocaleString('zh-CN', { hour12: false }) : '—'
}
function stateText(state: string) {
  const map: Record<string, string> = {
    pending: '待过站', passed: '已通过', station_done: '已通过', completed: '已完工',
    failed: '不良', fail: '不良', rework: '维修中', hold: '待处理', packed: '已装箱',
  }
  return map[state] || state || '—'
}
function resultText(result: string) {
  const map: Record<string, string> = { pass: '通过', fail: '不良', replace: '换标', receive: '收货', skip: '跳过' }
  return map[result] || result || '—'
}

async function load() {
  if (!sn.value) return
  loading.value = true; error.value = ''; detail.value = null
  try { detail.value = await api.unifiedQuerySn(sn.value); wos.value = await api.listWO() }
  catch (e: any) { error.value = e.message || '详情加载失败' }
  finally { loading.value = false }
}

async function setFreeze(frozen: boolean) {
  if (!sn.value || freezing.value) return
  freezing.value = true; error.value = ''
  try {
    await (frozen ? api.snFreeze(sn.value) : api.snUnfreeze(sn.value))
    await load()
  } catch (e: any) { error.value = e.message || '冻结操作失败' }
  finally { freezing.value = false }
}

async function submitReassign() {
  if (!reassignWo.value || !reassignReason.value.trim()) return
  if (!window.confirm(`确认将 ${sn.value} 改派到新工单？原履历保留，操作将写入审计。`)) return
  reassigning.value = true
  try {
    const r: any = await api.snReassign({ sn: sn.value, newWoId: Number(reassignWo.value), station: reassignStation.value, reason: reassignReason.value })
    reassignOpen.value = false
    reassignReason.value = ''
    notice.value = `已改派：${r.before.wo || '原工单'} → ${r.after.wo}`
    await load()
  } catch (e: any) { error.value = e.message || '改派失败' }
  finally { reassigning.value = false }
}

onMounted(load)
</script>

<style scoped>
.detail-wrap { max-width: 980px; margin: 0 auto; }
.detail-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.kv { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px 24px; padding: 12px 0 20px; }
.kv div { display: flex; flex-direction: column; gap: 4px; }
.kv span { color: var(--muted); font-size: 12px; }
.kv b { color: var(--ink); font-size: 15px; }
.freeze-actions { display: flex; gap: 8px; flex-wrap: wrap; padding-bottom: 14px; }
h3 { margin: 8px 0 12px; }
.chain-block { margin: 10px 0 18px; }
.chain-block .sub { margin: 0 0 8px; }
@media (max-width: 768px) { .kv { grid-template-columns: 1fr; } }
</style>
