# -*- coding: utf-8 -*-
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)

def probe(name, widget):
    widget.show()
    app.processEvents()
    widget.grab()
    print("paint ok:", name)
    widget.hide()
    app.processEvents()

from relay.theme import RelayTheme
theme = RelayTheme()
from relay.ui.top_bar import AgentStateIndicator, PulsingIcon, ProviderCapsule, MenuEllipsisButton, _SmallIcon, _VDivider

probe("AgentStateIndicator", AgentStateIndicator(theme))
probe("PulsingIcon", PulsingIcon("arrow.uturn.forward", 17))
probe("ProviderCapsule", ProviderCapsule(theme))
probe("MenuEllipsisButton", MenuEllipsisButton())
probe("_SmallIcon", _SmallIcon("brain"))
probe("_VDivider", _VDivider())
print("ALL OK")
app.quit()
