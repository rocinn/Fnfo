#!/usr/bin/env python3
"""背光跟随当前推送通道（串口 / 蓝牙 BLE）与 BlePushSender 控制队列单元测试（无硬件可跑）。"""
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "fnfo" / "app"
sys.path.insert(0, str(APP))

os.environ["BRIDGE_CONF"] = ""
os.environ["SERIAL_PUSH"] = "0"
os.environ["BLE_PUSH"] = "0"

import ble_worker  # noqa: E402
import bridge  # noqa: E402


class FakeSerialSender:
    fd = None

    def __init__(self):
        self.fd = object()
        self.calls = []

    def set_backlight(self, on, level=100, timeout=1.5):
        self.calls.append((on, level))
        return {"ok": True, "backlight": bool(on), "level": int(level), "bl_pin": 3}, ""


class FakeBleSender:
    def __init__(self, connected=True, gen=1):
        self.address = "AA:BB:CC:DD:EE:FF"
        self._connected = connected
        self._gen = gen
        self.calls = []

    def is_connected(self):
        return self._connected

    def generation(self):
        return self._gen

    def set_backlight(self, on, level=100, timeout=8.0):
        self.calls.append((on, level))
        return {"ok": True, "backlight": bool(on), "level": int(level), "bl_pin": 3}


def _reset_state(serial_push, ble_push, serial_open=False, ble_connected=False):
    bridge.STATE["serial_push"] = serial_push
    bridge.STATE["ble_push"] = ble_push
    bridge.STATE["serial_open"] = serial_open
    bridge.STATE["ble_connected"] = ble_connected
    bridge.STATE["backlight"] = True
    bridge.STATE["backlight_level"] = 100
    bridge.BACKLIGHT_SYNC.update({"fd": None, "on": None, "level": None, "ble_gen": None})
    bridge.BACKLIGHT_REQ.update({"requested": False, "on": True, "level": 100,
                                "result": False, "error": "", "channel": ""})


def test_channel_selection_and_bridge_routing():
    orig_serial, orig_ble = bridge.SERIAL_SENDER, bridge.BLE_SENDER
    orig_conf = bridge.CONF_FILE
    tmp = tempfile.NamedTemporaryFile(prefix="fnfo-bl-conf-", delete=False)
    tmp.close()
    try:
        bridge.CONF_FILE = tmp.name

        # 1. 仅蓝牙开启：背光只走 BLE，绝不借用仍打开的串口 fd
        _reset_state(serial_push=False, ble_push=True, serial_open=True)
        fs = FakeSerialSender()
        fb = FakeBleSender(connected=True)
        bridge.SERIAL_SENDER, bridge.BLE_SENDER = fs, fb
        assert bridge.backlight_channel() == "ble"
        bridge.BACKLIGHT_REQ.update({"requested": True, "on": False, "level": 35})
        bridge._process_backlight_request()
        assert bridge.BACKLIGHT_REQ["result"] is True, bridge.BACKLIGHT_REQ
        assert bridge.BACKLIGHT_REQ["channel"] == "ble"
        assert fb.calls == [(False, 35)] and fs.calls == []
        assert bridge.STATE["backlight"] is False and bridge.STATE["backlight_level"] == 35
        conf_text = Path(tmp.name).read_text(encoding="utf-8")
        assert "BACKLIGHT=0" in conf_text and "BACKLIGHT_LEVEL=35" in conf_text

        # BLE 自动补同步：手动下发已覆盖当前会话，不重复补发；新会话代次（重连）再补一次
        bridge._sync_backlight_state()
        bridge._sync_backlight_state()
        assert len(fb.calls) == 1
        fb._gen = 2
        bridge._sync_backlight_state()
        assert len(fb.calls) == 2 and fs.calls == []

        # 2. 蓝牙未连接：报蓝牙错误，不回落串口
        _reset_state(serial_push=False, ble_push=True, serial_open=True)
        fs = FakeSerialSender()
        fb = FakeBleSender(connected=False)
        bridge.SERIAL_SENDER, bridge.BLE_SENDER = fs, fb
        bridge.BACKLIGHT_REQ.update({"requested": True, "on": True, "level": 60})
        bridge._process_backlight_request()
        assert bridge.BACKLIGHT_REQ["result"] is False
        assert "蓝牙" in bridge.BACKLIGHT_REQ["error"]
        assert fs.calls == [] and fb.calls == []

        # 3. 双通道开启且串口在线：优先串口；串口掉线回退到已连接的 BLE
        _reset_state(serial_push=True, ble_push=True, serial_open=True, ble_connected=True)
        fs = FakeSerialSender()
        fb = FakeBleSender(connected=True)
        bridge.SERIAL_SENDER, bridge.BLE_SENDER = fs, fb
        assert bridge.backlight_channel() == "serial"
        bridge.BACKLIGHT_REQ.update({"requested": True, "on": True, "level": 70})
        bridge._process_backlight_request()
        assert bridge.BACKLIGHT_REQ["result"] is True
        assert fs.calls == [(True, 70)] and fb.calls == []
        bridge.STATE["serial_open"] = False
        assert bridge.backlight_channel() == "ble"

        # 4. 两通道都关：明确拒绝并提示开启通道
        _reset_state(serial_push=False, ble_push=False)
        bridge.SERIAL_SENDER, bridge.BLE_SENDER = FakeSerialSender(), FakeBleSender()
        bridge.BACKLIGHT_REQ.update({"requested": True, "on": True, "level": 80})
        bridge._process_backlight_request()
        assert bridge.BACKLIGHT_REQ["result"] is False
        assert "开启" in bridge.BACKLIGHT_REQ["error"]
    finally:
        bridge.SERIAL_SENDER, bridge.BLE_SENDER = orig_serial, orig_ble
        bridge.CONF_FILE = orig_conf
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


class _FakeSecurity:
    def __init__(self, *args, **kwargs):
        self.verbose = False

    def encrypt_data(self, data):
        return data

    def decrypt_data(self, data):
        return data


class _FakeTransportBle:
    instances = []
    support_backlight = True

    def __init__(self, **kwargs):
        self.received = []
        self.closed = False
        _FakeTransportBle.instances.append(self)

    async def connect(self, devname=None, iface=None):
        return True

    async def disconnect(self):
        self.closed = True

    async def send_data(self, ep_name, data):
        assert ep_name == "fnfo-push"
        self.received.append(data)
        req = json.loads(data)
        if req.get("cmd") == "backlight":
            if not _FakeTransportBle.support_backlight:
                # 2.3.17 旧固件 fnfo-push 的固定应答
                resp = {"ok": True}
            else:
                resp = {"ok": True, "backlight": req["on"],
                        "level": req["level"], "bl_pin": 3}
        else:
            resp = {"ok": True}
        await asyncio.sleep(0.01)
        return json.dumps(resp)


async def _fake_establish_session(tp, sec):
    return True


def test_ble_sender_control_queue():
    orig_tp = ble_worker.transport.Transport_BLE
    orig_sec = ble_worker.security.Security1
    orig_req = ble_worker.prov.custom_data_request
    orig_est = ble_worker.esp_prov_cli.establish_session
    try:
        ble_worker.transport.Transport_BLE = _FakeTransportBle
        ble_worker.security.Security1 = _FakeSecurity
        ble_worker.prov.custom_data_request = lambda sec, s: s
        ble_worker.esp_prov_cli.establish_session = _fake_establish_session

        sender = ble_worker.BlePushSender("AA:BB:CC:DD:EE:FF", "winrt")
        try:
            deadline = time.monotonic() + 3
            while not sender.is_connected() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert sender.is_connected(), "BLE 假会话未建立"
            assert sender.generation() == 1

            # 遥测塞满队列时控制命令仍独立送达，且返回固件背光字段
            for i in range(10):
                sender.send({}, ('{"online":true,"n":%d}\n' % i).encode())
            reply = sender.set_backlight(False, 45, timeout=3)
            assert reply["backlight"] is False and reply["level"] == 45 and reply["bl_pin"] == 3

            # 旧固件只回 {"ok":true}：明确报不支持而不是误报成功或干等超时
            _FakeTransportBle.support_backlight = False
            t0 = time.monotonic()
            try:
                sender.set_backlight(True, 50, timeout=3)
                raise AssertionError("旧固件应返回不支持错误")
            except RuntimeError as exc:
                assert "2.3.18" in str(exc), str(exc)
            assert time.monotonic() - t0 < 2.0
            _FakeTransportBle.support_backlight = True
        finally:
            sender.close()
        assert not sender._thread.is_alive()
    finally:
        ble_worker.transport.Transport_BLE = orig_tp
        ble_worker.security.Security1 = orig_sec
        ble_worker.prov.custom_data_request = orig_req
        ble_worker.esp_prov_cli.establish_session = orig_est


def test_ui_and_firmware_wiring():
    page = bridge.STATUS_PAGE
    assert 'id="toggle_backlight"' in page and "s.backlight_channel" in page
    # 背光不再位于「串口设置」卡片内部
    serial_card = page.split('<div class="k">串口设置', 1)[1].split('</div>\n  </div>', 1)[0]
    assert 'id="toggle_backlight"' not in serial_card
    ino = (Path(__file__).resolve().parents[3]
           / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "fnfo20.ino")
    src = ino.read_text(encoding="utf-8")
    assert '"2.3.18"' in src and '"backlight"' in src
    assert "bleBlCmdReady" in src and 'strcmp(bdoc["cmd"] | "", "backlight")' in src


if __name__ == "__main__":
    test_channel_selection_and_bridge_routing()
    test_ble_sender_control_queue()
    test_ui_and_firmware_wiring()
    print("BACKLIGHT_CHANNEL_TESTS_OK")
