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
  buffer: ArrayBuffer
  width: number
  height: number
}

self.onmessage = async (event: MessageEvent<DecodeRequest>) => {
  const { id, profile, buffer, width, height } = event.data
  try {
    const imageData = new ImageData(new Uint8ClampedArray(buffer), width, height)
    const results: any[] = await readBarcodes(imageData, profile === 'fast' ? FAST_OPTIONS : DEEP_OPTIONS)
    const hit = results?.[0]
    ;(self as any).postMessage({
      id,
      result: hit?.text ? { text: String(hit.text), format: String(hit.format || 'WASM识别') } : null,
    })
  } catch {
    ;(self as any).postMessage({ id, result: null })
  }
}
