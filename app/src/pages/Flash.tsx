import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  Cpu,
  FileUp,
  Info,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Square,
  Terminal,
  Usb,
  Zap,
} from 'lucide-react'
import {
  FLASH_ADDRESS,
  checkWebSerialSupport,
  flashFirmware,
  formatBytes,
  inspectDevice,
  resolveAssetUrl,
  toFriendlyError,
  validateFirmwareBytes,
  type FirmwareManifest,
  type FirmwareVersionEntry,
  type FlashMode,
  type FlashResult,
  type FriendlyError,
  type DeviceInfo,
  type FlashSource,
} from '@/lib/flasher'

interface CustomBin {
  name: string
  size: number
  bytes: Uint8Array
}

type BusyKind = 'flash' | 'inspect' | null

export default function Flash() {
  const support = useMemo(() => checkWebSerialSupport(), [])
  const [manifest, setManifest] = useState<FirmwareManifest | null>(null)
  const [manifestError, setManifestError] = useState<string | null>(null)
  const [useBuiltin, setUseBuiltin] = useState(true)
  const [version, setVersion] = useState('')
  const [mode, setMode] = useState<FlashMode>('upgrade')
  const [customBin, setCustomBin] = useState<CustomBin | null>(null)
  const [dragOver, setDragOver] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState<BusyKind>(null)
  const [stageText, setStageText] = useState('')
  const [percent, setPercent] = useState(0)
  const [logs, setLogs] = useState<string[]>([])
  const [showLogs, setShowLogs] = useState(false)
  const [result, setResult] = useState<FlashResult | null>(null)
  const [deviceInfo, setDeviceInfo] = useState<DeviceInfo | null>(null)
  const [errorInfo, setErrorInfo] = useState<FriendlyError | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const logBoxRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    fetch(resolveAssetUrl('/firmware/manifest.json'))
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json() as Promise<FirmwareManifest>
      })
      .then((data) => {
        if (cancelled) return
        if (!data.versions || data.versions.length === 0) {
          throw new Error('manifest 中没有可用固件版本')
        }
        setManifest(data)
        setVersion(data.defaultVersion || data.versions[0].version)
      })
      .catch((e) => {
        if (cancelled) return
        setManifestError(String(e?.message || e))
        setUseBuiltin(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const el = logBoxRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [logs, showLogs])

  const appendLog = useCallback((line: string) => {
    const time = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    setLogs((prev) => [...prev.slice(-400), `[${time}] ${line}`])
  }, [])

  const selectedEntry: FirmwareVersionEntry | undefined = useMemo(() => {
    if (!manifest) return undefined
    return manifest.versions.find((v) => v.version === version) ?? manifest.versions[0]
  }, [manifest, version])

  const acceptFile = useCallback(async (file: File | undefined) => {
    if (!file) return
    try {
      const buf = await file.arrayBuffer()
      setCustomBin({ name: file.name, size: file.size, bytes: new Uint8Array(buf) })
      setUseBuiltin(false)
      setErrorInfo(null)
    } catch (e) {
      setErrorInfo(toFriendlyError(e))
    }
  }, [])

  const buildSource = (): { source: FlashSource; label: string } => {
    if (useBuiltin) {
      if (!selectedEntry) throw new Error('内置固件清单尚未加载完成，请稍候或改用本地 .bin 文件。')
      const part = mode === 'upgrade' ? selectedEntry.app : selectedEntry.merged
      const label =
        mode === 'upgrade'
          ? `v${selectedEntry.version} 应用固件`
          : `v${selectedEntry.version} 整片 merged 固件`
      return { source: { kind: 'remote', meta: part, label }, label }
    }
    if (!customBin) {
      throw new Error('请先点击「选择本地 .bin 文件」或拖入固件文件，再开始刷机。')
    }
    return {
      source: { kind: 'bytes', bytes: customBin.bytes, label: customBin.name },
      label: customBin.name,
    }
  }

  const requestPortOrHandleCancel = async (): Promise<SerialPort | null> => {
    // 必须在按钮点击的用户手势中同步调用 requestPort
    return await navigator.serial.requestPort()
  }

  const handlePortPickerError = (e: unknown) => {
    const f = toFriendlyError(e)
    if (f.kind === 'cancelled') {
      // 内置 Electron 浏览器不支持串口选择框，会直接抛 NotFoundError；绝不能静默吞掉
      setErrorInfo({
        kind: 'cancelled',
        title: '未选择串口（若未看到弹窗，说明当前浏览器不支持选串口）',
        detail:
          '如果你刚才是手动关掉了串口弹窗，重新点击按钮即可；但如果你点击后根本没看到任何串口弹窗（例如在本软件右侧的内置浏览器里），请点下方按钮，复制链接到电脑版 Chrome 或 Edge 打开后再刷机。',
        raw: f.raw,
      })
      setStageText('')
    } else {
      setErrorInfo(f)
    }
  }

  const getShareUrl = () => new URL('./#flash', window.location.href).toString()

  const copyPageLink = async () => {
    const url = getShareUrl()
    try {
      await navigator.clipboard.writeText(url)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = url
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 2500)
  }

  const openInExternalBrowser = () => {
    window.open(getShareUrl(), '_blank', 'noopener,noreferrer')
    void copyPageLink()
  }

  const externalActionButtons = () => (
    <div className="mt-3 flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={openInExternalBrowser}
        className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground transition-colors hover:bg-accent-foreground"
      >
        <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        在 Chrome / Edge 中打开
      </button>
      <button
        type="button"
        onClick={() => void copyPageLink()}
        className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border bg-background px-3 text-xs font-medium hover:bg-secondary"
      >
        {copied ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
        {copied ? '链接已复制，去 Chrome/Edge 粘贴打开' : '复制刷机链接'}
      </button>
    </div>
  )

  const handleFlash = async () => {
    if (busy) return
    setErrorInfo(null)
    setResult(null)
    setDeviceInfo(null)
    setPercent(0)

    let port: SerialPort
    try {
      const picked = await requestPortOrHandleCancel()
      if (!picked) return
      port = picked
    } catch (e) {
      handlePortPickerError(e)
      return
    }

    let src: { source: FlashSource; label: string }
    try {
      src = buildSource()
      if (src.source.kind === 'bytes') {
        validateFirmwareBytes(src.source.bytes, src.label, mode)
      }
    } catch (e) {
      setErrorInfo({
        kind: 'generic',
        title: '固件文件不适用',
        detail: e instanceof Error ? e.message : String(e),
      })
      return
    }

    const controller = new AbortController()
    abortRef.current = controller
    setBusy('flash')
    setStageText('正在准备…')
    setLogs([])
    appendLog(`开始${mode === 'upgrade' ? '升级固件（保留设置）' : '全新整片烧录'}，目标串口授权已获取。`)

    try {
      const res = await flashFirmware(port, mode, src.source, {
        signal: controller.signal,
        onStage: (_s, text) => setStageText(text),
        onProgress: (p) => setPercent(p),
        onLog: appendLog,
      })
      setResult(res)
      setStageText(res.verified ? '刷机成功，版本已核对' : '刷写完成（校验通过）')
      appendLog('✅ 全部流程结束。')
    } catch (e) {
      const f = toFriendlyError(e)
      setErrorInfo(f)
      setStageText(f.kind === 'cancelled' ? '操作已停止' : '未完成')
      appendLog(`[结束] ${f.title}：${f.raw || f.detail}`)
    } finally {
      setBusy(null)
      abortRef.current = null
    }
  }

  const handleInspect = async () => {
    if (busy) return
    setErrorInfo(null)
    setResult(null)
    setDeviceInfo(null)
    setStageText('')

    let port: SerialPort
    try {
      const picked = await requestPortOrHandleCancel()
      if (!picked) return
      port = picked
    } catch (e) {
      handlePortPickerError(e)
      return
    }

    const controller = new AbortController()
    abortRef.current = controller
    setBusy('inspect')
    setStageText('正在连接…')
    setLogs([])
    appendLog('仅检测模式：不会向设备写入任何固件。')

    try {
      const info = await inspectDevice(port, {
        signal: controller.signal,
        onStage: (_s, text) => setStageText(text),
        onLog: appendLog,
      })
      setDeviceInfo(info)
      setStageText('设备连接正常')
    } catch (e) {
      const f = toFriendlyError(e)
      setErrorInfo(f)
      setStageText(f.kind === 'cancelled' ? '操作已停止' : '连接失败')
    } finally {
      setBusy(null)
      abortRef.current = null
    }
  }

  const handleStop = () => {
    abortRef.current?.abort()
  }

  const actionDisabled = busy !== null || !support.ok
  const expectedSize = useBuiltin
    ? selectedEntry
      ? (mode === 'upgrade' ? selectedEntry.app.size : selectedEntry.merged.size)
      : null
    : customBin?.size ?? null

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b border-border bg-card/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between px-4 sm:px-6">
          <Link
            to="/"
            className="inline-flex items-center gap-2 rounded-md text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden />
            返回 Fnfo 首页
          </Link>
          <span className="font-display text-sm font-semibold tracking-tight">Fnfo 网页刷机</span>
        </div>
      </header>

      <main className="mx-auto max-w-3xl space-y-5 px-4 py-8 sm:px-6 sm:py-10">
        {/* 标题区 */}
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-accent px-2.5 py-0.5 text-xs font-medium text-accent-foreground">
            <Usb className="h-3.5 w-3.5" aria-hidden />
            仅适用 ESP32-C3 屏幕板（Super Mini / Pro Mini）
          </div>
          <h1 className="mt-3 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
            网页一键刷固件
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            不用装 Python、不用装刷机软件。用电脑版 Chrome / Edge 打开本页，插上线点一下即可写入，固件不会上传到服务器。
          </p>
          {externalActionButtons()}
        </div>

        {!support.ok && (
          <div className="flex items-start gap-3 rounded-xl border border-destructive/40 bg-destructive/5 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden />
            <div className="text-sm">
              <p className="font-semibold text-destructive">当前环境不支持网页刷机</p>
              <p className="mt-1 text-muted-foreground">{support.reason}</p>
            </div>
          </div>
        )}

        {/* 串口占用提醒 */}
        <div className="flex items-start gap-3 rounded-xl border border-border bg-accent/50 p-4 text-xs leading-relaxed text-foreground/85 shadow-fluent-card sm:text-sm">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
          <p>
            <span className="font-medium">刷机前先退出 Fnfo 电脑端</span>（右下角托盘 Fnfo 图标右键退出），否则电脑端占用串口会导致「拒绝访问 / 串口被占用」。刷完再打开它就能继续推送数据。
          </p>
        </div>

        {/* 第一步：选固件 */}
        <section className="rounded-xl border border-border bg-card p-5 shadow-fluent-card sm:p-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">1</span>
              选择固件与刷写方式
            </h2>
          </div>

          {/* 来源切换 */}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setUseBuiltin(true)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                useBuiltin ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground/80 hover:bg-secondary/70'
              }`}
            >
              内置固件{selectedEntry ? `（最新 v${selectedEntry.version}）` : ''}
            </button>
            <button
              type="button"
              onClick={() => setUseBuiltin(false)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                !useBuiltin ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground/80 hover:bg-secondary/70'
              }`}
            >
              本地 .bin 文件
            </button>
          </div>

          <div className="mt-4">
            {useBuiltin ? (
              <div>
                <label htmlFor="fw-version" className="block text-xs font-medium text-muted-foreground">
                  固件版本
                </label>
                <select
                  id="fw-version"
                  value={selectedEntry?.version ?? ''}
                  onChange={(e) => setVersion(e.target.value)}
                  disabled={busy !== null || !selectedEntry}
                  className="mt-1.5 h-10 w-full rounded-md border border-input bg-background px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-ring/20 disabled:opacity-60"
                >
                  {manifest?.versions.map((v) => (
                    <option key={v.version} value={v.version}>
                      v{v.version}（标签 {v.tag}）
                    </option>
                  ))}
                  {!manifest && <option value="">正在加载固件清单…</option>}
                </select>
                {manifestError && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    内置固件清单加载失败（{manifestError}），可切换为「本地 .bin 文件」手动选择。
                  </p>
                )}
              </div>
            ) : (
              <div
                onDragOver={(e) => {
                  e.preventDefault()
                  setDragOver(true)
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setDragOver(false)
                  void acceptFile(e.dataTransfer.files?.[0])
                }}
                className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors ${
                  dragOver ? 'border-primary bg-accent/40' : 'border-border bg-background/60'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".bin"
                  className="hidden"
                  onChange={(e) => {
                    void acceptFile(e.target.files?.[0])
                    e.target.value = ''
                  }}
                />
                {customBin ? (
                  <>
                    <FileUp className="h-6 w-6 text-primary" aria-hidden />
                    <p className="mt-2 break-all font-mono-num text-xs font-medium sm:text-sm">{customBin.name}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{formatBytes(customBin.size)}</p>
                  </>
                ) : (
                  <>
                    <FileUp className="h-6 w-6 text-muted-foreground" aria-hidden />
                    <p className="mt-2 text-sm font-medium">点击选择或拖入 .bin 固件文件</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {mode === 'upgrade' ? '升级模式请选择不带 merged 的应用 bin' : '全新烧录请选择 -merged.bin 整片镜像（4MB）'}
                    </p>
                  </>
                )}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="mt-3 inline-flex h-8 items-center rounded-md border border-border bg-card px-3 text-xs font-medium shadow-fluent-card hover:bg-secondary"
                >
                  {customBin ? '重新选择文件' : '浏览本地文件'}
                </button>
              </div>
            )}
          </div>

          {/* 刷写模式二选一 */}
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => setMode('upgrade')}
              disabled={busy !== null}
              className={`rounded-xl border p-4 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                mode === 'upgrade'
                  ? 'border-primary bg-accent/40 ring-1 ring-primary'
                  : 'border-border bg-background hover:bg-secondary/50'
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                <ShieldCheck className="h-4 w-4 text-primary" aria-hidden />
                升级固件（推荐）
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                写入 <code className="font-mono-num">0x10000</code> 应用分区，<span className="font-medium text-foreground/80">保留配色、布局和蓝牙配对</span>。
              </p>
            </button>

            <button
              type="button"
              onClick={() => setMode('factory')}
              disabled={busy !== null}
              className={`rounded-xl border p-4 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                mode === 'factory'
                  ? 'border-destructive bg-destructive/5 ring-1 ring-destructive'
                  : 'border-border bg-background hover:bg-secondary/50'
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Zap className="h-4 w-4 text-destructive" aria-hidden />
                全新烧录 / 恢复出厂
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                写入 <code className="font-mono-num">0x0</code> 整片 merged 镜像，<span className="font-medium text-destructive">会清空所有配置和蓝牙配对</span>。
              </p>
            </button>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-md bg-secondary/70 px-3 py-2 text-xs text-muted-foreground">
            <span>
              写入地址：<code className="font-mono-num font-medium text-foreground">0x{FLASH_ADDRESS[mode].toString(16)}</code>
              {expectedSize !== null && (
                <>
                  <span className="mx-2">·</span>文件大小：
                  <span className="font-mono-num">{formatBytes(expectedSize)}</span>
                </>
              )}
            </span>
            {mode === 'factory' && <span className="font-medium text-destructive">注意：将重置设备配置</span>}
          </div>
        </section>

        {/* 第二步：连接与刷机 */}
        <section className="rounded-xl border border-border bg-card p-5 shadow-fluent-card sm:p-6">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">2</span>
            连接设备并刷写
          </h2>

          <div className="mt-4 flex flex-col gap-3 sm:flex-row">
            <button
              type="button"
              onClick={() => void handleFlash()}
              disabled={actionDisabled}
              className="inline-flex h-12 flex-1 items-center justify-center gap-2 rounded-md bg-primary px-6 text-sm font-semibold text-primary-foreground shadow-[0_1px_2px_rgba(0,0,0,0.15)] transition-all hover:bg-accent-foreground active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy === 'flash' ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              ) : (
                <Usb className="h-4 w-4" aria-hidden />
              )}
              {busy === 'flash' ? '正在刷机…' : '开始刷机（自动弹出串口选择）'}
            </button>

            <button
              type="button"
              onClick={() => void handleInspect()}
              disabled={actionDisabled}
              className="inline-flex h-12 items-center justify-center gap-2 rounded-md border border-border bg-background px-4 text-xs font-medium shadow-fluent-card transition-colors hover:bg-secondary disabled:cursor-not-allowed disabled:opacity-50 sm:text-sm"
            >
              <RefreshCw className="h-4 w-4" aria-hidden />
              仅检测连接
            </button>

            {busy !== null && (
              <button
                type="button"
                onClick={handleStop}
                className="inline-flex h-12 items-center justify-center gap-2 rounded-md border border-destructive/40 bg-destructive/5 px-4 text-sm font-medium text-destructive hover:bg-destructive/10"
              >
                <Square className="h-3.5 w-3.5" aria-hidden />
                停止
              </button>
            )}
          </div>

          <p className="mt-3 text-xs text-muted-foreground">
            点击后浏览器会弹出串口列表，请选择 <code className="font-mono-num">COMx</code>（USB 串行设备 / USB Serial）。「仅检测连接」只读取芯片和当前固件版本，不改写数据，不确定串口时先点它。
          </p>

          {/* 进度条 */}
          {(busy !== null || stageText) && (
            <div className="mt-5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-foreground">{stageText}</span>
                <span className="font-mono-num text-muted-foreground">{percent}%</span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-secondary">
                <div
                  className={`h-full rounded-full transition-all duration-200 ${errorInfo && errorInfo.kind !== 'cancelled' ? 'bg-destructive' : result || (deviceInfo && busy === null) ? 'bg-emerald-500' : 'bg-primary'}`}
                  style={{ width: `${busy === 'inspect' ? 100 : percent}%` }}
                />
              </div>
            </div>
          )}

          {/* 成功结果 */}
          {result && !errorInfo && (
            <div className="mt-5 flex items-start gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
              <div className="text-sm">
                <p className="font-semibold text-emerald-700">刷机完成，固件已校验通过！</p>
                <ul className="mt-1.5 space-y-0.5 text-xs text-muted-foreground">
                  <li>
                    芯片型号：{result.chipName}
                    {result.mac ? ` · MAC ${result.mac}` : ''}
                  </li>
                  {result.fwVersion ? (
                    <li className="font-medium text-emerald-700">
                      设备当前回报固件版本：v{result.fwVersion}
                      {useBuiltin && selectedEntry && result.fwVersion !== selectedEntry.version
                        ? `（注意：本次选择的版本为 v${selectedEntry.version}）`
                        : '（与所选固件一致）'}
                    </li>
                  ) : (
                    <li>状态回读未收到回应：若刷完后 Fnfo 电脑端已自动重连占用串口属正常现象，可直接看屏幕是否点亮。</li>
                  )}
                  {result.bleName && <li>蓝牙名称：{result.bleName}</li>}
                </ul>
              </div>
            </div>
          )}

          {/* 检测结果 */}
          {deviceInfo && !errorInfo && (
            <div className="mt-5 flex items-start gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4">
              <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
              <div className="text-sm">
                <p className="font-semibold text-emerald-700">设备连接正常，串口没选错</p>
                <p className="mt-1.5 text-xs text-muted-foreground">
                  芯片：{deviceInfo.chipName}
                  {deviceInfo.mac ? ` · MAC ${deviceInfo.mac}` : ''}
                </p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  当前固件版本：{deviceInfo.fwVersion ? `v${deviceInfo.fwVersion}` : '未收到回报（串口可能已被其他程序占用）'}
                  {deviceInfo.bleName ? ` · 蓝牙名 ${deviceInfo.bleName}` : ''}
                </p>
              </div>
            </div>
          )}

          {/* 错误提示 */}
          {errorInfo && (
            <div
              className={`mt-5 flex items-start gap-3 rounded-xl border p-4 ${
                errorInfo.kind === 'cancelled'
                  ? 'border-border bg-secondary/60'
                  : errorInfo.kind === 'busy' || errorInfo.kind === 'timeout'
                    ? 'border-amber-500/40 bg-amber-500/10'
                    : 'border-destructive/40 bg-destructive/5'
              }`}
            >
              {errorInfo.kind === 'cancelled' ? (
                <Info className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
              ) : (
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" aria-hidden />
              )}
              <div className="min-w-0 flex-1 text-sm">
                <p className="font-semibold">{errorInfo.title}</p>
                {errorInfo.detail && <p className="mt-1 text-xs leading-relaxed text-muted-foreground sm:text-sm">{errorInfo.detail}</p>}
                {errorInfo.kind === 'cancelled' && (
                  <>
                    {externalActionButtons()}
                    <p className="mt-2 text-xs text-muted-foreground">
                      小提示：如果点「在 Chrome / Edge 中打开」后弹出的仍是内置窗口，请点「复制刷机链接」，手动粘贴到电脑上的 Chrome 或 Edge 地址栏打开。
                    </p>
                  </>
                )}
                {errorInfo.raw && (
                  <details className="mt-2 text-xs text-muted-foreground">
                    <summary className="cursor-pointer select-none">查看原始错误信息</summary>
                    <pre className="mt-1 overflow-x-auto whitespace-pre-wrap break-all rounded bg-background/80 p-2 font-mono-num text-[11px]">{errorInfo.raw}</pre>
                  </details>
                )}
              </div>
            </div>
          )}
        </section>

        {/* 详细日志（可折叠） */}
        <section className="rounded-xl border border-border bg-card shadow-fluent-card">
          <button
            type="button"
            onClick={() => setShowLogs((v) => !v)}
            className="flex w-full items-center justify-between px-5 py-3.5 text-sm font-medium"
          >
            <span className="inline-flex items-center gap-2">
              <Terminal className="h-4 w-4 text-muted-foreground" aria-hidden />
              详细刷机日志
              {logs.length > 0 && (
                <span className="rounded-full bg-secondary px-2 py-0.5 font-mono-num text-[11px] text-muted-foreground">{logs.length}</span>
              )}
            </span>
            {showLogs ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
          {showLogs && (
            <div
              ref={logBoxRef}
              className="max-h-64 min-h-32 overflow-y-auto border-t border-border bg-[#0f172a] px-4 py-3 font-mono-num text-[11px] leading-relaxed text-slate-200"
            >
              {logs.length === 0 ? (
                <p className="text-slate-400">开始刷机后，这里会显示芯片连接、写入和校验的实时过程。</p>
              ) : (
                logs.map((l, i) => <div key={i} className="whitespace-pre-wrap break-all">{l}</div>)
              )}
            </div>
          )}
        </section>

        {/* 常见问题速查 */}
        <section className="rounded-xl border border-border bg-card p-5 text-xs leading-relaxed text-muted-foreground shadow-fluent-card sm:p-6 sm:text-sm">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
            <Sparkles className="h-4 w-4 text-primary" aria-hidden />
            遇到问题看这里
          </h2>
          <div className="mt-3 space-y-3">
            <div>
              <p className="font-medium text-foreground/90">一直卡在连接 / 提示超时？</p>
              <p className="mt-0.5">用「按住 BOOT 法」：按住板子上的 BOOT 键不放 → 点「开始刷机」→ 在弹窗里选中串口点连接 → 看到进度条开始走动后松开 BOOT。</p>
            </div>
            <div>
              <p className="font-medium text-foreground/90">提示串口被占用 / Access denied？</p>
              <p className="mt-0.5">退出 Fnfo 电脑端（托盘图标右键退出，或在任务管理器结束 <code className="font-mono-num">fnfo-pc-v*.exe</code>），并关闭其他串口工具，刷新页面重试。</p>
            </div>
            <div>
              <p className="font-medium text-foreground/90">刷完之后要做什么？</p>
              <p className="mt-0.5">拔掉 USB 重新插上（或按一下 RST 复位），再打开 Fnfo 电脑端推送数据即可。全新烧录后的蓝牙配对信息已重置，重连即可。</p>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}
