# -*- coding: utf-8 -*-
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="relay_set2_")

from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QLineEdit, QTabWidget
app = QApplication(sys.argv)

from relay.theme import RelayTheme
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.ui.settings import RelaySettingsView, MemoryListView, MemoryDetailView
from relay.models import MemoryCategory

theme = RelayTheme()
ms = MemoryStore()
pm = ProviderManager()
sm = SearchManager()
ms.add_memory(content="用户偏好深色模式", category=MemoryCategory.userPreference, importance=0.9, tags=["偏好", "UI"])

v = RelaySettingsView(theme, ms, pm, sm)
tw = v.findChild(QTabWidget)

def walk(w, depth, out):
    if isinstance(w, QLabel):
        t = w.text().strip()
        if t and not t.startswith("<img"): out.append(("  "*depth) + "L " + t)
    elif isinstance(w, QPushButton):
        t = w.text().strip()
        if t: out.append(("  "*depth) + "B " + t)
    elif isinstance(w, QLineEdit):
        out.append(("  "*depth) + f"E ph={w.placeholderText()!r}")
    for c in w.children():
        if hasattr(c, "children"): walk(c, depth+1, out)

out = []
walk(tw, 0, out)
with open("D:\\realy windos版本\\scripts\\_settings_dump.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("dumped", len(out), "text items")

ml = MemoryListView(ms, theme)
ml.show(); app.processEvents(); ml.grab(); ml.hide()
print("MemoryListView paint ok")

# 详情视图
from relay.models import MemoryEntry
mem = ms.memories[0]
md = MemoryDetailView(mem, ms, theme)
md.show(); app.processEvents(); md.grab(); md.hide()
print("MemoryDetailView paint ok")
app.quit()
