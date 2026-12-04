<template>
  <span class="copy-field">
    <span class="copy-value" :class="{ mono }">{{ value }}</span>
    <button class="copy-btn" type="button" :aria-label="`复制${label || value}`" :title="`复制${label || value}`" @click.stop="copy">
      ⧉
    </button>
    <span v-if="copied" class="copy-tip">已复制</span>
  </span>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const props = withDefaults(defineProps<{ value: string; label?: string; mono?: boolean }>(), { mono: true })
const copied = ref(false)
let timer = 0

async function copy() {
  const text = String(props.value ?? '')
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const input = document.createElement('textarea')
    input.value = text
    document.body.appendChild(input)
    input.select()
    document.execCommand('copy')
    document.body.removeChild(input)
  }
  copied.value = true
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { copied.value = false }, 1400)
}
</script>

<style scoped>
.copy-field { display: inline-flex; align-items: center; gap: 5px; position: relative; }
.copy-value { overflow-wrap: anywhere; }
.copy-btn { border: 0; background: transparent; color: var(--dm-text-3, #8C9199); cursor: pointer; font-size: 12px; padding: 2px 4px; border-radius: 4px; line-height: 1; }
.copy-btn:hover { color: var(--dm-red-500, #E61736); background: var(--dm-red-50, #FDECEA); }
.copy-tip { position: absolute; bottom: 100%; right: 0; background: var(--dm-text-1, #2B2E31); color: #fff; font-size: 11px; padding: 3px 7px; border-radius: 4px; white-space: nowrap; }
</style>
