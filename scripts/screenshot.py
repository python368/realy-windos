# -*- coding: utf-8 -*-
"""离屏渲染主界面截图（浅色/深色）用于视觉对照。"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_shot_")

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

import datetime as dt
from relay.theme import RelayTheme, RelayAppearance, RelayAccentColor, MotionPreference
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.automation import AutomationLayer
from relay.agent import RelayAgentEngine
from relay.ui.main_window import MainWindow
from relay.models import Message

theme = RelayTheme()
theme.appearance = RelayAppearance.light
theme.accent = RelayAccentColor.blue
theme.reduce_transparency = False
theme.motion = MotionPreference.standard
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()
am = AutomationLayer()
eng = RelayAgentEngine(ms, pm, sm, am)

win = MainWindow(theme, ms, pm, sm, eng)
win.resize(860, 640)
win.show()
app.processEvents()

# 空状态（浅色）
win.grab().save("D:\\realy windos版本\\shots\\01-empty-light.png")

# 加几条消息
now = dt.datetime.now(dt.timezone.utc)
msgs = [
    Message(text="你好，我是 Relay", isUser=False, timestamp=now),
    Message(text="把桌面整理一下", isUser=True, timestamp=now),
    Message(text="好的，我正在处理：「把桌面整理一下」。", isUser=False, timestamp=now),
]
win._messages = list(msgs)
win._chat.set_messages(msgs)
app.processEvents()
win.grab().save("D:\\realy windos版本\\shots\\02-chat-light.png")

# 深色 + 紫色
theme.appearance = RelayAppearance.dark
theme.accent = RelayAccentColor.purple
win.refresh_theme()
app.processEvents()
win.grab().save("D:\\realy windos版本\\shots\\03-chat-dark-purple.png")

# 减少透明度 + 减少动态效果
theme.reduce_transparency = True
theme.motion = MotionPreference.reduced
win.refresh_theme()
app.processEvents()
win.grab().save("D:\\realy windos版本\\shots\\04-chat-dark-opaque.png")

print("screenshots saved")
app.quit()
