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
    print("paint ok:", name, flush=True)
    widget.hide()
    app.processEvents()

from relay.theme import RelayTheme
theme = RelayTheme()
from relay.ui.chat import ChatEmptyState, GradientIcon, MessageBubble, ChatView
from relay.ui.widgets import ExampleChip

probe("GradientIcon", GradientIcon("arrow.uturn.forward", 64))
probe("ExampleChip", ExampleChip("把桌面整理一下", theme.semantic_colors.glass_background, theme.semantic_colors.glass_border, theme.semantic_colors.secondary_text))
probe("ChatEmptyState", ChatEmptyState(theme))
probe("ChatView", ChatView(theme))
print("ALL OK")
app.quit()
