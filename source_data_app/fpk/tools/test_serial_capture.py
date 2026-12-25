#!/usr/bin/env python3
"""SerialSender 串口写提交与 CRC 帧截图回读/自动重传单元测试（无硬件可跑）。"""
import os
import sys
import time
import zlib
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "fnfo" / "app"
sys.path.insert(0, str(APP))

os.environ.setdefault("BRIDGE_CONF", "")
os.environ.setdefault("SERIAL_PUSH", "0")
os.environ.setdefault("BLE_PUSH", "0")

import bridge  # noqa: E402

MARKER = b"SCREENSHOT:25600\n"
PAYLOAD = bytes((i * 37 + 11) % 256 for i in range(25600))


def make_response(payload=None):
    fb = PAYLOAD if payload is None else payload
    crc = zlib.crc32(fb) & 0xFFFFFFFF
    return MARKER + fb + f"\n{crc:08X}\n".encode("ascii")


class FakeFd:
    """模拟按速率渐进到达的串口流；每个 screenshot 命令触发一个预设响应。"""

    def __init__(self, scripted_responses, bytes_per_ms=400):
        self.scripted = list(scripted_responses)
        self.rx = bytearray()
        self.written = []
        self.flushes = 0
        self.rate = bytes_per_ms  # bytes per ms
        self.last_tick = time.monotonic()
        self.available_bytes = 0

    def _progress(self):
        now = time.monotonic()
        elapsed_ms = (now - self.last_tick) * 1000
        self.last_tick = now
        self.available_bytes = min(len(self.rx), self.available_bytes + elapsed_ms * self.rate)

    @property
    def in_waiting(self):
        self._progress()
        return int(self.available_bytes)

    def write(self, data):
        self.written.append(bytes(data))
        if b'"screenshot"' in data and self.scripted:
            resp = self.scripted.pop(0)
            # 若是新帧，追加到流尾（前面的响应应已被读走）
            self.rx.extend(resp)

    def flush(self):
        self.flushes += 1

    def read(self, n):
        self._progress()
        take = min(n, int(self.available_bytes))
        out = bytes(self.rx[:take])
        del self.rx[:take]
        self.available_bytes -= take
        return out

    def reset_input_buffer(self):
        raise AssertionError("capture_screenshot 不得调用 reset_input_buffer（PURGE_RXABORT 会破坏流同步）")

    def close(self):
        pass


def run():
    assert bridge._PYSERIAL is not None, "需要可 import pyserial"
    good_resp = make_response()

    # 1. send 在 Windows 写后必须 flush
    s = bridge.SerialSender("COM4")
    s.fd = FakeFd([])
    f0 = s.fd.flushes
    s.send({"ip": "1.1.1.1"}, b'{"ip":"1.1.1.1"}\n')
    assert s.fd.flushes > f0, "SerialSender.send 未在 write 后 flush"

    # 2. 正常 CRC 帧（含前缀日志噪声行）返回精确 25600B 且不调用 reset_input_buffer
    s.fd = FakeFd([b"[boot] log line\r\n" + good_resp])
    t0 = time.monotonic()
    fb, err = s.capture_screenshot(timeout=3.0)
    assert err == "" and fb == PAYLOAD, f"valid frame failed: {err}"
    assert time.monotonic() - t0 < 2.0

    # 3. 首帧内容被改坏 1 字节（CRC 不符）→ 立即识别并重发，第二帧完好返回
    bad_bytes = bytearray(good_resp)
    bad_bytes[17 + 1234] ^= 0xFF
    s.fd = FakeFd([bytes(bad_bytes), good_resp])
    t0 = time.monotonic()
    fb, err = s.capture_screenshot(timeout=5.0)
    dt = time.monotonic() - t0
    assert err == "" and fb == PAYLOAD, f"retry after CRC mismatch failed: {err}"
    assert len([w for w in s.fd.written if b'"screenshot"' in w]) == 2, "CRC 失败未重新发送 screenshot 命令"
    assert dt < 2.5, f"CRC 失败重试过慢: {dt:.2f}s"

    # 3b. 兼容旧固件（无 CRC 尾）：收满 25,600B 且 120ms 内无后续字节 → 正常返回
    s.fd = FakeFd([MARKER + PAYLOAD])
    fb_legacy, err_legacy = s.capture_screenshot(timeout=3.0)
    assert err_legacy == "" and fb_legacy == PAYLOAD, f"legacy non-CRC frame failed: {err_legacy}"

    # 4. 连续 3 次全坏 → 明确返回错误，绝不把坏帧当好帧返回
    s.fd = FakeFd([bytes(bad_bytes), bytes(bad_bytes), bytes(bad_bytes)])
    fb3, err3 = s.capture_screenshot(timeout=5.0)
    assert fb3 is None and err3, "连续 CRC 错误应返回失败"

    print("SerialSender flush / CRC 帧校验 / 坏帧自动重传 / 禁 PurgeComm 测试全部通过")


if __name__ == "__main__":
    run()
