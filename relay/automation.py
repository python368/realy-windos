# -*- coding: utf-8 -*-
"""自动化层 —— Windows 等价实现，对应原版 RelayAutomationLayer.swift。

原版 macOS 技术：ScreenCaptureKit / CGWindowList / NSPasteboard / AX API / CGEvent /
NSWorkspace / Process(zsh)
Windows 等价技术：QScreen 截屏 / Win32 EnumWindows / QClipboard / 模拟 Ctrl+C /
SendInput（ctypes）/ 进程操作 / subprocess(cmd)

所有方法签名与返回语义与原版一致（async 方法返回可 await 对象）。
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import shutil
import subprocess
import tempfile
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication, QImage

from .models import Observation, SystemInfo, WindowInfo

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# ---------------------------------------------------------------------------
# Win32 常量
# ---------------------------------------------------------------------------
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

# 原版 keyCodeForSpecialKey 名称 → Windows VK
_VK_MAP = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "space": 0x20, "escape": 0x1B,
    "left": 0x25, "right": 0x27, "down": 0x28, "up": 0x26,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "delete": 0x2E, "backspace": 0x08, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
}


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD),
                ("union", ctypes.c_ubyte * 24)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


def _send_mouse(flags: int, x: int = 0, y: int = 0, data: int = 0):
    inp = _INPUT()
    inp.type = 0
    mi = _MOUSEINPUT()
    mi.dx = x
    mi.dy = y
    mi.mouseData = data
    mi.dwFlags = flags
    ctypes.memmove(inp.union, ctypes.addressof(mi), ctypes.sizeof(mi))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def _screen_to_abs(x: float, y: float) -> tuple:
    sx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    sy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    sw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    sh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    ax = int((x - sx) * 65535 / max(sw - 1, 1))
    ay = int((y - sy) * 65535 / max(sh - 1, 1))
    return ax, ay


def _send_key(vk: int, up: bool):
    inp = _INPUT()
    inp.type = 1
    ki = _KEYBDINPUT()
    ki.wVk = vk
    ki.dwFlags = KEYEVENTF_KEYUP if up else 0
    ctypes.memmove(inp.union, ctypes.addressof(ki), ctypes.sizeof(ki))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def _send_unicode(ch: str):
    """Unicode 字符输入（Windows 等价于 macOS 逐字符 keyDown/keyUp）。"""
    for unit in ch.encode("utf-16-le"):
        inp = _INPUT()
        inp.type = 1
        ki = _KEYBDINPUT()
        ki.wScan = unit
        ki.dwFlags = KEYEVENTF_UNICODE
        ctypes.memmove(inp.union, ctypes.addressof(ki), ctypes.sizeof(ki))
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


class AutomationLayer(QObject):
    """原版 AutomationLayer 的 Windows 等价实现。"""

    # MARK: 屏幕捕获 --------------------------------------------------------
    async def capture_screen(self) -> bytes:
        # 原版: ScreenCaptureKit 捕获主屏幕 -> PNG
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("无可用显示器")
        pixmap = screen.grabWindow(0)
        img: QImage = pixmap.toImage()
        buf = bytearray()
        import io
        from PySide6.QtCore import QBuffer
        b = QBuffer()
        b.open(QBuffer.OpenModeFlag.WriteOnly)
        img.save(b, "PNG")
        return bytes(b.data())

    # MARK: 窗口管理 --------------------------------------------------------
    async def get_open_windows(self) -> list:
        # 原版: CGWindowListCopyWindowInfo(.optionOnScreenOnly, .excludeDesktopElements)
        #       layer == 0（普通窗口），isActive = alpha > 0.5
        results: list[WindowInfo] = []

        def _enum(hwnd, _):
            if not user32.IsWindowVisible(hwnd):
                return True
            # 排除工具窗口（对应 macOS layer > 0）
            ex = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
            if ex & 0x00000080:  # WS_EX_TOOLWINDOW
                return True
            # 对应 kCGWindowAlpha > 0.5：排除 cloaked（不可见）窗口
            cloaked = wintypes.DWORD(0)
            try:
                import ctypes.wintypes as wt
                DwmGetWindowAttribute = ctypes.windll.dwmapi.DwmGetWindowAttribute
                DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            except Exception:
                pass
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, title, 512)
            if not title.value:
                return True
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            results.append(WindowInfo(
                appName=_process_name(pid.value),
                windowTitle=title.value,
                bounds={"x": float(rect.left), "y": float(rect.top),
                        "width": float(rect.right - rect.left),
                        "height": float(rect.bottom - rect.top)},
                isActive=cloaked.value == 0))
            return True

        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(EnumWindowsProc(_enum), 0)
        return results

    async def get_active_application(self) -> str | None:
        # 原版: NSWorkspace.shared.frontmostApplication.localizedName
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name = _process_name(pid.value)
        return name or None

    # MARK: 剪贴板与选中文本 ------------------------------------------------
    async def get_clipboard(self) -> str | None:
        from PySide6.QtWidgets import QApplication
        return QApplication.clipboard().text()

    def set_clipboard(self, text: str):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(text)

    async def get_selected_text(self) -> str | None:
        # 原版: Accessibility API 读取选中文本。
        # Windows 等价: 模拟 Ctrl+C 复制选中内容（读后恢复原剪贴板）。
        from PySide6.QtWidgets import QApplication
        clip = QApplication.clipboard()
        old = clip.text()
        old_mime = clip.mimeData()
        old_data = ""
        if old_mime is not None and old_mime.hasText():
            old_data = old_mime.text()
        _send_key(0x11, False)   # Ctrl down
        _send_key(0x43, False)   # C down
        _send_key(0x43, True)
        _send_key(0x11, True)
        await asyncio.sleep(0.05)
        selected = clip.text()
        # 恢复原剪贴板
        clip.setText(old_data if old_data is not None else old or "")
        if not selected:
            return None
        return selected

    # MARK: 鼠标操作 --------------------------------------------------------
    async def click(self, x: float, y: float):
        ax, ay = _screen_to_abs(x, y)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTDOWN, ax, ay)
        await asyncio.sleep(0.05)   # 原版 50ms
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTUP, ax, ay)

    async def double_click(self, x: float, y: float):
        await self.click(x, y)
        await asyncio.sleep(0.1)   # 原版 100ms
        await self.click(x, y)

    async def right_click(self, x: float, y: float):
        ax, ay = _screen_to_abs(x, y)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_RIGHTDOWN, ax, ay)
        await asyncio.sleep(0.05)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_RIGHTUP, ax, ay)

    def move_mouse(self, x: float, y: float):
        ax, ay = _screen_to_abs(x, y)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE, ax, ay)

    async def drag(self, from_x: float, from_y: float, to_x: float, to_y: float):
        fx, fy = _screen_to_abs(from_x, from_y)
        tx, ty = _screen_to_abs(to_x, to_y)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTDOWN, fx, fy)
        await asyncio.sleep(0.1)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE, tx, ty)
        await asyncio.sleep(0.1)
        _send_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTUP, tx, ty)

    async def scroll(self, dx: float, dy: float):
        # 原版: wheel1=dy, wheel2=dx
        if dy:
            _send_mouse(MOUSEEVENTF_WHEEL, data=int(dy))
        if dx:
            _send_mouse(MOUSEEVENTF_HWHEEL, data=int(dx))

    # MARK: 键盘操作 --------------------------------------------------------
    async def type(self, text: str):
        # 原版: 逐字符 keyDown/keyUp，每字符 10ms
        for ch in text:
            _send_unicode(ch)
            await asyncio.sleep(0.01)

    async def press_key(self, key: str):
        vk = _VK_MAP.get(key.lower(), 0)
        _send_key(vk, False)
        _send_key(vk, True)

    def press_hot_key(self, modifiers: list, key: int):
        for mod in modifiers:
            _send_key(mod, False)
        _send_key(key, False)
        _send_key(key, True)
        for mod in reversed(modifiers):
            _send_key(mod, True)

    # MARK: 应用控制 --------------------------------------------------------
    async def open_application(self, named: str):
        # 原版: NSWorkspace urlForApplication(withName:) -> open; 找不到抛
        #       "找不到应用: \(name)"
        try:
            exe = shutil.which(named) or shutil.which(named + ".exe")
            if exe:
                subprocess.Popen([exe], close_fds=True)
                return
            # 通过 shell start 命令（App Paths 注册的应用）
            r = subprocess.run(["cmd", "/c", "start", "", named],
                               capture_output=True, timeout=10)
            return
        except Exception:
            pass
        raise RuntimeError(f"找不到应用: {named}")

    async def close_application(self, named: str):
        # 原版: runningApplications(withBundleIdentifier:).terminate()
        base = named.lower()
        if base.endswith(".exe"):
            base = base[:-4]
        cmd = f"taskkill /F /IM {base}.exe /T"
        try:
            subprocess.run(cmd, shell=True, capture_output=True, timeout=30)
        except Exception:
            pass

    async def activate_application(self, named: str):
        base = named.lower()
        if base.endswith(".exe"):
            base = base[:-4]

        def _enum(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if _process_name(pid.value).lower() == base and user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
                return False
            return True

        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(EnumWindowsProc(_enum), 0)

    # MARK: 文件操作 --------------------------------------------------------
    async def open_file(self, at: str):
        os.startfile(at)

    async def save_file(self, at: str, content: str):
        # 原版: atomically 写 UTF-8（临时文件 + 替换）
        target = Path(at)
        fd, tmp = tempfile.mkstemp(dir=str(target.parent or "."), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp, str(target))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    async def read_file(self, at: str) -> str:
        return Path(at).read_text(encoding="utf-8")

    # MARK: Shell 命令 ------------------------------------------------------
    async def run_shell_command(self, command: str) -> str:
        # 原版: /bin/zsh -c, stdout+stderr 合并
        proc = await asyncio.create_subprocess_shell(
            command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        out, _ = await proc.communicate()
        return out.decode("utf-8", errors="replace")


def _process_name(pid: int) -> str:
    import ctypes
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return "unknown"
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        ok = kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        if ok:
            return Path(buf.value).stem
        return "unknown"
    finally:
        kernel32.CloseHandle(h)
