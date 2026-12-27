#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 系统托盘支持（纯 ctypes Win32，零第三方依赖，供 PC exe 使用）。

行为约定：
- 最小化或点击关闭（X）主窗口时，隐藏窗口到系统托盘，串口/蓝牙推送与状态页后台服务持续运行；
- 单击 / 双击托盘图标，或右键菜单「显示主窗口」，恢复并置顶主窗口；
- 右键菜单「退出 Fnfo」才真正结束程序；退出前主动 NIM_DELETE 移除图标，避免托盘残留幽灵图标；
- 托盘消息窗口运行在自己的守护线程与独立 Win32 消息循环中，不依赖 pywebview 内部消息泵；
  仅当托盘图标创建成功后才接管最小化/关闭事件，避免托盘不可用时窗口被隐藏后找不回来。
"""

import ctypes
import itertools
import os
import sys
import threading
import time
from ctypes import POINTER, WINFUNCTYPE, Structure, byref, c_int, c_ssize_t, c_size_t, c_void_p, sizeof
from ctypes import wintypes

# ctypes 回调对象一旦被 GC，Windows 再回调到已释放 trampoline 会造成内存破坏。
# 模块级列表永久持有所有创建的 WNDPROC，彻底杜绝悬空调用。
_WNDPROC_KEEPALIVE = []
_CLASS_SEQ = itertools.count(1)

# 菜单命令 ID（WM_COMMAND / TrackPopupMenu 返回值）
IDM_SHOW = 1001
IDM_QUIT = 1002

MENU_SHOW_TEXT = "显示主窗口"
MENU_QUIT_TEXT = "退出 Fnfo"

# Win32 常量
WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_CONTEXTMENU = 0x007B
WM_QUIT = 0x0012
WM_APP = 0x8000
WM_TRAYICON = WM_APP + 1

WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010

NIIF_INFO = 0x00000001

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040

SM_CXSMICON = 49
SM_CYSMICON = 50

SW_HIDE = 0
SW_SHOWNORMAL = 1
SW_RESTORE = 9

SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040

SPI_GETWORKAREA = 0x0030
MONITOR_DEFAULTTONULL = 0

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_DEFAULT = 0x00001000

TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100

IDI_APPLICATION = 32512
IDC_ARROW = 32512

ERROR_CLASS_ALREADY_EXISTS = 1410

LRESULT = c_ssize_t
WNDPROC = WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class NOTIFYICONDATAW(Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uTimeout", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", wintypes.BYTE * 16),
        ("hBalloonIcon", wintypes.HICON),
    ]


class WNDCLASSW(Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", c_int),
        ("cbWndExtra", c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)

    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    user32.RegisterClassW.argtypes = [POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, c_void_p,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.DestroyWindow.restype = wintypes.BOOL
    user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
    user32.UnregisterClassW.restype = wintypes.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.PostQuitMessage.restype = None
    user32.GetMessageW.argtypes = [POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = ctypes.c_int
    user32.TranslateMessage.argtypes = [POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostThreadMessageW.restype = wintypes.BOOL
    user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wintypes.UINT
    user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    user32.LoadCursorW.restype = wintypes.HANDLE
    user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    user32.LoadIconW.restype = wintypes.HICON
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HICON
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    user32.DestroyIcon.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.CreatePopupMenu.argtypes = []
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, c_size_t, wintypes.LPCWSTR]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, wintypes.HWND, c_void_p]
    user32.TrackPopupMenu.restype = wintypes.UINT
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL
    user32.GetMenuItemCount.argtypes = [wintypes.HMENU]
    user32.GetMenuItemCount.restype = ctypes.c_int
    user32.GetCursorPos.argtypes = [POINTER(wintypes.POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = [wintypes.HWND, POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.MonitorFromRect.argtypes = [POINTER(wintypes.RECT), wintypes.DWORD]
    user32.MonitorFromRect.restype = wintypes.HANDLE
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, c_int, c_int, c_int, c_int, wintypes.UINT]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, c_void_p, wintypes.UINT]
    user32.SystemParametersInfoW.restype = wintypes.BOOL
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD

    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wintypes.BOOL
    shell32.ExtractIconExW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, POINTER(wintypes.HICON),
                                      POINTER(wintypes.HICON), wintypes.UINT]
    shell32.ExtractIconExW.restype = wintypes.UINT
else:
    user32 = kernel32 = shell32 = None


def default_icon_path():
    """源码运行时的 fnfo.ico 路径（不存在时返回空串）。"""
    p = os.path.abspath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "exe", "fnfo.ico"))
    return p if os.path.isfile(p) else ""


class WinTrayIcon:
    """独立守护线程上的系统托盘图标与隐藏消息窗口。"""

    WINDOW_CLASS_PREFIX = "FnfoTrayWindow_"

    def __init__(self, on_show, on_quit, tooltip="Fnfo 状态推送", icon_path=""):
        self._on_show = on_show
        self._on_quit = on_quit
        self._tooltip = (tooltip or "Fnfo")[:127]
        self._icon_path = icon_path or default_icon_path()

        self._ready = threading.Event()
        self._stop = threading.Event()
        self._ok = False
        self._error = ""

        self._hwnd = None
        self._tid = 0
        self._hicon = None
        self._own_hicon = False
        self._taskbar_created = 0
        self._hinst = None
        self._class_name = f"{self.WINDOW_CLASS_PREFIX}{os.getpid()}_{next(_CLASS_SEQ)}"
        self._balloon_shown = False
        self._last_show_ts = 0.0
        self._wndproc_ref = None      # 必须持有引用，防止 ctypes 回调被 GC 回收
        self._thread = None

    def start(self, timeout=5.0):
        """启动托盘线程并等待 Shell_NotifyIconW(NIM_ADD) 完成。成功返回 True。"""
        if os.name != "nt":
            return False
        if self._thread is not None:
            return self._ready.wait(timeout) and self._ok
        self._thread = threading.Thread(target=self._run, name="fnfo-tray", daemon=True)
        self._thread.start()
        self._ready.wait(timeout)
        return self._ready.is_set() and self._ok

    def is_running(self):
        return bool(self._ok and self._thread is not None and self._thread.is_alive()
                    and not self._stop.is_set())

    def hwnd(self):
        return int(self._hwnd) if self._hwnd else 0

    def notify_once(self, title, text, timeout_ms=5000):
        """每次进程运行最多弹一次气泡提示，告知窗口已收起到托盘。"""
        if self._balloon_shown or not self.is_running():
            return False
        self._balloon_shown = True
        try:
            nid = self._make_nid(NIF_INFO)
            nid.szInfo = (text or "")[:255]
            nid.szInfoTitle = (title or "")[:63]
            nid.dwInfoFlags = NIIF_INFO
            nid.uTimeout = int(timeout_ms)
            return bool(shell32.Shell_NotifyIconW(NIM_MODIFY, byref(nid)))
        except Exception:
            return False

    def stop(self, join_timeout=3.0):
        """移除托盘图标并结束托盘线程（幂等，可从任意线程调用）。"""
        self._stop.set()
        hwnd = self._hwnd
        if hwnd:
            self._delete_icon()
            try:
                user32.PostMessageW(wintypes.HWND(hwnd), WM_CLOSE, 0, 0)
            except Exception:
                pass
        if self._tid:
            try:
                user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        t = self._thread
        if t is not None and t.is_alive() and threading.current_thread() is not t:
            t.join(timeout=join_timeout)

    # ---------------------------------------------------------------- 内部实现
    def _make_nid(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = sizeof(NOTIFYICONDATAW)
        nid.hWnd = wintypes.HWND(self._hwnd)
        nid.uID = 1
        nid.uFlags = flags
        if flags & NIF_MESSAGE:
            nid.uCallbackMessage = WM_TRAYICON
        if flags & NIF_ICON:
            nid.hIcon = wintypes.HICON(self._hicon)
        if flags & NIF_TIP:
            nid.szTip = self._tooltip
        return nid

    def _add_icon(self):
        if not self._hwnd or not self._hicon:
            return False
        nid = self._make_nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        return bool(shell32.Shell_NotifyIconW(NIM_ADD, byref(nid)))

    def _delete_icon(self):
        if not self._hwnd:
            return
        try:
            nid = self._make_nid(0)
            shell32.Shell_NotifyIconW(NIM_DELETE, byref(nid))
        except Exception:
            pass

    def _load_icon(self):
        """优先取 exe 内嵌图标（32x32 大图标交给系统缩放更清晰），退回 .ico 文件或系统默认图标。"""
        # 1) PyInstaller exe 内嵌图标资源
        if getattr(sys, "frozen", False) and sys.executable and os.path.isfile(sys.executable):
            large = wintypes.HICON()
            small = wintypes.HICON()
            try:
                if shell32.ExtractIconExW(sys.executable, 0, byref(large), byref(small), 1):
                    chosen = large.value if large.value else small.value
                    other = small.value if large.value else large.value
                    if other:
                        user32.DestroyIcon(wintypes.HICON(other))
                    if chosen:
                        self._hicon = chosen
                        self._own_hicon = True
                        return self._hicon
            except Exception:
                pass

        # 2) 外部 fnfo.ico 文件（源码运行或未嵌入图标时）
        if self._icon_path and os.path.isfile(self._icon_path):
            cx = max(16, int(user32.GetSystemMetrics(SM_CXSMICON)))
            cy = max(16, int(user32.GetSystemMetrics(SM_CYSMICON)))
            hicon = user32.LoadImageW(None, self._icon_path, IMAGE_ICON, cx, cy, LR_LOADFROMFILE)
            if hicon:
                self._hicon = hicon
                self._own_hicon = True
                return self._hicon

        # 3) 系统默认图标（共享句柄，不可 DestroyIcon）
        hicon = user32.LoadIconW(None, wintypes.LPCWSTR(IDI_APPLICATION))
        if hicon:
            self._hicon = hicon
            self._own_hicon = False
        return self._hicon

    def _build_menu(self):
        """构建右键弹出菜单（独立出来便于测试，不在此处弹出）。"""
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING | MF_DEFAULT, IDM_SHOW, MENU_SHOW_TEXT)
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, IDM_QUIT, MENU_QUIT_TEXT)
        return menu

    def _show_menu(self):
        menu = self._build_menu()
        try:
            pt = wintypes.POINT()
            user32.GetCursorPos(byref(pt))
            # TrackPopupMenu 要求前台窗口，否则点击菜单外部时菜单不消失；结束后发 WM_NULL 解除挂起
            user32.SetForegroundWindow(wintypes.HWND(self._hwnd))
            cmd = user32.TrackPopupMenu(
                menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, wintypes.HWND(self._hwnd), None)
            user32.PostMessageW(wintypes.HWND(self._hwnd), WM_NULL, 0, 0)
            if cmd:
                user32.PostMessageW(wintypes.HWND(self._hwnd), WM_COMMAND, int(cmd), 0)
        finally:
            user32.DestroyMenu(menu)

    def _spawn_show(self):
        now = time.monotonic()
        if now - self._last_show_ts < 0.25:    # 双击会产生 LBUTTONUP×2 + DBLCLK，防抖合并
            return
        self._last_show_ts = now
        self._spawn(self._on_show)

    @staticmethod
    def _spawn(fn):
        threading.Thread(target=fn, daemon=True).start()

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAYICON:
                event = int(lparam) & 0xFFFF
                if event in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                    self._spawn_show()
                elif event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_menu()
                return 0
            if self._taskbar_created and msg == self._taskbar_created:
                # Explorer 重启后托盘图标会丢失，收到 TaskbarCreated 重新注册
                self._add_icon()
                return 0
            if msg == WM_COMMAND:
                cmd_id = int(wparam) & 0xFFFF
                if cmd_id == IDM_SHOW:
                    self._spawn_show()
                    return 0
                if cmd_id == IDM_QUIT:
                    self._spawn(self._on_quit)
                    return 0
            elif msg == WM_CLOSE:
                self._delete_icon()
                user32.DestroyWindow(wintypes.HWND(hwnd))
                if int(hwnd or 0) == self._hwnd:
                    self._hwnd = None
                return 0
            elif msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            # 窗口过程回调绝不能把 Python 异常抛回 Win32
            pass
        return user32.DefWindowProcW(wintypes.HWND(hwnd), msg, wparam, lparam)

    def _run(self):
        try:
            self._tid = int(kernel32.GetCurrentThreadId())
            hinst = kernel32.GetModuleHandleW(None)
            self._hinst = hinst
            self._wndproc_ref = WNDPROC(self._wnd_proc)
            _WNDPROC_KEEPALIVE.append(self._wndproc_ref)

            wc = WNDCLASSW()
            wc.style = 0
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = hinst
            wc.hCursor = user32.LoadCursorW(None, wintypes.LPCWSTR(IDC_ARROW))
            wc.lpszClassName = self._class_name
            atom = user32.RegisterClassW(byref(wc))
            if not atom and ctypes.get_last_error() != ERROR_CLASS_ALREADY_EXISTS:
                raise RuntimeError(f"RegisterClassW 失败（GetLastError={ctypes.get_last_error()}）")

            self._hwnd = user32.CreateWindowExW(
                0, self._class_name, "FnfoTrayMessageWindow", 0,
                0, 0, 0, 0, None, None, hinst, None)
            if not self._hwnd:
                raise RuntimeError(f"CreateWindowExW 失败（GetLastError={ctypes.get_last_error()}）")
            self._hwnd = int(self._hwnd)   # 统一存 int，避免跨线程 ctypes HWND 包装歧义

            self._taskbar_created = int(user32.RegisterWindowMessageW("TaskbarCreated"))
            if not self._load_icon():
                raise RuntimeError("无法加载托盘图标")

            self._ok = self._add_icon()
            if not self._ok:
                raise RuntimeError("Shell_NotifyIconW(NIM_ADD) 返回失败")
        except Exception as exc:
            self._ok = False
            self._error = str(exc)
        finally:
            self._ready.set()

        if not self._ok:
            self._cleanup_window_and_icon()
            return

        try:
            msg = wintypes.MSG()
            while not self._stop.is_set():
                ret = user32.GetMessageW(byref(msg), None, 0, 0)
                if ret == 0 or ret == -1:
                    break
                user32.TranslateMessage(byref(msg))
                user32.DispatchMessageW(byref(msg))
        finally:
            self._cleanup_window_and_icon()

    def _cleanup_window_and_icon(self):
        self._delete_icon()
        if self._hwnd:
            try:
                user32.DestroyWindow(wintypes.HWND(self._hwnd))
            except Exception:
                pass
            self._hwnd = None
        if self._class_name and self._hinst:
            try:
                user32.UnregisterClassW(self._class_name, self._hinst)
            except Exception:
                pass
            self._class_name = None
        if self._hicon and self._own_hicon:
            try:
                user32.DestroyIcon(wintypes.HICON(self._hicon))
            except Exception:
                pass
        self._hicon = None
        self._own_hicon = False


class TrayController:
    """把 pywebview 窗口事件与系统托盘连接起来。

    注意 pywebview 事件约定：
    - ``closing`` 回调同步执行，返回 ``False`` 才会取消关闭（winforms 层据此设 args.Cancel=True）；
    - ``minimized`` 回调在 pywebview 新建的工作线程执行，可直接调用 window.hide()；
    - ``window.destroy()`` 内部用 Invoke 投递 Close 到 UI 线程，必须在非 UI 线程调用。
    """

    def __init__(self, window, log=None, title="Fnfo", icon_path=""):
        self.window = window
        self.log = log or (lambda _m: None)
        self.title = title
        self.quit_event = threading.Event()
        self.tray = WinTrayIcon(
            on_show=self.show_window,
            on_quit=self.quit,
            tooltip="Fnfo 状态推送",
            icon_path=icon_path,
        )
        self._started = False
        self._watchdog = None
        # 串行化 show/hide 窗口操作：只在工作线程获取（UI 线程的 _on_closing 不直接取锁，不会死锁），
        # 避免恢复窗口的 SW_RESTORE 收尾与紧接着的最小化/关闭隐藏交错，导致窗口被重新弹出。
        self._op_lock = threading.Lock()
        self._normal_rect = None       # 最近一次正常（非最小化）且在屏幕内的窗口外框 (l, t, r, b)

    def start(self):
        """先建托盘图标，成功后再接管最小化/关闭事件；失败返回 False 且不改变原窗口行为。"""
        if os.name != "nt":
            return False
        if not self.tray.start(timeout=5.0):
            self.log(f"系统托盘图标创建失败：{self.tray._error or '超时'}")
            self.tray.stop()
            return False
        self.window.events.minimized += self._on_minimized
        self.window.events.closing += self._on_closing
        # 记录正常窗口几何位置，供屏幕外兜底恢复使用（事件回调带可变参数，兼容 moved/resized/shown）
        for ev_name in ("shown", "moved", "resized"):
            ev = getattr(self.window.events, ev_name, None)
            if ev is not None:
                try:
                    ev += self._on_geom_changed
                except Exception:
                    pass
        self._started = True
        return True

    def is_window_visible(self):
        if os.name != "nt":
            return False
        hwnd = self._native_hwnd()
        return bool(hwnd and user32.IsWindowVisible(wintypes.HWND(hwnd)))

    def _native_hwnd(self):
        if os.name != "nt":
            return 0
        native = getattr(self.window, "native", None)
        handle = getattr(native, "Handle", None) if native is not None else None
        if handle is not None:
            for getter in (lambda: int(handle.ToInt64()), lambda: int(handle)):
                try:
                    val = getter()
                    if val:
                        return val
                except Exception:
                    pass
        # 兜底按标题找本进程窗口，避免多开时误聚焦别的实例
        hwnd = user32.FindWindowW(None, self.title)
        if hwnd:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, byref(pid))
            if int(pid.value) == os.getpid():
                return int(hwnd)
        return 0

    def _window_rect_info(self, hwnd):
        r = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(hwnd), byref(r))
        rect = (int(r.left), int(r.top), int(r.right), int(r.bottom))
        on_screen = bool(user32.MonitorFromRect(byref(r), MONITOR_DEFAULTTONULL)) and rect[0] > -10000 and rect[1] > -10000
        return rect, on_screen

    def _on_geom_changed(self, *_args):
        # pywebview moved(x, y) / resized(w, h) / shown() 均会调用；仅在窗口可见且非最小化时记录
        try:
            hwnd = self._native_hwnd()
            if hwnd and user32.IsWindowVisible(wintypes.HWND(hwnd)) and not user32.IsIconic(wintypes.HWND(hwnd)):
                rect, on_screen = self._window_rect_info(hwnd)
                if on_screen and rect[2] - rect[0] >= 200 and rect[3] - rect[1] >= 200:
                    self._normal_rect = rect
        except Exception:
            pass

    def _fallback_rect(self):
        """计算屏幕内可见的窗口位置尺寸：优先上次正常位置，否则主显示器工作区居中。"""
        if self._normal_rect is not None:
            l, t, r, b = self._normal_rect
            probe = wintypes.RECT(l, t, r, b)
            if bool(user32.MonitorFromRect(byref(probe), MONITOR_DEFAULTTONULL)) and l > -10000 and t > -10000:
                return (l, t, max(420, r - l), max(480, b - t))
        wr = wintypes.RECT()
        user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, byref(wr), 0)
        aw = max(640, int(wr.right - wr.left))
        ah = max(480, int(wr.bottom - wr.top))
        w = min(960, aw)
        h = min(760, ah)
        x = int(wr.left) + (int(wr.right - wr.left) - w) // 2
        y = int(wr.top) + (int(wr.bottom - wr.top) - h) // 2
        return (x, y, w, h)

    def _hide_safely(self, reason):
        with self._op_lock:
            if self.quit_event.is_set() or not self.tray.is_running():
                return
            try:
                hwnd = self._native_hwnd()
                if hwnd and user32.IsIconic(wintypes.HWND(hwnd)):
                    # 关键顺序：先把最小化窗口恢复为 Normal 再 Hide。
                    # 若在 Minimized 状态下直接 Hide，Win32/WinForms 会把 normalRect 记成
                    # -32000/-25600 最小化停靠点与最小尺寸，之后 Show 只能恢复到屏幕外。
                    self.window.restore()
                self.window.hide()
                self.log(f"窗口已收起到系统托盘（{reason}），后台推送与状态页继续运行")
            except Exception as exc:
                self.log(f"隐藏窗口到托盘失败：{exc}")

    def _notify_background_tip(self):
        self.tray.notify_once(
            "Fnfo 正在后台运行",
            "窗口已收起到系统托盘，数据推送不会中断。\n单击托盘图标恢复窗口，右键选择「退出 Fnfo」结束程序。",
        )

    def _on_minimized(self):
        # 签名保持 0 个位置参数，匹配 pywebview Event.execute 的 inspect.signature 分支
        if self.quit_event.is_set():
            return
        self._hide_safely("最小化")
        self._notify_background_tip()

    def _on_closing(self):
        if self.quit_event.is_set():
            return True                     # 真退出：不取消关闭
        timer = threading.Timer(0.05, self._hide_after_close)
        timer.daemon = True
        timer.start()
        self._notify_background_tip()
        return False                        # pywebview：任一回调返回 False 即取消关闭

    def _hide_after_close(self):
        self._hide_safely("关闭按钮")

    def show_window(self):
        with self._op_lock:
            if self.quit_event.is_set():
                return
            try:
                self.window.show()
            except Exception as exc:
                self.log(f"show 调用异常（忽略并继续置顶）：{exc}")
            hwnd = self._native_hwnd()
            if hwnd and os.name == "nt":
                try:
                    wh = wintypes.HWND(hwnd)
                    if user32.IsIconic(wh):
                        user32.ShowWindow(wh, SW_RESTORE)
                        try:
                            self.window.restore()
                        except Exception:
                            pass
                    # 屏幕外兜底：位置不在任何显示器内（或被最小化坐标污染/外接屏拔出），拉回可见区域
                    _rect, on_screen = self._window_rect_info(hwnd)
                    if not on_screen:
                        x, y, w, h = self._fallback_rect()
                        user32.ShowWindow(wh, SW_RESTORE)
                        # 纯 Win32 物理像素坐标（与 GetWindowRect/_normal_rect 同一坐标系），
                        # 不再叠加 window.move/resize（后者是逻辑像素，DPI 缩放>100% 时会二次放大）
                        user32.SetWindowPos(wh, None, x, y, w, h, SWP_NOZORDER | SWP_SHOWWINDOW)
                        self.log(f"检测到窗口位置不在屏幕内，已拉回 ({x}, {y}) 尺寸 {w}x{h}")
                    user32.BringWindowToTop(wh)
                    user32.SetForegroundWindow(wh)
                except Exception:
                    pass

    def quit(self):
        """托盘菜单「退出」：幂等；移除托盘图标并销毁窗口，5 秒未完成兜底强制退出。"""
        if self.quit_event.is_set():
            return
        self.quit_event.set()
        self.log("收到托盘「退出」请求，正在退出 Fnfo...")

        watchdog = threading.Timer(5.0, lambda: os._exit(0))
        watchdog.daemon = True
        self._watchdog = watchdog
        watchdog.start()

        try:
            self.tray.stop()
        except Exception:
            pass
        try:
            self.window.destroy()
        except Exception as exc:
            self.log(f"销毁窗口异常：{exc}")

    def stop(self):
        """webview.start() 返回后的兜底清理（取消兜底强退定时器并移除托盘图标）。"""
        self.quit_event.set()
        if self._watchdog is not None:
            self._watchdog.cancel()
            self._watchdog = None
        self.tray.stop()
