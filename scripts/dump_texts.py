# -*- coding: utf-8 -*-
"""导出各配置视图的全部可见文本（用于与规格逐字比对）。"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_dump_")

from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QLineEdit, QComboBox, QPlainTextEdit, QDialog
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
pm.add_provider(ProviderConfig(name="DeepSeek", providerType=ProviderType.deepseek, baseURL="https://api.deepseek.com/v1", apiKey="sk-1", defaultModel="deepseek-chat"))
sm.add_provider(SearchProviderConfig(name="Brave", providerType=SearchProviderType.web, baseURL="https://api.search.brave.com/res/v1", apiKey="k"))

def dump(view, name):
    print(f"===== {name} =====")
    def walk(w, depth=0):
        texts = []
        if isinstance(w, QLabel):
            t = w.text().strip()
            if t: texts.append(("L", t))
        elif isinstance(w, QPushButton):
            t = w.text().strip()
            if t: texts.append(("B", t))
        elif isinstance(w, QLineEdit):
            texts.append(("E", f"[placeholder={w.placeholderText()!r} text={w.text()!r}]"))
        elif isinstance(w, QComboBox):
            items = [w.itemText(i) for i in range(w.count())]
            texts.append(("C", str(items)))
        elif isinstance(w, QPlainTextEdit):
            texts.append(("T", f"[{w.toPlainText()[:30]!r}]"))
        if texts:
            print("  " * depth + "; ".join(f"{k}{t}" for k, t in texts))
        for c in w.children():
            if hasattr(c, "children"):
                walk(c, depth + 1)
    walk(view)

dump(RelayProviderConfigView(pm, theme), "RelayProviderConfigView")
dump(AddProviderView(pm, theme), "AddProviderView")
dump(EditProviderView(pm, pm.providers[0], theme), "EditProviderView")
dump(RelaySearchConfigView(sm, theme), "RelaySearchConfigView")
dump(AddSearchProviderView(sm, theme), "AddSearchProviderView")
dump(EditSearchProviderView(sm, sm.providers[0], theme), "EditSearchProviderView")
app.quit()
