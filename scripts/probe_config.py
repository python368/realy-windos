# -*- coding: utf-8 -*-
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_cfg_")

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

from relay.theme import RelayTheme
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.ui.provider_config import RelayProviderConfigView, AddProviderView, EditProviderView
from relay.ui.search_config import RelaySearchConfigView, AddSearchProviderView, EditSearchProviderView
from relay.models import ProviderConfig, ProviderType, AuthType, SearchProviderConfig, SearchProviderType

theme = RelayTheme()
pm = ProviderManager()
sm = SearchManager()

# 空状态视图
v = RelayProviderConfigView(pm, theme)
v.show(); app.processEvents(); v.grab(); v.hide()
print("ProviderConfigView(empty) paint ok")

# 有数据视图
pm.add_provider(ProviderConfig(name="DeepSeek", providerType=ProviderType.deepseek, baseURL="https://api.deepseek.com/v1", apiKey="sk-1", authType=AuthType.bearer))
pm.add_provider(ProviderConfig(name="Ollama 本地", providerType=ProviderType.ollama, baseURL="http://127.0.0.1:11434", defaultModel="llama2"))
v2 = RelayProviderConfigView(pm, theme)
v2.show(); app.processEvents(); v2.grab(); v2.hide()
print("ProviderConfigView(with data) paint ok")

# 添加/编辑表单
a = AddProviderView(pm, theme); a.show(); app.processEvents(); a.grab(); a.hide()
print("AddProviderView paint ok")
e = EditProviderView(pm, pm.providers[0], theme); e.show(); app.processEvents(); e.grab(); e.hide()
print("EditProviderView paint ok")

sv = RelaySearchConfigView(sm, theme)
sv.show(); app.processEvents(); sv.grab(); sv.hide()
print("SearchConfigView(empty) paint ok")
sm.add_provider(SearchProviderConfig(name="Brave", providerType=SearchProviderType.web, baseURL="https://api.search.brave.com/res/v1", apiKey="k"))
sv2 = RelaySearchConfigView(sm, theme)
sv2.show(); app.processEvents(); sv2.grab(); sv2.hide()
print("SearchConfigView(with data) paint ok")
sa = AddSearchProviderView(sm, theme); sa.show(); app.processEvents(); sa.grab(); sa.hide()
print("AddSearchProviderView paint ok")
se = EditSearchProviderView(sm, sm.providers[0], theme); se.show(); app.processEvents(); se.grab(); se.hide()
print("EditSearchProviderView paint ok")
app.quit()
