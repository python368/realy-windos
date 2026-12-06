# -*- coding: utf-8 -*-
"""主窗口 —— 1:1 移植自原版 ContentView.swift。

结构: 背景(background + 呼吸动画) / TopStatusBar / ChatView / RelayComposer
菜单(原版 toolbar ellipsis.circle): 设置 / 模型提供商 / 搜索引擎 / --- / Agent 面板
窗口: 标题 Relay，最小 520x400
发送行为（D-27 照搬）: 追加用户消息 -> 记忆 -> 400ms 后追加占位回复
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QPainter
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QMainWindow, QMenu, QToolButton,
                               QVBoxLayout, QWidget)

from ..agent import RelayAgentEngine
from ..icons import draw_icon
from ..memory_store import MemoryStore
from ..models import AgentStateKind, Message
from ..providers.manager import ProviderManager
from ..search.manager import SearchManager
from ..theme import RelayTheme
from .chat import ChatView
from .composer import RelayComposer
from .top_bar import TopStatusBar
from .widgets import font, with_alpha


class MainWindow(QMainWindow):
    def __init__(self, theme: RelayTheme, memory_store: MemoryStore,
                 provider_manager: ProviderManager, search_manager: SearchManager,
                 agent_engine: RelayAgentEngine, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._memory_store = memory_store
        self._provider_manager = provider_manager
        self._search_manager = search_manager
        self._agent_engine = agent_engine
        self._messages: list = []

        self.setWindowTitle("Relay")
        self.setMinimumSize(520, 400)
        self.resize(860, 640)

        self._central = _BackgroundWidget(theme)
        self.setCentralWidget(self._central)

        layout = QVBoxLayout(self._central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._top_bar = TopStatusBar(theme)
        self._top_bar.provider_clicked.connect(self.show_provider_sheet)
        layout.addWidget(self._top_bar)

        self._chat = ChatView(theme)
        layout.addWidget(self._chat, 1)

        self._composer = RelayComposer(theme)
        self._composer.send_requested.connect(self.send_message)
        composer_row = QHBoxLayout()
        composer_row.setContentsMargins(20, 0, 20, 20)
        composer_row.addWidget(self._composer, 1)
        layout.addLayout(composer_row)

        # 工具栏菜单（原版 ellipsis.circle；已集成在 TopStatusBar 最右端）
        self._top_bar.menu_clicked.connect(self._show_menu)

        # 弹窗缓存
        self._settings_dialog = None
        self._provider_dialog = None
        self._search_dialog = None
        self._agent_panel = None

        self._refresh_top_bar()
        theme.changed.connect(self.refresh_theme)
        agent_engine.state_changed.connect(self._on_agent_state)
        memory_store.memories_changed.connect(self._refresh_top_bar)
        provider_manager.selected_provider_changed.connect(self._refresh_top_bar)
        provider_manager.providers_changed.connect(self._refresh_top_bar)

    # -- 菜单（原版 toolbar Menu: 设置/模型提供商/搜索引擎/---/Agent 面板） --
    def _show_menu(self):
        menu = self._build_menu()
        btn = self._top_bar._menu_btn
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)
        a1 = QAction("设置", menu)
        a2 = QAction("模型提供商", menu)
        a3 = QAction("搜索引擎", menu)
        a4 = QAction("Agent 面板", menu)
        a1.triggered.connect(self.show_settings_sheet)
        a2.triggered.connect(self.show_provider_sheet)
        a3.triggered.connect(self.show_search_sheet)
        a4.triggered.connect(self.show_agent_panel)
        menu.addAction(a1)
        menu.addAction(a2)
        menu.addAction(a3)
        menu.addSeparator()
        menu.addAction(a4)
        return menu

    # -- 弹窗（原版 sheet） --
    def show_settings_sheet(self):
        from .settings import RelaySettingsView
        if self._settings_dialog is None:
            self._settings_dialog = RelaySettingsView(
                self._theme, self._memory_store, self._provider_manager,
                self._search_manager, self)
        self._settings_dialog.exec()

    def show_provider_sheet(self):
        from .provider_config import RelayProviderConfigView
        if self._provider_dialog is None:
            self._provider_dialog = RelayProviderConfigView(
                self._provider_manager, self._theme, self)
        self._provider_dialog.exec()

    def show_search_sheet(self):
        from .search_config import RelaySearchConfigView
        if self._search_dialog is None:
            self._search_dialog = RelaySearchConfigView(
                self._search_manager, self._theme, self)
        self._search_dialog.exec()

    def show_agent_panel(self):
        from .agent_panel import AgentPanelView
        if self._agent_panel is None:
            self._agent_panel = AgentPanelView(self._agent_engine, self._theme, self)
        self._agent_panel.exec()

    # -- 发送消息（D-27 照搬原版 sendMessage） --
    def send_message(self):
        text = self._composer.text().strip()
        if not text:
            return
        user_message = Message(text=text, isUser=True)
        self._messages.append(user_message)
        self._memory_store.add_message(user_message)
        self._composer.clear()

        # 原版: 400ms 后占位回复
        def reply():
            relay_text = f"好的，我正在处理：「{text}」。"
            relay_message = Message(text=relay_text, isUser=False)
            self._messages.append(relay_message)
            self._memory_store.add_message(relay_message)
            self._chat.append_message(relay_message, animate=True)

        QTimer.singleShot(400, reply)
        self._chat.append_message(user_message, animate=True)

    # -- Agent 状态 -> 界面 --
    def _on_agent_state(self):
        s = self._agent_engine.state
        self._top_bar.set_agent_state(s)
        self._composer.set_processing(
            s in (AgentStateKind.acting, AgentStateKind.planning))

    def _refresh_top_bar(self):
        self._top_bar.set_provider(self._provider_manager.selected_provider)
        self._top_bar.set_memory_count(len(self._memory_store.memories))
        self._top_bar.set_agent_state(self._agent_engine.state)

    def refresh_theme(self):
        self._central.refresh_theme()
        self._top_bar.refresh_theme()
        self._chat.refresh_theme()
        self._composer.refresh_theme()




class _BackgroundWidget(QWidget):
    """背景层（原版 ZStack: background + BreathingBackground @0.3）。

    呼吸背景直接在本组件 paintEvent 中绘制（3 个强调色模糊圆，scale
    1+0.15*sin(phase+i*2)，居中，opacity 0.3，reduced motion 时 0）。
    """

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._bg = QColor("#F7F7F7")
        self._breath_opacity = 0.3
        self._phase = 0.0
        self._tick_t = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.refresh_theme()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self._bg = sc.background
        self._accent = QColor(sc.accent)
        dur = self._theme.animation_config.background_breath_duration
        self._breath_opacity = 0.0 if self._theme.motion.value == "reduced" else 0.3
        if dur > 0 and self._breath_opacity > 0:
            self._timer.start(33)
        else:
            self._timer.stop()
            self._phase = 0.0
        self.update()

    def _tick(self):
        dur = self._theme.animation_config.background_breath_duration
        self._tick_t += 0.033
        self._phase = (self._tick_t / dur) * 2 * math.pi
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self._bg)
        if self._breath_opacity > 0:
            w, h = self.width(), self.height()
            r = 0.8 * min(w, h) / 2
            from PySide6.QtGui import QBrush
            p.setPen(Qt.PenStyle.NoPen)
            color = with_alpha(self._accent, 0.03 * self._breath_opacity)
            p.setBrush(QBrush(color))
            for i in range(3):
                scale = 1 + 0.15 * math.sin(self._phase + i * 2.0)
                p.drawEllipse(QPointF(w / 2, h / 2), r * scale, r * scale)
        p.end()
