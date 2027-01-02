import assert from 'node:assert/strict'
import {
  formatBytes,
  validateFirmwareBytes,
  parseStatusLine,
  toFriendlyError,
  queryFirmwareStatus,
  FLASH_ADDRESS,
} from '../src/lib/flasher.ts'

// 1. 基础格式化与常量
assert.equal(FLASH_ADDRESS.upgrade, 0x10000)
assert.equal(FLASH_ADDRESS.factory, 0x0)
assert.equal(formatBytes(4194304), '4.00 MB')
assert.equal(formatBytes(1474272), '1.41 MB')

// 2. 固件字节校验
const appBin = new Uint8Array(1024 * 600).fill(0)
appBin[0] = 0xe9
assert.doesNotThrow(() => validateFirmwareBytes(appBin, 'app.bin', 'upgrade'))
assert.throws(() => validateFirmwareBytes(appBin, 'app.bin', 'factory'), /merged/)

const mergedBin = new Uint8Array(4 * 1024 * 1024).fill(0xff)
mergedBin[0] = 0xe9
assert.doesNotThrow(() => validateFirmwareBytes(mergedBin, 'merged.bin', 'factory'))

const badMagic = new Uint8Array(2048).fill(0x00)
assert.throws(() => validateFirmwareBytes(badMagic, 'x.bin', 'upgrade'), /0xE9/)
assert.throws(() => validateFirmwareBytes(new Uint8Array(10), 'tiny.bin', 'upgrade'), /太小/)

// 3. status JSON 解析
assert.deepEqual(
  parseStatusLine('{"ok":true,"fw":"2.3.17","ble_name":"FNFO_3A7F","free_heap":123456}'),
  { fw: '2.3.17', bleName: 'FNFO_3A7F' },
)
assert.equal(parseStatusLine('ESP-ROM:esp32c3-20210219 boot:0x...'), null)
assert.equal(parseStatusLine('{"ok":true,"partial":'), null)

// 4. 常见错误中文归类
assert.equal(toFriendlyError(Object.assign(new Error('no port'), { name: 'NotFoundError' })).kind, 'cancelled')
assert.equal(toFriendlyError(Object.assign(new Error('Failed to open serial port'), { name: 'NetworkError' })).kind, 'busy')
assert.equal(toFriendlyError(new Error('Access is denied. PermissionError')).kind, 'busy')
assert.equal(toFriendlyError(new Error('Timed out waiting for packet header')).kind, 'timeout')
assert.equal(toFriendlyError(new Error('Failed to connect to the chip')).kind, 'timeout')
assert.equal(toFriendlyError(new Error('Digest mismatch on flash write')).kind, 'verify')

// 5. 模拟 USB CDC 重枚举 + 串口状态回读
let openAttempts = 0
let closed = false
const encoder = new TextEncoder()
const portMock = {
  readable: null,
  writable: null,
  async open() {
    openAttempts++
    if (openAttempts < 3) throw new Error('NetworkError: device re-enumerating')
    // 打开成功后构造一对可读/可写流，模拟固件回包
    let controllerRef
    const readable = new ReadableStream({
      start(c) {
        controllerRef = c
      },
    })
    const writable = new WritableStream({
      write(chunk) {
        const txt = new TextDecoder().decode(chunk)
        assert.ok(txt.includes('"cmd":"status"'))
        controllerRef.enqueue(encoder.encode('boot noise line\n'))
        controllerRef.enqueue(encoder.encode('{"ok":true,"fw":"2.3.17","ble_name":"FNFO_1234"}\n'))
      },
    })
    this.readable = readable
    this.writable = writable
  },
  async close() {
    closed = true
    this.readable = null
    this.writable = null
  },
}

const st = await queryFirmwareStatus(portMock, { timeoutMs: 8000 })
assert.deepEqual(st, { fw: '2.3.17', bleName: 'FNFO_1234' })
assert.equal(openAttempts, 3, '应重试到第三次才打开成功')
assert.equal(closed, true, '读完后必须关闭串口释放句柄')

console.log('ALL_FLASHER_LOGIC_TESTS_PASSED')
