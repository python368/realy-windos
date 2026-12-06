# -*- coding: utf-8 -*-
"""输入区 —— 1:1 移植自原版 RelayComposer.swift。

规格：
- 容器: 圆角 20，渐变 windowBackgroundColor@0.9 -> @0.85，边框 1px（hover 0.6x / focus
  accent@0.4 2px），阴影 black@0.08 r16 y8 + black@0.04 r4 y2，内边距 h16 v12
- 输入框: body 字体，内边距 h16 v12，圆角 14，背景 深 #1F1F1F / 浅 #FAFAFA，
  placeholder "告诉 Relay 你的目标…"，1-6 行，回车发送（D-28: Shift+Enter 换行）
- 处理中: mini spinner + "思考中…" caption2 secondary（输入框内 trailing）
- 发送按钮: 44x44 圆，paperplane.fill / hourglass，常态 scale 1.05、按下 0.92（D-29）
"""
from __future__ import annotations

from PySide6.QtCore import (Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF,
                            Qt, Signal)
from PySide6.QtGui import (QColor, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (QHBoxLayout, QLabel,
                               QPlainTextEdit, QVBoxLayout, QWidget)

from ..icons import draw_icon
from ..theme import RelayTheme
from .widgets import MiniSpinner, font, with_alpha


class ComposerTextEdit(QPlainTextEdit):
    """输入框（原版 TextField axis .vertical, lineLimit 1...6, submitLabel .send）。"""

    submitted = Signal()
    text_changed_signal = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._placeholder = ""
        self._dark = False
        self._hovered = False
        self._focused = False
        self.setFont(font("body"))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.textChanged.connect(self._on_text_changed)

    def _on_text_changed(self):
        self._enforce_lines()
        self.text_changed_signal.emit()
        self.viewport().update()

    def set_placeholder(self, text: str):
        self._placeholder = text
        self.viewport().update()

    def set_colors(self, dark: bool, focus_ring: QColor, border: QColor):
        self._dark = dark
        self._focus_ring = QColor(focus_ring)
        self._border = QColor(border)
        from PySide6.QtGui import QPalette
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Base,
                     QColor("#1F1F1F") if self._dark else QColor("#FAFAFA"))
        pal.setColor(QPalette.ColorRole.Text,
                     QColor("#FFFFFF") if self._dark else QColor("#000000"))
        self.setPalette(pal)
        self.viewport().update()

    def focusInEvent(self, ev):
        self._focused = True
        super().focusInEvent(ev)
        self.parent().update()

    def focusOutEvent(self, ev):
        self._focused = False
        super().focusOutEvent(ev)
        self.parent().update()

    def enterEvent(self, ev):
        self._hovered = True
        self.parent().update()
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._hovered = False
        self.parent().update()
        super().leaveEvent(ev)

    def is_focused(self) -> bool:
        return self._focused

    def is_hovered(self) -> bool:
        return self._hovered

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not (ev.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                self.submitted.emit()
                return
        super().keyPressEvent(ev)

    def _enforce_lines(self):
        # lineLimit 1...6
        if self.document().blockCount() > 6:
            cursor = self.textCursor()
            cursor.select(cursor.SelectionType.Document)
            text = cursor.selectedText()
            lines = text.split("\u2029")
            if len(lines) > 6:
                cursor.select(cursor.SelectionType.Document)
                cursor.insertText("\u2029".join(lines[:6]))

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        fm = QFontMetrics(font("body"))
        h = fm.lineSpacing() + 24
        return QSize(120, h)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._focused:
            pen = QPen(self._focus_ring)
            pen.setWidthF(2)
        else:
            pen = QPen(with_alpha(self._border, 0.5) if self._hovered else self._border)
            pen.setWidthF(1)
        p.setPen(pen)
        p.drawRoundedRect(QRectF(self.viewport().rect()).adjusted(1, 1, -1, -1), 14, 14)
        if self._placeholder and not self.toPlainText():
            p.setPen(QColor(128, 128, 128, 140))
            p.setFont(font("body"))
            p.drawText(QRectF(18, 0, self.viewport().width() - 36, self.viewport().height()),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       self._placeholder)


class SendButton(QWidget):
    """发送按钮（44x44 圆；常态 scale 1.05、按下 0.92，弹簧 0.12/0.7 -> 120ms OutCubic）。"""

    clicked = Signal()

    def __init__(self, accent: QColor, parent: QWidget | None = None):
        super().__init__(parent)
        self._accent = QColor(accent)
        self._active = False
        self._processing = False
        self._pressed = False
        self._scale = 1.05
        self.setFixedSize(48, 48)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"scale", self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def set_accent(self, c: QColor):
        self._accent = QColor(c)
        self.update()

    def set_state(self, active: bool, processing: bool):
        self._active = active
        self._processing = processing
        self.update()

    def get_scale(self):
        return self._scale

    def set_scale(self, v):
        self._scale = v
        self.update()

    scale = Property(float, get_scale, set_scale)

    def _target(self):
        return 0.92 if self._pressed else 1.05

    def mousePressEvent(self, ev):
        self._pressed = True
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(self._target())
        self._anim.start()
        super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        self._pressed = False
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(self._target())
        self._anim.start()
        inside = self.rect().contains(ev.position().toPoint())
        if inside and ev.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.clicked.emit()
        super().mouseReleaseEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.rect().center()
        r = 22.0 * self._scale
        enabled = self._active and not self._processing and self.isEnabled()
        bg = self._accent if enabled else with_alpha(QColor("#808080"), 0.3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QPointF(c), r, r)
        # 阴影（原版: 可发送时 accent@0.4 r8 y2）
        if enabled:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(with_alpha(self._accent, 0.4))
            p.setOpacity(0.5)
            p.drawEllipse(QPointF(c.x(), c.y() + 2), r + 2, r + 2)
            p.setOpacity(1.0)
        icon = "hourglass" if self._processing else "paperplane.fill"
        draw_icon(p, icon, QRectF(c.x() - 15 * self._scale, c.y() - 15 * self._scale,
                                  30 * self._scale, 30 * self._scale), QColor("#FFFFFF"))


def _over(base: QColor, fg: QColor) -> QColor:
    a = fg.alphaF()
    if a >= 1.0:
        return QColor(fg.red(), fg.green(), fg.blue())
    if a <= 0.0:
        return QColor(base.red(), base.green(), base.blue())
    return QColor(int(base.red() * (1 - a) + fg.red() * a),
                  int(base.green() * (1 - a) + fg.green() * a),
                  int(base.blue() * (1 - a) + fg.blue() * a))


class RelayComposer(QWidget):
    """底部输入栏（原版 RelayComposer + ComposerBackground）。"""

    send_requested = Signal()

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._is_processing = False
        self._hovered = False

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(16, 12, 16, 12)
        self._layout.setSpacing(12)

        # 输入框（内含处理中指示器的区域）
        self._edit_area = QWidget()
        area = QVBoxLayout(self._edit_area)
        area.setContentsMargins(0, 0, 0, 0)
        area.setSpacing(0)
        self._edit = ComposerTextEdit()
        self._edit.set_placeholder("告诉 Relay 你的目标…")
        self._edit.submitted.connect(self.send_requested)
        self._edit.text_changed_signal.connect(self._refresh_state)
        area.addWidget(self._edit, 1)

        # 处理中指示（覆盖在输入框右侧，原版 trailing padding 8）
        self._spinner = MiniSpinner(12)
        self._thinking = QLabel("思考中…")
        self._thinking.setFont(font("caption2"))
        self._thinking.setStyleSheet("background: transparent; border: none; color: #808080;")
        self._spinner.setParent(self._edit_area)
        self._thinking.setParent(self._edit_area)
        self._spinner.raise_()
        self._thinking.raise_()
        self._spinner.hide()
        self._thinking.hide()
        self._edit_area.resizeEvent = self._position_indicator

        self._btn = SendButton(theme.effective_accent_color)
        self._btn.clicked.connect(self.send_requested)

        self._layout.addWidget(self._edit_area, 1)
        self._layout.addWidget(self._btn, 0, Qt.AlignmentFlag.AlignBottom)

        self.refresh_theme()
        self._refresh_state()

    def text(self) -> str:
        return self._edit.toPlainText()

    def set_text(self, t: str):
        self._edit.setPlainText(t)

    def clear(self):
        self._edit.clear()

    def is_processing(self) -> bool:
        return self._is_processing

    def set_processing(self, v: bool):
        self._is_processing = v
        self._refresh_state()

    def _position_indicator(self, ev):
        w = self._edit_area.width()
        th = self._thinking.sizeHint()
        self._thinking.setGeometry(max(0, w - th.width() - 8), 8, th.width(), th.height())
        self._spinner.setGeometry(max(0, w - th.width() - 8 - 18), 10, 12, 12)
        QWidget.resizeEvent(self._edit_area, ev)

    def focus_input(self):
        self._edit.setFocus()

    def _refresh_state(self):
        can_send = bool(self._edit.toPlainText().strip())
        self._btn.setEnabled(not self._is_processing)
        self._btn.set_state(can_send, self._is_processing)
        self._edit.setEnabled(not self._is_processing)
        # 处理中指示器：插入输入框右侧
        self._spinner.setVisible(self._is_processing)
        self._thinking.setVisible(self._is_processing)
        self.update()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        dark = self._theme.effective_dark()
        self._edit.set_colors(dark, with_alpha(sc.accent, 0.4),
                              with_alpha(sc.primary_text, 0.06))
        wbg = QColor(50, 50, 50) if dark else QColor(236, 236, 236)
        self._c1 = _over(sc.background, with_alpha(wbg, 0.9))
        self._c2 = _over(sc.background, with_alpha(wbg, 0.85))
        self._border = with_alpha(sc.primary_text, 0.06)
        self._focus = with_alpha(sc.accent, 0.4)
        self._btn.set_accent(sc.accent)
        self._refresh_state()
        self.update()

    def enterEvent(self, ev):
        self._hovered = True
        self.update()
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._hovered = False
        self.update()
        super().leaveEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 20, 20)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, self._c1)
        g.setColorAt(1.0, self._c2)
        p.fillPath(path, g)
        if self._edit.is_focused():
            pen = QPen(self._focus)
            pen.setWidthF(2)
        else:
            pen = QPen(with_alpha(self._border, 0.6) if self._hovered else self._border)
            pen.setWidthF(1)
        p.setPen(pen)
        p.drawPath(path)
