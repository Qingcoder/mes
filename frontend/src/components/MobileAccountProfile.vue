<template>
  <div v-if="visible" class="map-mask" @click.self="onMaskClick">
    <div class="map-sheet" role="dialog" aria-modal="true">
      <div class="map-head">
        <b>个人资料</b>
        <button type="button" aria-label="关闭" @click="emit('close')">✕</button>
      </div>
      <div class="map-avatar">{{ form.avatar || form.name?.slice(0, 1) || '用' }}</div>
      <label>头像标识</label>
      <input v-model="form.avatar" maxlength="4" placeholder="留空取昵称首字" />
      <label>昵称</label>
      <input v-model="form.name" maxlength="64" placeholder="请输入昵称" />
      <label>登录账号</label>
      <input :value="form.username" readonly class="readonly" />
      <label>角色</label>
      <input :value="roleLabel" readonly class="readonly" />
      <p v-if="error" class="map-error">{{ error }}</p>
      <div class="map-actions">
        <button class="btn cancel" type="button" @click="emit('close')">取消</button>
        <button class="btn primary" type="button" :disabled="saving" @click="save">保存</button>
      </div>
      <p class="map-tip">登录账号和角色由管理员维护，这里只能修改昵称和头像标识。</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { api, setUser } from '../api'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ close: [] }>()

const form = reactive<any>({ username: '', name: '', avatar: '', role: '' })
const saving = ref(false)
const error = ref('')
const roleLabel = computed(() => {
  const map: Record<string, string> = { admin: '系统管理员', role_001: '操作员', role_002: '一级角色' }
  const role = String(form.role || '')
  return map[role] || role || '—'
})

watch(() => props.visible, async (open) => {
  if (!open) return
  error.value = ''
  try {
    const profile: any = await api.accountProfile()
    form.username = profile.username || ''
    form.name = profile.name || profile.username || ''
    form.avatar = profile.avatar || ''
    form.role = profile.role || ''
  } catch (e: any) { error.value = e.message || '资料加载失败' }
})

function onMaskClick() {
  if (!saving.value) emit('close')
}

async function save() {
  const name = String(form.name || '').trim()
  const avatar = String(form.avatar || '').trim()
  if (!name) { error.value = '昵称不能为空'; return }
  if (name.length > 64) { error.value = '昵称不能超过 64 字符'; return }
  if (avatar.length > 4) { error.value = '头像标识不能超过 4 字符'; return }
  saving.value = true
  error.value = ''
  try {
    const result: any = await api.updateAccountProfile({ name, avatar })
    setUser({
      username: result.username || form.username,
      name: result.name || name,
      role: result.role || form.role,
      avatar: result.avatar || avatar,
    })
    form.name = result.name || name
    form.avatar = result.avatar || avatar
    emit('close')
  } catch (e: any) { error.value = e.message || '保存失败' }
  finally { saving.value = false }
}
</script>

<style scoped>
.map-mask { position: fixed; inset: 0; z-index: 60; background: rgba(20,24,31,.45); display: flex; align-items: flex-end; justify-content: center; }
.map-sheet { width: min(430px, 100%); background: #fff; border-radius: 18px 18px 0 0; padding: 20px 18px 26px; max-height: 88vh; overflow: auto; }
.map-head { display: flex; align-items: center; justify-content: space-between; }
.map-head b { font-size: 18px; color: #242629; }
.map-head button { border: 0; background: transparent; color: #8B8F94; font-size: 17px; cursor: pointer; }
.map-avatar { width: 54px; height: 54px; border-radius: 50%; background: #E8EAED; color: #4A4E52; display: grid; place-items: center; font-size: 18px; font-weight: 700; margin: 14px auto 6px; }
label { display: block; font-size: 13px; color: #33373A; font-weight: 600; margin: 14px 0 6px; }
input { width: 100%; height: 42px; border: 1px solid #DCDFE3; border-radius: 8px; padding: 0 12px; font-size: 14px; font-family: inherit; }
.readonly { background: #F4F5F7; color: #8B8F94; }
.map-error { margin-top: 10px; padding: 9px 10px; border-radius: 7px; background: #FDECEA; color: #D81E2E; font-size: 12px; }
.map-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 18px; }
.btn { height: 44px; border-radius: 9px; font-size: 15px; font-weight: 700; cursor: pointer; }
.btn.cancel { background: #fff; border: 1px solid #DDE0E4; color: #4A4E52; }
.btn.primary { background: #E61736; border: 1px solid #E61736; color: #fff; }
.btn:disabled { opacity: .55; }
.map-tip { margin-top: 14px; font-size: 11px; color: #9A9EA3; line-height: 1.6; text-align: center; }
</style>
