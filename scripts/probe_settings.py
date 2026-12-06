# -*- coding: utf-8 -*-
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_set_")

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

from relay.theme import RelayTheme
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.ui.settings import RelaySettingsView
from relay.ui.provider_config import AddProviderView, EditProviderView
from relay.ui.search_config import AddSearchProviderView, EditSearchProviderView

theme = RelayTheme()
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()

v = RelaySettingsView(theme, ms, pm, sm)
v.show()
app.processEvents()
v.grab()
print("RelaySettingsView paint ok")
v.hide()

# 检查六个 Tab 是否都存在
from PySide6.QtWidgets import QTabWidget
tw = v.findChild(QTabWidget)
if tw is not None:
    print("tabs:", [tw.tabText(i) for i in range(tw.count())])
else:
    print("NO QTabWidget found")

# 记忆管理入口类
import relay.ui.settings as S
for name in ("MemoryListView", "MemoryDetailView"):
    print(name, ":", hasattr(S, name))
app.quit()
