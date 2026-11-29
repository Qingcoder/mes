<template>
  <teleport to="body">
    <div v-if="visible" class="scanner-mask">
      <div class="scanner-shell">
        <div class="scanner-viewport" :class="hintTone" @click="focusOnTap">
          <video ref="videoEl" playsinline muted autoplay></video>
          <div class="scanner-shade"></div>
          <div class="scanner-frame">
            <i class="corner tl"></i><i class="corner tr"></i>
            <i class="corner bl"></i><i class="corner br"></i>
            <i class="scan-line"></i>
            <span class="frame-hint">{{ hint }}</span>
          </div>
          <button class="scanner-x" type="button" aria-label="关闭扫描" @click="close">✕</button>
        </div>

        <div class="scanner-panel">
          <div v-if="error" class="scanner-error">{{ error }}</div>

          <div v-if="manualMode" class="manual-box">
            <label>手动输入序列号</label>
            <div class="manual-row">
              <input v-model="manualValue" placeholder="请输入或粘贴序列号" @keyup.enter="submitManual" />
              <button type="button" @click="submitManual">确认</button>
            </div>
          </div>

          <input ref="photoInput" class="photo-input" type="file" accept="image/*" capture="environment" @change="onPhotoChange" />
          <input ref="albumInput" class="photo-input" type="file" accept="image/*" @change="onPhotoChange" />

          <button class="btn primary" type="button" :disabled="photoBusy" @click="pickPhoto('camera')">
            {{ photoBusy ? '识别中…' : '拍照识别' }}
          </button>
          <div class="scanner-actions">
            <button class="btn" type="button" :disabled="!flashSupported" @click="toggleFlash">{{ flashEnabled ? '关闭闪光' : '开启闪光' }}</button>
            <button class="btn" type="button" @click="pickPhoto('album')">相册</button>
            <button class="btn" type="button" @click="manualMode = !manualMode">{{ manualMode ? '收起输入' : '手动输入' }}</button>
          </div>
          <button v-if="error" class="btn ghost" type="button" @click="restart">重试识别</button>
          <p class="scanner-foot">将条码 / 二维码放入框内，保持 10–20cm、标签平整无反光</p>
          <p v-if="diagnostic" class="scanner-diagnostic">{{ diagnostic }}</p>
        </div>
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
const diagnostic = ref('')

let reader: BrowserMultiFormatReader | null = null
let controls: any = null
let stream: MediaStream | null = null
let misses = 0
let decoded = false
let preferAlbum = false

const SUPPORTED_FORMATS = [
  BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.CODE_93,
  BarcodeFormat.CODABAR, BarcodeFormat.ITF, BarcodeFormat.EAN_13,
  BarcodeFormat.UPC_A, BarcodeFormat.QR_CODE, BarcodeFormat.DATA_MATRIX,
  BarcodeFormat.PDF_417, BarcodeFormat.AZTEC,
]

function decodeHints(): Map<DecodeHintType, any> {
  return new Map([
    [DecodeHintType.POSSIBLE_FORMATS, SUPPORTED_FORMATS],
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
        width: { ideal: 2560 },
        height: { ideal: 1440 },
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

const NATIVE_FORMATS = [
  'code_128', 'code_39', 'code_93', 'codabar', 'itf',
  'ean_13', 'upc_a', 'qr_code', 'data_matrix', 'pdf417', 'aztec',
]

async function tryNativeDetector(image: HTMLImageElement): Promise<{ text: string; format: string } | null> {
  const Ctor = (window as any).BarcodeDetector
  if (!Ctor) return null
  try {
    const detector = new Ctor({ formats: NATIVE_FORMATS })
    const codes = await detector.detect(image)
    const hit = codes?.[0]
    if (hit?.rawValue) return { text: String(hit.rawValue), format: String(hit.format || '原生识别') }
  } catch { /* 设备不支持部分格式时回退 zxing */ }
  return null
}

function imageVariant(image: HTMLImageElement, mode: 'enlarge' | 'gray' | 'binary'): string {
  const canvas = document.createElement('canvas')
  const scale = 2
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale))
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale))
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return ''
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
  if (mode !== 'enlarge') {
    const data = ctx.getImageData(0, 0, canvas.width, canvas.height)
    for (let i = 0; i < data.data.length; i += 4) {
      const gray = Math.round(data.data[i] * 0.299 + data.data[i + 1] * 0.587 + data.data[i + 2] * 0.114)
      const value = mode === 'binary' ? (gray > 150 ? 245 : 10) : gray
      data.data[i] = value; data.data[i + 1] = value; data.data[i + 2] = value
    }
    ctx.putImageData(data, 0, 0)
  }
  return canvas.toDataURL('image/png')
}

async function decodeImageVariant(decoder: BrowserMultiFormatReader, url: string) {
  try {
    const result: any = await decoder.decodeFromImageUrl(url)
    const text = result?.getText?.()
    if (text) return { text: String(text), format: String(result.getBarcodeFormat?.() || '条码') }
  } catch { /* 当前档位失败，继续下一档 */ }
  return null
}

async function onPhotoChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  error.value = ''
  hint.value = '正在识别图片…'
  hintTone.value = 'scanning'
  photoBusy.value = true
  diagnostic.value = ''
  const url = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = url
    if (image.decode) await image.decode()
    else await new Promise<void>((resolve, reject) => { image.onload = () => resolve(); image.onerror = reject })

    const attempts: string[] = ['原生识别', '原图', '放大', '灰度增强', '二值化']
    const native = await tryNativeDetector(image)
    if (native) { diagnostic.value = `引擎：${native.format}`; completeScan(native.text, native.format); return }

    const decoder = new BrowserMultiFormatReader(decodeHints())
    const variants = [
      ['原图', url],
      ['放大', imageVariant(image, 'enlarge')],
      ['灰度增强', imageVariant(image, 'gray')],
      ['二值化', imageVariant(image, 'binary')],
    ] as const
    for (const [label, source] of variants) {
      if (!source) continue
      const hit = await decodeImageVariant(decoder, source)
      if (hit) { diagnostic.value = `引擎：zxing · ${label}`; completeScan(hit.text, hit.format); return }
    }
    diagnostic.value = `尝试：${attempts.join(' → ')}；未识别，请重拍或手动输入`
    throw new Error('未识别到条码')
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
  const text = String(manualValue.value || '').trim()
  if (!text) {
    error.value = '请输入序列号内容后再确认。'
    hintTone.value = 'error'
    return
  }
  completeScan(text, '手动输入')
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

function focusOnTap() {
  const track: any = stream?.getVideoTracks?.()[0]
  if (!track?.applyConstraints) return
  try { void track.applyConstraints({ advanced: [{ focusMode: 'singleShot' } as any] }) } catch { /* 设备不支持点按对焦时忽略 */ }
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
.scanner-mask { position: fixed; inset: 0; z-index: 2000; background: rgba(4,8,18,.94); display: flex; align-items: stretch; justify-content: center; }
.scanner-shell { width: 100%; max-width: 430px; height: 100%; display: flex; flex-direction: column; }
.scanner-viewport { position: relative; flex: 1; min-height: 0; overflow: hidden; background: #05070A; }
.scanner-viewport video { display: block; width: 100%; height: 100%; object-fit: cover; }
.scanner-shade { position: absolute; inset: 0; background: rgba(4,8,18,.55); pointer-events: none; }
.scanner-frame { position: absolute; width: 78%; height: 58%; left: 11%; top: 18%; pointer-events: none; }
.corner { position: absolute; width: 24px; height: 24px; border-color: #E61736; border-style: solid; border-width: 0; }
.corner.tl { top: 0; left: 0; border-top-width: 4px; border-left-width: 4px; border-radius: 8px 0 0 0; }
.corner.tr { top: 0; right: 0; border-top-width: 4px; border-right-width: 4px; border-radius: 0 8px 0 0; }
.corner.bl { bottom: 0; left: 0; border-bottom-width: 4px; border-left-width: 4px; border-radius: 0 0 0 8px; }
.corner.br { bottom: 0; right: 0; border-bottom-width: 4px; border-right-width: 4px; border-radius: 0 0 8px 0; }
.scan-line { position: absolute; left: 8px; right: 8px; height: 2px; background: rgba(230,23,54,.85); animation: scan 2.2s ease-in-out infinite; }
@keyframes scan { 0%,100% { top: 12%; } 50% { top: 86%; } }
.frame-hint { position: absolute; left: 0; right: 0; bottom: -30px; text-align: center; color: #fff; font-size: 12px; text-shadow: 0 1px 5px #000; }
.scanner-viewport.success .corner { border-color: #1A7A4C; }
.scanner-viewport.success .scan-line { animation: none; top: 50%; background: #1A7A4C; }
.scanner-viewport.success .frame-hint { color: #7BE0A6; }
.scanner-viewport.error .corner { border-color: #E61736; }
.scanner-viewport.error .frame-hint { color: #FF9AA7; }
.scanner-x { position: absolute; top: 16px; right: 16px; z-index: 2; width: 36px; height: 36px; border: 0; border-radius: 50%; background: rgba(255,255,255,.14); color: #fff; font-size: 16px; cursor: pointer; }
.scanner-panel { background: #fff; border-radius: 16px 16px 0 0; padding: 16px 18px 22px; display: grid; gap: 10px; }
.scanner-error { padding: 9px 11px; border-radius: 8px; background: #FDECEA; color: #E61736; font-size: 12px; line-height: 1.6; }
.manual-box { padding: 10px; border: 1px solid #E6E8EB; border-radius: 10px; background: #F8F9FA; }
.manual-box label { display: block; font-size: 12px; color: #484B4E; font-weight: 600; margin-bottom: 6px; }
.manual-row { display: flex; gap: 8px; }
.manual-row input { flex: 1; min-width: 0; height: 40px; border: 1px solid #DCDFE3; border-radius: 8px; padding: 0 12px; font-size: 15px; font-family: Consolas, Menlo, monospace; }
.manual-row button { width: 64px; border: 0; border-radius: 8px; background: #E61736; color: #fff; font-size: 13px; font-weight: 700; cursor: pointer; }
.photo-input { display: none; }
.btn { height: 48px; border-radius: 10px; border: 1px solid #E6E8EB; background: #fff; color: #484B4E; font-size: 14px; font-weight: 600; cursor: pointer; font-family: inherit; }
.btn.primary { width: 100%; background: #E61736; border-color: #E61736; color: #fff; }
.btn.ghost { background: transparent; color: #8C9199; height: 42px; }
.scanner-actions { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 8px; }
.scanner-actions .btn { height: 42px; font-size: 12px; }
.btn:disabled { background: #F2F3F5; border-color: #F2F3F5; color: #B7BCC2; cursor: not-allowed; }
.scanner-foot { margin: 0; text-align: center; color: #8C9199; font-size: 11px; }
.scanner-diagnostic { margin: 0; text-align: center; color: #B7BCC2; font-size: 10px; word-break: break-all; }
</style>
