# -*- coding: utf-8 -*-
"""Agent 面板 —— 1:1 移植自原版 ContentView.swift 的 RelayAgentPanelView。

规格: 400x500；brain 图标 48 蓝；"Agent 任务" title2 semibold；
"描述你的目标，Relay 将自动规划并执行" body secondary 居中；
输入框 placeholder "例如：把桌面整理一下"；"开始执行"/"执行中..." prominent 大按钮；
执行计划区（D-15: 原版 currentTask 值拷贝导致计划列表恒为空，照搬）；
标题 "Agent 面板"，关闭按钮 "关闭"；点击开始 2 秒后自动关闭。
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ..agent import RelayAgentEngine
from ..icons import draw_icon
from ..theme import RelayTheme
from .widgets import font


class AgentPanelView(QDialog):
    def __init__(self, agent_engine: RelayAgentEngine, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._engine = agent_engine
        self._theme = theme
        self._running = False
        self.setWindowTitle("Agent 面板")
        self.resize(400, 500)
        self.setFixedSize(400, 500)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(24)

        icon = _IconLabel("brain", 64, QColor("#007AFF"))
        outer.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)

        title = QLabel("Agent 任务")
        title.setFont(font("title2", "semibold"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("background: transparent; border: none;")
        outer.addWidget(title)

        desc = QLabel("描述你的目标，Relay 将自动规划并执行")
        desc.setFont(font("body"))
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        desc.setStyleSheet("background: transparent; border: none; color: #808080;")
        outer.addWidget(desc)

        self._goal = QLineEdit()
        self._goal.setPlaceholderText("例如：把桌面整理一下")
        self._goal.setFont(font("body"))
        self._goal.setStyleSheet(
            "QLineEdit { border: 1px solid rgba(128,128,128,90); border-radius: 8px; "
            "padding: 8px 12px; background: palette(base); }")
        self._goal.textChanged.connect(self._refresh)
        outer.addWidget(self._goal)

        self._start = QPushButton("开始执行")
        self._start.setFont(font("body", "medium"))
        self._start.setCursor(Qt.CursorShape.PointingHandCursor)
        self._start.setMinimumHeight(40)
        self._start.clicked.connect(self._on_start)
        outer.addWidget(self._start)

        # 执行计划区（原版: if let task 显示; actions 恒空 -> 只有标题）
        self._plan_box = QFrame()
        self._plan_box.setStyleSheet("background: rgba(128,128,128,26); border-radius: 12px;")
        plan_layout = QVBoxLayout(self._plan_box)
        plan_layout.setContentsMargins(16, 16, 16, 16)
        plan_layout.setSpacing(12)
        self._plan_title = QLabel("执行计划")
        self._plan_title.setFont(font("body", "semibold"))
        plan_layout.addWidget(self._plan_title)
        self._actions_box = QVBoxLayout()
        self._actions_box.setSpacing(12)
        plan_layout.addLayout(self._actions_box)
        self._plan_box.setVisible(False)
        outer.addWidget(self._plan_box)

        outer.addStretch(1)

        # 关闭按钮
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.setFont(font("body"))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        outer.addLayout(close_row)

        self._refresh()
        # 面板标题与关闭按钮已在原生标题栏；close_btn 保留（原版 toolbar 关闭）

    def _refresh(self):
        goal = self._goal.text().strip()
        self._start.setEnabled(bool(goal) and not self._running)
        self._start.setText("执行中..." if self._running else "开始执行")
        self._plan_box.setVisible(self._engine.current_task is not None)

    def _on_start(self):
        self._running = True
        self._refresh()
        self._engine.start_task(goal=self._goal.text())
        # 原版: 2 秒后停止并关闭
        QTimer.singleShot(2000, self._finish)

    def _finish(self):
        self._running = False
        self.accept()

    def closeEvent(self, ev):
        if self._running:
            self._running = False
        super().closeEvent(ev)


class _IconLabel(QLabel):
    def __init__(self, icon: str, size: int, color: QColor, parent=None):
        super().__init__(parent)
        self._icon = icon
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(p, self._icon, QRectF(0, 0, self.width(), self.height()), self._color)
