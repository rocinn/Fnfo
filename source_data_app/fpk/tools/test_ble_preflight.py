#!/usr/bin/env python3
"""ble_worker Windows 蓝牙环境预检（WinRT RadioState 映射与适配器信息）单元测试（无硬件/mock 可跑）。

回归背景：WinRT RadioState 实际定义为 Unknown=0 / On=1 / Off=2 / Disabled=3（无 Uninitialized），
旧实现误写为 On=2 / Off=3 / Disabled=4，导致蓝牙开启报「状态未知 / powered=False」、关闭反报「已开启」。
"""
import asyncio
import contextlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1] / "fnfo" / "app"
sys.path.insert(0, str(APP))

import ble_worker  # noqa: E402


class _FakeRadioKind:
    BLUETOOTH = 3
    WIFI = 1


class _FakeRadio:
    def __init__(self, kind=3, state=1, name="蓝牙"):
        self.kind = kind
        self.state = state
        self.name = name


class _FakeBluetoothAdapter:
    def __init__(self, addr=0x0C9192561016, device_id=""):
        self.bluetooth_address = addr
        self.device_id = device_id


@contextlib.contextmanager
def _fake_winrt(radios, adapter=None):
    """注入假的 winrt.windows.devices.radios / bluetooth 模块（兼容非 Windows 无 winrt 环境）。"""
    radio_mod = types.ModuleType("winrt.windows.devices.radios")
    bt_mod = types.ModuleType("winrt.windows.devices.bluetooth")

    async def _get_radios_async():
        return radios

    async def _get_default_async():
        return adapter

    radio_mod.Radio = types.SimpleNamespace(get_radios_async=_get_radios_async)
    bt_mod.BluetoothAdapter = types.SimpleNamespace(get_default_async=_get_default_async)

    mods = {
        "winrt": types.ModuleType("winrt"),
        "winrt.windows": types.ModuleType("winrt.windows"),
        "winrt.windows.devices": types.ModuleType("winrt.windows.devices"),
        "winrt.windows.devices.radios": radio_mod,
        "winrt.windows.devices.bluetooth": bt_mod,
    }
    saved = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestWinRtPreflight(unittest.TestCase):
    def _radios(self, state, adapter=True):
        rlist = [] if state is None else [_FakeRadio(kind=3, state=state)]
        # 混入 WiFi（kind=1）确认会被过滤
        rlist.append(_FakeRadio(kind=1, state=1, name="WLAN"))
        ba = _FakeBluetoothAdapter(
            device_id=r"\\?\USB#VID_8087&PID_0033#5&1#0&1#{92383b0e-f90e-4ac9-8d44-8c2d0d0ebda2}"
        ) if adapter else None
        with _fake_winrt(rlist, ba):
            with mock.patch.object(ble_worker, "_win_bt_adapter_details", return_value={"name": "英特尔(R) 无线 Bluetooth(R)"}):
                return asyncio.run(ble_worker._winrt_radios_async())

    def _preflight(self, state, adapter=True):
        rlist = [] if state is None else [_FakeRadio(kind=3, state=state)]
        ba = _FakeBluetoothAdapter() if adapter else None
        with _fake_winrt(rlist, ba), mock.patch.object(os_name_target(), "name", "nt"), \
                mock.patch.object(ble_worker, "BLE_DEPS_OK", True), \
                mock.patch.object(ble_worker, "_win_bt_adapter_details", return_value={}):
            return ble_worker._preflight_impl()

    def test_on_state_1_reported_powered_and_available(self):
        radios = self._radios(1)
        self.assertEqual(len(radios), 1)                      # WiFi 被过滤
        self.assertEqual(radios[0]["state"], 1)
        self.assertTrue(radios[0]["powered"])
        self.assertEqual(radios[0]["note"], "已开启")
        self.assertEqual(radios[0]["name"], "英特尔(R) 无线 Bluetooth(R)")
        self.assertEqual(radios[0]["address"], "0C:91:92:56:10:16")

        info = self._preflight(1)
        self.assertTrue(info["available"])
        self.assertEqual(info["hardware"], "present")
        self.assertEqual(info["error"], "")
        self.assertTrue(info["adapters"][0]["powered"])

    def test_off_state_2_reported_off_and_unavailable(self):
        # 旧代码把 state=2 当成已开启，这里专门防回归
        radios = self._radios(2)
        self.assertFalse(radios[0]["powered"])
        self.assertEqual(radios[0]["note"], "已关闭")

        info = self._preflight(2)
        self.assertFalse(info["available"])
        self.assertEqual(info["hardware"], "present")
        self.assertIn("已关闭", info["error"])
        self.assertIn("Windows 设置", info["error"])

    def test_disabled_state_3_unavailable(self):
        radios = self._radios(3)
        self.assertFalse(radios[0]["powered"])
        self.assertEqual(radios[0]["note"], "已禁用")

        info = self._preflight(3)
        self.assertFalse(info["available"])
        self.assertIn("已关闭/被禁用", info["error"])

    def test_unknown_state_0_not_treated_as_off(self):
        info = self._preflight(0)
        self.assertTrue(info["available"])          # Unknown 交给扫描实测，不误杀
        self.assertFalse(info["adapters"][0]["powered"])
        self.assertEqual(info["adapters"][0]["note"], "状态未知")

    def test_no_bluetooth_radio_reports_hardware_none(self):
        info = self._preflight(None, adapter=False)
        self.assertFalse(info["available"])
        self.assertEqual(info["hardware"], "none")
        self.assertIn("未检测到蓝牙硬件", info["error"])

    def test_enrichment_failure_keeps_radio_info(self):
        rlist = [_FakeRadio(kind=3, state=1)]
        with _fake_winrt(rlist, None):
            # BluetoothAdapter.get_default_async 返回 None 时不应抛异常，保留原始 name/address
            radios = asyncio.run(ble_worker._winrt_radios_async())
        self.assertEqual(len(radios), 1)
        self.assertTrue(radios[0]["powered"])
        self.assertEqual(radios[0]["address"], "本机")


def os_name_target():
    import os
    return os


if __name__ == "__main__":
    unittest.main(verbosity=2)
