<template>
  <form class="auth-form" @submit.prevent="emit('submit')">
    <div class="field">
      <label for="login-username">用户名</label>
      <input
        id="login-username"
        :value="username"
        autocomplete="username"
        placeholder="请输入账号"
        @input="emit('update:username', ($event.target as HTMLInputElement).value)"
      />
    </div>
    <div class="field">
      <label for="login-password">密码</label>
      <div class="password-field">
        <input
          id="login-password"
          :type="showPassword ? 'text' : 'password'"
          :value="password"
          autocomplete="current-password"
          placeholder="请输入密码"
          @input="emit('update:password', ($event.target as HTMLInputElement).value)"
          @keyup.enter="emit('submit')"
        />
        <button
          class="pwd-toggle"
          type="button"
          :aria-label="showPassword ? '隐藏密码' : '显示密码'"
          @click="showPassword = !showPassword"
        >
          <svg v-if="showPassword" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M2 12c1-2.5 5-7 10-7s9 4.5 10 7c-1 2.5-5 7-10 7S3 14.5 2 12Z" />
            <circle cx="12" cy="12" r="3" />
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M3 3l18 18" />
            <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
            <path d="M9.4 5.2A10.8 10.8 0 0 1 12 5c5 0 9 4.5 10 7-.5 1.2-1.5 2.8-3 4.1" />
            <path d="M6.2 6.7C4.3 8.1 3 10.2 2 12c1 2.5 5 7 10 7 1.5 0 2.9-.3 4.1-.9" />
          </svg>
        </button>
      </div>
    </div>
    <div v-if="error" class="msg err">{{ error }}</div>
    <button class="btn primary" type="submit" :disabled="loading">
      {{ loading ? '登录中…' : '登 录' }}
    </button>
  </form>
</template>

<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  username: string
  password: string
  loading: boolean
  error?: string
}>()

const emit = defineEmits<{
  'update:username': [value: string]
  'update:password': [value: string]
  submit: []
}>()

const showPassword = ref(false)
</script>
