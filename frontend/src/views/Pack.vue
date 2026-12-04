<template>
  <div class="pk-page">
    <header class="pk-head">
      <button class="pk-back" type="button" aria-label="返回" @click="router.back()">‹</button>
      <b>PK10 包装出库站</b>
      <span class="pk-operator">包装员 {{ operatorName }}</span>
    </header>

    <div class="pk-context">
      <span class="pk-ctx-item">产品 <b>{{ product || '未指定' }}</b></span>
      <span class="pk-ctx-item">配比 <input v-model.number="ratio" class="pk-ratio" type="number" min="1" /> 台/箱</span>
      <span class="pk-ctx-item">本箱进度 <b class="mono">{{ boxUnits.length + externalQty }}</b> / {{ ratio }}</span>
    </div>

    <div v-if="msg" :class="['msg', ok ? 'ok' : 'err']">{{ msg }}</div>

    <div class="pk-grid">
      <!-- 左：扫码录入 + 待选配队列 -->
      <section class="card pk-left">
        <div class="field">
          <label>箱号（扫码或输入）</label>
          <input v-model="boxNo" class="mono" placeholder="BOX-20261203-001" @keyup.enter="focusSn" />
        </div>
        <div class="field">
          <label>扫入 SN（回车入箱）</label>
          <input ref="snInputEl" v-model="snInput" class="mono" placeholder="16 位 SN" @keyup.enter="onSnEnter" />
        </div>
        <button class="btn sm" type="button" @click="externalOpen = true">＋ 添加流程外物品</button>

        <h3 class="pk-sub">待选配队列 <small>{{ queue.length }}</small></h3>
        <div class="pk-queue">
          <button v-for="item in queue" :key="item.sn" type="button" class="pk-queue-row" :class="{ frozen: item.frozen }" @click="addSn(item.sn)">
            <span class="mono">{{ item.sn }}</span>
            <small>{{ item.woNo }} · {{ stateText(item.state) }}</small>
            <span v-if="item.frozen" class="tag failed">冻结</span>
          </button>
          <div v-if="!queue.length" class="empty">本流程暂无待装箱 SN</div>
        </div>
      </section>

      <!-- 中：本箱物品 -->
      <section class="card pk-mid">
        <div class="panel-head">
          <b>本箱物品</b>
          <span class="mini">{{ boxUnits.length }} 台 + {{ externals.length }} 项外品</span>
        </div>
        <div class="pk-items">
          <div v-for="(u, i) in boxUnits" :key="u.sn" class="pk-item">
            <span class="mono">{{ u.sn }}</span>
            <small>{{ u.woNo }} · {{ stateText(u.state) }}</small>
            <button class="link danger" type="button" @click="boxUnits.splice(i, 1)">移除</button>
          </div>
          <div v-for="(e, i) in externals" :key="'ext' + i" class="pk-item external">
            <span>{{ e.name }} <small>{{ e.spec }}</small></span>
            <small>x{{ e.qty }} · 未过本流程</small>
            <button class="link danger" type="button" @click="externals.splice(i, 1)">移除</button>
          </div>
          <div v-if="!boxUnits.length && !externals.length" class="empty">尚无物品，扫 SN 或添加流程外物品</div>
        </div>
        <details class="pk-rule">
          <summary>装箱规则说明</summary>
          <ul>
            <li>包装员自主选配，系统记录来源与状态，不做强拦截</li>
            <li>本流程 SN 保留流程状态与工单追溯</li>
            <li>流程外物品登记名称 / 规格 / 数量，标注「未过本流程」</li>
            <li>配比为参考值，可按实际装箱调整</li>
          </ul>
        </details>
      </section>

      <!-- 右：附件 + 客户 -->
      <section class="card pk-right">
        <div class="panel-head"><b>随箱附件</b><span class="mini">{{ checkedCount }} 项随箱</span></div>
        <div class="pk-attach">
          <div v-for="(a, i) in attachments" :key="i" class="pk-attach-row">
            <input v-model="a.checked" type="checkbox" :aria-label="`附件${i + 1}随箱`" />
            <input v-model="a.name" class="pk-attach-name" placeholder="附件名称" />
            <button class="link danger" type="button" @click="attachments.splice(i, 1)">删除</button>
          </div>
          <div v-if="!attachments.length" class="empty-mini">
            {{ productInLibrary ? '该产品暂无默认附件' : '产品不在库内，请手动添加附件' }}
          </div>
        </div>
        <button class="btn sm" type="button" @click="attachments.push({ name: '', checked: true, note: '' })">＋ 添加附件</button>

        <div class="field pk-customer">
          <label>发货客户（可手填 / 选历史）</label>
          <input v-model="customer" list="pack-customers" placeholder="输入或选择客户" />
          <datalist id="pack-customers">
            <option v-for="c in customers" :key="c.name" :value="c.name">{{ c.code }}</option>
          </datalist>
          <small class="mini">首次为空，封箱后自动收录；仅作快捷选项，不改当次记录</small>
        </div>
        <div class="field">
          <label>操作人</label>
          <input :value="operatorName" disabled />
        </div>
        <div class="field">
          <label>备注</label>
          <input v-model="remark" placeholder="选填" />
        </div>
      </section>
    </div>

    <footer class="pk-foot">
      <button class="btn" type="button" @click="resetBox">暂存空箱</button>
      <button class="btn primary" type="button" :disabled="submitting || (!boxUnits.length && !externals.length) || !boxNo.trim()" @click="submit">
        {{ submitting ? '封箱中…' : '封箱出库' }}
      </button>
    </footer>

    <div v-if="externalOpen" class="modal-mask" @click.self="externalOpen = false">
      <div class="modal">
        <h3>添加流程外物品</h3>
        <p class="sub">未走本流程的物品（外购件、客供料、配件等），系统照单记录并标注未过本流程。</p>
        <div class="field"><label>名称</label><input v-model="extForm.name" placeholder="如 配件包" /></div>
        <div class="field"><label>规格</label><input v-model="extForm.spec" placeholder="如 含螺丝 4 颗" /></div>
        <div class="field"><label>数量</label><input v-model.number="extForm.qty" type="number" min="1" /></div>
        <div class="modal-foot">
          <button class="btn" type="button" @click="externalOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="!extForm.name.trim()" @click="addExternal">加入本箱</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getUser } from '../api'
import { unitStateText } from '../utils/stateText'

const route = useRoute()
const router = useRouter()
const user = getUser()

const boxNo = ref('')
const snInput = ref('')
const snInputEl = ref<HTMLInputElement | null>(null)
const product = ref('')
const ratio = ref(1)
const boxUnits = ref<any[]>([])
const externals = ref<any[]>([])
const attachments = ref<any[]>([])
const customers = ref<any[]>([])
const customer = ref('')
const remark = ref('')
const queue = ref<any[]>([])
const msg = ref('')
const ok = ref(true)
const submitting = ref(false)
const externalOpen = ref(false)
const extForm = ref({ name: '', spec: '', qty: 1 })
const productInLibrary = ref(false)
const operatorName = computed(() => user?.name || user?.username || '当前账号')
const checkedCount = computed(() => attachments.value.filter(a => a.checked).length)
const externalQty = computed(() => externals.value.reduce((sum, e) => sum + (Number(e.qty) || 1), 0))

function stateText(s: string) { return unitStateText(s) }
function setMsg(text: string, good = true) { msg.value = text; ok.value = good }

function focusSn() { snInputEl.value?.focus() }

function onSnEnter() { addSn() }

function addSn(sn = '') {
  const raw = String(sn || snInput.value).trim().toUpperCase()
  if (!raw) return
  if (!/^[A-Z0-9]{16}$/.test(raw)) { setMsg(`SN 格式错误：${raw}；要求 16 位大写字母或数字`, false); return }
  if (boxUnits.value.some(u => u.sn === raw)) { setMsg(`SN ${raw} 已在本箱`, false); return }
  const fromQueue = queue.value.find(q => q.sn === raw)
  boxUnits.value.push({ sn: raw, woNo: fromQueue?.woNo || '', state: fromQueue?.state || 'station_done' })
  queue.value = queue.value.filter(q => q.sn !== raw)
  snInput.value = ''
  setMsg(`已加入 ${raw}，注意：冻结件请复核后再出库`, !fromQueue?.frozen)
}

function addExternal() {
  const name = extForm.value.name.trim()
  if (!name) return
  externals.value.push({ name, spec: extForm.value.spec.trim(), qty: Math.max(1, Number(extForm.value.qty) || 1) })
  extForm.value = { name: '', spec: '', qty: 1 }
  externalOpen.value = false
}

function resetBox() {
  boxUnits.value = []; externals.value = []; customer.value = ''; remark.value = ''
  snInput.value = ''
  setMsg('已清空本箱')
  void loadQueue()
}

async function loadQueue() {
  try {
    const r: any = await api.packQueue(product.value)
    queue.value = r.items || []
  } catch { queue.value = [] }
}

async function loadAttachments() {
  try {
    const r: any = await api.packAttachmentsTemplate(product.value)
    productInLibrary.value = !!r.fromLibrary
    attachments.value = (r.items || []).map((x: any) => ({ name: x.name || '', checked: x.checked !== false, note: x.note || '' }))
  } catch { attachments.value = [] }
}

async function loadCustomers() {
  try {
    const r: any = await api.packCustomers()
    customers.value = r.items || []
  } catch { customers.value = [] }
}

async function submit() {
  if (!boxNo.value.trim()) { setMsg('请先填写箱号', false); return }
  submitting.value = true
  try {
    await api.packClose({
      box_no: boxNo.value.trim(),
      sns: boxUnits.value.map(u => u.sn),
      product: product.value,
      customer: customer.value,
      externals: externals.value,
      attachments: attachments.value,
      remark: remark.value,
      operator: user?.username || '',
    })
    setMsg(`封箱成功：${boxNo.value.trim()}，共 ${boxUnits.value.length} 台 + ${externals.value.length} 项外品`)
    boxUnits.value = []; externals.value = []; customer.value = ''; remark.value = ''
    boxNo.value = ''
    await Promise.all([loadQueue(), loadCustomers()])
  } catch (e: any) {
    setMsg(e.message || '封箱失败', false)
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  if (route.query.box) boxNo.value = String(route.query.box)
  if (route.query.product) product.value = String(route.query.product)
  await Promise.all([loadQueue(), loadAttachments(), loadCustomers()])
})
</script>

<style scoped>
.pk-page { max-width: 1500px; margin: 0 auto; display: flex; flex-direction: column; gap: var(--dm-space-3); }
.pk-head { display: flex; align-items: center; gap: var(--dm-space-3); }
.pk-head b { font-size: var(--dm-fs-h2); }
.pk-back { width: 34px; height: 34px; border: 1px solid var(--dm-border); background: var(--dm-card); border-radius: var(--dm-radius-control); font-size: 20px; cursor: pointer; }
.pk-operator { margin-left: auto; color: var(--dm-text-3); font-size: var(--dm-fs-sm); }
.pk-context { display: flex; flex-wrap: wrap; gap: var(--dm-space-4); align-items: center; padding: var(--dm-space-3) var(--dm-space-4); background: var(--dm-card); border: 1px solid var(--dm-border); border-radius: var(--dm-radius-card); font-size: var(--dm-fs-sm); color: var(--dm-text-2); }
.pk-ratio { width: 64px; min-height: 30px; height: 30px; padding: 0 8px; }
.pk-grid { display: grid; grid-template-columns: minmax(300px, 1fr) minmax(280px, 1fr) minmax(300px, 1fr); gap: var(--dm-space-3); align-items: start; }
.pk-ctx-item { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.pk-ctx-item + .pk-ctx-item { border-left: 1px solid var(--dm-border); padding-left: var(--dm-space-4); }
.pk-sub { margin: var(--dm-space-4) 0 var(--dm-space-2); font-size: var(--dm-fs-sm); }
.pk-sub small { color: var(--dm-text-3); font-weight: 400; }
.pk-queue { display: grid; gap: 6px; max-height: 320px; overflow-y: auto; }
.pk-queue-row { display: grid; gap: 2px; text-align: left; border: 1px solid var(--dm-border); background: var(--dm-card); border-radius: var(--dm-radius-control); padding: 8px 10px; cursor: pointer; font-family: inherit; }
.pk-queue-row small { color: var(--dm-text-3); font-size: var(--dm-fs-xs); }
.pk-queue-row.frozen { border-color: var(--dm-danger); }
.pk-items { display: grid; gap: 6px; max-height: 360px; overflow-y: auto; }
.pk-item { display: flex; align-items: center; gap: var(--dm-space-3); border: 1px solid var(--dm-border); border-radius: var(--dm-radius-control); padding: 8px 10px; font-size: var(--dm-fs-sm); }
.pk-item small { color: var(--dm-text-3); font-size: var(--dm-fs-xs); }
.pk-item.external { background: var(--dm-warning-soft); border-color: var(--dm-warning); }
.pk-rule { margin-top: var(--dm-space-4); font-size: var(--dm-fs-xs); color: var(--dm-text-3); }
.pk-rule ul { margin: 6px 0 0; padding-left: 18px; line-height: 1.9; }
.pk-attach { display: grid; gap: 6px; margin-bottom: var(--dm-space-3); }
.pk-attach-row { display: flex; align-items: center; gap: 8px; }
.pk-attach-name { flex: 1; min-width: 0; }
.pk-customer { margin-top: var(--dm-space-4); }
.pk-foot { display: flex; justify-content: flex-end; gap: var(--dm-space-3); padding: var(--dm-space-3) 0; }
.empty, .empty-mini { color: var(--dm-text-3); font-size: var(--dm-fs-sm); text-align: center; padding: var(--dm-space-4); }
.empty-mini { padding: var(--dm-space-2); font-size: var(--dm-fs-xs); }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
@media (max-width: 1100px) { .pk-grid { grid-template-columns: 1fr; } }
</style>
