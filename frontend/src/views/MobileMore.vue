<template>
  <div class="mx-page">
    <header class="mx-head">
      <button class="mx-back" type="button" aria-label="返回" @click="router.back()">‹</button>
      <h1>其他</h1>
      <span class="mx-dot"></span>
    </header>

    <section v-for="g in groups" :key="g.key" class="mx-group">
      <h3>{{ g.label }}</h3>
      <div class="mx-grid">
        <router-link v-for="item in g.items" :key="item.path" class="mx-item" :to="item.path">
          <span class="mx-ico">{{ item.icon }}</span><b>{{ item.label }}</b>
        </router-link>
      </div>
    </section>
    <div v-if="!groups.length" class="empty">当前账号暂无其他模块权限</div>

    <nav class="mx-tabbar">
      <router-link class="mx-tab" to="/m/home"><span>🔧</span>站点</router-link>
      <router-link class="mx-tab" to="/m/scope"><span>📦</span>产品</router-link>
      <router-link class="mx-tab" to="/m/me"><span>👤</span>人员</router-link>
      <router-link class="mx-tab active" to="/m/more"><span>⋯</span>其他</router-link>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { sharedPerms } from '../stores/permStore'

const router = useRouter()
const perms = computed(() => sharedPerms.value || [])
const has = (p: string) => perms.value.includes(p) || perms.value.includes('system:role:manage')

const groups = computed(() => {
  const g = []
  const other = [
    { label: '看板', path: '/dashboard', icon: '📊', perm: 'dashboard:view' },
    { label: '工单管理', path: '/wo', icon: '📋', perm: 'wo:view' },
    { label: '数据查询', path: '/query', icon: '🔍', perm: 'query:view' },
    { label: '设备管理', path: '/machine', icon: '⚙️', perm: 'machine:manage' },
    { label: '物料管理', path: '/material', icon: '📦', perm: 'material:manage' },
    { label: '工艺管理', path: '/method', icon: '🛠️', perm: 'method:manage' },
    { label: '环境配置', path: '/environment', icon: '🌤️', perm: 'environment:manage' },
  ].filter(x => has(x.perm))
  if (other.length) g.push({ key: 'others', label: '其他', items: other })

  const people = [
    { label: '人员管理', path: '/person', icon: '👥', perm: 'person:manage' },
    { label: '角色权限', path: '/roles', icon: '🔑', perm: 'system:role:manage' },
  ].filter(x => has(x.perm))
  if (people.length) g.push({ key: 'people', label: '人员', items: people })
  return g
})
</script>

<style scoped>
.mx-page { min-height: 100vh; background: var(--dm-bg, #F5F6F8); color: var(--dm-text-1, #2B2E31); padding-bottom: 76px; }
.mx-head { display: flex; align-items: center; gap: 10px; padding: 16px; }
.mx-head h1 { flex: 1; text-align: center; font-size: 17px; }
.mx-back { width: 34px; height: 34px; border: 1px solid var(--dm-border); background: #fff; border-radius: 10px; font-size: 20px; cursor: pointer; }
.mx-dot { width: 34px; }
.mx-group { margin: 0 16px 14px; }
.mx-group h3 { margin: 0 0 8px; font-size: 13px; color: var(--dm-text-2); }
.mx-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.mx-item { display: flex; align-items: center; gap: 8px; background: var(--dm-card, #fff); border: 1px solid var(--dm-border); border-radius: 12px; padding: 14px; text-decoration: none; color: inherit; font-size: 13px; }
.mx-ico { font-size: 18px; }
.mx-tabbar { position: fixed; left: 0; right: 0; bottom: 0; display: flex; border-top: 1px solid var(--dm-border); background: #fff; padding: 8px 0 14px; }
.mx-tab { flex: 1; text-align: center; color: var(--dm-text-3, #8C9199); font-size: 11px; text-decoration: none; }
.mx-tab span { display: block; font-size: 20px; }
.mx-tab.active { color: var(--dm-red-500, #E61736); font-weight: 600; }
</style>
