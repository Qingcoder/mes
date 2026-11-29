import { prepareZXingModule, readBarcodes } from 'zxing-wasm/reader'

prepareZXingModule({
  overrides: {
    locateFile: (path: string, prefix: string) =>
      path.endsWith('.wasm') ? `${import.meta.env.BASE_URL}zxing_reader.wasm` : `${prefix}${path}`,
  } as any,
})

const FAST_OPTIONS = {
  tryHarder: false,
  tryRotate: false,
  tryInvert: false,
  tryDownscale: false,
  formats: ['Code128', 'Code39', 'Code93', 'Codabar', 'ITF', 'EAN13', 'UPCA', 'QRCode', 'DataMatrix', 'PDF417'],
  maxNumberOfSymbols: 1,
} as any

const DEEP_OPTIONS = {
  tryHarder: true,
  tryRotate: true,
  tryInvert: true,
  tryDownscale: true,
  formats: ['AllReadable'],
  maxNumberOfSymbols: 1,
} as any

type DecodeRequest = {
  id: number
  profile: 'fast' | 'deep'
  bitmap?: ImageBitmap
  buffer?: ArrayBuffer
  width: number
  height: number
}

self.onmessage = async (event: MessageEvent<DecodeRequest>) => {
  const { id, profile, bitmap, buffer, width, height } = event.data
  try {
    let imageData: ImageData
    if (bitmap) {
      const canvas = new OffscreenCanvas(width, height)
      const ctx = canvas.getContext('2d', { willReadFrequently: true }) as OffscreenCanvasRenderingContext2D | null
      if (!ctx) throw new Error('no worker canvas')
      ctx.drawImage(bitmap, 0, 0, width, height)
      imageData = ctx.getImageData(0, 0, width, height)
      bitmap.close()
    } else if (buffer) {
      imageData = new ImageData(new Uint8ClampedArray(buffer), width, height)
    } else {
      throw new Error('no image source')
    }

    const results: any[] = await readBarcodes(imageData, profile === 'fast' ? FAST_OPTIONS : DEEP_OPTIONS)
    const hit = results?.[0]
    ;(self as any).postMessage({
      id,
      result: hit?.text ? { text: String(hit.text), format: String(hit.format || 'WASM识别') } : null,
    })
  } catch {
    try { bitmap?.close() } catch { /* 已关闭 */ }
    ;(self as any).postMessage({ id, result: null })
  }
}
