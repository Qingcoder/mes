<template>
  <div class="onboard-page">
    <div class="onboard-grid">
      <section class="card list-card">
        <div class="list-head"><b>产品列表</b></div>
        <input v-model="keyword" placeholder="按编码 / 名称筛选" />
        <button
          v-for="p in filteredProducts"
          :key="p.code"
          class="product-row"
          :class="{ active: currentCode === p.code }"
          type="button"
          @click="select(p.code)"
        >
          {{ p.code }} · {{ p.name }}
        </button>
        <button class="btn new-product" type="button" @click="createProduct">＋ 新建产品</button>
      </section>

      <section class="card form-card">
        <h2>基本信息</h2>
        <div class="form-grid">
          <div><label>产品编码</label><input :value="form.code || '自动生成'" readonly class="readonly" /></div>
          <div><label>产品名称</label><input v-model="form.name" placeholder="如：V3.0 数采夹爪模组" /></div>
          <div><label>所属系列</label><input v-model="form.family" placeholder="如：夹爪模组" /></div>
          <div><label>产品描述</label><textarea v-model="form.description" rows="3" placeholder="型号 / 规格简述，选填"></textarea></div>
        </div>

        <h2>SN 规则</h2>
        <div class="form-grid three">
          <div><label>SN 长度</label><select v-model.number="form.snRule.length"><option :value="16">16</option><option :value="20">20</option></select></div>
          <div><label>左件前缀</label><input v-model="form.snRule.leftPrefix" placeholder="如：Z" /></div>
          <div><label>右件前缀</label><input v-model="form.snRule.rightPrefix" placeholder="如：Y" /></div>
        </div>
        <p class="hint">按前缀校验扫码序列号并建议型号；前缀冲突时人工确认。</p>

        <h2>工艺路线</h2>
        <div class="route-row">
          <select v-model="templateKey">
            <option value="claw">夹爪主线 V1</option>
            <option value="generic">通用主线</option>
          </select>
          <span class="version">版本 V1 · 启用</span>
        </div>
        <div class="steps">
          <div v-for="(step, index) in routeSteps" :key="step.code" class="step">
            <b>{{ index + 1 }}</b><span>{{ step.code }} {{ step.name }}</span>
          </div>
        </div>

        <h2>关联资源</h2>
        <div class="resources">
          <div><label>关联设备</label><div class="chips"><span v-for="item in related.equipment" :key="item">{{ item }}</span></div></div>
          <div><label>关联人员</label><div class="chips"><span v-for="item in related.persons" :key="item">{{ item }}</span></div></div>
          <div><label>不良代码</label><div class="chips"><span v-for="item in related.failCodes" :key="item">{{ item }}</span></div></div>
        </div>

        <div class="form-foot">
          <button class="btn" type="button" @click="select(currentCode)">取消</button>
          <button class="btn primary" type="button" :disabled="!form.name || saving" @click="save">保存并接入</button>
        </div>
        <p v-if="msg" class="msg" :class="ok ? 'ok' : 'err'">{{ msg }}</p>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../api'

type Product = { code: string; name: string; [key: string]: any }

const products = ref<Product[]>([])
const keyword = ref('')
const currentCode = ref('')
const templateKey = ref('claw')
const saving = ref(false)
const msg = ref('')
const ok = ref(true)
const form = reactive<any>({
  code: '', name: '', family: '', description: '',
  snRule: { length: 16, leftPrefix: '', rightPrefix: '', sideBy: '' },
})
const related = reactive({ equipment: [] as string[], persons: [] as string[], failCodes: [] as string[] })

const filteredProducts = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return q ? products.value.filter(p => `${p.code} ${p.name}`.toLowerCase().includes(q)) : products.value
})
const routeSteps = computed(() => templateKey.value === 'claw'
  ? [{ code: 'OP10', name: '夹爪测试' }, { code: 'OP20', name: '外参标定' }, { code: 'OP30', name: '数采测试' }]
  : [{ code: 'OP10', name: '首站收货' }, { code: 'OP20', name: '检验' }])

onMounted(async () => {
  try {
    const list: any[] = await api.productProfiles()
    products.value = list.filter(p => p.code)
    if (products.value.length) select(products.value[0].code)
  } catch { msg.value = '产品列表加载失败'; ok.value = false }
})

function select(code: string) {
  const p = products.value.find(item => item.code === code)
  if (!p) return
  currentCode.value = code
  form.code = p.code
  form.name = p.name || ''
  form.family = p.family || ''
  form.description = p.description || ''
  const rule = p.snRule || {}
  form.snRule = {
    length: Number(rule.length || 16), leftPrefix: rule.leftPrefix || '',
    rightPrefix: rule.rightPrefix || '', sideBy: rule.sideBy || '',
  }
  related.equipment = (p.relatedEquipment || []).map((item: any) => item.name || item.code)
  related.persons = (p.relatedPersons || []).map((item: any) => item.name || item.code)
  related.failCodes = (p.failCodes || []).map((item: any) => item.name || item.code)
  msg.value = ''
}
async function createProduct() {
  form.name = ''; form.family = ''; form.description = ''
  form.snRule = { length: 16, leftPrefix: '', rightPrefix: '', sideBy: '' }
  currentCode.value = ''
  try {
    const next: any = await api.nextProductCode()
    form.code = next.code || 'P0001'
    msg.value = `已生成产品编码 ${form.code}，填写名称后保存`
  } catch { form.code = 'P0001'; msg.value = '请填写新产品信息后保存' }
  ok.value = true
}
async function save() {
  saving.value = true; msg.value = ''
  try {
    const payload = { ...form, relatedEquipment: related.equipment, relatedPersons: related.persons, failCodes: related.failCodes }
    if (currentCode.value) await api.updateProductProfile(currentCode.value, payload)
    else await api.createProductProfile(payload)
    ok.value = true; msg.value = '产品接入配置已保存'
    const list: any[] = await api.productProfiles()
    products.value = list.filter(p => p.code)
    if (!currentCode.value && products.value.length) select(products.value[products.value.length - 1].code)
  } catch (e: any) { ok.value = false; msg.value = e.message || '保存失败' }
  finally { saving.value = false }
}
</script>

<style scoped>
.onboard-page { max-width: 1180px; }
.onboard-grid { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 16px; align-items: start; }
.card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 20px; }
.list-head { font-size: 16px; font-weight: 700; margin-bottom: 14px; }
input, select, textarea { width: 100%; border: 1px solid #DCDFE3; border-radius: 8px; padding: 9px 11px; font-size: 14px; font-family: inherit; }
.product-row { display: block; width: 100%; text-align: left; border: 0; border-left: 3px solid transparent; background: transparent; padding: 10px 12px; font-size: 13px; color: #4A4E52; cursor: pointer; }
.product-row.active { background: #FDECEA; border-left-color: var(--red); color: var(--red); font-weight: 700; }
.new-product { width: 100%; margin-top: 12px; }
.form-card h2 { font-size: 15px; margin: 18px 0 10px; }
.form-card h2:first-child { margin-top: 0; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.form-grid.three { grid-template-columns: repeat(3, 1fr); }
label { display: block; font-size: 12px; color: #6B7076; margin-bottom: 5px; }
.readonly { background: #F4F5F7; color: #6B7076; }
.hint { font-size: 11px; color: #9A9EA3; margin-top: 6px; }
.route-row { display: flex; align-items: center; gap: 12px; }
.route-row select { max-width: 240px; }
.version { font-size: 12px; color: #1A7A4C; }
.steps { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.step { display: flex; align-items: center; gap: 8px; border: 1px solid #E3E5E8; border-radius: 8px; padding: 8px 12px; font-size: 13px; }
.step b { width: 22px; height: 22px; border-radius: 50%; background: #F0F2F5; display: grid; place-items: center; font-size: 11px; }
.resources { display: grid; gap: 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips span { padding: 4px 8px; border-radius: 10px; background: #FDECEA; color: var(--red); font-size: 11px; }
.form-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
.btn { border: 1px solid #D8DCE0; background: #fff; color: #4A4E52; border-radius: 8px; padding: 9px 14px; cursor: pointer; }
.btn.primary { background: var(--red); border-color: var(--red); color: #fff; }
.msg { margin-top: 12px; padding: 10px 12px; border-radius: 6px; font-size: 13px; }
.msg.ok { background: #E8F4EE; color: #1A7A4C; }
.msg.err { background: #FDECEA; color: var(--red); }
@media (max-width: 900px) { .onboard-grid, .form-grid, .form-grid.three { grid-template-columns: 1fr; } }
</style>
