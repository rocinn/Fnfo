#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""蓝牙预检防卡死 + 状态页非阻塞回归测试（无需蓝牙硬件，mock 可跑）。

回归背景（线上实测日志确认）：
在无蓝牙硬件、BlueZ(org.bluez) 未运行但有 D-Bus 激活配置的机器上，旧 preflight 直接向
org.bluez 发 introspect，触发 D-Bus/systemd 自动激活 bluetooth.service 并卡满 25 秒超时；
同时 bridge 的 /api/status 同步等待 preflight、缓存只在成功后更新且无锁，前端每 2 秒无去重轮询，
导致并发请求堆到 60+、单请求等待超过 100 秒，页面迟迟加载不出、切换布局后旧快照回跳。
"""
import asyncio
import json
import os
import sys
import threading
import time
import unittest
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

APP = Path(__file__).resolve().parents[1] / "fnfo" / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "vendor"))

import ble_worker  # noqa: E402
import bridge  # noqa: E402


def _hw_none():
    return {"verdict": "none", "hci": [], "usb": [], "pci": []}


def _hw_present():
    return {"verdict": "present", "hci": ["hci0"], "usb": [], "pci": []}


class TestLinuxPreflightGuards(unittest.TestCase):
    def test_no_hardware_skips_dbus_entirely(self):
        with mock.patch.object(os, "name", "posix"), \
                mock.patch.object(ble_worker, "BLE_DEPS_OK", True), \
                mock.patch.object(ble_worker, "_linux_hardware", return_value=_hw_none()), \
                mock.patch.object(ble_worker.asyncio, "run", side_effect=AssertionError("无硬件不应调用 D-Bus")):
            t0 = time.monotonic()
            info = ble_worker._preflight_impl()
            dt = time.monotonic() - t0
        self.assertLess(dt, 0.5)
        self.assertEqual(info["hardware"], "none")
        self.assertFalse(info["available"])
        self.assertIn("未检测到蓝牙硬件", info["error"])

    def test_name_has_owner_false_never_introspects_bluez(self):
        from dbus_fast import MessageType

        class FakeBus:
            introspect_calls = 0
            disconnected = False

            async def connect(self):
                return self

            async def call(self, msg):
                self.last_member = msg.member
                return SimpleNamespace(message_type=MessageType.METHOD_RETURN, body=[False])

            async def introspect(self, *a, **kw):
                FakeBus.introspect_calls += 1
                return None

            def disconnect(self):
                self.disconnected = True

        created = []

        def make_bus(**kw):
            b = FakeBus()
            created.append(b)
            return b

        import types
        fake_aio = types.ModuleType("dbus_fast.aio")
        fake_aio.MessageBus = lambda **kw: make_bus(**kw)
        with mock.patch.dict(sys.modules, {"dbus_fast.aio": fake_aio}):
            t0 = time.monotonic()
            with self.assertRaises(ble_worker._BlueZServiceNotRunning):
                asyncio.run(ble_worker._list_adapters())
            dt = time.monotonic() - t0
        self.assertLess(dt, 0.5)
        self.assertEqual(FakeBus.introspect_calls, 0, "org.bluez 无属主时绝不能调 introspect 触发激活")
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].disconnected, "异常路径也必须断开 D-Bus 连接")

    def test_dbus_introspect_hang_is_bounded_by_timeout(self):
        from dbus_fast import MessageType

        class SlowBus:
            async def connect(self):
                return self

            async def call(self, msg):
                return SimpleNamespace(message_type=MessageType.METHOD_RETURN, body=[True])  # BlueZ 声称在线

            async def introspect(self, *a, **kw):
                await asyncio.sleep(5)          # 模拟 bluetoothd 卡死不应答
                return None

            def disconnect(self):
                pass

        import types
        fake_aio = types.ModuleType("dbus_fast.aio")
        fake_aio.MessageBus = lambda **kw: SlowBus()
        with mock.patch.dict(sys.modules, {"dbus_fast.aio": fake_aio}), \
                mock.patch.object(ble_worker, "_DBUS_CALL_TIMEOUT", 0.2), \
                mock.patch.object(os, "name", "posix"), \
                mock.patch.object(ble_worker, "BLE_DEPS_OK", True), \
                mock.patch.object(ble_worker, "_linux_hardware", return_value=_hw_present()):
            t0 = time.monotonic()
            info = ble_worker._preflight_impl()
            dt = time.monotonic() - t0
        self.assertLess(dt, 1.5, "D-Bus 卡死必须在硬超时内返回")
        self.assertFalse(info["available"])
        self.assertIn("BlueZ 服务未运行", info["error"])


class TestStatusApiNonBlocking(unittest.TestCase):
    def setUp(self):
        # 清理模块级缓存与单飞状态，避免测试间污染
        with bridge._BT_CACHE_LOCK:
            bridge._BT_CACHE.update(t=0.0, info=None)
        with bridge._BT_STATE_LOCK:
            bridge._BT_TASK.update(thread=None, event=None)
        bridge._BT_LOG_SIG["sig"] = None

        self.srv = bridge._StatusHTTPServer(("127.0.0.1", 0), bridge.StatusHandler)
        self.port = self.srv.server_address[1]
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        with bridge._BT_STATE_LOCK:
            t = bridge._BT_TASK.get("thread")
        if t is not None:
            t.join(timeout=5)

    def _get_status(self):
        t0 = time.monotonic()
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/status", timeout=5) as r:
            body = json.loads(r.read())
        return time.monotonic() - t0, body

    def test_status_never_blocks_on_25s_like_preflight_and_singleflight(self):
        counter = {"calls": 0, "running_max": 0}
        c_lock = threading.Lock()
        release = threading.Event()

        def slow_preflight():
            with c_lock:
                counter["calls"] += 1
                counter["running_max"] = max(counter["running_max"], counter["calls"] - (counter.get("finished") or 0))
            # 模拟线上卡 25 秒的预检（这里用 event 阻塞模拟，完成由测试控制）
            release.wait(timeout=5)
            with c_lock:
                counter["finished"] = counter.get("finished", 0) + 1
            return {"available": False, "adapters": [], "hardware": "none",
                    "error": "模拟慢蓝牙预检（BlueZ 服务未运行）"}

        with mock.patch.object(bridge, "ble_worker") as fake_bw:
            fake_bw.preflight.side_effect = slow_preflight
            # 第一次请求即使遇到慢预检也必须在远小于 25s 的时间内返回
            dt0, body0 = self._get_status()
            self.assertLess(dt0, 0.5, f"首次 /api/status 不得阻塞等待慢预检，实际 {dt0:.3f}s")

            # 预检卡住期间连发 40 个并发 /api/status
            with ThreadPoolExecutor(max_workers=16) as pool:
                results = list(pool.map(lambda _: self._get_status(), range(40)))
            max_dt = max(r[0] for r in results)
            self.assertLess(max_dt, 1.5, f"慢预检期间所有 /api/status 都必须快速返回（原卡顿 25s+），最慢 {max_dt:.3f}s")
            self.assertEqual(counter["calls"], 1, "慢预检未完成期间只能有 1 个后台预检任务在跑（单飞）")

            # 后台慢预检完成后，/api/status 能拿到真实结论，且负缓存生效不立刻重跑
            release.set()
            for _ in range(50):
                _, body = self._get_status()
                if body["bluetooth"].get("error", "").startswith("模拟慢蓝牙预检"):
                    break
                time.sleep(0.05)
            self.assertEqual(body["bluetooth"]["hardware"], "none")
            for _ in range(5):
                self._get_status()
            self.assertEqual(counter["calls"], 1, "不可用结果应有 30s 负缓存，不应每次轮询立刻重跑")

    def test_manual_bluetooth_check_forces_and_waits_for_fresh_result(self):
        counter = {"calls": 0}

        def fake_preflight():
            counter["calls"] += 1
            n = counter["calls"]
            return {"available": n > 1, "adapters": [], "hardware": "present",
                    "error": "" if n > 1 else "尚未可用", "tag": f"run{n}"}

        with mock.patch.object(bridge, "ble_worker") as fake_bw:
            fake_bw.preflight.side_effect = fake_preflight
            self._get_status()      # 首次触发后台刷新
            for _ in range(50):
                _, b = self._get_status()
                if b["bluetooth"].get("tag") == "run1":
                    break
                time.sleep(0.05)
            # 手动 /api/bluetooth 必须强制重检并等到新结果，即使缓存还没过期
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/bluetooth", timeout=3) as r:
                res = json.loads(r.read())
            self.assertEqual(res.get("tag"), "run2")
            self.assertTrue(res.get("ok"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
