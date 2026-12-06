# -*- coding: utf-8 -*-
"""自动化层只读功能探针（截屏/窗口枚举/活动应用/剪贴板，不动鼠标键盘）。"""
import os, sys, asyncio
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from relay.automation import AutomationLayer

async def main():
    a = AutomationLayer()
    try:
        shot = await a.capture_screen()
        print("capture_screen:", len(shot), "bytes PNG")
    except Exception as e:
        print("capture_screen FAILED:", e)
    try:
        wins = await a.get_open_windows()
        print("get_open_windows:", len(wins), "windows;", wins[:3] if wins else [])
    except Exception as e:
        print("get_open_windows FAILED:", e)
    try:
        act = await a.get_active_application()
        print("get_active_application:", act)
    except Exception as e:
        print("get_active_application FAILED:", e)
    try:
        clip = await a.get_clipboard()
        print("get_clipboard:", repr(clip)[:80])
    except Exception as e:
        print("get_clipboard FAILED:", e)
    try:
        sel = await a.get_selected_text()
        print("get_selected_text:", repr(sel))
    except Exception as e:
        print("get_selected_text FAILED:", e)
    app.quit()

asyncio.run(main())
