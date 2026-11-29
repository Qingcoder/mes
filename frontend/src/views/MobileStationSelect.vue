<template>
  <div class="m-select">
    <header class="m-head">
      <button class="m-back" type="button" aria-label="返回" @click="router.back()">←</button>
      <b>选择作业站点</b>
      <button class="m-user" type="button" aria-label="个人资料" @click="profileOpen = true">{{ user?.avatar || (user?.name || '操')[0] }}</button>
    </header>
    <p class="m-lead">根据当前账号权限，可作业以下站点</p>

    <button class="m-person" type="button" @click="profileOpen = true">
      <span class="m-avatar">{{ user?.avatar || (user?.name || user?.username || '操')[0] }}</span>
      <span class="m-person-main">
        <b>{{ user?.name || user?.username || '—' }}</b>
        <small>{{ wo?.wo_no || '—' }} · {{ wo?.product || '—' }}</small>
      </span>
      <span class="m-person-chevron">›</span>
    </button>

    <template v-if="stations.length">
      <button
        v-for="(item, index) in stations"
        :key="item.id"
        class="m-station"
        :class="{ done: index === 0 }"
        type="button"
        @click="choose(item)"
      >
        <span class="m-st-icon">{{ index === 0 ? '▣' : (index === 1 ? '⚙' : '✓') }}</span>
        <span class="m-st-main">
          <b>{{ item.name }} {{ item.code }}</b>
          <small>编号 {{ item.code }} · {{ index === 0 ? '已完成' : '进行中' }}</small>
        </span>
        <span class="m-badge">{{ index === 0 ? '已完成' : '可作业' }}</span>
        <span class="m-chevron">›</span>
      </button>
    </template>
    <div v-else class="m-empty">
      <div class="m-empty-icon"><i></i><i></i><i></i><i></i></div>
      <h3>暂无可作业站点</h3>
      <p>当前账号未分配站点权限，<br />请联系管理员在角色或站点流程中授权</p>
    </div>

    <p v-if="error" class="m-error">{{ error }}</p>
    <p class="m-count">共 {{ stations.length }} 个授权站点</p>
    <MobileAccountProfile :visible="profileOpen" @close="profileOpen = false" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, getUser } from '../api'
import MobileAccountProfile from '../components/MobileAccountProfile.vue'

const router = useRouter()
const user = getUser()
const wo = ref<any>(null)
const flow = ref<any[]>([])
const error = ref('')
const profileOpen = ref(false)
const stations = computed(() => flow.value.map(item => ({
  id: String(item.id || ''),
  code: String(item.code || item.id || ''),
  name: String(item.name || item.id || ''),
})))

onMounted(async () => {
  try {
    const ctx: any = await api.firstStationContext()
    wo.value = ctx.wo || null
    flow.value = (ctx.flow || []).map((item: any) => ({ ...item, id: item.code || item.id }))
  } catch (e: any) { error.value = e.message || '站点列表加载失败' }
})
function choose(item: { id: string; code: string }) {
  router.push({ path: `/m/station/${encodeURIComponent(item.id || item.code)}` })
}
</script>

<style scoped>
.m-select { max-width: 430px; min-height: 100vh; margin: 0 auto; background: #F4F5F7; padding-bottom: 30px; }
.m-head { height: 58px; display: flex; align-items: center; justify-content: space-between; padding: 0 18px; background: #fff; border-bottom: 1px solid #ECEEF0; }
.m-head b { font-size: 16px; color: #242629; }
.m-back { border: 0; background: transparent; font-size: 28px; color: #242629; cursor: pointer; line-height: 1; }
.m-user { width: 30px; height: 30px; border: 0; border-radius: 50%; background: #E8EAED; color: #4A4E52; font-size: 13px; font-weight: 700; display: grid; place-items: center; cursor: pointer; }
.m-lead { font-size: 13px; color: #8B8F94; padding: 16px 18px 10px; }
.m-person { width: calc(100% - 36px); display: flex; align-items: center; gap: 12px; margin: 0 18px 16px; padding: 14px; background: #fff; border: 0; border-radius: 12px; box-shadow: 0 2px 8px rgba(20,24,31,.05); text-align: left; cursor: pointer; }
.m-person-main { flex: 1; min-width: 0; }
.m-person-chevron { color: #D81E2E; font-size: 20px; }
.m-avatar { width: 44px; height: 44px; border-radius: 50%; background: #E8EAED; color: #4A4E52; display: grid; place-items: center; font-weight: 700; }
.m-person small { display: block; font-size: 12px; color: #8B8F94; margin-bottom: 4px; }
.m-person b { font-size: 14px; color: #242629; }
.m-station { width: calc(100% - 36px); margin: 0 18px 12px; display: flex; align-items: center; gap: 12px; text-align: left; background: #fff; border: 1px solid #E8EAED; border-radius: 12px; padding: 14px; cursor: pointer; }
.m-station.done { opacity: .65; background: #FAFBFC; }
.m-st-icon { width: 42px; height: 42px; border-radius: 12px; background: #FDECEA; color: #D81E2E; display: grid; place-items: center; font-size: 20px; flex: none; }
.m-station.done .m-st-icon { background: #E8EAED; color: #8B8F94; }
.m-st-main { flex: 1; min-width: 0; }
.m-st-main b { display: block; font-size: 15px; color: #242629; margin-bottom: 4px; }
.m-st-main small { font-size: 12px; color: #8B8F94; }
.m-badge { font-size: 11px; padding: 3px 8px; border-radius: 10px; background: #E8F4EE; color: #1A7A4C; }
.m-station.done .m-badge { background: #F0F2F5; color: #8B8F94; }
.m-chevron { color: #D81E2E; font-size: 20px; }
.m-error { color: #D81E2E; font-size: 13px; margin: 0 18px; }
.m-count { text-align: center; font-size: 12px; color: #9A9EA3; margin-top: 20px; }
.m-empty { text-align: center; padding: 120px 24px 60px; }
.m-empty-icon { width: 92px; height: 92px; margin: 0 auto 22px; border-radius: 24px; background: #ECEFF2; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; padding: 20px; }
.m-empty-icon i { border: 5px solid #AFB6BD; border-radius: 8px; display: block; }
.m-empty h3 { font-size: 18px; color: #242629; margin-bottom: 10px; }
.m-empty p { font-size: 13px; color: #9A9EA3; line-height: 1.8; }
</style>
