# -*- coding: utf-8 -*-
"""集成测试：完整走通 Provider/搜索配置流程（离屏）。"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_tmp = tempfile.mkdtemp(prefix="relay_integ_")
os.environ["APPDATA"] = _tmp

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

from relay.theme import RelayTheme
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.ui.provider_config import AddProviderView, RelayProviderConfigView
from relay.ui.search_config import AddSearchProviderView
from relay.models import ProviderType, AuthType, SearchProviderType

theme = RelayTheme()
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()

# 1. 通过 AddProviderView 表单填写
from PySide6.QtWidgets import QComboBox, QLineEdit
add = AddProviderView(pm, theme)
# 找控件（按类型）
edits = add.findChildren(QLineEdit)
combos = add.findChildren(QComboBox)
# 名称 / Base URL / 默认模型 / API Key 顺序（取决于子代理实现，逐项查找 placeholder 或位置）
print("line edits:", [(e.placeholderText(), e.text()) for e in edits])
print("combo items:", [combos[0].itemText(i) for i in range(combos[0].count())] if combos else "none")

# 按常见顺序填写: 名称, Base URL, 默认模型, API Key
edits[0].setText("OpenAI 官方")
edits[1].setText("https://api.openai.com/v1")
edits[2].setText("gpt-4o-mini")
edits[3].setText("sk-test-key")
combos[0].setCurrentIndex(0)  # OpenAI
print("添加按钮状态:", add._get_add_button() if hasattr(add, "_get_add_button") else "n/a")
app.quit()
