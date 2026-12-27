#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""win_tray 系统托盘单元测试（Windows 本机运行，不依赖真实串口/蓝牙/ESP32 硬件）。

覆盖：
- Shell_NotifyIconW 图标真实注册到系统托盘（Shell_NotifyIconGetRect 校验）并在 stop 后彻底清除；
- 右键菜单项文本、分隔线与命令 ID；
- 托盘窗口消息循环分发：WM_TRAYICON 单击恢复、WM_COMMAND「显示主窗口」与「退出 Fnfo」；
- pywebview 事件约定：minimized 不接管（最小化到任务栏）、closing 返回 False 取消关闭并隐藏、quit 后不取消关闭。
"""
import ctypes
import sys
import time
import unittest
from ctypes import wintypes
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "fnfo" / "app"
sys.path.insert(0, str(APP))

import win_tray  # noqa: E402


class _NOTIFYICONIDENTIFIER(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("guidItem", wintypes.BYTE * 16),
    ]


class _FakeEvent:
    """模拟 pywebview Event：closing 有回调返回 False 时 set() 返回 True。"""

    def __init__(self):
        self.handlers = []

    def __iadd__(self, fn):
        self.handlers.append(fn)
        return self

    def fire(self, cancelable=False):
        results = [fn() for fn in self.handlers]
        if cancelable:
            return any(r is False for r in results)
        return results


class _FakeWindow:
    def __init__(self):
        self.events = type("E", (), {})()
        self.events.minimized = _FakeEvent()
        self.events.closing = _FakeEvent()
        self.native = None
        self.visible = True
        self.restored = False
        self.destroyed = False

    def hide(self):
        self.visible = False

    def show(self):
        self.visible = True

    def restore(self):
        self.restored = True

    def destroy(self):
        # 模拟真实窗口销毁：先触发 closing，未取消才关闭
        cancel = self.events.closing.fire(cancelable=True)
        if not cancel:
            self.destroyed = True
            self.visible = False


@unittest.skipIf(sys.platform != "win32", "仅 Windows 支持系统托盘")
class WinTrayTest(unittest.TestCase):
    def _icon_in_tray(self, hwnd):
        idn = _NOTIFYICONIDENTIFIER()
        idn.cbSize = ctypes.sizeof(_NOTIFYICONIDENTIFIER)
        idn.hWnd = wintypes.HWND(hwnd)
        idn.uID = 1
        rect = wintypes.RECT()
        hr = win_tray.shell32.Shell_NotifyIconGetRect(ctypes.byref(idn), ctypes.byref(rect))
        if hr != 0:
            return None
        return (rect.left, rect.top, rect.right, rect.bottom)

    def test_icon_menu_and_lifecycle(self):
        tray = win_tray.WinTrayIcon(on_show=lambda: None, on_quit=lambda: None)
        self.assertTrue(tray.start(timeout=5.0), f"托盘启动失败: {tray._error}")
        try:
            self.assertTrue(tray.is_running())
            self.assertTrue(tray.hwnd())
            rect = self._icon_in_tray(tray.hwnd())
            self.assertIsNotNone(rect, "Shell_NotifyIconGetRect 未找到托盘图标")
            self.assertGreater(rect[2] - rect[0], 0)
            self.assertGreater(rect[3] - rect[1], 0)

            # 菜单结构：显示主窗口 / 分隔线 / 退出 Fnfo
            menu = tray._build_menu()
            try:
                self.assertEqual(win_tray.user32.GetMenuItemCount(menu), 3)
                buf = ctypes.create_unicode_buffer(64)
                get_menu_string = win_tray.user32.GetMenuStringW
                get_menu_string.argtypes = [wintypes.HMENU, wintypes.UINT,
                                            wintypes.LPWSTR, ctypes.c_int, wintypes.UINT]
                get_menu_string.restype = ctypes.c_int
                MF_BYCOMMAND = 0x0000
                self.assertEqual(get_menu_string(menu, win_tray.IDM_SHOW, buf, 64, MF_BYCOMMAND), len(win_tray.MENU_SHOW_TEXT))
                self.assertEqual(buf.value, win_tray.MENU_SHOW_TEXT)
                get_menu_string(menu, win_tray.IDM_QUIT, buf, 64, MF_BYCOMMAND)
                self.assertEqual(buf.value, win_tray.MENU_QUIT_TEXT)
            finally:
                win_tray.user32.DestroyMenu(menu)
        finally:
            hwnd_tray = tray.hwnd()
            tray.stop()

        self.assertFalse(tray._thread.is_alive(), "stop 后托盘线程未及时退出")
        self.assertIsNone(self._icon_in_tray(hwnd_tray), "stop 后托盘图标仍残留")

    def test_tray_controller_events_and_commands(self):
        win = _FakeWindow()
        ctl = win_tray.TrayController(win, title="FnfoTestNoWindow")
        self.assertTrue(ctl.start(), f"TrayController 启动失败: {ctl.tray._error}")
        try:
            hwnd_tray = ctl.tray.hwnd()
            self.assertIsNotNone(self._icon_in_tray(hwnd_tray))

            # 1. 最小化 → 不接管（不订阅 minimized 事件），保持窗口最小化到任务栏而非隐藏到托盘
            self.assertEqual(len(win.events.minimized.handlers), 0, "不应订阅 minimized 事件")
            win.events.minimized.fire()
            self.assertTrue(win.visible, "最小化不应把窗口隐藏到托盘")
            self.assertFalse(ctl.quit_event.is_set())
            self.assertIsNotNone(self._icon_in_tray(hwnd_tray))

            # 2. 关闭按钮 X（closing）→ 返回 False 取消关闭，延迟隐藏到托盘
            should_cancel = win.events.closing.fire(cancelable=True)
            self.assertTrue(should_cancel, "closing 应返回 True（即回调返回 False 取消关闭）")
            for _ in range(30):
                if not win.visible:
                    break
                time.sleep(0.05)
            self.assertFalse(win.visible, "关闭取消后窗口未隐藏到托盘")
            self.assertFalse(ctl.quit_event.is_set())

            # 3. 隐藏状态下托盘单击消息 → 恢复窗口（验证独立线程消息循环真实工作）
            time.sleep(0.3)  # 超过 0.25s 防双击防抖窗口
            win_tray.user32.PostMessageW(wintypes.HWND(hwnd_tray), win_tray.WM_TRAYICON, 0, win_tray.WM_LBUTTONUP)
            for _ in range(30):
                if win.visible:
                    break
                time.sleep(0.1)
            self.assertTrue(win.visible, "单击托盘图标消息未恢复窗口")

            # 4. 再次点 X 隐藏到托盘后，菜单命令 IDM_SHOW → 恢复窗口
            win.events.closing.fire(cancelable=True)
            for _ in range(30):
                if not win.visible:
                    break
                time.sleep(0.05)
            self.assertFalse(win.visible, "第二次关闭未收起到托盘")
            time.sleep(0.3)
            win_tray.user32.PostMessageW(wintypes.HWND(hwnd_tray), win_tray.WM_COMMAND, win_tray.IDM_SHOW, 0)
            for _ in range(30):
                if win.visible:
                    break
                time.sleep(0.1)
            self.assertTrue(win.visible, "IDM_SHOW 未恢复窗口")

            # 5. 菜单命令 IDM_QUIT → 真退出（不再取消关闭）、销毁窗口、移除托盘图标
            win_tray.user32.PostMessageW(wintypes.HWND(hwnd_tray), win_tray.WM_COMMAND, win_tray.IDM_QUIT, 0)
            for _ in range(50):
                if win.destroyed and not ctl.tray._thread.is_alive():
                    break
                time.sleep(0.1)
            self.assertTrue(ctl.quit_event.is_set(), "IDM_QUIT 未置位 quit_event")
            self.assertTrue(win.destroyed, "退出时窗口未被销毁（closing 仍被取消）")
            self.assertFalse(ctl.tray._thread.is_alive(), "退出后托盘线程未结束")
        finally:
            ctl.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
