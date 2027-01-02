import {
  ESPLoader,
  Transport,
  type IEspLoaderTerminal,
} from '@espressif/esptool-js'

export type FlashMode = 'upgrade' | 'factory'

export interface FirmwareFileMeta {
  url: string
  size: number
  sha256: string
}

export interface FirmwareVersionEntry {
  version: string
  tag: string
  app: FirmwareFileMeta
  merged: FirmwareFileMeta
}

export interface FirmwareManifest {
  chipFamily: string
  defaultVersion: string
  versions: FirmwareVersionEntry[]
}

export interface FriendlyError {
  title: string
  detail: string
  raw?: string
  kind: 'cancelled' | 'busy' | 'timeout' | 'chip' | 'verify' | 'generic'
}

export interface DeviceInfo {
  chipName: string
  mac?: string
  fwVersion?: string
  bleName?: string
}

export interface FlashCallbacks {
  onStage?: (stage: string, text: string) => void
  onProgress?: (percent: number) => void
  onLog?: (line: string) => void
  signal?: AbortSignal
}

export interface FlashResult {
  chipName: string
  mac?: string
  fwVersion?: string
  bleName?: string
  verified: boolean
}

export const FLASH_ADDRESS: Record<FlashMode, number> = {
  upgrade: 0x10000,
  factory: 0x0,
}

const ESP_IMAGE_MAGIC = 0xe9

/** 检查当前环境是否支持 Web Serial 网页刷机 */
export function checkWebSerialSupport(): { ok: boolean; reason?: string } {
  if (typeof window === 'undefined') return { ok: false, reason: '当前不是浏览器环境。' }
  if (!('serial' in navigator)) {
    return {
      ok: false,
      reason: '当前浏览器不支持 Web Serial。请使用电脑端 Chrome 或 Edge（89+）打开本页面。',
    }
  }
  if (!window.isSecureContext) {
    return {
      ok: false,
      reason: '浏览器要求 HTTPS 或 localhost 安全环境才允许访问串口，请使用安全链接打开。',
    }
  }
  return { ok: true }
}

/** 将 manifest 中相对/根路径解析为当前页面同源可访问的绝对 URL */
export function resolveAssetUrl(url: string): string {
  if (/^https?:\/\//i.test(url)) return url
  const rel = url.replace(/^\.?\//, '')
  const baseDir = new URL('./', window.location.href)
  return new URL(rel, baseDir).toString()
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

/** 校验自定义 bin 是否为合法 ESP 镜像；factory 模式必须是整片 merged */
export function validateFirmwareBytes(bytes: Uint8Array, label: string, mode: FlashMode): void {
  if (bytes.byteLength < 1024) {
    throw new Error(`「${label}」文件太小（不足 1KB），不是有效的固件文件。`)
  }
  if (bytes[0] !== ESP_IMAGE_MAGIC) {
    throw new Error(
      `「${label}」文件头不是有效的 ESP32 镜像标识（0xE9），请确认选的是 .bin 固件而不是 zip / hex 文件。`,
    )
  }
  if (mode === 'factory' && bytes.byteLength < 4 * 1024 * 1024) {
    throw new Error(
      '「全新烧录 / 恢复出厂」需要整片 merged 固件（4MB）。当前文件是应用固件，请改用「升级固件」模式，或改用 -merged.bin 文件。',
    )
  }
}

export function parseStatusLine(line: string): { fw: string; bleName?: string } | null {
  const trimmed = line.trim()
  if (!trimmed.startsWith('{') || !trimmed.includes('"fw"')) return null
  try {
    const obj = JSON.parse(trimmed) as { fw?: unknown; ble_name?: unknown }
    if (typeof obj.fw === 'string' && obj.fw.length > 0) {
      return {
        fw: obj.fw,
        bleName: typeof obj.ble_name === 'string' ? obj.ble_name : undefined,
      }
    }
  } catch {
    // 忽略串口启动噪声等非 JSON 行
  }
  return null
}

export function toFriendlyError(err: unknown): FriendlyError {
  if (err instanceof Error && err.name === 'FriendlyFlashError') {
    return (err as Error & { friendly?: FriendlyError }).friendly ?? {
      title: err.message,
      detail: '',
      kind: 'generic',
    }
  }
  const e = err as { name?: string; message?: string } | null
  const name = e?.name ?? ''
  const msg = e?.message ?? String(err ?? '未知错误')
  const combined = `${name} ${msg}`.toLowerCase()

  if (name === 'NotFoundError') {
    return {
      kind: 'cancelled',
      title: '已取消串口选择',
      detail: '没有选择任何串口，设备未被改动。准备好后重新点击按钮即可。',
      raw: msg,
    }
  }
  if (name === 'AbortError' || combined.includes('已手动停止')) {
    return {
      kind: 'cancelled',
      title: '已停止操作',
      detail: '已断开串口连接。若中断发生在写入过程中，重新完整刷一次即可恢复。',
      raw: msg,
    }
  }
  if (
    combined.includes('failed to open') ||
    combined.includes('access is denied') ||
    combined.includes('permissionerror') ||
    combined.includes('already open') ||
    combined.includes('resource busy') ||
    combined.includes('exclusive')
  ) {
    return {
      kind: 'busy',
      title: '串口被占用或无法打开',
      detail:
        '通常是 Fnfo 电脑端正在推送数据占用了串口。请先右键退出右下角托盘的 Fnfo 图标（或在任务管理器结束 fnfo-pc-v*.exe 进程），关闭串口监视器后重试。',
      raw: msg,
    }
  }
  if (
    combined.includes('timed out') ||
    combined.includes('timeout') ||
    combined.includes('failed to connect') ||
    combined.includes('no serial data') ||
    combined.includes('missingchipid') ||
    combined.includes('unable to verify flash chip')
  ) {
    return {
      kind: 'timeout',
      title: '连接开发板超时',
      detail:
        '请确认选中了板子的串口。若反复超时，请用「按住 BOOT 法」：按住板子上的 BOOT 键不放 → 点击「开始刷机」并在弹窗中选中串口 → 看到进度条开始走动后松开 BOOT 键。',
      raw: msg,
    }
  }
  if (
    combined.includes('unexpectedchip') ||
    combined.includes('chip magic') ||
    combined.includes('magic number')
  ) {
    return {
      kind: 'chip',
      title: '芯片型号不匹配',
      detail: '本工具只适用于 ESP32-C3 屏幕板（Super Mini / Pro Mini）。请确认没有误选其他 ESP32 型号设备。',
      raw: msg,
    }
  }
  if (combined.includes('digest mismatch') || combined.includes('md5')) {
    return {
      kind: 'verify',
      title: '固件数据校验未通过',
      detail: '传输数据有误，常见于 USB 线接触不良或供电不稳。请换一根短一点的数据线或换一个 USB 口重试（重新刷写即可）。',
      raw: msg,
    }
  }
  if (combined.includes('networkerror') || combined.includes('disconnected')) {
    return {
      kind: 'generic',
      title: '设备连接中途断开',
      detail: 'USB 连接被断开或串口句柄失效。请重新插拔设备，确认 Fnfo 电脑端未占用串口后重试。',
      raw: msg,
    }
  }
  return { kind: 'generic', title: '操作未完成', detail: msg, raw: msg }
}

function friendly(title: string, detail: string, kind: FriendlyError['kind'] = 'generic'): Error {
  const err = new Error(detail || title)
  err.name = 'FriendlyFlashError'
  ;(err as Error & { friendly?: FriendlyError }).friendly = { title, detail, kind }
  return err
}

export function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function assertNotAborted(signal?: AbortSignal) {
  if (signal?.aborted) throw new DOMException('已手动停止', 'AbortError')
}

/** 创建把 esptool-js 输出过滤、节流后转发到日志区的终端对象 */
function createTerminal(onLog?: (line: string) => void): IEspLoaderTerminal {
  let buffer = ''
  let lastReportedDecade = -1
  const emitLine = (raw: string) => {
    const line = raw.trim()
    if (!line) return
    // 进度细节交给进度条展示，日志里每跨 10% 记一条即可
    const pctMatch = line.match(/Writing at.*\(\s*(\d+)\s*%\s*\)/)
    if (pctMatch) {
      const pct = Number(pctMatch[1])
      const decade = Math.floor(pct / 10)
      if (decade !== lastReportedDecade) {
        lastReportedDecade = decade
        onLog?.(`写入中… ${pct}%`)
      }
      return
    }
    if (/^\.+$/.test(line) || line.startsWith('.')) return
    onLog?.(line)
  }
  return {
    clean() {
      buffer = ''
    },
    writeLine(data: string) {
      buffer += data
      const parts = buffer.split('\n')
      buffer = parts.pop() ?? ''
      for (const p of parts) emitLine(p.replace(/\r/g, ''))
    },
    write(data: string) {
      buffer += data
      const parts = buffer.split(/\r?\n/)
      buffer = parts.pop() ?? ''
      for (const p of parts) emitLine(p)
    },
  }
}

/** 读取指定 URL 的固件并做 SHA256 完整性校验（带内存缓存避免重复下载） */
const binCache = new Map<string, Uint8Array>()

async function loadFirmwareBytes(meta: FirmwareFileMeta, label: string, signal?: AbortSignal): Promise<Uint8Array> {
  const url = resolveAssetUrl(meta.url)
  let bytes = binCache.get(url)
  if (!bytes) {
    const res = await fetch(url, { cache: 'force-cache' })
    if (!res.ok) throw new Error(`下载固件失败（HTTP ${res.status}）：${url}`)
    const buf = await res.arrayBuffer()
    bytes = new Uint8Array(buf)
    binCache.set(url, bytes)
  }
  assertNotAborted(signal)
  validateFirmwareBytes(bytes, label, url.includes('-merged') ? 'factory' : 'upgrade')
  if (meta.sha256 && crypto.subtle) {
    // 拷贝出独立 ArrayBuffer 供 WebCrypto 使用
    const copy = new Uint8Array(bytes.byteLength)
    copy.set(bytes)
    const hashBuf = await crypto.subtle.digest('SHA-256', copy.buffer)
    const hex = Array.from(new Uint8Array(hashBuf))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('')
    if (hex !== meta.sha256.toLowerCase()) {
      throw new Error('固件 SHA256 校验不一致，文件可能损坏或被缓存污染，请强制刷新页面后重试。')
    }
  }
  return bytes
}

async function connectLoader(port: SerialPort, cb: FlashCallbacks): Promise<{ esploader: ESPLoader; transport: Transport; chipName: string }> {
  cb.onStage?.('connecting', '正在连接开发板并识别芯片…')
  const transport = new Transport(port, false)
  const esploader = new ESPLoader({
    transport,
    baudrate: 460800,
    romBaudrate: 115200,
    terminal: createTerminal(cb.onLog),
    debugLogging: false,
  })
  try {
    const chipDesc = await esploader.main()
    assertNotAborted(cb.signal)
    if (esploader.chip.CHIP_NAME !== 'ESP32-C3') {
      throw friendly(
        '芯片型号不匹配',
        `检测到芯片为「${chipDesc}」（${esploader.chip.CHIP_NAME}），本固件只适用于 ESP32-C3。已自动停止，未写入任何数据。`,
        'chip',
      )
    }
    return { esploader, transport, chipName: esploader.chip.CHIP_NAME }
  } catch (err) {
    try {
      await transport.disconnect()
    } catch {
      // 忽略断开时的二次异常
    }
    throw err
  }
}

/**
 * 通过普通应用串口读取固件版本（无需进入下载模式）。
 * 刷写后设备会重启并重新枚举 USB，因此内部带重试与自动重开串口。
 */
export async function queryFirmwareStatus(
  port: SerialPort,
  opts: { timeoutMs?: number; initialDelayMs?: number; signal?: AbortSignal; onLog?: (line: string) => void } = {},
): Promise<{ fw: string; bleName?: string } | null> {
  const timeoutMs = opts.timeoutMs ?? 12000
  if (opts.initialDelayMs) await delay(opts.initialDelayMs)
  const deadline = Date.now() + timeoutMs
  const encoder = new TextEncoder()
  const decoder = new TextDecoder()
  let buf = ''

  while (Date.now() < deadline) {
    assertNotAborted(opts.signal)
    if (port.readable && port.writable) {
      let reader: ReadableStreamDefaultReader<Uint8Array> | undefined
      let writer: WritableStreamDefaultWriter<Uint8Array> | undefined
      let pingTimer: ReturnType<typeof setInterval> | undefined
      let deadlineTimer: ReturnType<typeof setTimeout> | undefined
      try {
        writer = port.writable.getWriter()
        reader = port.readable.getReader()
        const statusFrame = encoder.encode('{"cmd":"status"}\n')
        await writer.write(statusFrame)
        // 定时补发 status，并用定时器 cancel 读流唤醒挂起的 read()，避免悬空 read 吞数据
        pingTimer = setInterval(() => {
          if (writer) void writer.write(statusFrame).catch(() => {})
        }, 900)
        deadlineTimer = setTimeout(() => {
          if (reader) void reader.cancel().catch(() => {})
        }, Math.max(50, deadline - Date.now()))

        while (Date.now() < deadline) {
          if (opts.signal?.aborted) throw new DOMException('已手动停止', 'AbortError')
          const result = await reader.read()
          if (result.done) break // 到期取消或流关闭，由外层决定重开
          if (result.value && result.value.byteLength > 0) {
            buf += decoder.decode(result.value, { stream: true })
            const lines = buf.split('\n')
            buf = lines.pop() ?? ''
            for (const l of lines) {
              const parsed = parseStatusLine(l)
              if (parsed) {
                opts.onLog?.(`设备回报：fw=${parsed.fw}${parsed.bleName ? `，蓝牙名=${parsed.bleName}` : ''}`)
                return parsed
              }
            }
          }
        }
      } catch (err) {
        if ((err as Error)?.name === 'AbortError') throw err
      } finally {
        if (pingTimer) clearInterval(pingTimer)
        if (deadlineTimer) clearTimeout(deadlineTimer)
        if (reader) {
          try {
            reader.releaseLock()
          } catch {
            // ignore
          }
        }
        if (writer) {
          try {
            writer.releaseLock()
          } catch {
            // ignore
          }
        }
        try {
          await port.close()
        } catch {
          // ignore
        }
      }
    }

    // 串口未打开：尝试重新打开（USB CDC 重枚举期间会短暂失败，重试即可）
    try {
      await port.open({ baudRate: 115200 })
      opts.onLog?.('已重新打开串口，正在读取固件状态…')
    } catch {
      await delay(600)
    }
  }

  // 收尾：确保不遗留打开的串口句柄
  try {
    if (port.readable || port.writable) await port.close()
  } catch {
    // ignore
  }
  return null
}

/**
 * 完整刷机流程。注意：navigator.serial.requestPort() 必须在按钮点击的用户手势里先调用，
 * 所以由调用方拿到 port 后传入，避免拉取固件耗时导致浏览器手势授权过期。
 */
export type FlashSource =
  | { kind: 'remote'; meta: FirmwareFileMeta; label: string }
  | { kind: 'bytes'; bytes: Uint8Array; label: string }

export async function flashFirmware(
  port: SerialPort,
  mode: FlashMode,
  source: FlashSource,
  cb: FlashCallbacks = {},
): Promise<FlashResult> {
  let transport: Transport | null = null
  const onAbort = () => {
    if (transport) void transport.disconnect().catch(() => {})
  }
  cb.signal?.addEventListener('abort', onAbort)
  try {
    // 先准备好固件（本地或内网一般很快；若首次加载慢也不影响 port 已拿到）
    cb.onStage?.('preparing', '正在准备固件并校验 SHA256…')
    const bytes =
      source.kind === 'bytes'
        ? source.bytes
        : await loadFirmwareBytes(source.meta, source.label, cb.signal)
    validateFirmwareBytes(bytes, source.label, mode)
    cb.onLog?.(
      `已加载固件：${source.label}（${formatBytes(bytes.byteLength)}），写入地址 0x${FLASH_ADDRESS[mode].toString(16)}`,
    )

    const { esploader, transport: t, chipName } = await connectLoader(port, cb)
    transport = t
    let mac: string | undefined
    try {
      mac = await esploader.chip.readMac(esploader)
    } catch {
      mac = undefined
    }
    cb.onLog?.(`识别到芯片：${chipName}${mac ? `，MAC：${mac}` : ''}`)

    cb.onStage?.('flashing', mode === 'upgrade' ? '正在写入应用固件（保留配置）…' : '正在整片写入（含恢复出厂）…')
    cb.onProgress?.(0)
    await esploader.writeFlash({
      fileArray: [{ data: bytes, address: FLASH_ADDRESS[mode] }],
      flashMode: 'keep',
      flashFreq: 'keep',
      flashSize: 'keep',
      eraseAll: false,
      compress: true,
      reportProgress: (_fileIndex, written, total) => {
        const pct = total > 0 ? Math.min(100, Math.round((written / total) * 100)) : 0
        cb.onProgress?.(pct)
      },
    })
    assertNotAborted(cb.signal)
    cb.onProgress?.(100)
    cb.onLog?.('写入完成，芯片内部 MD5 校验通过。')

    cb.onStage?.('resetting', '正在重启开发板…')
    await esploader.after('hard_reset')
    await transport.disconnect()
    transport = null

    cb.onStage?.('verifying', '正在回读设备状态，确认固件版本…')
    const st = await queryFirmwareStatus(port, {
      initialDelayMs: 2000,
      timeoutMs: 12000,
      signal: cb.signal,
      onLog: cb.onLog,
    })
    return {
      chipName,
      mac,
      fwVersion: st?.fw,
      bleName: st?.bleName,
      verified: Boolean(st?.fw),
    }
  } finally {
    cb.signal?.removeEventListener('abort', onAbort)
    if (transport) {
      try {
        await transport.disconnect()
      } catch {
        // ignore
      }
    }
  }
}

/** 只连接读取信息并断开，不写入任何数据（用于自检 / 确认串口选对没有） */
export async function inspectDevice(port: SerialPort, cb: FlashCallbacks = {}): Promise<DeviceInfo> {
  let transport: Transport | null = null
  const onAbort = () => {
    if (transport) void transport.disconnect().catch(() => {})
  }
  cb.signal?.addEventListener('abort', onAbort)
  try {
    const { esploader, transport: t, chipName } = await connectLoader(port, cb)
    transport = t
    let mac: string | undefined
    try {
      mac = await esploader.chip.readMac(esploader)
    } catch {
      mac = undefined
    }
    cb.onStage?.('resetting', '已识别设备，正在重启回应用…')
    await esploader.after('hard_reset')
    await transport.disconnect()
    transport = null

    cb.onStage?.('verifying', '正在读取当前固件版本…')
    const st = await queryFirmwareStatus(port, {
      initialDelayMs: 1500,
      timeoutMs: 10000,
      signal: cb.signal,
      onLog: cb.onLog,
    })
    return { chipName, mac, fwVersion: st?.fw, bleName: st?.bleName }
  } finally {
    cb.signal?.removeEventListener('abort', onAbort)
    if (transport) {
      try {
        await transport.disconnect()
      } catch {
        // ignore
      }
    }
  }
}
