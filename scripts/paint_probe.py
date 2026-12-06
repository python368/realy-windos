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
    widget.grab()  # 强制离屏渲染
    print("paint ok:", name)
    widget.hide()
    app.processEvents()

from relay.theme import RelayTheme
theme = RelayTheme()
from relay.ui.top_bar import TopStatusBar
from relay.ui.chat import ChatView, MessageBubble, ChatEmptyState
from relay.ui.composer import RelayComposer
from relay.models import Message
from relay.ui.widgets import Toggle, SegmentedControl, EmptyStateView, ExampleChip, RoundCard, MiniSpinner

probe("TopStatusBar", TopStatusBar(theme))
probe("ChatEmptyState", ChatEmptyState(theme))
probe("ChatView", ChatView(theme))
probe("RelayComposer", RelayComposer(theme))
probe("MessageBubble", MessageBubble(Message(text="你好，这是一条测试消息，包含足够多的文字来测试气泡的换行与自适应高度是否正确工作。", isUser=True), False))
probe("MessageBubble assistant", MessageBubble(Message(text="Hello, Relay!", isUser=False), False))
probe("Toggle", Toggle(True))
probe("Segmented", SegmentedControl(["跟随系统", "浅色", "深色"]))
probe("EmptyStateView", EmptyStateView("暂无模型提供商", "cpu", "添加 AI 模型提供商以启用 AI 对话功能"))
probe("ExampleChip", ExampleChip("把桌面整理一下", theme.semantic_colors.glass_background, theme.semantic_colors.glass_border, theme.semantic_colors.secondary_text))
probe("RoundCard", RoundCard(theme.semantic_colors.card, theme.semantic_colors.divider))
probe("MiniSpinner", MiniSpinner(12))
print("ALL PAINT OK")
app.quit()
