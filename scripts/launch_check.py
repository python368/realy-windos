# -*- coding: utf-8 -*-
"""真实显示环境启动验证：3 秒后自动退出。"""
import os, sys, tempfile
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_launch_")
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
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()
am = AutomationLayer()
eng = RelayAgentEngine(ms, pm, sm, am)
win = MainWindow(theme, ms, pm, sm, eng)
win.show()
print("LAUNCH OK: window visible =", win.isVisible(), "size =", win.width(), "x", win.height())
QTimer.singleShot(3000, app.quit)
sys.exit(app.exec())
