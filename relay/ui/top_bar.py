# -*- coding: utf-8 -*-
"""顶部状态栏 —— 1:1 移植自原版 ContentView.swift 的 TopStatusBar/AgentStateIndicator。

结构: [logo+Relay] | [provider 胶囊] | [brain N 记忆] ... [Agent 状态指示]
背景: glassBackground + 底部分隔线 0.5px; 内边距 h20 v12; 间距 16
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QWidget)

from ..icons import draw_icon
from ..models import AgentStateKind, ProviderConfig
from ..theme import RelayTheme
from .widgets import font, with_alpha

# 原版 AgentStateIndicator.stateColor
_STATE_COLORS = {
    AgentStateKind.idle: "tertiary",
    AgentStateKind.observing: "blue",
    AgentStateKind.planning: "purple",
    AgentStateKind.acting: "accent",
    AgentStateKind.verifying: "orange",
    AgentStateKind.recovering: "red",
    AgentStateKind.completed: "green",
    AgentStateKind.failed: "red",
}

_STATE_COLOR_RGB = {
    "blue": QColor.fromRgbF(0.0, 0.48, 1.0),
    "purple": QColor.fromRgbF(0.69, 0.32, 0.87),
    "orange": QColor.fromRgbF(1.0, 0.58, 0.0),
    "red": QColor.fromRgbF(1.0, 0.23, 0.19),
    "green": QColor.fromRgbF(0.20, 0.78, 0.35),
}


class AgentStateIndicator(QWidget):
    """Agent 状态指示器（圆点 + 扩散脉冲 + 等宽状态文本 + 状态色胶囊背景）。"""

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._state = AgentStateKind.idle
        self._phase = 0.0
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 4, 10, 4)
        self._layout.setSpacing(6)
        self._dot = _StateDot(self)
        self._text = QLabel(self)
        self._text.setFont(font("caption", mono=True))
        self._layout.addWidget(self._dot)
        self._layout.addWidget(self._text)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self._refresh()

    def set_state(self, s: AgentStateKind):
        self._state = s
        self._refresh()

    def _tick(self):
        dur = self._theme.animation_config.agent_pulse_duration
        if dur > 0:
            self._phase += 0.066 / dur
            if self._phase >= 1.0:
                self._phase = 0.0
            self._dot.update()
        elif self._phase != 0:
            self._phase = 0.0

    def _state_color(self) -> QColor:
        name = _STATE_COLORS[self._state]
        sc = self._theme.semantic_colors
        if name == "tertiary":
            return sc.tertiary_text
        if name == "accent":
            return sc.accent
        return _STATE_COLOR_RGB[name]

    def _refresh(self):
        color = self._state_color()
        text = self._state.state_text()
        self._text.setText(text)
        sc = self._theme.semantic_colors
        self._text.setStyleSheet(
            f"background: transparent; border: none; color: {sc.secondary_text.name()};")
        self._dot.set_colors(color)
        self._bg = with_alpha(color, 0.15)
        self.update()

    def refresh_theme(self):
        self._refresh()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self.height() / 2, self.height() / 2)
        p.fillPath(path, self._bg)


class _StateDot(QWidget):
    """8px 状态圆点 + 脉冲环（scale 2, opacity -> 0, 1.5s 循环）。"""

    def __init__(self, indicator: AgentStateIndicator):
        super().__init__(indicator)
        self._indicator = indicator
        self.setFixedSize(16, 16)

    def set_colors(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.rect().center()
        phase = self._indicator._phase
        # 脉冲环
        if phase > 0:
            ring_r = 4 + 4 * phase
            p.setPen(QPen(with_alpha(self._color, 0.5 * (1 - phase)), 2))
            p.drawEllipse(QPointF(c), ring_r, ring_r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(c), 4.0, 4.0)


class ProviderCapsule(QPushButton):
    """Provider 状态胶囊（cpu 图标 + 名称，glass 背景 + 边框）。"""

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 4, 10, 4)
        self._layout.setSpacing(6)
        self._icon = _SmallIcon("cpu", self)
        self._label = QLabel(self)
        self._label.setFont(font("caption"))
        self._layout.addWidget(self._icon)
        self._layout.addWidget(self._label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._bg = QColor("#FFFFFF")
        self._border = QColor("#000000")
        self.refresh_theme()

    def set_provider(self, provider: ProviderConfig | None):
        self._label.setText(provider.name if provider else "未配置模型")
        self.refresh_theme()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self._bg = sc.glass_background
        self._border = sc.glass_border
        self._icon.set_color(sc.accent)
        self._label.setStyleSheet(
            f"background: transparent; border: none; color: {sc.secondary_text.name()};")
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self.height() / 2, self.height() / 2)
        p.fillPath(path, self._bg)
        p.setPen(QPen(self._border, 1.0))
        p.drawPath(path)
        p.end()


class _SmallIcon(QWidget):
    def __init__(self, name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._name = name
        self._color = QColor("#007AFF")
        self.setFixedSize(15, 15)

    def set_color(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(p, self._name, QRectF(0, 0, 15, 15), self._color)


class TopStatusBar(QWidget):
    """顶部状态栏（原版 TopStatusBar）。"""

    provider_clicked = Signal()
    search_clicked = Signal()
    agent_clicked = Signal()
    menu_clicked = Signal()

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(20, 12, 20, 12)
        self._layout.setSpacing(16)

        # Logo / 标题
        self._logo_icon = PulsingIcon("arrow.uturn.forward", 17, self)
        self._logo_text = QLabel("Relay", self)
        self._logo_text.setFont(font("title2", "semibold"))
        self._layout.addWidget(self._logo_icon)
        self._layout.addWidget(self._logo_text)

        d1 = _VDivider(self)
        self._layout.addWidget(d1)

        # Provider 胶囊
        self._provider = ProviderCapsule(theme)
        self._provider.clicked.connect(self.provider_clicked)
        self._layout.addWidget(self._provider)

        d2 = _VDivider(self)
        self._layout.addWidget(d2)

        # 记忆计数
        self._brain = _SmallIcon("brain", self)
        self._brain.setFixedSize(11, 11)
        self._memory_label = QLabel("0 记忆", self)
        self._memory_label.setFont(font("caption"))
        self._layout.addWidget(self._brain)
        self._layout.addWidget(self._memory_label)

        self._layout.addStretch(1)

        # Agent 状态指示器
        self._indicator = AgentStateIndicator(theme)
        self._layout.addWidget(self._indicator)

        # 工具栏菜单按钮（原版 toolbar ellipsis.circle；Windows 无标题栏工具栏，
        # 放在状态栏最右端，点击弹菜单，行为与原版一致）
        self._menu_btn = MenuEllipsisButton(self)
        self._layout.addWidget(self._menu_btn)

        self._glass = QColor("#FFFFFF")
        self._divider_c = QColor("#000000")
        self.refresh_theme()

    def set_provider(self, provider: ProviderConfig | None):
        self._provider.set_provider(provider)

    def set_memory_count(self, n: int):
        self._memory_label.setText(f"{n} 记忆")

    def set_agent_state(self, s: AgentStateKind):
        self._indicator.set_state(s)

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self._glass = sc.glass_background
        self._divider_c = sc.divider
        self._logo_text.setStyleSheet(
            f"background: transparent; border: none; color: {sc.primary_text.name()};")
        self._logo_icon.set_color(sc.accent)
        self._logo_icon.set_pulse(self._theme.motion.value != "reduced")
        self._brain.set_color(sc.accent)
        self._memory_label.setStyleSheet(
            f"background: transparent; border: none; color: {sc.tertiary_text.name()};")
        self._provider.refresh_theme()
        self._indicator.refresh_theme()
        self._menu_btn.set_color(sc.primary_text)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self._glass)
        p.setPen(QPen(self._divider_c, 0.5))
        p.drawLine(0, self.height() - 0.5, self.width(), self.height() - 0.5)
        p.end()


class _VDivider(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.VLine)
        self.setFixedSize(1, 24)


class PulsingIcon(QWidget):
    """带脉冲的图标（symbolEffect .pulse repeating）。"""

    def __init__(self, name: str, size: int, parent: QWidget | None = None):
        super().__init__(parent)
        self._name = name
        self._color = QColor("#007AFF")
        self._pulse = False
        self._phase = 0.0
        self.setFixedSize(int(size * 1.3), int(size * 1.3))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_color(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def set_pulse(self, v: bool):
        self._pulse = v
        if not v:
            self._phase = 0.0
        self.update()

    def _tick(self):
        if self._pulse:
            self._phase += 0.09
            self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = 1.0 + (0.1 * math.sin(self._phase) if self._pulse else 0.0)
        c = self.rect().center()
        r = QRectF(c.x() - 8.5 * s, c.y() - 8.5 * s, 17 * s, 17 * s)
        draw_icon(p, self._name, r, self._color)


class MenuEllipsisButton(QWidget):
    """ellipsis.circle 按钮（原版 toolbar ToolbarItem 菜单入口）。"""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor("#000000")
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_color(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def mouseReleaseEvent(self, ev):
        if self.rect().contains(ev.position().toPoint()) and \
                ev.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(p, "ellipsis.circle", QRectF(0, 0, self.width(), self.height()),
                  self._color)
