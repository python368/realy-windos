# -*- coding: utf-8 -*-
"""设置页/配置页截图。"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_dlg_")

from PySide6.QtWidgets import QApplication, QTabWidget
app = QApplication(sys.argv)

from relay.theme import RelayTheme
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.ui.settings import RelaySettingsView, MemoryListView
from relay.ui.provider_config import RelayProviderConfigView, AddProviderView
from relay.ui.search_config import AddSearchProviderView
from relay.models import ProviderConfig, ProviderType, MemoryCategory

theme = RelayTheme()
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()
pm.add_provider(ProviderConfig(name="DeepSeek", providerType=ProviderType.deepseek, baseURL="https://api.deepseek.com/v1", defaultModel="deepseek-chat"))
sm.add_provider(__import__("relay.models", fromlist=["SearchProviderConfig"]).SearchProviderConfig(
    name="Brave", providerType=__import__("relay.models", fromlist=["SearchProviderType"]).SearchProviderType.web,
    baseURL="https://api.search.brave.com/res/v1"))
ms.add_memory(content="用户偏好深色模式", category=MemoryCategory.userPreference, importance=0.9, tags=["偏好"])

out = "D:\\realy windos版本\\shots"
v = RelaySettingsView(theme, ms, pm, sm)
tw = v.findChild(QTabWidget)
for i in range(tw.count()):
    tw.setCurrentIndex(i)
    v.show(); app.processEvents()
    v.grab().save(f"{out}\\settings-tab{i}.png")
    print("tab", tw.tabText(i), "saved")
v.hide()

pv = RelayProviderConfigView(pm, theme); pv.show(); app.processEvents()
pv.grab().save(f"{out}\\provider-config.png"); pv.hide()
print("provider config saved")
av = AddProviderView(pm, theme); av.show(); app.processEvents()
av.grab().save(f"{out}\\add-provider.png"); av.hide()
print("add provider saved")
sav = AddSearchProviderView(sm, theme); sav.show(); app.processEvents()
sav.grab().save(f"{out}\\add-search.png"); sav.hide()
print("add search saved")
ml = MemoryListView(ms, theme); ml.show(); app.processEvents()
ml.grab().save(f"{out}\\memory-list.png"); ml.hide()
print("memory list saved")
app.quit()
