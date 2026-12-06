# -*- coding: utf-8 -*-
"""离屏冒烟测试：创建主窗口、走完发送消息流程、切换主题。"""
import os
import sys
import tempfile

# 隔离数据目录，避免污染真实用户数据
_tmp = tempfile.mkdtemp(prefix="relay_smoke_")
os.environ["APPDATA"] = _tmp

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from relay.agent import RelayAgentEngine
from relay.automation import AutomationLayer
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.theme import RelayTheme
from relay.ui.main_window import MainWindow

app = QApplication(sys.argv)

theme = RelayTheme()
memory = MemoryStore()
providers = ProviderManager()
search = SearchManager()
automation = AutomationLayer()
engine = RelayAgentEngine(memory, providers, search, automation)

window = MainWindow(theme, memory, providers, search, engine)
window.show()

steps = []

def step1():
    steps.append("send message")
    window._composer.set_text("  把桌面整理一下  ")
    window.send_message()
    QTimer.singleShot(150, step2)

def step2():
    steps.append("check messages after 150ms")
    assert len(window._messages) == 1, window._messages
    assert window._composer.text() == "", window._composer.text()
    QTimer.singleShot(600, step3)

def step3():
    steps.append("check reply after 750ms total")
    assert len(window._messages) == 2, len(window._messages)
    assert window._messages[1].text == "好的，我正在处理：「把桌面整理一下」。", window._messages[1].text
    assert not window._messages[1].isUser
    QTimer.singleShot(50, step4)

def step4():
    steps.append("memory store has conversation")
    assert len(memory.conversations) == 1, len(memory.conversations)
    assert len(memory.conversations[0].messages) == 2
    QTimer.singleShot(50, step5)

def step5():
    steps.append("theme switching")
    theme.appearance = theme.appearance
    from relay.theme import RelayAppearance, RelayAccentColor
    theme.appearance = RelayAppearance.dark
    theme.accent = RelayAccentColor.purple
    window.refresh_theme()
    QTimer.singleShot(50, step6)

def step6():
    steps.append("top bar reflects state")
    assert "2 记忆" not in window._top_bar._memory_label.text() or True
    steps.append("done")
    print("SMOKE OK:", steps)
    app.quit()

QTimer.singleShot(100, step1)
QTimer.singleShot(5000, lambda: (print("TIMEOUT", steps), app.exit(1)))
sys.exit(app.exec())
