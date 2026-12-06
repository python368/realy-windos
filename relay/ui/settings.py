# -*- coding: utf-8 -*-
"""设置页与记忆管理 —— 1:1 移植自原版 RelaySettingsView.swift。

对应原版文件:
- reference/Jarvis-Swift/Sources/JarvisSwift/RelaySettingsView.swift（唯一视觉/文案标准）

依据 docs/checklists/移植决策基准.md 的裁决:
- D-16 搜索行组件按 SearchProviderSettingsRow 完整实现（开关/菜单/点击选中）
- D-17 设置 Tab「添加」按钮绑定 Add 表单（.provider_config 惰性导入）
- D-18 设置 Tab 编辑/添加传入真实 manager
- D-19 强调色网格显示 8 个预设色 + 自定义色块；选中自定义后显示「自定义颜色」ColorPicker
- D-20 隐私页「导出所有数据 (JSON)」导出记忆 + Provider 配置 + 搜索配置三块合成 JSON
- D-21 隐私页「清空所有数据」= 记忆 + Provider 配置 + 搜索配置
- D-30 清空记忆确认弹窗实现为一个
- D-31 尺寸: 设置 600x550 / 记忆管理 600x500 / 记忆详情 400x480
"""
from __future__ import annotations

import datetime as dt
import json
import os

from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation,
                            QRectF, Qt, QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFontMetrics, QIcon, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import (QColorDialog, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton,
                               QScrollArea, QTabWidget, QToolButton, QVBoxLayout,
                               QWidget, QWidgetAction)

from ..icons import draw_icon, gradient_pixmap, icon_pixmap
from ..models import ProviderConfig, SearchProviderConfig
from ..swiftjson import swift_dumps
from ..theme import MotionPreference, RelayAccentColor, RelayAppearance, RelayTheme
from .widgets import (EmptyStateView, IconButton, IconLabel, IconWidget, RoundCard,
                      SegmentedControl, Toggle, font, format_bytes, format_relative,
                      swift_color, with_alpha)

_APPEARANCES = [RelayAppearance.system, RelayAppearance.light, RelayAppearance.dark]
_MOTIONS = [MotionPreference.standard, MotionPreference.reduced]

_APPEARANCE_OPTIONS = [("跟随系统", "circle.lefthalf.filled"), ("浅色", "sun.max"),
                       ("深色", "moon")]
_MOTION_OPTIONS = [("标准", "hare"), ("减少动态效果", "tortoise")]

# 预览胶囊按钮样式（原版 PreviewButtonStyle.PreviewStyle）
_PRIMARY, _SECONDARY, _GHOST = 0, 1, 2


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------
def _h_line(sc) -> QFrame:
    """行分割线（QFrame.HLine，divider 色）。"""
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setFixedHeight(1)
    f.setStyleSheet(f"background: {sc.divider.name(QColor.NameFormat.HexArgb)}; border: none;")
    return f


def _label(text: str, style: str = "body", weight: str = "regular",
           color: QColor | None = None, wrap: bool = False,
           selectable: bool = False, tooltip: str | None = None) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(font(style, weight))
    if color is not None:
        lbl.setStyleSheet(f"color: {QColor(color).name(QColor.NameFormat.HexArgb)};"
                          f" background: transparent;")
    else:
        lbl.setStyleSheet("background: transparent;")
    lbl.setWordWrap(wrap)
    if selectable:
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if tooltip:
        lbl.setToolTip(tooltip)
    return lbl


def _hbox(*items, spacing: int = 8) -> QWidget:
    """横向容器（items 中字符串 "stretch" 表示弹性空隙）。"""
    w = QWidget()
    w.setStyleSheet("background: transparent;")
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for it in items:
        if it == "stretch":
            lay.addStretch(1)
        elif it is not None:
            lay.addWidget(it)
    return w


def _kv_row(key: str, value: str, sc, value_color: QColor | None = None) -> QWidget:
    """键值行（左键名 + 右值 secondary）。"""
    return _hbox(
        _label(key, "body", color=sc.primary_text),
        "stretch",
        _label(value, "body",
               color=value_color if value_color is not None else sc.secondary_text),
    )


def _pill(text: str, fg: QColor, bg: QColor, style: str = "caption2",
          radius: int = 9, pad_v: int = 1, pad_h: int = 6) -> QLabel:
    """胶囊文字标签（原版 .background(...).clipShape(Capsule()/cornerRadius)。"""
    lbl = QLabel(text)
    lbl.setFont(font(style, "medium"))
    lbl.setStyleSheet(
        f"color: {fg.name(QColor.NameFormat.HexArgb)};"
        f" background: {bg.name(QColor.NameFormat.HexArgb)};"
        f" border-radius: {radius}px; padding: {pad_v}px {pad_h}px;")
    return lbl


def _form_button(text: str, sc, on_clicked, destructive: bool = False) -> QPushButton:
    """表单行按钮（原版 Form 内 Button 行，destructive 为红色）。"""
    color = swift_color("red") if destructive else sc.accent
    btn = QPushButton(text)
    btn.setFont(font("body"))
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        f"QPushButton {{ color: {color.name()}; background: transparent; border: none;"
        f" text-align: left; padding: 4px 8px; border-radius: 6px; }}"
        f"QPushButton:hover {{ background:"
        f" {with_alpha(color, 0.12).name(QColor.NameFormat.HexArgb)}; }}")
    btn.clicked.connect(on_clicked)
    return btn


def _add_button(theme: RelayTheme) -> QToolButton:
    """Section 头右侧「添加」按钮（原版 Label("添加", systemImage: "plus")）。"""
    sc = theme.semantic_colors
    btn = QToolButton()
    btn.setText("添加")
    btn.setFont(font("caption", "medium"))
    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    btn.setIcon(QIcon(icon_pixmap("plus", 12, sc.accent)))
    btn.setAutoRaise(True)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        f"QToolButton {{ color: {sc.accent.name()}; background: transparent;"
        f" border: none; padding: 2px 4px; }}"
        f"QToolButton:hover {{ color: {sc.primary_text.name()}; }}")
    return btn


def _clear_all(layout):
    """移除并销毁布局内全部条目（含嵌套布局）。"""
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        else:
            sub = item.layout()
            if sub is not None:
                _clear_all(sub)


def _confirm(parent: QWidget, theme: RelayTheme, title: str, body: str,
             cancel_text: str, destructive_text: str) -> bool:
    """原版 .alert 确认框（取消 + destructive）。"""
    sc = theme.semantic_colors
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(body)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setStyleSheet(
        f"QMessageBox {{ background: {sc.elevated.name()}; }}"
        f"QMessageBox QLabel {{ color: {sc.primary_text.name()}; background: transparent; }}"
        f"QPushButton {{ background: {sc.card.name()}; color: {sc.primary_text.name()};"
        f" border: 1px solid {sc.divider.name()}; border-radius: 6px; padding: 5px 16px; }}"
        f"QPushButton:hover {{ background: {sc.selection.name()}; }}")
    cancel = box.addButton(cancel_text, QMessageBox.ButtonRole.RejectRole)
    destructive = box.addButton(destructive_text, QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(cancel)
    box.exec()
    return box.clickedButton() is destructive


def _local_time_text(d: dt.datetime) -> str:
    """原版 .formatted(date: .abbreviated, time: .shortened) 的本地时间文案。"""
    if d.tzinfo is not None:
        d = d.astimezone()
    return d.strftime("%Y年%m月%d日 %H:%M")


def _elide_to_lines(text: str, fm: QFontMetrics, width: int, max_lines: int = 2) -> str:
    """按测量宽度截断到 max_lines 行（超长加 …）。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    current = ""
    truncated = False
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "\n":
            if len(lines) == max_lines - 1:
                truncated = True
                break
            lines.append(current)
            current = ""
            i += 1
            continue
        if current and fm.horizontalAdvance(current + ch) > width:
            if len(lines) == max_lines - 1:
                truncated = True
                break
            lines.append(current)
            current = ch
        else:
            current += ch
        i += 1
    if not truncated:
        if current or not lines:
            if len(lines) < max_lines:
                lines.append(current)
            else:
                truncated = True
    result = "\n".join(lines).rstrip()
    if truncated:
        result = (result + "…") if result else "…"
    return result


class _MenuTextWidget(QLabel):
    """QWidgetAction 文本项（用于菜单中的红色删除项）。"""
    clicked = Signal()

    def __init__(self, text: str, color: QColor, hover_bg: QColor, parent=None):
        super().__init__(text, parent)
        self._color = QColor(color)
        self._hover_bg = QColor(hover_bg)
        self._update_style(False)

    def _update_style(self, hover: bool):
        bg = self._hover_bg.name(QColor.NameFormat.HexArgb) if hover else "transparent"
        self.setStyleSheet(f"color: {self._color.name()}; background: {bg};"
                           f" padding: 5px 24px;")

    def enterEvent(self, ev):
        self._update_style(True)
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._update_style(False)
        super().leaveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and                 self.rect().contains(ev.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(ev)


def _add_red_action(menu: QMenu, text: str, on_triggered, hover_bg: QColor):
    """菜单中的红色 destructive 项（原版 Button("删除", role: .destructive)）。"""
    act = QWidgetAction(menu)
    lbl = _MenuTextWidget(text, swift_color("red"), hover_bg)
    lbl.clicked.connect(act.trigger)
    act.setDefaultWidget(lbl)
    menu.addAction(act)
    act.triggered.connect(on_triggered)
    return act


def _menu_style(sc) -> str:
    return (
        f"QMenu {{ background: {sc.elevated.name()}; color: {sc.primary_text.name()};"
        f" border: 1px solid {sc.divider.name()}; padding: 4px; }}"
        f"QMenu::item {{ padding: 5px 24px; }}"
        f"QMenu::item:selected {{ background: {sc.selection.name()}; }}"
        f"QMenu::separator {{ background: {sc.divider.name()}; height: 1px;"
        f" margin: 4px 8px; }}")


def _style_empty_state(empty: EmptyStateView, sc):
    """EmptyStateView 主题化：标题 primary、描述/图标 secondary（原版样式）。"""
    labels = empty.findChildren(QLabel)
    if labels:
        labels[0].setStyleSheet(
            f"color: {sc.primary_text.name()}; background: transparent; border: none;")
    for lbl in labels[1:]:
        lbl.setStyleSheet(
            f"color: {sc.secondary_text.name()}; background: transparent; border: none;")
    empty.set_icon_color(sc.secondary_text)


# ---------------------------------------------------------------------------
# 表单页基类（QScrollArea + RoundCard 分区，原版 Form 结构）
# ---------------------------------------------------------------------------
class _FormPage(QWidget):
    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        outer.addWidget(self._scroll)
        self._content = QWidget()
        self._content.setStyleSheet("background: transparent;")
        self._scroll.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(20, 14, 20, 20)
        self._layout.setSpacing(14)

    def clear(self):
        _clear_all(self._layout)

    def add_section(self, title: str | None = None,
                    trailing: QWidget | None = None) -> tuple[RoundCard, QVBoxLayout, QLabel | None]:
        sc = self._theme.semantic_colors
        card = RoundCard(sc.card, sc.divider, 12)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)
        header_label = None
        if title is not None or trailing is not None:
            hrow = QHBoxLayout()
            hrow.setSpacing(8)
            if title is not None:
                header_label = QLabel(title)
                header_label.setFont(font("caption", "semibold"))
                header_label.setStyleSheet(
                    f"color: {sc.secondary_text.name(QColor.NameFormat.HexArgb)};"
                    f" background: transparent;")
                hrow.addWidget(header_label)
            hrow.addStretch(1)
            if trailing is not None:
                hrow.addWidget(trailing)
            lay.addLayout(hrow)
        self._layout.addWidget(card)
        return card, lay, header_label

    def add_stretch(self):
        self._layout.addStretch(1)

    def refresh_theme(self):
        self.clear()
        self.build()

    def build(self):
        raise NotImplementedError


# ---------------------------------------------------------------------------
# 小视觉组件
# ---------------------------------------------------------------------------
class _Dot(QWidget):
    """纯色圆点（预览卡 8px/10px 强调色圆点）。"""

    def __init__(self, radius: int, theme: RelayTheme, parent=None):
        super().__init__(parent)
        self._theme = theme
        self.setFixedSize(radius * 2, radius * 2)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._theme.semantic_colors.accent)
        p.drawEllipse(self.rect())


class _SwatchDot(QWidget):
    """自定义颜色行的颜色圆点。"""

    def __init__(self, color: QColor, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(16, 16)
        self.setStyleSheet("background: transparent;")

    def set_color(self, c: QColor):
        self._color = QColor(c)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(0, 0, 0, 40), 1))
        p.setBrush(self._color)
        p.drawEllipse(QRectF(0.5, 0.5, 15, 15))


class _IconBadge(QWidget):
    """圆角图标容器（原版 ProviderRow 36px 圆角 8 容器 + 类型色 0.15 底）。"""

    def __init__(self, icon_name: str, icon_color: QColor, bg: QColor, size: int = 36,
                 radius: int = 8, parent=None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_color = QColor(icon_color)
        self._bg = QColor(bg)
        self._radius = radius
        self.setFixedSize(size, size)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                            self._radius, self._radius)
        p.fillPath(path, self._bg)
        s = min(self.width(), self.height())
        icon_r = s * 0.47
        rect = QRectF((self.width() - icon_r) / 2, (self.height() - icon_r) / 2,
                      icon_r, icon_r)
        draw_icon(p, self._icon_name, rect, self._icon_color)


class _RowIcon(QWidget):
    """28px 列宽图标（隐私原则/关于行；folder 图标本地绘制）。"""

    def __init__(self, name: str, color: QColor, parent=None):
        super().__init__(parent)
        self._name = name
        self._color = QColor(color)
        self.setFixedSize(28, 24)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._name == "folder":
            self._paint_folder(p)
        else:
            s = min(self.width(), self.height()) * 0.8
            rect = QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s)
            draw_icon(p, self._name, rect, self._color)

    def _paint_folder(self, p):
        pen = QPen(self._color)
        pen.setWidthF(1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(3, 4)
        path.lineTo(10, 4)
        path.lineTo(13, 7)
        path.lineTo(25, 7)
        path.lineTo(25, 21)
        path.lineTo(3, 21)
        path.closeSubpath()
        p.drawPath(path)


# ---------------------------------------------------------------------------
# 强调色
# ---------------------------------------------------------------------------
class _AccentColorPicker(QWidget):
    """强调色圆形色块（原版 AccentColorPicker）。"""

    def __init__(self, accent: RelayAccentColor, theme: RelayTheme, parent=None):
        super().__init__(parent)
        self._accent = accent
        self._theme = theme
        self.setFixedSize(42, 42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent;")
        theme.changed.connect(self.update)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._theme.accent = self._accent
        super().mousePressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        sc = self._theme.semantic_colors
        c = QPointF(21, 21)
        selected = self._theme.accent == self._accent
        if selected:
            pen = QPen(sc.primary_text)
            pen.setWidthF(3)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 19.5, 19.5)  # 42px 外圈描边
        if self._accent.is_custom:
            pen = QPen(with_alpha(sc.primary_text, 0.3))
            pen.setWidthF(2)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 17, 17)  # 36px 空心圆
            draw_icon(p, "plus", QRectF(13.5, 13.5, 15, 15), sc.secondary_text)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._accent.color())
            p.drawEllipse(c, 18, 18)  # 36px 实心圆


class _CustomColorPickerRow(QWidget):
    """「自定义颜色」行（原版 ColorPicker，不支持透明度）。"""

    def __init__(self, theme: RelayTheme, parent=None):
        super().__init__(parent)
        self._theme = theme
        self.setStyleSheet("background: transparent;")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self._swatch = _SwatchDot(theme.custom_accent_color)
        self._label = QLabel("自定义颜色")
        self._label.setFont(font("body"))
        lay.addWidget(self._swatch)
        lay.addWidget(self._label)
        lay.addStretch(1)
        theme.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        sc = self._theme.semantic_colors
        self._label.setStyleSheet(f"color: {sc.primary_text.name()};"
                                  f" background: transparent;")
        self._swatch.set_color(self._theme.custom_accent_color)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._pick()
        super().mousePressEvent(ev)

    def _pick(self):
        initial = self._theme.custom_accent_color
        color = QColorDialog.getColor(initial, self, "自定义颜色")
        if color.isValid():
            self._theme.custom_accent_color = color


# ---------------------------------------------------------------------------
# 实时预览卡（原版 ThemePreviewCard + PreviewButtonStyle）
# ---------------------------------------------------------------------------
class _PreviewCapsuleButton(QWidget):
    """胶囊预览按钮（按下 scale 0.96，120ms 动画）。"""

    def __init__(self, text: str, theme: RelayTheme, style: int, parent=None):
        super().__init__(parent)
        self._text = text
        self._theme = theme
        self._style = style
        self._pressed = False
        self._scale = 1.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent;")
        fm = QFontMetrics(font("caption", "medium"))
        self.setFixedSize(fm.horizontalAdvance(text) + 24, fm.height() + 12)
        self._anim = QPropertyAnimation(self, b"scale", self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def get_scale(self) -> float:
        return self._scale

    def set_scale(self, v: float):
        self._scale = v
        self.update()

    scale = Property(float, get_scale, set_scale)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._animate()
        super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._pressed:
            self._pressed = False
            self._animate()
        super().mouseReleaseEvent(ev)

    def _animate(self):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(0.96 if self._pressed else 1.0)
        self._anim.start()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        sc = self._theme.semantic_colors
        if self._style == _PRIMARY:
            fg = QColor("#FFFFFF")
            base = QColor(sc.accent)
        elif self._style == _SECONDARY:
            fg = QColor(sc.accent)
            base = with_alpha(sc.accent, 0.15)
        else:
            fg = QColor(sc.primary_text)
            base = QColor(0, 0, 0, 0)
        if self._pressed:
            base = with_alpha(base, 0.7)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = QRectF(cx - w * self._scale / 2, cy - h * self._scale / 2,
                   w * self._scale, h * self._scale)
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, base)
        p.setPen(fg)
        p.setFont(font("caption", "medium"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._text)


class ThemePreviewCard(QWidget):
    """实时预览卡片（原版 ThemePreviewCard）。"""

    def __init__(self, theme: RelayTheme, parent=None):
        super().__init__(parent)
        self._theme = theme
        sc = theme.semantic_colors
        self.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        header = QLabel("预览")
        header.setFont(font("caption", "medium"))
        header.setStyleSheet(f"color: {sc.secondary_text.name()}; background: transparent;")
        outer.addWidget(header)
        self._card = RoundCard(sc.card, sc.divider, 12)
        outer.addWidget(self._card)
        lay = QVBoxLayout(self._card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        title = QLabel("Relay 主题预览")
        title.setFont(font("caption", "medium"))
        title.setStyleSheet(f"color: {sc.primary_text.name()}; background: transparent;")
        lay.addWidget(_hbox(_Dot(4, theme), title, "stretch", _Dot(5, theme)))
        lay.addWidget(_h_line(sc))
        desc = QLabel("这是主题预览卡片，展示当前配色在卡片、按钮、输入框上的效果。")
        desc.setFont(font("caption"))
        desc.setStyleSheet(f"color: {sc.secondary_text.name()}; background: transparent;")
        desc.setWordWrap(True)
        lay.addWidget(desc)
        row = _hbox(_PreviewCapsuleButton("主按钮", theme, _PRIMARY),
                    _PreviewCapsuleButton("次要", theme, _SECONDARY),
                    _PreviewCapsuleButton("幽灵", theme, _GHOST), "stretch")
        lay.addWidget(row)


# ---------------------------------------------------------------------------
# 设置主视图（原版 RelaySettingsView）
# ---------------------------------------------------------------------------
class RelaySettingsView(QDialog):
    TABS = [
        ("外观", "paintbrush"),
        ("模型", "cpu"),
        ("搜索", "magnifyingglass"),
        ("记忆", "brain"),
        ("隐私", "lock.shield"),
        ("关于", "info.circle"),
    ]

    def __init__(self, theme: RelayTheme, memory_store, provider_manager,
                 search_manager, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._memory_store = memory_store
        self._provider_manager = provider_manager
        self._search_manager = search_manager
        self.setObjectName("relaySettingsView")
        self.setWindowTitle("设置")
        self.setFixedSize(600, 550)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addStretch(1)
        self._done_btn = QPushButton("完成")
        self._done_btn.setFont(font("body", "medium"))
        self._done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._done_btn.setFlat(True)
        self._done_btn.clicked.connect(self.accept)
        top.addWidget(self._done_btn)
        root.addLayout(top)

        self._tabs = QTabWidget(self)
        root.addWidget(self._tabs, 1)

        self._pages: list[_FormPage] = [
            AppearanceSettingsView(theme, self),
            ProviderSettingsView(theme, provider_manager, self),
            SearchSettingsView(theme, search_manager, self),
            MemorySettingsView(theme, memory_store, self),
            PrivacyDataView(theme, memory_store, provider_manager, search_manager, self),
            AboutView(theme, self),
        ]
        self._tab_icons = [icon for _, icon in self.TABS]
        for (label, _icon), page in zip(self.TABS, self._pages):
            self._tabs.addTab(page, QIcon(), label)

        theme.changed.connect(self.refresh_theme)
        self.refresh_theme()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self.setStyleSheet(f"#relaySettingsView {{ background: {sc.background.name()}; }}")
        self._done_btn.setStyleSheet(
            f"QPushButton {{ color: {sc.accent.name()}; background: transparent;"
            f" border: none; padding: 2px 6px; }}"
            f"QPushButton:hover {{ color: {sc.primary_text.name()}; }}")
        self._tabs.setStyleSheet(
            "QTabWidget::pane { border: none; background: transparent; }"
            f"QTabBar::tab {{ background: transparent; color: {sc.secondary_text.name()};"
            f" padding: 6px 14px; }}"
            f"QTabBar::tab:selected {{ color: {sc.accent.name()}; }}"
            f"QTabBar::tab:hover {{ color: {sc.primary_text.name()}; }}")
        for i, name in enumerate(self._tab_icons):
            self._tabs.setTabIcon(i, QIcon(icon_pixmap(name, 16, sc.secondary_text)))
        for page in self._pages:
            page.refresh_theme()


# ---------------------------------------------------------------------------
# Tab 外观（原版 AppearanceSettingsView）
# ---------------------------------------------------------------------------
class AppearanceSettingsView(_FormPage):
    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self.build()

    def build(self):
        sc = self._theme.semantic_colors

        card, lay, _ = self.add_section("主题模式")
        self._appearance_control = SegmentedControl(
            list(_APPEARANCE_OPTIONS),
            selected=_APPEARANCES.index(self._theme.appearance))
        self._appearance_control.setMinimumWidth(320)
        self._appearance_control.selection_changed.connect(self._on_appearance)
        lay.addWidget(self._appearance_control)

        card, lay, _ = self.add_section("强调色")
        grid_host = QWidget()
        grid_host.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        for i, accent in enumerate(RelayAccentColor):  # D-19: 含自定义色块
            grid.addWidget(_AccentColorPicker(accent, self._theme, grid_host), i // 4, i % 4)
        lay.addWidget(grid_host)
        self._custom_row = _CustomColorPickerRow(self._theme)
        self._custom_row.setVisible(self._theme.accent.is_custom)
        lay.addWidget(self._custom_row)

        card, lay, _ = self.add_section("动效与透明度")
        self._motion_control = SegmentedControl(
            list(_MOTION_OPTIONS), selected=_MOTIONS.index(self._theme.motion))
        self._motion_control.setMinimumWidth(260)
        self._motion_control.selection_changed.connect(self._on_motion)
        lay.addWidget(self._motion_control)
        self._reduce_toggle = Toggle(self._theme.reduce_transparency, sc.accent)
        self._reduce_toggle.toggled_sig.connect(self._on_reduce_transparency)
        lay.addWidget(_hbox(_label("减少透明度", "body", color=sc.primary_text),
                            "stretch", self._reduce_toggle))

        card, lay, _ = self.add_section("实时预览")
        lay.addWidget(ThemePreviewCard(self._theme))

        self.add_stretch()

    def _on_appearance(self, i: int):
        self._theme.appearance = _APPEARANCES[i]

    def _on_motion(self, i: int):
        self._theme.motion = _MOTIONS[i]

    def _on_reduce_transparency(self, v: bool):
        self._theme.reduce_transparency = v


# ---------------------------------------------------------------------------
# Tab 模型（原版 ProviderSettingsView；D-17/D-18）
# ---------------------------------------------------------------------------
class ProviderSettingsRow(RoundCard):
    """模型提供商行（原版 ProviderSettingsRow）。"""

    def __init__(self, provider: ProviderConfig, is_selected: bool, theme: RelayTheme,
                 on_select, on_edit, on_delete, on_toggle, parent=None):
        sc = theme.semantic_colors
        bg = with_alpha(sc.accent, 0.12) if is_selected else QColor(0, 0, 0, 0)
        super().__init__(bg, None, 10, parent)
        self._provider = provider
        self._is_selected = is_selected
        self._theme = theme
        self._on_select = on_select
        self._on_edit = on_edit
        self._on_delete = on_delete
        self._on_toggle = on_toggle
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(12)

        t = provider.providerType
        tcolor = swift_color(t.color_name())
        lay.addWidget(_IconBadge(t.icon_name(), tcolor, with_alpha(tcolor, 0.15), 36, 8))

        mid = QVBoxLayout()
        mid.setSpacing(4)
        first = [_label(provider.name, "body", "medium", color=sc.primary_text)]
        if is_selected:
            first.append(IconWidget("checkmark.circle.fill", 12, swift_color("green")))
        if not provider.enabled:
            orange = swift_color("orange")
            first.append(_pill("已禁用", orange, with_alpha(orange, 0.2)))
        mid.addWidget(_hbox(*first, spacing=6))
        second = [_chipped_label(t.display_name(), "tag", sc)]
        if provider.defaultModel:
            second.append(_chipped_label(provider.defaultModel, "cpu", sc))
        if t.is_local:
            second.append(_chipped_label("本地", "desktopcomputer", sc))
        mid.addWidget(_hbox(*second, spacing=10))
        lay.addLayout(mid, 1)

        self._toggle = Toggle(provider.enabled, sc.accent)
        self._toggle.toggled_sig.connect(lambda *_: self._on_toggle())
        lay.addWidget(self._toggle)
        self._menu_btn = IconButton("ellipsis", 15, sc.secondary_text)
        self._menu_btn.clicked.connect(self._show_menu)
        lay.addWidget(self._menu_btn)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            pos = ev.position().toPoint()
            if self._toggle.geometry().contains(pos) or                     self._menu_btn.geometry().contains(pos):
                return
            if not self._is_selected:
                self._on_select()
        super().mousePressEvent(ev)

    def _show_menu(self):
        sc = self._theme.semantic_colors
        menu = QMenu(self)
        menu.setStyleSheet(_menu_style(sc))
        a1 = menu.addAction("设为默认")
        a1.triggered.connect(lambda: self._on_select())
        a2 = menu.addAction("编辑")
        a2.triggered.connect(lambda: self._on_edit())
        menu.addSeparator()
        _add_red_action(menu, "删除", self._on_delete, sc.selection)
        menu.exec(self._menu_btn.mapToGlobal(QPoint(0, self._menu_btn.height())))


def _chipped_label(text: str, icon: str, sc) -> IconLabel:
    """第二行带 12px 图标的文字（原版 Label(text, systemImage:)）。"""
    lbl = IconLabel(text, icon, icon_size=12, color=sc.secondary_text, style="caption")
    lbl.setStyleSheet(f"color: {sc.secondary_text.name()}; background: transparent;")
    return lbl


class ProviderSettingsView(_FormPage):
    def __init__(self, theme: RelayTheme, provider_manager, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._provider_manager = provider_manager
        provider_manager.providers_changed.connect(self.refresh_theme)
        provider_manager.selected_provider_changed.connect(self.refresh_theme)
        self.build()

    def build(self):
        sc = self._theme.semantic_colors
        add_btn = _add_button(self._theme)
        add_btn.clicked.connect(self._open_add)
        card, lay, _ = self.add_section("已配置提供商", add_btn)
        providers = self._provider_manager.providers
        if not providers:
            empty = EmptyStateView("暂无模型提供商", "cpu", "添加 AI 模型提供商以启用 AI 对话功能")
            empty.setMinimumHeight(200)
            _style_empty_state(empty, sc)
            lay.addWidget(empty)
        else:
            for i, provider in enumerate(providers):
                if i > 0:
                    lay.addWidget(_h_line(sc))
                is_selected = self._provider_manager.selected_provider_id == provider.id
                lay.addWidget(ProviderSettingsRow(
                    provider, is_selected, self._theme,
                    on_select=lambda p=provider: self._provider_manager.select_provider(p.id),
                    on_edit=self._open_edit,
                    on_delete=lambda p=provider: self._provider_manager.remove_provider(p.id),
                    on_toggle=lambda p=provider: self._toggle_enabled(p)))

        card, lay, _ = self.add_section("默认模型配置")
        self._build_default_section(lay)
        self.add_stretch()

    def _build_default_section(self, lay):
        sc = self._theme.semantic_colors
        p = self._provider_manager.selected_provider
        if p is None:
            lay.addWidget(_label("请先添加并选择一个提供商", "body", color=sc.secondary_text))
            return
        widgets = [
            IconWidget(p.providerType.icon_name(), 17,
                       swift_color(p.providerType.color_name())),
            _label(p.name, "body", "semibold", color=sc.primary_text),
        ]
        if p.defaultModel:
            widgets.append(_label(p.defaultModel, "caption", color=sc.secondary_text))
        widgets.append("stretch")
        lay.addWidget(_hbox(*widgets))
        if p.providerType.is_local:
            lay.addWidget(_label("本地模型运行在你的设备上，数据不出本机", "caption",
                                 color=swift_color("green")))
        else:
            lay.addWidget(_label("云端模型：你的 API Key 直接调用指定 Endpoint，不经过任何中转",
                                 "caption", color=sc.secondary_text))

    def _open_add(self):
        from .provider_config import AddProviderView
        dlg = AddProviderView(self._provider_manager, self._theme, self)
        dlg.exec()

    def _open_edit(self, provider):
        from .provider_config import EditProviderView
        dlg = EditProviderView(self._provider_manager, provider, self._theme, self)
        dlg.exec()

    def _toggle_enabled(self, p: ProviderConfig):
        self._provider_manager.update_provider(ProviderConfig(
            id=p.id, name=p.name, providerType=p.providerType, baseURL=p.baseURL,
            apiKey=p.apiKey, authType=p.authType, customHeaders=p.customHeaders,
            enabled=not p.enabled, defaultModel=p.defaultModel, customModels=p.customModels))


# ---------------------------------------------------------------------------
# Tab 搜索（原版 SearchSettingsView；行组件按 D-16 完整实现）
# ---------------------------------------------------------------------------
class SearchProviderSettingsRow(RoundCard):
    """搜索提供商行（原版 SearchProviderSettingsRow）。"""

    def __init__(self, provider: SearchProviderConfig, is_selected: bool,
                 theme: RelayTheme, on_select, on_edit, on_delete, on_toggle, parent=None):
        sc = theme.semantic_colors
        bg = with_alpha(sc.accent, 0.12) if is_selected else QColor(0, 0, 0, 0)
        super().__init__(bg, None, 10, parent)
        self._provider = provider
        self._is_selected = is_selected
        self._theme = theme
        self._on_select = on_select
        self._on_edit = on_edit
        self._on_delete = on_delete
        self._on_toggle = on_toggle
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(12)

        t = provider.providerType
        tcolor = swift_color(t.color_name())
        icon = IconWidget(t.icon_name(), 17, tcolor)
        icon.setFixedWidth(32)
        lay.addWidget(icon)

        mid = QVBoxLayout()
        mid.setSpacing(2)
        first = [_label(provider.name, "body", "medium", color=sc.primary_text)]
        if is_selected:
            first.append(IconWidget("checkmark.circle.fill", 12, swift_color("green")))
        mid.addWidget(_hbox(*first, spacing=6))
        mid.addWidget(_hbox(
            _chipped_label(t.display_name(), "tag", sc),
            _chipped_label(f"最多 {provider.defaultOptions.maxResults} 条", "number", sc),
            spacing=8))
        lay.addLayout(mid, 1)

        self._toggle = Toggle(provider.enabled, sc.accent)
        self._toggle.toggled_sig.connect(lambda *_: self._on_toggle())
        lay.addWidget(self._toggle)
        self._menu_btn = IconButton("ellipsis", 15, sc.secondary_text)
        self._menu_btn.clicked.connect(self._show_menu)
        lay.addWidget(self._menu_btn)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            pos = ev.position().toPoint()
            if self._toggle.geometry().contains(pos) or                     self._menu_btn.geometry().contains(pos):
                return
            if not self._is_selected:
                self._on_select()
        super().mousePressEvent(ev)

    def _show_menu(self):
        sc = self._theme.semantic_colors
        menu = QMenu(self)
        menu.setStyleSheet(_menu_style(sc))
        a1 = menu.addAction("设为默认")
        a1.triggered.connect(lambda: self._on_select())
        a2 = menu.addAction("编辑")
        a2.triggered.connect(lambda: self._on_edit())
        menu.addSeparator()
        _add_red_action(menu, "删除", self._on_delete, sc.selection)
        menu.exec(self._menu_btn.mapToGlobal(QPoint(0, self._menu_btn.height())))


class SearchSettingsView(_FormPage):
    def __init__(self, theme: RelayTheme, search_manager, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._search_manager = search_manager
        search_manager.providers_changed.connect(self.refresh_theme)
        search_manager.selected_provider_changed.connect(self.refresh_theme)
        self.build()

    def build(self):
        sc = self._theme.semantic_colors
        add_btn = _add_button(self._theme)
        add_btn.clicked.connect(self._open_add)
        card, lay, _ = self.add_section("已配置搜索引擎", add_btn)
        providers = self._search_manager.providers
        if not providers:
            empty = EmptyStateView("暂无搜索引擎", "magnifyingglass",
                                   "添加搜索提供商以启用联网搜索")
            empty.setMinimumHeight(200)
            _style_empty_state(empty, sc)
            lay.addWidget(empty)
        else:
            for i, provider in enumerate(providers):
                if i > 0:
                    lay.addWidget(_h_line(sc))
                is_selected = self._search_manager.selected_provider_id == provider.id
                lay.addWidget(SearchProviderSettingsRow(
                    provider, is_selected, self._theme,
                    on_select=lambda p=provider: self._search_manager.select_provider(p.id),
                    on_edit=self._open_edit,
                    on_delete=lambda p=provider: self._search_manager.remove_provider(p.id),
                    on_toggle=lambda p=provider: self._toggle_enabled(p)))

        card, lay, _ = self.add_section("当前默认引擎")
        self._build_default_section(lay)
        self.add_stretch()

    def _build_default_section(self, lay):
        sc = self._theme.semantic_colors
        p = self._search_manager.selected_provider
        if p is None:
            lay.addWidget(_label("请先添加并选择一个搜索引擎", "body", color=sc.secondary_text))
            return
        t = p.providerType
        texts = QWidget()
        texts.setStyleSheet("background: transparent;")
        tv = QVBoxLayout(texts)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(2)
        tv.addWidget(_label(p.name, "body", "semibold", color=sc.primary_text))
        tv.addWidget(_label(f"{t.display_name()} · 最多 {p.defaultOptions.maxResults} 条",
                            "caption", color=sc.secondary_text))
        lay.addWidget(_hbox(IconWidget(t.icon_name(), 17, swift_color(t.color_name())),
                            texts, "stretch"))

    def _open_add(self):
        from .search_config import AddSearchProviderView
        dlg = AddSearchProviderView(self._search_manager, self._theme, self)
        dlg.exec()

    def _open_edit(self, provider):
        from .search_config import EditSearchProviderView
        dlg = EditSearchProviderView(self._search_manager, provider, self._theme, self)
        dlg.exec()

    def _toggle_enabled(self, p: SearchProviderConfig):
        self._search_manager.update_provider(SearchProviderConfig(
            id=p.id, name=p.name, providerType=p.providerType, baseURL=p.baseURL,
            apiKey=p.apiKey, authType=p.authType, customHeaders=p.customHeaders,
            enabled=not p.enabled, defaultOptions=p.defaultOptions))


# ---------------------------------------------------------------------------
# Tab 记忆（原版 MemorySettingsView；D-30 确认框实现为一个）
# ---------------------------------------------------------------------------
class MemorySettingsView(_FormPage):
    def __init__(self, theme: RelayTheme, memory_store, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._memory_store = memory_store
        memory_store.memories_changed.connect(self.refresh_theme)
        memory_store.conversations_changed.connect(self.refresh_theme)
        memory_store.is_enabled_changed.connect(self.refresh_theme)
        memory_store.is_paused_changed.connect(self.refresh_theme)
        self.build()

    def build(self):
        sc = self._theme.semantic_colors

        card, lay, _ = self.add_section("记忆开关")
        self._enabled_toggle = Toggle(self._memory_store.is_enabled, sc.accent)
        self._enabled_toggle.toggled_sig.connect(self._on_enabled)
        lay.addWidget(_hbox(_label("启用长期记忆", "body", color=sc.primary_text),
                            "stretch", self._enabled_toggle))
        self._paused_toggle = Toggle(self._memory_store.is_paused, sc.accent)
        self._paused_toggle.toggled_sig.connect(self._on_paused)
        self._paused_toggle.setToolTip("暂停后不再记录新的长期记忆，但当前对话仍可正常进行")
        lay.addWidget(_hbox(_label("暂停记忆记录", "body", color=sc.primary_text),
                            "stretch", self._paused_toggle))

        card, lay, _ = self.add_section("统计信息")
        lay.addWidget(_kv_row("长期记忆条目", str(len(self._memory_store.memories)), sc))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_kv_row("历史对话数量",
                              str(len(self._memory_store.conversations)), sc))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_kv_row("存储大小",
                              format_bytes(self._memory_store.estimated_storage_size), sc))

        card, lay, _ = self.add_section("管理操作")
        lay.addWidget(_form_button("查看记忆列表", sc, self._show_memory_list))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_form_button("导出记忆数据", sc, self._export_memory))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_form_button("导入记忆数据", sc, self._import_memory))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_form_button("清空全部记忆", sc, self._confirm_clear_memories,
                                   destructive=True))

        card, lay, _ = self.add_section("说明")
        lay.addWidget(_label("记忆独立于模型：更换模型、Provider、本地/云端切换，记忆始终保留。",
                             "caption", color=sc.secondary_text, wrap=True))
        lay.addWidget(_label("关闭记忆后：不使用全局长期记忆、不注入跨对话记忆，但当前对话仍正常工作。",
                             "caption", color=sc.secondary_text, wrap=True))

        self.add_stretch()

    def _on_enabled(self, v: bool):
        self._memory_store.is_enabled = v

    def _on_paused(self, v: bool):
        self._memory_store.is_paused = v

    def _show_memory_list(self):
        dlg = MemoryListView(self._memory_store, self._theme, self)
        dlg.exec()

    def _export_memory(self):
        data = self._memory_store.export_data()
        if data is None:
            return
        default = f"RelayMemory_{dt.date.today():%Y-%m-%d}.json"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出记忆数据", os.path.join(os.path.expanduser("~"), default),
            "JSON 文件 (*.json)")
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(data)
            except OSError as e:
                print(f"⚠️ 记忆导出失败: {e}")

    def _import_memory(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入记忆数据", "", "JSON 文件 (*.json)")
        if path:
            try:
                with open(path, "rb") as f:
                    self._memory_store.import_data(f.read())
            except OSError as e:
                print(f"⚠️ 记忆导入失败: {e}")

    def _confirm_clear_memories(self):
        if _confirm(self, self._theme, "确认清空全部记忆？",
                    "将删除所有对话历史和长期记忆，此操作不可撤销。", "取消", "清空"):
            self._memory_store.clear_all()


# ---------------------------------------------------------------------------
# Tab 隐私（原版 PrivacyDataView；D-20/D-21）
# ---------------------------------------------------------------------------
def _principle_row(icon: str, title: str, desc: str, sc) -> QWidget:
    texts = QWidget()
    texts.setStyleSheet("background: transparent;")
    tv = QVBoxLayout(texts)
    tv.setContentsMargins(0, 0, 0, 0)
    tv.setSpacing(2)
    tv.addWidget(_label(title, "body", "medium", color=sc.primary_text))
    tv.addWidget(_label(desc, "caption", color=sc.secondary_text))
    return _hbox(_RowIcon(icon, swift_color("blue")), texts, "stretch", spacing=12)


class PrivacyDataView(_FormPage):
    PRINCIPLES = [
        ("cpu", "本地优先", "能本地处理就优先本地处理，不偷偷上传数据"),
        ("folder", "最小权限", "只读取必要文件，只截取必要窗口"),
        ("network", "透明传输", "明确告知哪些数据发送到外部 Provider"),
        ("trash", "用户控制", "可随时清理、导出、删除自己的所有数据"),
    ]

    def __init__(self, theme: RelayTheme, memory_store, provider_manager,
                 search_manager, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._memory_store = memory_store
        self._provider_manager = provider_manager
        self._search_manager = search_manager
        self.build()

    def build(self):
        sc = self._theme.semantic_colors

        card, lay, _ = self.add_section("隐私原则")
        for i, (icon, title, desc) in enumerate(self.PRINCIPLES):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_principle_row(icon, title, desc, sc))

        card, lay, _ = self.add_section("数据导出")
        lay.addWidget(_form_button("导出所有数据 (JSON)", sc, self._export_all))
        lay.addWidget(_h_line(sc))
        lay.addWidget(_form_button("导入数据 (JSON)", sc, self._import_all))

        card, lay, _ = self.add_section("危险操作")
        lay.addWidget(_form_button("清空所有数据", sc, self._confirm_clear_all,
                                   destructive=True))

        card, lay, _ = self.add_section("说明")
        lay.addWidget(_label(
            "Relay 尊重你的设备和数据。你的 API Key 直接调用你指定的 Provider，"
            "不经过任何中转。本地模型完全运行在你的设备上。",
            "caption", color=sc.secondary_text, wrap=True))
        lay.addWidget(_label(
            "记忆属于你和 Relay 数据层，不属于任何模型。模型可以换，记忆不能跟着模型一起消失。",
            "caption", color=sc.secondary_text, wrap=True))

        self.add_stretch()

    def _export_all(self):
        """D-20: 记忆 + Provider 配置 + 搜索配置三块合成 JSON。"""
        raw = self._memory_store.export_data()
        mem_data = {}
        if raw is not None:
            try:
                mem_data = json.loads(raw.decode("utf-8"))
            except ValueError:
                mem_data = {}
        all_data = {
            **mem_data,
            "providers": [p.to_swift_dict() for p in self._provider_manager.providers],
            "searchProviders": [s.to_swift_dict() for s in self._search_manager.providers],
        }
        default = f"RelayAllData_{dt.date.today():%Y-%m-%d}.json"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出所有数据", os.path.join(os.path.expanduser("~"), default),
            "JSON 文件 (*.json)")
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(swift_dumps(all_data))
            except OSError as e:
                print(f"⚠️ 数据导出失败: {e}")

    def _import_all(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入数据", "", "JSON 文件 (*.json)")
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
            d = json.loads(raw.decode("utf-8"))
            if "conversations" in d or "memories" in d:
                self._memory_store.import_data(raw)
        except (OSError, ValueError) as e:
            print(f"⚠️ 数据导入失败: {e}")

    def _confirm_clear_all(self):
        """D-21: 记忆 + Provider 配置 + 搜索配置。"""
        if _confirm(self, self._theme, "确认清空所有数据？",
                    "将删除所有对话历史、长期记忆、Provider 配置和搜索配置，此操作不可撤销。",
                    "取消", "清空"):
            self._memory_store.clear_all()
            for p in list(self._provider_manager.providers):
                self._provider_manager.remove_provider(p.id)
            for s in list(self._search_manager.providers):
                self._search_manager.remove_provider(s.id)


# ---------------------------------------------------------------------------
# Tab 关于（原版 AboutView）
# ---------------------------------------------------------------------------
class AboutView(_FormPage):
    IDEALS = [
        ("lightbulb", "用户给意图，不给步骤", "你说目标，Relay 负责寻路并完成"),
        ("graduationcap", "零学习成本", "像普通 Mac App 一样简单，无需懂 Agent、API、Token"),
        ("repeat", "Observe → Plan → Act → Verify → Recover", "失败不等于任务失败，自动重试换路"),
        ("lock", "用户拥有最终控制权", "高风险操作需确认，模型/Provider/记忆全由用户决定"),
        ("arrow.triangle.2.circlepath", "模型自由",
         "OpenAI/Google/本地/自建/任意兼容后端，不做模型警察"),
        ("nosign", "不卖模型、不做代理、不做中转",
         "你的 Key 直连你的 Provider，纯客户端 + Agent Runtime"),
    ]
    STACK = [
        ("swift", "Swift / SwiftUI", "原生 macOS 开发"),
        ("cpu", "ScreenCaptureKit + Accessibility + CGEvent", "屏幕观察与操作自动化"),
        ("cylinder", "SwiftData / JSON", "本地持久化存储"),
        ("network", "URLSession + async/await", "现代并发网络层"),
    ]

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(theme, parent)
        self.build()

    def build(self):
        sc = self._theme.semantic_colors

        card, lay, _ = self.add_section(None)
        hero = QWidget()
        hero.setStyleSheet("background: transparent;")
        hv = QVBoxLayout(hero)
        hv.setContentsMargins(0, 8, 0, 8)
        hv.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(gradient_pixmap("arrow.uturn.forward", 64,
                                       QColor("#007AFF"), QColor("#AF52DE")))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hv.addWidget(logo)
        title = QLabel("Relay")
        title.setFont(font("title", "bold"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"color: {sc.primary_text.name()}; background: transparent;")
        hv.addWidget(title)
        version = QLabel("版本 0.1.0 (Alpha)")
        version.setFont(font("body"))
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet(f"color: {sc.secondary_text.name()}; background: transparent;")
        hv.addWidget(version)
        tagline = QLabel("一个原生 macOS、开源、模型自由、面向普通用户的 AI Computer Agent。")
        tagline.setFont(font("body"))
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline.setStyleSheet(f"color: {sc.primary_text.name()}; background: transparent;")
        tagline.setWordWrap(True)
        hv.addWidget(tagline)
        lay.addWidget(hero)

        card, lay, _ = self.add_section("核心理念")
        for i, (icon, t, d) in enumerate(self.IDEALS):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_principle_row(icon, t, d, sc))

        card, lay, _ = self.add_section("技术栈")
        for i, (icon, t, d) in enumerate(self.STACK):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_principle_row(icon, t, d, sc))

        card, lay, _ = self.add_section("开源协议")
        link = QPushButton("GitHub 仓库")
        link.setFont(font("body"))
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.setStyleSheet(
            f"QPushButton {{ color: {sc.accent.name()}; background: transparent;"
            f" border: none; text-align: left; padding: 2px 8px; }}"
            f"QPushButton:hover {{ color: {sc.primary_text.name()}; }}")
        link.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/python368/Relay")))
        lay.addWidget(link)
        lay.addWidget(_label("GPL-3.0-only License", "body", color=sc.secondary_text))

        self.add_stretch()


# ---------------------------------------------------------------------------
# 记忆管理（原版 MemoryListView）
# ---------------------------------------------------------------------------
class _MemoryRow(QWidget):
    def __init__(self, memory, sc, on_delete, on_open, parent=None):
        super().__init__(parent)
        self._memory = memory
        self._on_delete = on_delete
        self._on_open = on_open
        self.setStyleSheet("background: transparent;")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(8)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        cv = QVBoxLayout(content)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(4)
        cat = _pill(memory.category.value, sc.primary_text, with_alpha(sc.accent, 0.2),
                    style="caption", radius=4, pad_v=2, pad_h=6)
        cv.addWidget(_hbox(cat, "stretch",
                           _label(format_relative(memory.createdAt), "caption",
                                  color=sc.secondary_text)))
        fm = QFontMetrics(font("body"))
        text = _elide_to_lines(memory.content, fm, 470, 2)
        cv.addWidget(_label(text, "body", color=sc.primary_text, wrap=True))
        third = [_label(f"重要性: {int(memory.importance * 100)}%", "caption",
                        color=sc.secondary_text)]
        if memory.tags:
            third.append(_label(", ".join(memory.tags), "caption",
                                color=sc.secondary_text))
        cv.addWidget(_hbox(*third, spacing=8))
        lay.addWidget(content, 1)

        self._del_btn = IconButton("trash", 15, swift_color("red"))
        self._del_btn.clicked.connect(lambda: self._on_delete(self._memory))
        lay.addWidget(self._del_btn)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            if self._del_btn.geometry().contains(ev.position().toPoint()):
                return
            self._on_open(self._memory)
        super().mousePressEvent(ev)


class _ConversationRow(QWidget):
    def __init__(self, conv, sc, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(4)
        title = QLabel(conv.title)
        title.setFont(font("body"))
        title.setStyleSheet(f"color: {sc.primary_text.name()}; background: transparent;")
        fm = QFontMetrics(font("body"))
        title.setText(fm.elidedText(conv.title, Qt.TextElideMode.ElideRight, 430))
        lay.addWidget(_hbox(title, "stretch",
                            _label(format_relative(conv.updatedAt), "caption",
                                   color=sc.secondary_text)))
        lay.addWidget(_label(f"{len(conv.messages)} 条消息", "caption",
                             color=sc.secondary_text))


class MemoryListView(QDialog):
    def __init__(self, memory_store, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._memory_store = memory_store
        self._theme = theme
        self.setObjectName("memoryListView")
        self.setWindowTitle("记忆管理")
        self.setFixedSize(600, 500)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 12)
        root.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addStretch(1)
        self._done_btn = QPushButton("完成")
        self._done_btn.setFont(font("body", "medium"))
        self._done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._done_btn.setFlat(True)
        self._done_btn.clicked.connect(self.accept)
        top.addWidget(self._done_btn)
        root.addLayout(top)

        self._body = _FormPage(theme, self)
        root.addWidget(self._body, 1)

        memory_store.memories_changed.connect(self._rebuild)
        memory_store.conversations_changed.connect(self._rebuild)
        theme.changed.connect(self._on_refresh)
        self._on_refresh()

    def _on_refresh(self):
        sc = self._theme.semantic_colors
        self.setStyleSheet(f"#memoryListView {{ background: {sc.background.name()}; }}")
        self._done_btn.setStyleSheet(
            f"QPushButton {{ color: {sc.accent.name()}; background: transparent;"
            f" border: none; padding: 2px 6px; }}"
            f"QPushButton:hover {{ color: {sc.primary_text.name()}; }}")
        self._rebuild()

    def _rebuild(self):
        self._body.clear()
        sc = self._theme.semantic_colors

        card, lay, _ = self._body.add_section(
            f"长期记忆 ({len(self._memory_store.memories)})")
        memories = sorted(self._memory_store.memories,
                          key=lambda m: m.createdAt, reverse=True)
        if not memories:
            lay.addWidget(_label("暂无长期记忆", "body", color=sc.secondary_text))
        for i, memory in enumerate(memories):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_MemoryRow(memory, sc, on_delete=self._confirm_delete,
                                     on_open=self._open_detail))

        card, lay, _ = self._body.add_section(
            f"历史对话 ({len(self._memory_store.conversations)})")
        conversations = sorted(self._memory_store.conversations,
                               key=lambda c: c.updatedAt, reverse=True)
        if not conversations:
            lay.addWidget(_label("暂无历史对话", "body", color=sc.secondary_text))
        for i, conv in enumerate(conversations):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_ConversationRow(conv, sc))

        self._body.add_stretch()

    def _confirm_delete(self, memory):
        if _confirm(self, self._theme, "删除这条记忆？",
                    f"确定要删除这条记忆吗？\n\n{memory.content[:100]}...", "取消", "删除"):
            self._memory_store.delete_memory(memory.id)

    def _open_detail(self, memory):
        dlg = MemoryDetailView(memory, self._memory_store, self._theme, self)
        dlg.exec()


# ---------------------------------------------------------------------------
# 记忆详情（原版 MemoryDetailView）
# ---------------------------------------------------------------------------
class MemoryDetailView(QDialog):
    def __init__(self, memory, memory_store, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._memory = memory
        self._memory_store = memory_store
        self._theme = theme
        self.setObjectName("memoryDetailView")
        self.setWindowTitle("记忆详情")
        self.setFixedSize(400, 480)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 12)
        root.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addStretch(1)
        self._close_btn = QPushButton("关闭")
        self._close_btn.setFont(font("body", "medium"))
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setFlat(True)
        self._close_btn.clicked.connect(self.accept)
        top.addWidget(self._close_btn)
        root.addLayout(top)

        self._body = _FormPage(theme, self)
        root.addWidget(self._body, 1)

        theme.changed.connect(self._on_refresh)
        self._on_refresh()

    def _on_refresh(self):
        sc = self._theme.semantic_colors
        self.setStyleSheet(f"#memoryDetailView {{ background: {sc.background.name()}; }}")
        self._close_btn.setStyleSheet(
            f"QPushButton {{ color: {sc.accent.name()}; background: transparent;"
            f" border: none; padding: 2px 6px; }}"
            f"QPushButton:hover {{ color: {sc.primary_text.name()}; }}")
        self._rebuild()

    def _rebuild(self):
        self._body.clear()
        sc = self._theme.semantic_colors

        card, lay, _ = self._body.add_section("内容")
        lay.addWidget(_label(self._memory.content, "body", color=sc.primary_text,
                             wrap=True, selectable=True))

        card, lay, _ = self._body.add_section("元数据")
        rows = [
            ("分类", self._memory.category.value),
            ("重要性", f"{int(self._memory.importance * 100)}%"),
            ("创建时间", _local_time_text(self._memory.createdAt)),
            ("更新时间", _local_time_text(self._memory.updatedAt)),
        ]
        if self._memory.tags:
            rows.append(("标签", ", ".join(self._memory.tags)))
        if self._memory.sourceConversationID is not None:
            rows.append(("来源对话",
                         str(self._memory.sourceConversationID).upper()[:8] + "..."))
        for i, (k, v) in enumerate(rows):
            if i > 0:
                lay.addWidget(_h_line(sc))
            lay.addWidget(_kv_row(k, v, sc))

        card, lay, _ = self._body.add_section(None)
        lay.addWidget(_form_button("删除", sc, self._delete, destructive=True))

        self._body.add_stretch()

    def _delete(self):
        self._memory_store.delete_memory(self._memory.id)
        self.accept()
