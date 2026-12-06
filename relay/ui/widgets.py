# -*- coding: utf-8 -*-
"""Relay UI 基础组件 —— 对应原版 SwiftUI 通用组件与样式。

字体语义（D-9）：Segoe UI 映射 SwiftUI 文本样式。
"""
from __future__ import annotations

import math

from PySide6.QtCore import (QEasingCurve, QEvent, Property, QPointF, QPropertyAnimation,
                            QRectF, Qt, QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsOpacityEffect, QLabel,
                               QPushButton, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)

from ..icons import draw_icon, icon_pixmap

FONT_FAMILY = "Segoe UI"
MONO_FAMILY = "Consolas"

# SwiftUI 文本样式 → 字号/字重（macOS 语义）
TEXT_STYLES = {
    "largeTitle": (26, QFont.Weight.Normal),
    "title": (22, QFont.Weight.Normal),
    "title2": (17, QFont.Weight.DemiBold),
    "title3": (15, QFont.Weight.Normal),
    "body": (13, QFont.Weight.Normal),
    "caption": (11, QFont.Weight.Normal),
    "caption2": (10, QFont.Weight.Normal),
}


def font(style: str = "body", weight: str = "regular", mono: bool = False) -> QFont:
    """返回对应 SwiftUI 文本样式的 QFont。weight: regular/medium/semibold/bold"""
    size, base_weight = TEXT_STYLES.get(style, (13, QFont.Weight.Normal))
    w = {"regular": QFont.Weight.Normal, "medium": QFont.Weight.Medium,
         "semibold": QFont.Weight.DemiBold, "bold": QFont.Weight.Bold}.get(weight, base_weight)
    f = QFont(MONO_FAMILY if mono else FONT_FAMILY, size, int(w))
    f.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    return f


def with_alpha(c: QColor, a: float) -> QColor:
    out = QColor(c)
    out.setAlphaF(a)
    return out


class IconWidget(QWidget):
    """按 SF Symbol 名称渲染矢量图标。"""

    def __init__(self, name: str, size: int = 17, color: QColor = QColor("#000000"),
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._name = name
        self._color = QColor(color)
        self._size = size
        self.setFixedSize(int(size * 1.35), int(size * 1.35))

    def set_icon(self, name: str):
        self._name = name
        self.update()

    def set_color(self, color: QColor):
        self._color = QColor(color)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(p, self._name, QRectF(0, 0, self.width(), self.height()), self._color)


class IconLabel(QLabel):
    """带图标的文字（图标 + 文本横向排列）。"""

    def __init__(self, text: str = "", icon: str | None = None, icon_size: int = 15,
                 color: QColor = QColor("#000000"), style: str = "body",
                 weight: str = "regular", spacing: int = 6, parent: QWidget | None = None):
        super().__init__(text, parent)
        self._icon_name = icon
        self._icon_size = icon_size
        self._color = QColor(color)
        self._spacing = spacing
        self.setFont(font(style, weight))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        if icon:
            pm = icon_pixmap(icon, icon_size, self._color)
            self.setPixmap(pm)
        else:
            self._sync_color()

    def _sync_color(self):
        if self._icon_name is None:
            self.setStyleSheet(f"color: {self._color.name(QColor.NameFormat.HexRgb)}; background: transparent;")

    def setText(self, text: str):
        if self._icon_name is not None:
            super().setText(text)
            self._rebuild()
            return
        super().setText(text)

    def set_color(self, c: QColor):
        self._color = QColor(c)
        if self._icon_name is not None:
            self._rebuild()
        else:
            self._sync_color()

    def _rebuild(self):
        # 图标 + 文本并排（用富文本实现间距控制）
        import base64
        pm = icon_pixmap(self._icon_name, self._icon_size, self._color,
                         dpr=self.devicePixelRatioF())
        buf = bytearray()
        from PySide6.QtCore import QBuffer
        b = QBuffer()
        b.open(QBuffer.OpenModeFlag.WriteOnly)
        pm.toImage().save(b, "PNG")
        b64 = base64.b64encode(bytes(b.data())).decode()
        self.setTextFormat(Qt.TextFormat.RichText)
        scale = self._icon_size
        html = (f'<img src="data:image/png;base64,{b64}" width="{scale}" height="{scale}" '
                f'style="vertical-align: middle; margin-right: {self._spacing}px; background: transparent;">'
                + "<span style='vertical-align: middle;'>" + self._esc(self.text()) + "</span>")
        QLabel.setText(self, html)

    @staticmethod
    def _esc(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class IconButton(QToolButton):
    """图标按钮：hover 缩放、按下缩放（对应 ComposerButtonStyle 等）。"""

    def __init__(self, icon_name: str, size: int = 17, color: QColor = QColor("#000000"),
                 hover_scale: float = 1.05, press_scale: float = 0.92,
                 duration_ms: int = 120, parent: QWidget | None = None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._color = QColor(color)
        self._hover_scale = hover_scale
        self._press_scale = press_scale
        self._duration = duration_ms
        self._scale = 1.0
        self._pressed = False
        self._hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoRaise(True)
        self.setFixedSize(int(size * 1.4), int(size * 1.4))
        self._anim = QPropertyAnimation(self, b"scale", self)
        self._anim.setDuration(duration_ms)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_scale(self) -> float:
        return self._scale

    def set_scale(self, v: float):
        self._scale = v
        self.update()

    scale = Property(float, get_scale, set_scale)

    def set_icon_name(self, name: str):
        self._icon_name = name
        self.update()

    def set_color(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def _target_scale(self) -> float:
        if self._pressed:
            return self._press_scale
        return self._hover_scale

    def enterEvent(self, ev):
        self._hovered = True
        self._animate_to(self._target_scale())
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._hovered = False
        self._pressed = False
        self._animate_to(self._target_scale())
        super().leaveEvent(ev)

    def mousePressEvent(self, ev):
        self._pressed = True
        self._animate_to(self._target_scale())
        super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        self._pressed = False
        self._animate_to(self._target_scale())
        super().mouseReleaseEvent(ev)

    def _animate_to(self, v: float):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(v)
        self._anim.start()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.rect()
        cx, cy = c.center().x(), c.center().y()
        s = self._scale
        target = QRectF(cx - c.width() * s / 2, cy - c.height() * s / 2,
                        c.width() * s, c.height() * s)
        color = QColor(self._color)
        if not self.isEnabled():
            color = with_alpha(color, 0.3)
        draw_icon(p, self._icon_name, target, color)




class CapsuleFrame(QFrame):
    """玻璃胶囊容器（glassBackground + glassBorder，圆角胶囊）。"""

    def __init__(self, bg: QColor, border: QColor, radius: int = 999,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._bg = QColor(bg)
        self._border = QColor(border)
        self._radius = radius

    def set_colors(self, bg: QColor, border: QColor):
        self._bg = QColor(bg)
        self._border = QColor(border)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, self._radius, self._radius)
        p.fillPath(path, self._bg)
        pen = QPen(self._border)
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.drawPath(path)


class Toggle(QWidget):
    """iOS/macOS 风格开关（原版 Toggle().toggleStyle(.switch)）。"""

    toggled_sig = Signal(bool)

    def __init__(self, checked: bool = False, accent: QColor = QColor("#007AFF"),
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._checked = checked
        self._accent = QColor(accent)
        self._pos = 1.0 if checked else 0.0
        self.setFixedSize(51, 31)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

    def is_checked(self) -> bool:
        return self._checked

    def set_checked(self, v: bool, animate: bool = True):
        if v == self._checked:
            return
        self._checked = v
        self._animate()
        self.toggled_sig.emit(v)

    def get_pos(self) -> float:
        return self._pos

    def set_pos(self, v: float):
        self._pos = v
        self.update()

    pos = Property(float, get_pos, set_pos)

    def _animate(self):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if self._checked else 0.0)
        self._anim.start()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.set_checked(not self._checked)
        super().mousePressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        # 轨道
        track = QRectF(0, 0, w, h)
        path = QPainterPath()
        path.addRoundedRect(track, h / 2, h / 2)
        base = QColor("#E9E9EB")
        if QApplication.instance() and self._accent.lightness() > 200:
            base = QColor("#D1D1D6")
        track_color = QColor(self._accent) if self._checked else base
        if not self._checked and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark:
            track_color = QColor("#39393D")
        p.fillPath(path, track_color)
        # 滑块（位置插值）
        m = h / 2 + 1
        x = m + self._pos * (w - 2 * m)
        knob = QRectF(x - m + 1, 1, 2 * m - 2, 2 * m - 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(knob)
        p.setPen(QPen(QColor(0, 0, 0, 24), 0.5))
        p.drawEllipse(knob)


class SegmentedControl(QWidget):
    """macOS 分段选择器（原版 Picker(.segmented)）。"""

    selection_changed = Signal(int)

    def __init__(self, items: list, selected: int = 0, parent: QWidget | None = None):
        super().__init__(parent)
        self._items = [i if isinstance(i, tuple) else (i, None) for i in items]
        self._selected = selected
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font("caption", "medium"))
        total = 0
        for label, _icon in self._items:
            total += fm.horizontalAdvance(label) + 52
        return QSize(max(total, 160), 30)

    def selected(self) -> int:
        return self._selected

    def set_selected(self, i: int):
        self._selected = i
        self.update()

    def _hit(self, x: float) -> int:
        w = self.width() / len(self._items)
        return min(int(x / w), len(self._items) - 1)

    def mousePressEvent(self, ev):
        i = self._hit(ev.position().x())
        if i != self._selected:
            self._selected = i
            self.update()
            self.selection_changed.emit(i)
        super().mousePressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        seg_w = w / len(self._items)
        # 容器
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 10))
        p.drawRoundedRect(QRectF(0, 0, w, h), 8, 8)
        # 选中段
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(self._selected * seg_w + 2, 2, seg_w - 4, h - 4), 6, 6)
        # 文字（可选图标）
        for i, (label, icon_name) in enumerate(self._items):
            f = font("caption", "medium")
            p.setFont(f)
            p.setPen(QColor("#000000") if i == self._selected else QColor(0, 0, 0, 130))
            if icon_name:
                icon_r = 12
                draw_icon(p, icon_name, QRectF(i * seg_w + 10, (h - icon_r) / 2, icon_r, icon_r),
                          QColor("#000000") if i == self._selected else QColor(0, 0, 0, 130))
                p.drawText(QRectF(i * seg_w + 26, 0, seg_w - 30, h),
                           Qt.AlignmentFlag.AlignCenter, label)
            else:
                p.drawText(QRectF(i * seg_w, 0, seg_w, h), Qt.AlignmentFlag.AlignCenter, label)


class MiniSpinner(QWidget):
    """小型加载指示器（对应 ProgressView().controlSize(.mini)）。"""

    def __init__(self, size: int = 14, color: QColor = QColor(0, 0, 0, 140),
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._angle = 0
        self._color = QColor(color)
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(80)

    def _tick(self):
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(self._angle)
        p.setPen(Qt.PenStyle.NoPen)
        base = with_alpha(self._color, 0.25)
        for i in range(12):
            p.setBrush(self._color if i < 4 else base)
            p.save()
            p.rotate(i * 30)
            p.drawRoundedRect(QRectF(-1.2, -self.height() / 2 + 1, 2.4, self.height() / 3), 1.2, 1.2)
            p.restore()


class EmptyStateView(QWidget):
    """原版 EmptyStateView：大图标 + 标题 + 描述。"""

    def __init__(self, title: str, system_image: str, description: str,
                 icon_color: QColor | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon = IconWidget(system_image, 48,
                                icon_color if icon_color else QColor(0, 0, 0, 128))
        self._icon.setFixedSize(64, 64)
        layout.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignHCenter)
        t = QLabel(title)
        t.setFont(font("title2", "medium"))
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(t)
        d = QLabel(description)
        d.setFont(font("body"))
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setWordWrap(True)
        d.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(d)

    def set_icon_color(self, c: QColor):
        self._icon.set_color(c)

    def set_text_colors(self, title_c: QColor, desc_c: QColor):
        for w in (self.findChildren(QLabel)):
            w.setStyleSheet(f"color: {title_c.name(QColor.NameFormat.HexRgb)}; "
                            f"background: transparent; border: none;")


class ExampleChip(QFrame):
    """空状态页示例胶囊芯片（原版 ExampleChip）。"""

    def __init__(self, text: str, bg: QColor, border: QColor, text_color: QColor,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._bg = QColor(bg)
        self._border = QColor(border)
        self._text_color = QColor(text_color)
        self._text = text
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def set_colors(self, bg: QColor, border: QColor, text_color: QColor):
        self._bg = QColor(bg)
        self._border = QColor(border)
        self._text_color = QColor(text_color)
        self.update()

    def sizeHint(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font("caption"))
        sz = fm.boundingRect(self._text).size()
        return QSize(sz.width() + 24, sz.height() + 12)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self.height() / 2, self.height() / 2)
        p.fillPath(path, self._bg)
        p.setPen(QPen(self._border, 1.0))
        p.drawPath(path)
        p.setPen(self._text_color)
        p.setFont(font("caption"))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)


class BreathingBackground(QWidget):
    """呼吸背景（原版 BreathingBackground：3 个模糊强调色圆缓慢缩放）。"""

    def __init__(self, accent: QColor, enabled: bool, duration: float = 8.0,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._accent = QColor(accent)
        self._enabled = enabled
        self._duration = duration
        self._phase = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._tick_t = 0.0
        if enabled and duration > 0:
            self._timer.start(33)

    def set_accent(self, c: QColor):
        self._accent = QColor(c)
        self.update()

    def set_enabled(self, v: bool):
        self._enabled = v
        if v and self._duration > 0:
            self._timer.start(33)
        else:
            self._timer.stop()
        self.update()

    def _tick(self):
        self._tick_t += 0.033
        self._phase = (self._tick_t / self._duration) * 2 * math.pi
        self.update()

    def paintEvent(self, ev):
        if not self._enabled:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        for i in range(3):
            r = 0.8 * min(w, h) / 2
            scale = 1 + 0.15 * math.sin(self._phase + i * 2.0)
            color = with_alpha(self._accent, 0.03)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawEllipse(QPointF(w / 2, h / 2), r * scale, r * scale)


class RoundCard(QFrame):
    """圆角卡片（供表单 Section 与预览卡使用）。"""

    def __init__(self, bg: QColor, border: QColor | None = None, radius: int = 12,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._bg = QColor(bg)
        self._border = QColor(border) if border else QColor(0, 0, 0, 0)
        self._radius = radius

    def set_colors(self, bg: QColor, border: QColor | None = None):
        self._bg = QColor(bg)
        if border is not None:
            self._border = QColor(border)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self._radius, self._radius)
        p.fillPath(path, self._bg)
        if self._border.alpha() > 0:
            p.setPen(QPen(self._border, 1.0))
            p.drawPath(path)


# ---------------------------------------------------------------------------
# 共享辅助
# ---------------------------------------------------------------------------
SWIFT_SYSTEM_COLORS = {
    "green": QColor.fromRgbF(0.20, 0.78, 0.35),
    "blue": QColor.fromRgbF(0.0, 0.48, 1.0),
    "orange": QColor.fromRgbF(1.0, 0.58, 0.0),
    "purple": QColor.fromRgbF(0.69, 0.32, 0.87),
    "red": QColor.fromRgbF(1.0, 0.23, 0.19),
    "pink": QColor.fromRgbF(1.0, 0.18, 0.33),
    "yellow": QColor.fromRgbF(1.0, 0.8, 0.0),
    "cyan": QColor.fromRgbF(0.35, 0.78, 0.98),
    "gray": QColor.fromRgbF(0.56, 0.56, 0.58),
    "mint": QColor.fromRgbF(0.0, 0.78, 0.75),
    "brown": QColor.fromRgbF(0.64, 0.52, 0.37),
    "indigo": QColor.fromRgbF(0.35, 0.34, 0.84),
    "teal": QColor.fromRgbF(0.19, 0.69, 0.78),
}


def swift_color(name: str) -> QColor:
    """SwiftUI 系统色名 -> QColor（原版 .green/.blue/... 的精确值）。"""
    return SWIFT_SYSTEM_COLORS.get(name, QColor("#8E8E93"))


def format_bytes(n: int) -> str:
    """原版 MemorySettingsView.formatBytes: %.1f + B/KB/MB/GB/TB。"""
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(n)
    idx = 0
    while size >= 1024 and idx < len(units) - 1:
        size /= 1024
        idx += 1
    return f"{size:.1f} {units[idx]}"


def format_relative(d: object) -> str:
    """近似 SwiftUI Text(date, style: .relative)（相对时间）。"""
    import datetime as dt
    if d.tzinfo is not None:
        d = d.astimezone()
    now = dt.datetime.now().astimezone() if d.tzinfo is not None else dt.datetime.now()
    delta = now - d
    secs = int(delta.total_seconds())
    if secs < 60:
        return "刚刚"
    mins = secs // 60
    if mins < 60:
        return f"{mins} 分钟前"
    hours = mins // 60
    if hours < 24:
        return f"{hours} 小时前"
    days = hours // 24
    if days < 30:
        return f"{days} 天前"
    months = days // 30
    if months < 12:
        return f"{months} 个月前"
    return f"{months // 12} 年前"
