# -*- coding: utf-8 -*-
"""聊天视图 —— 1:1 移植自原版 MessageBubble.swift + ContentView.swift 的 ChatView/EmptyState。

视觉规格（原版硬编码，不随主题强调色变化）：
- 用户气泡: 浅色 #0059D9 / 深色 #007AFF，文字白，圆角 TL20/TR4/BL20/BR20，阴影黑@0.15 r12 y4
- 助手气泡: 浅色 #F2F2F2 / 深色 #2E2E2E，文字 primary，圆角 TL4/TR20/BL20/BR4，阴影黑@0.08 r8 y2
- 头像 32px: 用户 #007AFF+person.fill 白；助手 gray@0.3+arrow.uturn.forward 灰
"""
from __future__ import annotations

import math

from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPropertyAnimation, QRectF,
                            Qt, QTimer)
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
                               QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from ..icons import draw_icon, gradient_pixmap
from ..models import Message
from ..theme import RelayTheme
from .widgets import ExampleChip, font, with_alpha


def _bubble_color(user: bool, dark: bool) -> QColor:
    # 原版 MessageBubble.bubbleColor / assistantBubbleColor（硬编码）
    if user:
        return QColor.fromRgbF(0.0, 0.48, 1.0) if dark else QColor.fromRgbF(0.0, 0.35, 0.85)
    return QColor.fromRgbF(0.18, 0.18, 0.18) if dark else QColor.fromRgbF(0.95, 0.95, 0.95)


class AvatarView(QWidget):
    """32px 圆形头像（原版 AvatarView）。"""

    def __init__(self, is_user: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self._is_user = is_user
        self.setFixedSize(32, 32)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._is_user:
            bg = QColor.fromRgbF(0.0, 0.48, 1.0)
            fg = QColor("#FFFFFF")
            icon = "person.fill"
        else:
            bg = with_alpha(QColor("#808080"), 0.3)
            fg = QColor("#808080")
            icon = "arrow.uturn.forward"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(self.rect())
        draw_icon(p, icon, QRectF(9, 9, 14, 14), fg)


class BubbleWidget(QWidget):
    """气泡本体：自绘四角不等圆角矩形 + 阴影（预留阴影边距）。"""

    M_L, M_T, M_R, M_B = 14, 2, 14, 16  # 阴影 r12 y4 需要的边距

    def __init__(self, user: bool, dark: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self._user = user
        self._dark = dark
        self._text = ""
        self._label = QLabel(self)
        self._label.setFont(font("body"))
        self._label.setWordWrap(True)
        self._label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._effect = QGraphicsDropShadowEffect(self)
        self._effect.setOffset(0, 4 if user else 2)
        self._effect.setBlurRadius(12 if user else 8)
        self._effect.setColor(QColor(0, 0, 0, int(0.15 * 255) if user else int(0.08 * 255)))
        self.setGraphicsEffect(self._effect)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._update_colors()

    def set_message(self, text: str):
        self._text = text
        self._label.setText(text)
        self.updateGeometry()

    def set_dark(self, dark: bool):
        self._dark = dark
        self._update_colors()

    def _update_colors(self):
        text_color = QColor("#FFFFFF") if self._user else (
            QColor("#FFFFFF") if self._dark else QColor("#000000"))
        self._label.setStyleSheet(
            f"background: transparent; border: none; color: {text_color.name()};")

    def _bubble_rect(self) -> QRectF:
        return QRectF(self.M_L, self.M_T, self.width() - self.M_L - self.M_R,
                      self.height() - self.M_T - self.M_B)

    def sizeHint(self):
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font("body"))
        maxw = max(60, self.maximumWidth() - self.M_L - self.M_R)
        rect = fm.boundingRect(QRectF(0, 0, maxw - 32, 5000).toRect(),
                               Qt.TextFlag.TextWordWrap, self._text)
        from PySide6.QtCore import QSize
        w = min(self.maximumWidth(), rect.width() + 32 + 4 + self.M_L + self.M_R)
        h = max(rect.height(), fm.height()) + 24 + self.M_T + self.M_B
        return QSize(w, h)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        r = self._bubble_rect()
        self._label.setGeometry(int(r.x()) + 16, int(r.y()) + 12,
                                max(int(r.width()) - 32, 1),
                                max(int(r.height()) - 24, 1))

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._bubble_rect()
        w, h = r.width(), r.height()
        path = QPainterPath()
        if self._user:
            tl, tr, bl, br = 20, 4, 20, 20
        else:
            tl, tr, bl, br = 4, 20, 20, 4
        path.moveTo(r.x() + tl, r.y())
        path.lineTo(r.x() + w - tr, r.y())
        path.arcTo(QRectF(r.x() + w - 2 * tr, r.y(), 2 * tr, 2 * tr), 90, -90)
        path.lineTo(r.x() + w, r.y() + h - br)
        path.arcTo(QRectF(r.x() + w - 2 * br, r.y() + h - 2 * br, 2 * br, 2 * br), 0, -90)
        path.lineTo(r.x() + bl, r.y() + h)
        path.arcTo(QRectF(r.x(), r.y() + h - 2 * bl, 2 * bl, 2 * bl), 270, -90)
        path.lineTo(r.x(), r.y() + tl)
        path.arcTo(QRectF(r.x(), r.y(), 2 * tl, 2 * tl), 180, -90)
        path.closeSubpath()
        p.fillPath(path, _bubble_color(self._user, self._dark))


class MessageBubble(QWidget):
    """消息行（原版 MessageBubble: [Spacer40] 气泡+时间戳 头像 / 头像 气泡+时间戳 [Spacer40]）。"""

    def __init__(self, message: Message, dark: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self._message = message
        self._dark = dark

        from PySide6.QtCore import QDateTime, QLocale
        # 原版 Text(timestamp, style: .time) -> 仅时间（本地时区）
        qt = QDateTime.fromSecsSinceEpoch(int(message.timestamp.timestamp()))
        ts_text = QLocale().toString(qt.toLocalTime(), QLocale.FormatType.NarrowFormat)

        self._bubble = BubbleWidget(message.isUser, dark)
        self._bubble.set_message(message.text)
        self._ts = QLabel(ts_text)
        self._ts.setFont(font("caption2"))
        self._ts.setStyleSheet("background: transparent; border: none; color: rgba(128,128,128,179);")

        # 气泡 + 时间戳（原版 VStack alignment trailing/leading, spacing 4）
        side = QVBoxLayout()
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(4)
        align = Qt.AlignmentFlag.AlignRight if message.isUser else Qt.AlignmentFlag.AlignLeft
        side.addWidget(self._bubble, 0, align | Qt.AlignmentFlag.AlignTop)
        side.addWidget(self._ts, 0, align)

        self._avatar = AvatarView(message.isUser)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        if message.isUser:
            self._layout.addStretch(1)
            self._layout.addLayout(side)
            self._layout.addWidget(self._avatar, 0, Qt.AlignmentFlag.AlignBottom)
        else:
            self._layout.addWidget(self._avatar, 0, Qt.AlignmentFlag.AlignBottom)
            self._layout.addLayout(side)
            self._layout.addStretch(1)

    def set_dark(self, dark: bool):
        self._dark = dark
        self._bubble.set_dark(dark)

    def set_max_bubble_width(self, w: int):
        self._bubble.setMaximumWidth(max(60, w))


class ScaleFadeWidget(QWidget):
    """插入动画包装（原版 .transition: scale 0.9 + opacity, spring 0.3/0.8）。
    用 render 缩放内部子件。"""

    def __init__(self, inner: QWidget, duration_ms: int = 300, parent: QWidget | None = None):
        super().__init__(parent)
        self._inner = inner
        self._prog = 0.0
        inner.setParent(None)
        inner.show()
        eff = QGraphicsOpacityEffect(self)
        eff.setOpacity(0.0)
        self.setGraphicsEffect(eff)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMinimumSize(inner.sizeHint())
        self._anim = QPropertyAnimation(self, b"prog", self)
        self._anim.setDuration(duration_ms)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def get_prog(self):
        return self._prog

    def set_prog(self, v):
        self._prog = v
        self.graphicsEffect().setOpacity(min(1.0, v * 2.0))
        self.update()

    prog = Property(float, get_prog, set_prog)

    def inner(self) -> QWidget:
        return self._inner

    def sizeHint(self):
        return self._inner.sizeHint()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = 0.9 + 0.1 * self._prog
        cw, ch = self.width(), self.height()
        inner = self._inner
        inner.resize(max(1, inner.sizeHint().width()), max(1, inner.sizeHint().height()))
        p.save()
        p.translate(cw / 2, ch / 2)
        p.scale(s, s)
        p.translate(-inner.width() / 2, -inner.height() / 2)
        inner.render(p, QPoint(0, 0))
        p.restore()


class GradientIcon(QWidget):
    """大图标（渐变 + 可选脉冲动画，对应 symbolEffect(.pulse)）。"""

    def __init__(self, name: str, size: int = 64, parent: QWidget | None = None):
        super().__init__(parent)
        self._name = name
        self._c1 = QColor("#007AFF")
        self._c2 = with_alpha(QColor("#007AFF"), 0.5)
        self._pulse = False
        self._phase = 0.0
        self.setFixedSize(int(size * 1.3), int(size * 1.3))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_colors(self, c1: QColor, c2: QColor):
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self.update()

    def set_pulse(self, v: bool):
        self._pulse = v
        if v:
            self._timer.start(33)
        else:
            self._timer.stop()
            self._phase = 0.0
        self.update()

    def _tick(self):
        self._phase += 0.1
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = 1.0
        if self._pulse:
            s = 1.0 + 0.06 * math.sin(self._phase)
        size = int(min(self.width(), self.height()) * 0.77)
        pm = gradient_pixmap(self._name, size, self._c1, self._c2,
                             dpr=self.devicePixelRatioF())
        w = size * s
        h = size * s
        p.drawPixmap(QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h),
                     pm, QRectF(pm.rect()))


class ChatEmptyState(QWidget):
    """空状态（原版 EmptyStateView + 3 个示例芯片）。"""

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 40, 0, 40)
        layout.setSpacing(24)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._icon = GradientIcon("arrow.uturn.forward", 64)
        layout.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignHCenter)

        self._title = QLabel("你好，我是 Relay")
        self._title.setFont(font("title", "medium"))
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title)

        self._desc = QLabel("告诉我你的目标，剩下的交给我")
        self._desc.setFont(font("body"))
        self._desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._desc.setWordWrap(True)
        layout.addWidget(self._desc)

        self._chips = []
        for text in ("把桌面整理一下", "打开 Final Cut，导入刚才的视频", "帮我搜索最新的 AI 论文"):
            chip = ExampleChip(text, QColor("#FFFFFF"), QColor("#000000"), QColor("#000000"))
            self._chips.append(chip)
            layout.addWidget(chip, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        self.refresh_colors()

    def refresh_colors(self):
        sc = self._theme.semantic_colors
        self._title.setStyleSheet(
            f"background: transparent; border: none; color: {sc.primary_text.name()};")
        self._desc.setStyleSheet(
            f"background: transparent; border: none; color: {sc.secondary_text.name()};")
        for chip in self._chips:
            chip.set_colors(sc.glass_background, sc.glass_border, sc.secondary_text)
        self._icon.set_colors(sc.accent, with_alpha(sc.accent, 0.5))
        self._icon.set_pulse(self._theme.motion.value != "reduced")


class ChatView(QScrollArea):
    """聊天滚动区（原版 ChatView: LazyVStack spacing 16, padding h20 v16）。"""

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._messages: list = []
        self._rows: list = []
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # 视口透明（露出主窗口呼吸背景）
        from PySide6.QtGui import QPalette
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, Qt.GlobalColor.transparent)
        pal.setColor(QPalette.ColorRole.Base, Qt.GlobalColor.transparent)
        self.setPalette(pal)
        self.viewport().setPalette(pal)
        self.viewport().setAutoFillBackground(False)
        self.setAutoFillBackground(False)

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._container.setAutoFillBackground(False)
        self._vbox = QVBoxLayout(self._container)
        self._vbox.setContentsMargins(20, 16, 20, 16)
        self._vbox.setSpacing(16)
        self.setWidget(self._container)

        self._empty = ChatEmptyState(theme)
        self._vbox.addWidget(self._empty, 1)
        self._vbox.addStretch(0)

    def set_messages(self, messages: list):
        self._messages = list(messages)
        while self._vbox.count() > 2:
            item = self._vbox.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._rows = []
        dark = self._theme.effective_dark()
        for m in messages:
            self._append_row(m, dark, animate=False)
        self._empty.setVisible(not messages)
        self._vbox.setStretch(0, 1 if not messages else 0)

    def append_message(self, message: Message, animate: bool = True):
        if not self._messages:
            self._empty.setVisible(False)
            self._vbox.setStretch(0, 0)
        self._messages.append(message)
        self._append_row(message, self._theme.effective_dark(), animate=animate)
        self._scroll_to_bottom()

    def _append_row(self, message: Message, dark: bool, animate: bool):
        bubble = MessageBubble(message, dark)
        bubble.set_max_bubble_width(max(60, self.viewport().width() - 136))
        row = ScaleFadeWidget(bubble, 300) if animate else bubble
        self._vbox.insertWidget(self._vbox.count() - 1, row)
        self._rows.append((row, bubble))

    def _scroll_to_bottom(self):
        sb = self.verticalScrollBar()
        self._sb_anim = QPropertyAnimation(sb, b"value", self)
        self._sb_anim.setDuration(250)
        self._sb_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sb_anim.setStartValue(sb.value())
        self._sb_anim.setEndValue(sb.maximum())
        self._sb_anim.start()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        w = max(60, self.viewport().width() - 136)
        for row, bubble in self._rows:
            bubble.set_max_bubble_width(w)
            row.updateGeometry()
        if self._messages:
            self._scroll_to_bottom()

    def refresh_theme(self):
        self._empty.refresh_colors()
        dark = self._theme.effective_dark()
        for row, bubble in self._rows:
            bubble.set_dark(dark)
