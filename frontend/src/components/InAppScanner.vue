<template>
  <teleport to="body">
    <div v-if="visible" class="scanner-mask">
      <div class="scanner-shell">
        <div class="scanner-viewport" :class="hintTone" @click="focusOnTap">
          <video ref="videoEl" playsinline muted autoplay></video>
          <div class="scanner-shade"></div>
          <div ref="frameEl" class="scanner-frame">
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
import { nextTick, onUnmounted, onMounted, ref } from 'vue'
import { BarcodeFormat, BrowserMultiFormatReader } from '@zxing/browser'
import { DecodeHintType } from '@zxing/library'
import { prepareZXingModule, readBarcodes } from 'zxing-wasm/reader'

const props = withDefaults(defineProps<{
  /** 连续扫码：命中后不关闭，短暂锁定后自动复位等待下一件 */
  continuous?: boolean
  /** 出口归一化：sn = NFKC + 去分隔符 + 大写；none = 原样透传 */
  normalize?: 'sn' | 'none'
}>(), { continuous: false, normalize: 'none' })

const emit = defineEmits<{
  (e: 'result', payload: { text: string; format: string }): void
  (e: 'close'): void
  (e: 'metrics', payload: { engine: string; ms: number; misses: number }): void
}>()

const visible = ref(false)
const videoEl = ref<HTMLVideoElement | null>(null)
const frameEl = ref<HTMLElement | null>(null)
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
let stream: MediaStream | null = null
let scanTimer = 0
let decoding = false
let misses = 0
let decoded = false
let lastText = ''
let lastAt = 0
let nativeFailures = 0

const SUPPORTED_FORMATS = [
  BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.CODE_93,
  BarcodeFormat.CODABAR, BarcodeFormat.ITF, BarcodeFormat.EAN_13,
  BarcodeFormat.UPC_A, BarcodeFormat.QR_CODE, BarcodeFormat.DATA_MATRIX,
  BarcodeFormat.PDF_417, BarcodeFormat.AZTEC,
]
const NATIVE_FORMATS = [
  'code_128', 'code_39', 'code_93', 'codabar', 'itf',
  'ean_13', 'upc_a', 'qr_code', 'data_matrix', 'pdf417', 'aztec',
]

prepareZXingModule({
  overrides: {
    locateFile: (path: string, prefix: string) =>
      path.endsWith('.wasm') ? `${import.meta.env.BASE_URL}zxing_reader.wasm` : `${prefix}${path}`,
  } as any,
})

const DEEP_OPTIONS = {
  tryHarder: true,
  tryRotate: true,
  tryInvert: true,
  tryDownscale: true,
  formats: ['AllReadable'],
  maxNumberOfSymbols: 1,
} as any

const scanStats = { attempts: 0, hits: 0, byEngine: { native: 0, wasmFast: 0, wasmDeep: 0, js: 0 } as Record<string, number> }

/** 统一复位扫码状态：修复「相册识别在相机成功一次后永久失效」 */
function resetScanState() {
  decoded = false
  lastText = ''
  lastAt = 0
  misses = 0
  nativeFailures = 0
  decoding = false
  hint.value = ''
  hintTone.value = 'default'
  diagnostic.value = ''
  error.value = ''
}

let wasmWorker: Worker | null = null
let wasmRequestId = 0
const wasmPending = new Map<number, (result: { text: string; format: string } | null) => void>()

function getWasmWorker(): Worker | null {
  if (wasmWorker) return wasmWorker
  try {
    wasmWorker = new Worker(new URL('../workers/barcode.worker.ts', import.meta.url), { type: 'module' })
    wasmWorker.onmessage = (event: MessageEvent<{ id: number; result: { text: string; format: string } | null }>) => {
      const resolve = wasmPending.get(event.data.id)
      if (!resolve) return
      wasmPending.delete(event.data.id)
      resolve(event.data.result)
    }
    wasmWorker.onerror = () => {
      wasmPending.forEach(resolve => resolve(null))
      wasmPending.clear()
      // 自愈：终止并置空实例，下次调用重建，避免解码永久停摆
      try { wasmWorker?.terminate() } catch { /* 已终止 */ }
      wasmWorker = null
    }
  } catch {
    wasmWorker = null
  }
  return wasmWorker
}

function decodeHints(): Map<DecodeHintType, any> {
  const hints = new Map<DecodeHintType, any>()
  hints.set(DecodeHintType.POSSIBLE_FORMATS, SUPPORTED_FORMATS)
  hints.set(DecodeHintType.TRY_HARDER, true)
  hints.set(DecodeHintType.CHARACTER_SET, 'UTF-8')
  return hints
}

function normalizeOut(raw: string): string {
  const text = String(raw || '').trim()
  if (props.normalize !== 'sn') return text
  // 统一出口归一化：全角转半角、去分隔符、转大写（与 SN 校验口径一致）
  return text.normalize('NFKC').replace(/[\s\-_—]+/g, '').toUpperCase()
}

function completeScan(rawText: string, format: string) {
  if (!rawText) return
  const text = normalizeOut(rawText)
  if (!text) return
  try { navigator.vibrate?.(60) } catch { /* 不支持振动时忽略 */ }
  hint.value = '识别成功'
  hintTone.value = 'success'
  diagnostic.value = `引擎：${format}`
  scanStats.hits++
  emit('result', { text, format })
  if (props.continuous) {
    // 连续模式：锁 800ms 防重复触发同一码，然后自动复位等下一件
    window.setTimeout(() => {
      if (!visible.value) return
      decoded = false
      lastText = ''
      lastAt = 0
      hint.value = '请扫描下一个条码'
      hintTone.value = 'default'
      diagnostic.value = ''
    }, 800)
  } else {
    window.setTimeout(close, 120)
  }
}

function acceptHit(hit: { text: string; format: string } | null) {
  if (!hit || decoded || !hit.text) return false
  const now = Date.now()
  if (hit.text === lastText && now - lastAt < 1000) return false
  lastText = hit.text; lastAt = now
  decoded = true
  completeScan(hit.text, hit.format)
  return true
}

function gradedHint(count: number): string {
  if (count < 25) return '正在识别，请对准条码…'
  if (count < 60) return '识别困难：请保持画面稳定，标签放平，必要时开启闪光'
  return '仍未识别：可点“拍照识别”做高清识别，或手动输入'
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

let nativeDetector: any = null
function getNativeDetector() {
  const Ctor = (window as any).BarcodeDetector
  if (!Ctor) return null
  if (!nativeDetector) {
    try { nativeDetector = new Ctor({ formats: NATIVE_FORMATS }) }
    catch { try { nativeDetector = new Ctor() } catch { nativeDetector = null } }
  }
  return nativeDetector
}

async function decodeWithNative(source: CanvasImageSource): Promise<{ text: string; format: string } | null> {
  const detector = getNativeDetector()
  if (!detector) return null
  try {
    const codes = await detector.detect(source)
    const hit = codes?.[0]
    if (hit?.rawValue) {
      nativeFailures = 0
      return { text: String(hit.rawValue), format: String(hit.format || '原生识别') }
    }
  } catch { /* 设备不支持该格式时回退 WASM */ }
  nativeFailures++
  return null
}

async function decodeWithWasm(
  source: HTMLCanvasElement | ImageBitmap,
  profile: 'fast' | 'deep' = 'deep',
): Promise<{ text: string; format: string } | null> {
  try {
    const worker = getWasmWorker()
    const id = ++wasmRequestId
    const result = await new Promise<{ text: string; format: string } | null>((resolve) => {
      // 超时兜底：3s 未回包视为失败并清理 pending，防止 decoding 永久为 true
      const timer = window.setTimeout(() => {
        if (!wasmPending.has(id)) return
        wasmPending.delete(id)
        resolve(null)
      }, 3000)
      wasmPending.set(id, (v) => { window.clearTimeout(timer); resolve(v) })
      if (worker && source instanceof ImageBitmap) {
        const width = source.width
        const height = source.height
        worker.postMessage({ id, profile, bitmap: source, width, height }, [source])
      } else {
        const canvas = source as HTMLCanvasElement
        const ctx = canvas.getContext('2d', { willReadFrequently: true })
        if (!ctx || !worker) { resolve(null); return }
        const buffer = ctx.getImageData(0, 0, canvas.width, canvas.height).data.buffer as ArrayBuffer
        worker.postMessage({ id, profile, buffer, width: canvas.width, height: canvas.height }, [buffer])
      }
    })
    if (result) return result

    // 快速档不做主线程深度兜底，避免实时扫码越跑越慢；只有图片/相册深度档才兜底。
    if (profile === 'deep' && source instanceof HTMLCanvasElement) {
      const ctx = source.getContext('2d', { willReadFrequently: true })
      if (!ctx) return null
      const imageData = ctx.getImageData(0, 0, source.width, source.height)
      const results: any[] = await readBarcodes(imageData, DEEP_OPTIONS)
      const hit = results?.[0]
      if (hit?.text) return { text: String(hit.text), format: String(hit.format || 'WASM识别') }
    }
  } catch { /* WASM 解码失败，继续下一档 */ }
  return null
}

async function decodeWithJs(canvas: HTMLCanvasElement): Promise<{ text: string; format: string } | null> {
  try {
    if (!reader) reader = new BrowserMultiFormatReader(decodeHints())
    const result: any = await reader.decodeFromImageUrl(canvas.toDataURL('image/jpeg', 0.92))
    const text = result?.getText?.()
    if (text) return { text: String(text), format: String(result.getBarcodeFormat?.() || '条码') }
  } catch { /* JS ZXing 兜底失败 */ }
  return null
}

function enhance(data: ImageData, binary = false) {
  const pixels = data.data
  for (let i = 0; i < pixels.length; i += 4) {
    const gray = Math.round(pixels[i] * 0.299 + pixels[i + 1] * 0.587 + pixels[i + 2] * 0.114)
    const value = binary ? (gray > 150 ? 245 : 10) : Math.max(0, Math.min(255, Math.round((gray - 128) * 1.35 + 128)))
    pixels[i] = value; pixels[i + 1] = value; pixels[i + 2] = value
  }
}

function videoCrop() {
  const video = videoEl.value
  if (!video || !video.videoWidth || !video.videoHeight) return null
  const vw = video.videoWidth
  const vh = video.videoHeight
  let sx = 0, sy = 0, sw = vw, sh = vh
  const videoRect = video.getBoundingClientRect()
  const frameRect = frameEl.value?.getBoundingClientRect()
  if (videoRect.width && videoRect.height && frameRect) {
    const scale = Math.max(videoRect.width / vw, videoRect.height / vh)
    const shownW = vw * scale
    const shownH = vh * scale
    const offsetX = (videoRect.width - shownW) / 2
    const offsetY = (videoRect.height - shownH) / 2
    sx = Math.max(0, Math.min(vw - 1, (frameRect.left - videoRect.left - offsetX) / scale))
    sy = Math.max(0, Math.min(vh - 1, (frameRect.top - videoRect.top - offsetY) / scale))
    sw = Math.min(vw - sx, frameRect.width / scale)
    sh = Math.min(vh - sy, frameRect.height / scale)
  }
  const zoom = Math.max(0.25, Math.min(2, 960 / Math.max(sw, sh, 1)))
  return { video, sx, sy, sw, sh, width: Math.max(1, Math.round(sw * zoom)), height: Math.max(1, Math.round(sh * zoom)) }
}

async function createVideoBitmap(): Promise<ImageBitmap | null> {
  const crop = videoCrop()
  if (!crop || typeof createImageBitmap !== 'function') return null
  try {
    return await createImageBitmap(crop.video, crop.sx, crop.sy, crop.sw, crop.sh, {
      resizeWidth: crop.width,
      resizeHeight: crop.height,
      resizeQuality: 'low',
    })
  } catch {
    return null
  }
}

function drawVideoFrame(enhanced = false): HTMLCanvasElement | null {
  const crop = videoCrop()
  if (!crop) return null
  const canvas = document.createElement('canvas')
  canvas.width = crop.width
  canvas.height = crop.height
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return null
  ctx.drawImage(crop.video, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, canvas.width, canvas.height)
  if (enhanced) {
    const data = ctx.getImageData(0, 0, canvas.width, canvas.height)
    enhance(data)
    ctx.putImageData(data, 0, 0)
  }
  return canvas
}

function imageToCanvas(image: HTMLImageElement, mode: 'raw' | 'enlarge' | 'gray' | 'binary'): HTMLCanvasElement | null {
  const zoom = mode === 'raw' ? 1 : 2
  const maxSide = 1600
  const naturalZoom = Math.min(zoom, maxSide / Math.max(image.naturalWidth, image.naturalHeight, 1))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(image.naturalWidth * naturalZoom))
  canvas.height = Math.max(1, Math.round(image.naturalHeight * naturalZoom))
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return null
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
  if (mode === 'gray' || mode === 'binary') {
    const data = ctx.getImageData(0, 0, canvas.width, canvas.height)
    enhance(data, mode === 'binary')
    ctx.putImageData(data, 0, 0)
  }
  return canvas
}

async function decodeFrame() {
  if (decoding || !visible.value || decoded) return
  const video = videoEl.value
  if (!video || video.readyState < 2) return
  decoding = true
  const startedAt = performance.now()
  try {
    scanStats.attempts++
    // 统一生成取景框裁剪位图：原生与 WASM 共用，避免整幅画面多码同框时 codes[0] 误取
    let bitmap: ImageBitmap | null = null
    try { bitmap = await createVideoBitmap() } catch { bitmap = null }

    if (nativeFailures < 3) {
      if (acceptHit(await decodeWithNative(bitmap || video))) {
        scanStats.byEngine.native++
        try { bitmap?.close() } catch { /* 已释放 */ }
        emit('metrics', { engine: 'native', ms: Math.round(performance.now() - startedAt), misses })
        return
      }
    }

    if (bitmap) {
      // 所有权转移给 worker，转移后本地不可再 close
      if (acceptHit(await decodeWithWasm(bitmap, 'fast'))) {
        scanStats.byEngine.wasmFast++
        emit('metrics', { engine: 'wasmFast', ms: Math.round(performance.now() - startedAt), misses })
        return
      }
      bitmap = null
    }

    // 连续失败后每隔几帧再做一次增强识别，避免每帧都跑重计算。
    if (misses > 6 && misses % 4 === 0) {
      const enhanced = drawVideoFrame(true)
      if (enhanced && acceptHit(await decodeWithWasm(enhanced, 'deep'))) {
        scanStats.byEngine.wasmDeep++
        emit('metrics', { engine: 'wasmDeep', ms: Math.round(performance.now() - startedAt), misses })
        return
      }
    }
    misses++
    hint.value = gradedHint(misses)
  } finally {
    decoding = false
  }
}

function scheduleScan() {
  if (!visible.value) return
  scanTimer = window.setTimeout(async () => {
    await decodeFrame()
    scheduleScan()
  }, 180)
}

async function start() {
  // 先释放上一路流与定时器，避免重复打开时相机指示灯常亮 / 占用报错
  stop()
  error.value = ''
  hint.value = '正在启动相机…'
  hintTone.value = 'scanning'
  diagnostic.value = ''
  resetScanState()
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
    const constraints: MediaStreamConstraints = {
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 2560 },
        height: { ideal: 1440 },
        advanced: [{ focusMode: 'continuous' } as any],
      },
      audio: false,
    }
    stream = await navigator.mediaDevices.getUserMedia(constraints)
    await nextTick()
    if (!videoEl.value) return
    videoEl.value.srcObject = stream
    await videoEl.value.play()
    const track: any = stream.getVideoTracks()[0]
    flashSupported.value = !!track?.getCapabilities?.()?.torch
    if (track?.getCapabilities?.()?.focusMode?.includes?.('continuous')) {
      await track.applyConstraints({ advanced: [{ focusMode: 'continuous' }] })
    }
    hint.value = '将条码放入框内，保持 10–20cm'
    hintTone.value = 'default'
    scheduleScan()
  } catch (e: any) {
    error.value = describeCameraError(e)
    hintTone.value = 'error'
    stop()
  }
}

function pickPhoto(kind: 'camera' | 'album') {
  if (photoBusy.value) return
  // 弹层内直接点相册/拍照时也要复位，否则上一次命中后的 decoded=true 会挡掉识别
  resetScanState()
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
  diagnostic.value = ''
  const url = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = url
    if (image.decode) await image.decode()
    else await new Promise<void>((resolve, reject) => { image.onload = () => resolve(); image.onerror = reject })

    // EXIF 方向校正：按图片自带 Orientation 标记解码，避免相册横/倒图识别失败
    let oriented: HTMLCanvasElement | null = null
    if (typeof createImageBitmap === 'function') {
      try {
        const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
        oriented = document.createElement('canvas')
        oriented.width = bitmap.width
        oriented.height = bitmap.height
        oriented.getContext('2d')?.drawImage(bitmap, 0, 0)
        bitmap.close()
      } catch { oriented = null }
    }

    if (acceptHit(await decodeWithNative(image))) return
    if (oriented && acceptHit(await decodeWithWasm(oriented, 'deep'))) {
      diagnostic.value = '引擎：WASM · EXIF 方向校正'
      return
    }

    // 惰性逐档构造：多数情况第一档即命中，避免一次性建 4 张 1600px canvas 撑爆内存
    const variantDefs = [
      ['原图', 'raw'],
      ['放大', 'enlarge'],
      ['灰度增强', 'gray'],
      ['二值化', 'binary'],
    ] as const
    for (const [, mode] of variantDefs) {
      const canvas = imageToCanvas(image, mode)
      if (canvas && acceptHit(await decodeWithWasm(canvas))) return
    }
    // JS 兜底仅在 WASM 全档失败后才重建（失败路径，耗时不再是瓶颈）
    for (const [label, mode] of variantDefs) {
      const canvas = imageToCanvas(image, mode)
      if (!canvas) continue
      if (acceptHit(await decodeWithJs(canvas))) {
        scanStats.byEngine.js++
        diagnostic.value = `引擎：JS ZXing · ${label}`
        return
      }
    }
    diagnostic.value = '已尝试原生识别、EXIF 校正、WASM 四档增强（含 0/90/180/270 度重试）、JS 兜底，仍未识别'
    throw new Error('未识别到条码')
  } catch {
    error.value = '未识别到条码。请让标签平整、正对镜头、光线充足后重新拍照；相册图片可手动旋转后重识，或改用手动输入。'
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
  if (scanTimer) { clearTimeout(scanTimer); scanTimer = 0 }
  reader = null
  if (stream) { stream.getTracks().forEach(track => track.stop()); stream = null }
  if (videoEl.value) videoEl.value.srcObject = null
  flashSupported.value = false; flashEnabled.value = false
}

function open(photoOnly = false) {
  // 幂等：已打开时不再重复启动相机，避免双路 getUserMedia
  if (visible.value) return
  resetScanState()
  visible.value = true
  manualMode.value = false
  manualValue.value = ''
  if (photoOnly) pickPhoto('album')
  else void start()
}

function close() {
  stop()
  visible.value = false
  emit('close')
}

function restart() {
  stop()
  error.value = ''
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

function onVisibilityChange() {
  if (document.hidden && visible.value) {
    // 切后台/来电：释放相机，避免占用与发热；切回后由用户点重试
    stop()
    hint.value = '已暂停（相机已释放），点“重试”继续'
    hintTone.value = 'default'
  }
}

onMounted(() => document.addEventListener('visibilitychange', onVisibilityChange))

defineExpose({ open, close, getStats: () => ({ ...scanStats, byEngine: { ...scanStats.byEngine } }) })
onUnmounted(() => {
  document.removeEventListener('visibilitychange', onVisibilityChange)
  stop()
})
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
