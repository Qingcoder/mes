<template>
  <teleport to="body">
    <div v-if="visible" class="scanner-mask" @click.self="onMaskClick">
      <div class="scanner-card">
        <div class="scanner-head">
          <h3>扫描序列号</h3>
          <button class="scanner-x" title="关闭" @click="close">✕</button>
        </div>

        <div class="scanner-viewport" :class="hintTone">
          <video ref="videoEl" playsinline muted autoplay></video>
          <div class="scanner-shade"></div>
          <div class="scanner-frame">
            <i class="corner tl"></i><i class="corner tr"></i>
            <i class="corner bl"></i><i class="corner br"></i>
            <i class="scan-line"></i>
          </div>
          <div class="scanner-hint" :class="hintTone">{{ hint }}</div>
        </div>

        <div v-if="error" class="scanner-error">{{ error }}</div>

        <div v-if="manualMode" class="manual-box">
          <label>手动输入序列号</label>
          <input v-model="manualValue" placeholder="16 位字母或数字" @keyup.enter="submitManual" />
          <button class="btn primary" type="button" @click="submitManual">确认</button>
        </div>

        <input ref="photoInput" class="photo-input" type="file" accept="image/*" capture="environment" @change="onPhotoChange" />
        <input ref="albumInput" class="photo-input" type="file" accept="image/*" @change="onPhotoChange" />

        <div class="scanner-actions">
          <button class="btn primary" type="button" :disabled="photoBusy" @click="pickPhoto('camera')">
            {{ photoBusy ? '识别中…' : '拍照识别' }}
          </button>
          <button v-if="flashSupported" class="btn" type="button" @click="toggleFlash">{{ flashEnabled ? '关闭闪光' : '开启闪光' }}</button>
          <button class="btn" type="button" @click="pickPhoto('album')">相册</button>
          <button class="btn" type="button" @click="manualMode = !manualMode">手动输入</button>
          <button class="btn ghost" type="button" @click="restart">重试</button>
        </div>
        <p class="scanner-foot">将条码 / 二维码放入框内，保持 10–20cm、标签平整无反光</p>
      </div>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { nextTick, onUnmounted, ref } from 'vue'
import { BarcodeFormat, BrowserMultiFormatReader } from '@zxing/browser'
import { DecodeHintType } from '@zxing/library'

const emit = defineEmits<{
  (e: 'result', payload: { text: string; format: string }): void
  (e: 'close'): void
}>()

const visible = ref(false)
const videoEl = ref<HTMLVideoElement | null>(null)
const hint = ref('正在启动相机…')
const hintTone = ref<'default' | 'scanning' | 'success' | 'error'>('scanning')
const error = ref('')
const flashSupported = ref(false)
const flashEnabled = ref(false)
const photoInput = ref<HTMLInputElement | null>(null)
const albumInput = ref<HTMLInputElement | null>(null)
const photoBusy = ref(false)
const manualMode = ref(false)
const manualValue = ref('')

let reader: BrowserMultiFormatReader | null = null
let controls: any = null
let stream: MediaStream | null = null
let misses = 0
let decoded = false
let preferAlbum = false

function decodeHints(): Map<DecodeHintType, any> {
  return new Map([
    [DecodeHintType.POSSIBLE_FORMATS, [BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.QR_CODE]],
    [DecodeHintType.TRY_HARDER, true],
    [DecodeHintType.CHARACTER_SET, 'UTF-8'],
  ])
}

function completeScan(text: string, format: string) {
  if (!text) return
  try { navigator.vibrate?.(60) } catch { /* 不支持振动时忽略 */ }
  hint.value = '识别成功'
  hintTone.value = 'success'
  emit('result', { text, format })
  window.setTimeout(close, 120)
}

function gradedHint(count: number): string {
  if (count < 25) return '正在识别，请对准条码…'
  if (count < 60) return '识别困难：请保持画面稳定，标签放平，必要时开启闪光'
  return '仍未识别：请检查光线、距离（10–20cm）与标签是否污损'
}

function describeCameraError(e: any): string {
  const name = e?.name || ''
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return '相机权限被拒绝。请在浏览器地址栏或系统设置中允许相机，然后重试。'
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return '未检测到摄像头，请确认设备具备后置摄像头。'
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return '摄像头被其他应用占用，请关闭其他相机应用后重试。'
  }
  return '摄像头启动失败：' + (e?.message || '请检查浏览器权限')
}

async function start() {
  error.value = ''
  hint.value = '正在启动相机…'
  hintTone.value = 'scanning'
  misses = 0
  decoded = false
  if (!window.isSecureContext) {
    error.value = '实时相机需要 HTTPS；当前页面不是安全上下文，请点击“拍照识别”或“相册”。'
    hintTone.value = 'error'
    return
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    error.value = '当前浏览器不支持实时相机，请点击“拍照识别”使用系统相机。'
    hintTone.value = 'error'
    return
  }
  try {
    reader = new BrowserMultiFormatReader(decodeHints())
    await nextTick()
    if (!videoEl.value) return
    const constraints: MediaStreamConstraints = {
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 1920 },
        height: { ideal: 1080 },
        advanced: [{ focusMode: 'continuous' } as any],
      },
      audio: false,
    }
    controls = await reader.decodeFromConstraints(constraints, videoEl.value, (result: any) => {
      if (decoded) return
      const text = result?.getText?.()
      if (text) {
        decoded = true
        completeScan(String(text).trim(), String(result.getBarcodeFormat?.() || 'BARCODE'))
        return
      }
      misses++
      hint.value = gradedHint(misses)
    })
    stream = videoEl.value.srcObject as MediaStream | null
    const track: any = stream?.getVideoTracks?.()[0]
    flashSupported.value = !!track?.getCapabilities?.()?.torch
    if (track?.getCapabilities?.()?.focusMode?.includes?.('continuous')) {
      await track.applyConstraints({ advanced: [{ focusMode: 'continuous' }] })
    }
    hint.value = '将条码放入框内，保持 10–20cm'
    hintTone.value = 'default'
  } catch (e: any) {
    error.value = describeCameraError(e)
    hintTone.value = 'error'
    stop()
  }
}

function pickPhoto(kind: 'camera' | 'album') {
  if (photoBusy.value) return
  error.value = ''
  hintTone.value = 'scanning'
  hint.value = '正在识别图片…'
  const target = kind === 'album' ? albumInput.value : photoInput.value
  target?.click()
}

async function onPhotoChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  error.value = ''
  hint.value = '正在识别图片…'
  hintTone.value = 'scanning'
  photoBusy.value = true
  const url = URL.createObjectURL(file)
  try {
    const decoder = new BrowserMultiFormatReader(decodeHints())
    const result: any = await decoder.decodeFromImageUrl(url)
    const text = result?.getText?.()
    if (!text) throw new Error('未识别到条码')
    completeScan(String(text).trim(), String(result.getBarcodeFormat?.() || 'BARCODE'))
  } catch {
    error.value = '未识别到条码。请让标签平整、正对镜头、光线充足后重新拍照，或改用手动输入。'
    hint.value = '可重新拍照或手动输入'
    hintTone.value = 'error'
  } finally {
    URL.revokeObjectURL(url)
    input.value = ''
    photoBusy.value = false
  }
}

function submitManual() {
  const text = String(manualValue.value || '').normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase()
  if (!text || !/^[A-Z0-9]{16}$/.test(text)) {
    error.value = '请输入 16 位字母或数字，空格和横杠会自动去除。'
    hintTone.value = 'error'
    return
  }
  completeScan(text, 'MANUAL')
}

function stop() {
  controls?.stop?.(); controls = null
  reader = null
  if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null }
  if (videoEl.value) videoEl.value.srcObject = null
  flashSupported.value = false; flashEnabled.value = false
}

function open(photoOnly = false) {
  visible.value = true
  manualMode.value = false
  manualValue.value = ''
  preferAlbum = photoOnly
  if (photoOnly) pickPhoto('album')
  else void start()
}

function onMaskClick() {
  if (!manualMode.value) close()
}

function close() {
  stop()
  visible.value = false
  emit('close')
}

function restart() {
  stop()
  error.value = ''
  manualMode.value = false
  void start()
}

async function toggleFlash() {
  const track: any = stream?.getVideoTracks?.()[0]
  if (!track?.getCapabilities?.()?.torch) { error.value = '当前设备或浏览器不支持闪光灯控制'; return }
  try {
    await track.applyConstraints({ advanced: [{ torch: !flashEnabled.value }] })
    flashEnabled.value = !flashEnabled.value
    hint.value = flashEnabled.value ? '闪光灯已开启' : '闪光灯已关闭'
    hintTone.value = 'default'
  } catch { error.value = '闪光灯控制失败，请手动增加环境光线' }
}

defineExpose({ open, close })
onUnmounted(stop)
</script>

<style scoped>
.scanner-mask { position: fixed; inset: 0; z-index: 2000; background: rgba(4,8,18,.78); display: flex; align-items: center; justify-content: center; padding: 18px; }
.scanner-card { width: 100%; max-width: 430px; max-height: min(92dvh, 760px); overflow: auto; background: #fff; border-radius: 16px; padding: 18px; box-shadow: 0 24px 70px rgba(0,0,0,.45); }
.scanner-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.scanner-head h3 { margin: 0; font-size: 18px; color: #242629; }
.scanner-x { border: 0; background: transparent; color: #8B8F94; font-size: 17px; cursor: pointer; }
.scanner-viewport { position: relative; border-radius: 12px; overflow: hidden; background: #05070A; }
.scanner-viewport video { display: block; width: 100%; height: clamp(200px, 42dvh, 300px); object-fit: cover; }
.scanner-shade { position: absolute; inset: 0; background: rgba(4,8,18,.34); pointer-events: none; }
.scanner-frame { position: absolute; inset: 34px 28px; pointer-events: none; }
.corner { position: absolute; width: 30px; height: 30px; border-color: #E61736; border-style: solid; border-width: 0; }
.corner.tl { top: 0; left: 0; border-top-width: 4px; border-left-width: 4px; border-radius: 6px 0 0 0; }
.corner.tr { top: 0; right: 0; border-top-width: 4px; border-right-width: 4px; border-radius: 0 6px 0 0; }
.corner.bl { bottom: 0; left: 0; border-bottom-width: 4px; border-left-width: 4px; border-radius: 0 0 0 6px; }
.corner.br { bottom: 0; right: 0; border-bottom-width: 4px; border-right-width: 4px; border-radius: 0 0 6px 0; }
.scan-line { position: absolute; left: 8px; right: 8px; height: 2px; background: #E61736; box-shadow: 0 0 12px rgba(230,23,54,.8); animation: scan 2.2s ease-in-out infinite; }
@keyframes scan { 0%,100% { top: 12%; } 50% { top: 86%; } }
.scanner-hint { position: absolute; left: 12px; right: 12px; bottom: 12px; text-align: center; color: #fff; font-size: 12px; text-shadow: 0 1px 5px #000; pointer-events: none; }
.scanner-hint.success { color: #7BE0A6; }
.scanner-hint.error { color: #FF9AA7; }
.scanner-error { margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: #FDECEA; color: #E61736; font-size: 12px; line-height: 1.6; }
.manual-box { margin-top: 12px; display: grid; gap: 7px; padding: 12px; border: 1px solid #E6E8EB; border-radius: 10px; background: #F8F9FA; }
.manual-box label { font-size: 12px; color: #484B4E; font-weight: 600; }
.manual-box input { height: 40px; border: 1px solid #DCDFE3; border-radius: 8px; padding: 0 12px; font-size: 15px; font-family: Consolas, Menlo, monospace; }
.photo-input { display: none; }
.scanner-actions { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 9px; margin-top: 12px; }
.btn { height: 42px; border-radius: 9px; border: 1px solid #E6E8EB; background: #fff; color: #484B4E; font-size: 14px; font-weight: 600; cursor: pointer; }
.btn.primary { background: #E61736; border-color: #E61736; color: #fff; }
.btn.ghost { background: transparent; color: #8C9199; }
.btn:disabled { opacity: .55; cursor: not-allowed; }
.scanner-foot { margin: 10px 0 0; text-align: center; color: #8C9199; font-size: 11px; }
</style>
