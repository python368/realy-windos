# -*- coding: utf-8 -*-
"""模型提供商配置视图 —— 1:1 移植自原版 RelayProviderConfigView.swift。

原版文件: reference/Jarvis-Swift/Sources/JarvisSwift/Providers/RelayProviderConfigView.swift
包含: RelayProviderConfigView / ProviderRow / AddProviderView / EditProviderView
      + parseHeaders 解析 + ProviderType 的 icon/color/displayName/isLocal（models.ProviderType 已内置）

本文件同时提供表单共用辅助（search_config.py 复用）:
    _ThemedDialog / _FormCard / _FormRow / _HLine / _StatusCapsule / parse_headers /
    make_line_edit / make_headers_editor / make_text_button / make_icon_text_button /
    make_type_combo / make_scroll_area / _meta_label / _headers_text
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMenu, QPlainTextEdit, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..icons import icon_pixmap
from ..models import AuthType, ProviderConfig, ProviderType
from ..theme import RelayTheme
from .widgets import (EmptyStateView, IconButton, IconLabel, IconWidget, RoundCard,
                      SegmentedControl, Toggle, font, swift_color, with_alpha)

_AUTH_TYPES = list(AuthType)          # bearer / apiKey / custom / none（枚举定义顺序）
_PROVIDER_TYPES = list(ProviderType)  # 13 项（枚举定义顺序）


# ---------------------------------------------------------------------------
# 共用辅助（原版 parseHeaders 与表单骨架）
# ---------------------------------------------------------------------------
def parse_headers(text: str) -> dict:
    """原版 parseHeaders: 按行 split(":", 1)，两侧 strip，合法行入 dict。

    与原版 Swift 一致: 先按 ":" 分割（丢弃空段）再 trim，恰好两段才入 dict。
    """
    # 与原版 Swift 逐行一致: split(":", 1) -> 两侧 trim -> 恰好两段才入 dict
    # （原版不丢弃空段: "a:" -> {"a": ""}，照搬）
    result: dict = {}
    for line in text.split("\n"):
        parts = [p.strip() for p in line.split(":", 1)]
        if len(parts) == 2:
            result[parts[0]] = parts[1]
    return result


def _headers_text(headers: dict | None) -> str:
    """customHeaders -> "k: v" 每行（Edit 视图初始值，与原版 map+joined 一致）。"""
    if not headers:
        return ""
    return "\n".join(f"{k}: {v}" for k, v in headers.items())


class _ThemedDialog(QDialog):
    """主题背景 QDialog（对应 SwiftUI sheet 背景，theme.changed 时刷新底色）。"""

    def __init__(self, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._theme = theme
        self._bg = QColor(theme.semantic_colors.background)

    def refresh_bg(self):
        self._bg = QColor(self._theme.semantic_colors.background)
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        p.fillRect(self.rect(), self._bg)


class _FormCard(RoundCard):
    """表单 Section 分区卡片: 圆角卡 + Section 头(caption semibold secondaryText 左对齐)。"""

    def __init__(self, title: str | None, theme: RelayTheme,
                 parent: QWidget | None = None):
        sc = theme.semantic_colors
        super().__init__(sc.card, sc.divider, 12, parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(10)
        self.header_label: QLabel | None = None
        if title:
            self.header_label = QLabel(title)
            self.header_label.setFont(font("caption", "semibold"))
            self.header_label.setStyleSheet(
                f"color: {sc.secondary_text.name(QColor.NameFormat.HexRgb)};"
                f" background: transparent;")
            outer.addWidget(self.header_label, 0, Qt.AlignmentFlag.AlignLeft)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        outer.addLayout(self.body)

    def add_widget(self, w: QWidget, stretch: int = 0):
        self.body.addWidget(w, stretch)

    def refresh(self, theme: RelayTheme):
        sc = theme.semantic_colors
        self.set_colors(sc.card, sc.divider)
        if self.header_label is not None:
            self.header_label.setStyleSheet(
                f"color: {sc.secondary_text.name(QColor.NameFormat.HexRgb)};"
                f" background: transparent;")


class _FormRow(QWidget):
    """表单行: 左侧 body 标签 + 右侧控件（right_aligned 时控件靠右）。"""

    def __init__(self, label: str, theme: RelayTheme, field: QWidget | None = None,
                 label_width: int = 110, right_aligned: bool = False,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(8)
        self.label_widget = QLabel(label)
        self.label_widget.setFont(font("body"))
        self.label_widget.setFixedWidth(label_width)
        self.label_widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._lay.addWidget(self.label_widget)
        self.field = field
        if field is not None:
            if right_aligned:
                self._lay.addStretch(1)
                self._lay.addWidget(field, 0)
            else:
                self._lay.addWidget(field, 1)

    def set_label(self, text: str):
        self.label_widget.setText(text)

    def refresh(self, theme: RelayTheme):
        sc = theme.semantic_colors
        self.label_widget.setStyleSheet(
            f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)};"
            f" background: transparent;")


class _HLine(QFrame):
    """行分割线（divider 色，对应 SwiftUI List 行分隔线）。"""

    def __init__(self, color: QColor, parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedHeight(1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), self._color)


class _StatusCapsule(QWidget):
    """橙色胶囊标签（caption2、橙@0.2 底、橙字）——「已禁用」。"""

    def __init__(self, text: str, bg: QColor, fg: QColor,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._bg = QColor(bg)
        self._fg = QColor(fg)
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font("caption2"))
        self.setFixedSize(fm.horizontalAdvance(text) + 12, 16)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        p.fillPath(path, self._bg)
        p.setPen(self._fg)
        p.setFont(font("caption2"))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)


def _line_edit_css(sc) -> str:
    return (f"QLineEdit {{ border: 1px solid {sc.divider.name(QColor.NameFormat.HexRgb)};"
            f" border-radius: 6px; padding: 6px 10px;"
            f" background: {sc.surface.name(QColor.NameFormat.HexRgb)};"
            f" color: {sc.primary_text.name(QColor.NameFormat.HexRgb)}; }}"
            f"QLineEdit:focus {{ border: 1px solid"
            f" {sc.focus_ring.name(QColor.NameFormat.HexRgb)}; }}")


def style_line_edit(edit: QLineEdit, sc):
    edit.setStyleSheet(_line_edit_css(sc))


def make_line_edit(theme: RelayTheme, placeholder: str = "",
                   password: bool = False) -> QLineEdit:
    e = QLineEdit()
    e.setFont(font("body"))
    e.setPlaceholderText(placeholder)
    if password:
        e.setEchoMode(QLineEdit.EchoMode.Password)
    style_line_edit(e, theme.semantic_colors)
    return e


def _editor_css(sc) -> str:
    border = with_alpha(sc.secondary_text, 0.3)
    b = f"rgba({border.red()}, {border.green()}, {border.blue()}, {border.alphaF():.2f})"
    return (f"QPlainTextEdit {{ border: 1px solid {b}; border-radius: 4px;"
            f" background: {sc.surface.name(QColor.NameFormat.HexRgb)};"
            f" color: {sc.primary_text.name(QColor.NameFormat.HexRgb)}; }}")


def style_editor(edit: QPlainTextEdit, sc):
    edit.setStyleSheet(_editor_css(sc))


def make_headers_editor(theme: RelayTheme) -> QPlainTextEdit:
    """自定义请求头编辑器: 高 80、等宽 caption、边框 secondary@0.3 圆角 4。"""
    e = QPlainTextEdit()
    e.setFont(font("caption", mono=True))
    e.setFixedHeight(80)
    style_editor(e, theme.semantic_colors)
    return e


def _button_css(color: QColor, disabled: QColor) -> str:
    hover = with_alpha(color, 0.8)
    return (f"QPushButton {{ color: {color.name(QColor.NameFormat.HexRgb)};"
            f" background: transparent; border: none; padding: 4px 10px; }}"
            f"QPushButton:hover {{ color: {hover.name(QColor.NameFormat.HexRgb)}; }}"
            f"QPushButton:disabled {{ color: {disabled.name(QColor.NameFormat.HexRgb)}; }}")


def make_text_button(text: str, theme: RelayTheme, destructive: bool = False) -> QPushButton:
    """强调色文字按钮（destructive=True 为红色，对应原版 Button role .destructive）。"""
    b = QPushButton(text)
    b.setFont(font("body", "medium"))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setMinimumHeight(30)
    b.setFlat(True)
    refresh_text_button(b, theme, destructive)
    return b


def refresh_text_button(b: QPushButton, theme: RelayTheme, destructive: bool = False):
    sc = theme.semantic_colors
    color = swift_color("red") if destructive else sc.accent
    b.setStyleSheet(_button_css(color, sc.tertiary_text))


def make_icon_text_button(text: str, icon_name: str, theme: RelayTheme) -> QPushButton:
    """图标 + 文字按钮（如「添加」plus）。"""
    b = make_text_button(text, theme)
    b._icon_name = icon_name
    refresh_icon_text_button(b, theme)
    return b


def refresh_icon_text_button(b: QPushButton, theme: RelayTheme):
    sc = theme.semantic_colors
    b.setIcon(QIcon(icon_pixmap(b._icon_name, 13, sc.accent, dpr=2.0)))
    refresh_text_button(b, theme)


def make_type_combo(types: list, theme: RelayTheme) -> QComboBox:
    """提供商类型下拉: 每项 display_name() + icon_name() 图标（字体 body）。

    枚举不存进 QVariant（str 枚举会被 Qt 转成纯字符串丢失类型），
    而是挂在 combo._types 上，按 currentIndex 取用。
    """
    sc = theme.semantic_colors
    combo = QComboBox()
    combo.setFont(font("body"))
    combo._types = list(types)
    for t in combo._types:
        combo.addItem(QIcon(icon_pixmap(t.icon_name(), 14, sc.primary_text, dpr=2.0)),
                      t.display_name())
    return combo


def refresh_type_combo(combo: QComboBox, theme: RelayTheme):
    sc = theme.semantic_colors
    for i, t in enumerate(combo._types):
        combo.setItemIcon(i, QIcon(icon_pixmap(t.icon_name(), 14, sc.primary_text,
                                               dpr=2.0)))


def make_scroll_area(theme: RelayTheme):
    """透明 QScrollArea + QWidgetResizable 内容（表单/列表通用）。"""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
    scroll.viewport().setAutoFillBackground(False)
    content = QWidget()
    content.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(content)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    scroll.setWidget(content)
    return scroll, lay


def _meta_label(text: str, icon_name: str, sc) -> IconLabel:
    """caption 次级色 图标标签（原版 Label(text, systemImage:)）。"""
    lbl = IconLabel(text, icon=icon_name, icon_size=11, color=sc.secondary_text,
                    style="caption")
    lbl.setText(text)  # 触发 _rebuild：图标 + 文本并排
    lbl.setStyleSheet(
        f"color: {sc.secondary_text.name(QColor.NameFormat.HexRgb)}; background: transparent;")
    return lbl


# ---------------------------------------------------------------------------
# 列表行（原版 ProviderRow 完整实现）
# ---------------------------------------------------------------------------
class _ProviderRow(QWidget):
    """提供商列表行: 36px 图标徽章 / 名称+选中绿勾+已禁用胶囊 / 元信息 / Toggle / 菜单。"""

    def __init__(self, provider: ProviderConfig, is_selected: bool, theme: RelayTheme,
                 on_select, on_edit, on_delete, on_toggle,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._provider = provider
        self._is_selected = is_selected
        self._on_select = on_select
        self._on_edit = on_edit
        self._on_delete = on_delete
        self._on_toggle = on_toggle
        sc = theme.semantic_colors
        self._accent = QColor(sc.accent)
        type_color = swift_color(provider.providerType.color_name())
        self.setFixedHeight(56)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 8, 6)
        lay.setSpacing(12)

        # 左: 36px 圆角 8 容器（底色 type.color@0.15，图标同色）
        badge = RoundCard(with_alpha(type_color, 0.15), QColor(0, 0, 0, 0), 8)
        badge.setFixedSize(36, 36)
        badge_lay = QVBoxLayout(badge)
        badge_lay.setContentsMargins(0, 0, 0, 0)
        badge_lay.addWidget(IconWidget(provider.providerType.icon_name(), 17, type_color),
                            0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(badge)

        # 中: 名称行 + 元信息行
        mid = QVBoxLayout()
        mid.setSpacing(3)
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        name_lbl = QLabel(provider.name)
        name_lbl.setFont(font("body", "medium"))
        name_lbl.setStyleSheet(
            f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)}; background: transparent;")
        name_row.addWidget(name_lbl)
        if is_selected:
            name_row.addWidget(IconWidget("checkmark.circle.fill", 11, swift_color("green")),
                               0, Qt.AlignmentFlag.AlignVCenter)
        if not provider.enabled:
            name_row.addWidget(_StatusCapsule("已禁用",
                                              with_alpha(swift_color("orange"), 0.2),
                                              swift_color("orange")),
                               0, Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch(1)
        mid.addLayout(name_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)
        meta_row.addWidget(_meta_label(provider.providerType.display_name(), "tag", sc))
        if provider.defaultModel:
            meta_row.addWidget(_meta_label(provider.defaultModel, "cpu", sc))
        if provider.providerType.is_local:
            meta_row.addWidget(_meta_label("本地", "desktopcomputer", sc))
        meta_row.addStretch(1)
        mid.addLayout(meta_row)
        lay.addLayout(mid, 1)

        # 右: Toggle（翻转 -> update_provider）+ ellipsis 菜单
        self._toggle = Toggle(provider.enabled, theme.effective_accent_color)
        self._toggle.toggled_sig.connect(lambda _v: self._on_toggle())
        lay.addWidget(self._toggle, 0, Qt.AlignmentFlag.AlignVCenter)

        self._menu_btn = IconButton("ellipsis", 16, sc.secondary_text)
        self._menu_btn.clicked.connect(self._show_menu)
        lay.addWidget(self._menu_btn, 0, Qt.AlignmentFlag.AlignVCenter)

    def _show_menu(self):
        # 菜单挂在窗口上（行可能随数据信号被重建删除）
        menu = QMenu(self.window())
        menu.setFont(font("body"))
        a_default = QAction("设为默认", menu)
        a_default.triggered.connect(self._on_select)
        a_edit = QAction("编辑", menu)
        a_edit.triggered.connect(self._on_edit)
        a_delete = QAction("删除", menu)
        a_delete.triggered.connect(self._on_delete)
        a_delete.setProperty("destructive", True)
        menu.addAction(a_default)
        menu.addAction(a_edit)
        menu.addSeparator()
        menu.addAction(a_delete)
        menu.setStyleSheet('QMenu::item[destructive="true"] { color: #FF3B30; }')
        menu.exec(self._menu_btn.mapToGlobal(self._menu_btn.rect().bottomLeft()))

    def mousePressEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(ev)
            return
        pos = ev.position().toPoint()
        # Toggle/菜单按钮自己处理点击（不触发行选中）
        if self._toggle.geometry().contains(pos) or self._menu_btn.geometry().contains(pos):
            super().mousePressEvent(ev)
            return
        if not self._is_selected:
            self._on_select()
        super().mousePressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._is_selected:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
            p.fillPath(path, with_alpha(self._accent, 0.12))


# ---------------------------------------------------------------------------
# 主视图（原版 RelayProviderConfigView）
# ---------------------------------------------------------------------------
class RelayProviderConfigView(_ThemedDialog):
    """模型提供商配置弹窗: 500x500；顶部右对齐「完成」+「添加」；列表/空状态。"""

    def __init__(self, provider_manager, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = provider_manager
        self.setWindowTitle("模型提供商")
        self.setFixedSize(500, 500)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)

        # 顶部: 右对齐 完成 + 添加
        header = QHBoxLayout()
        header.addStretch(1)
        self._done_btn = make_text_button("完成", theme)
        self._done_btn.clicked.connect(self.accept)
        self._add_btn = make_icon_text_button("添加", "plus", theme)
        self._add_btn.clicked.connect(self._show_add)
        header.addWidget(self._done_btn)
        header.addWidget(self._add_btn)
        outer.addLayout(header)

        # 内容区（数据变化时整体重建）
        self._content = QWidget()
        self._content.setStyleSheet("background: transparent;")
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(4)
        outer.addWidget(self._content, 1)

        provider_manager.providers_changed.connect(self._rebuild)
        provider_manager.selected_provider_changed.connect(self._rebuild)
        theme.changed.connect(self.refresh_theme)

        self._rebuild()

    # -- 原版 sheet 入口 --
    def _show_add(self):
        AddProviderView(self._manager, self._theme, self).exec()

    def _edit_provider(self, provider: ProviderConfig):
        EditProviderView(self._manager, provider, self._theme, self).exec()

    # -- 原版 ProviderRow onToggle: enabled 翻转 -> updateProvider --
    def _toggle_provider(self, provider: ProviderConfig):
        self._manager.update_provider(ProviderConfig(
            id=provider.id, name=provider.name, providerType=provider.providerType,
            baseURL=provider.baseURL, apiKey=provider.apiKey, authType=provider.authType,
            customHeaders=provider.customHeaders, enabled=not provider.enabled,
            defaultModel=provider.defaultModel, customModels=provider.customModels))

    def _rebuild(self):
        while self._content_layout.count():
            item = self._content_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        sc = self._theme.semantic_colors
        providers = self._manager.providers
        selected_id = self._manager.selected_provider_id
        if not providers:
            self._empty = EmptyStateView("暂无模型提供商", "cpu",
                                         "添加你的第一个 AI 模型提供商")
            self._apply_empty_colors()
            self._content_layout.addWidget(self._empty, 1)
            return
        scroll, rows = make_scroll_area(self._theme)
        for i, p in enumerate(providers):
            if i > 0:
                rows.addWidget(_HLine(sc.divider))
            row = _ProviderRow(
                p, p.id == selected_id, self._theme,
                on_select=lambda pid=p.id: self._manager.select_provider(pid),
                on_edit=lambda pv=p: self._edit_provider(pv),
                on_delete=lambda pid=p.id: self._manager.remove_provider(pid),
                on_toggle=lambda pv=p: self._toggle_provider(pv))
            rows.addWidget(row)
        rows.addStretch(1)
        self._content_layout.addWidget(scroll)

    def _apply_empty_colors(self):
        sc = self._theme.semantic_colors
        self._empty.set_icon_color(sc.secondary_text)
        lay = self._empty.layout()
        title = lay.itemAt(1).widget()
        desc = lay.itemAt(2).widget()
        title.setStyleSheet(f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)};"
                            f" background: transparent; border: none;")
        desc.setStyleSheet(f"color: {sc.secondary_text.name(QColor.NameFormat.HexRgb)};"
                           f" background: transparent; border: none;")

    def refresh_theme(self):
        self.refresh_bg()
        refresh_text_button(self._done_btn, self._theme)
        refresh_icon_text_button(self._add_btn, self._theme)
        self._rebuild()


# ---------------------------------------------------------------------------
# 添加（原版 AddProviderView）
# ---------------------------------------------------------------------------
class AddProviderView(_ThemedDialog):
    """添加提供商: 450x550；基本信息 / 认证 / 添加按钮。"""

    def __init__(self, provider_manager, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = provider_manager
        self.setWindowTitle("添加提供商")
        self.setFixedSize(450, 550)
        self.setModal(True)

        self._cards: list = []
        self._row_labels: list = []
        self._line_edits: list = []
        self._editors: list = []
        self._toggles: list = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)

        # 顶部左侧: 取消
        top = QHBoxLayout()
        self._cancel_btn = make_text_button("取消", theme)
        self._cancel_btn.clicked.connect(self.accept)
        top.addWidget(self._cancel_btn)
        top.addStretch(1)
        outer.addLayout(top)

        scroll, form = make_scroll_area(theme)
        outer.addWidget(scroll, 1)

        # Section 基本信息
        card = _FormCard("基本信息", theme)
        self._cards.append(card)

        self._name_edit = make_line_edit(theme)
        self._line_edits.append(self._name_edit)
        row = _FormRow("名称", theme, self._name_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._type_combo = make_type_combo(_PROVIDER_TYPES, theme)
        row = _FormRow("提供商类型", theme, self._type_combo)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._base_edit = make_line_edit(theme)
        self._line_edits.append(self._base_edit)
        row = _FormRow("Base URL", theme, self._base_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._model_edit = make_line_edit(theme)
        self._line_edits.append(self._model_edit)
        row = _FormRow("默认模型 (可选)", theme, self._model_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)
        form.addWidget(card)

        # Section 认证
        card = _FormCard("认证", theme)
        self._cards.append(card)

        self._auth_seg = SegmentedControl([t.value for t in _AUTH_TYPES], 0)
        self._auth_seg.setFixedWidth(240)
        self._auth_seg.selection_changed.connect(self._on_auth_changed)
        row = _FormRow("认证方式", theme, self._auth_seg)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._api_edit = make_line_edit(theme, password=True)
        self._line_edits.append(self._api_edit)
        self._api_row = _FormRow("API Key", theme, self._api_edit)
        self._row_labels.append(self._api_row.label_widget)
        card.add_widget(self._api_row)

        self._headers_toggle = Toggle(False, theme.effective_accent_color)
        self._toggles.append(self._headers_toggle)
        self._headers_toggle.toggled_sig.connect(self._on_headers_toggled)
        row = _FormRow("自定义请求头", theme, self._headers_toggle, right_aligned=True)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._headers_edit = make_headers_editor(theme)
        self._editors.append(self._headers_edit)
        self._headers_edit.setVisible(False)
        card.add_widget(self._headers_edit)
        form.addWidget(card)

        # Section: 添加按钮
        card = _FormCard(None, theme)
        self._cards.append(card)
        self._add_btn = make_text_button("添加", theme)
        self._add_btn.clicked.connect(self._on_add)
        card.add_widget(self._add_btn)
        form.addWidget(card)

        form.addStretch(1)

        self._name_edit.textChanged.connect(self._update_add_enabled)
        self._base_edit.textChanged.connect(self._update_add_enabled)
        self._api_edit.textChanged.connect(self._update_add_enabled)
        self._update_add_enabled()

        theme.changed.connect(self.refresh_theme)

    def _on_auth_changed(self, i: int):
        self._api_row.setVisible(_AUTH_TYPES[i] != AuthType.none)
        self._update_add_enabled()

    def _on_headers_toggled(self, on: bool):
        self._headers_edit.setVisible(on)

    # 原版: name.isEmpty || baseURL.isEmpty || (authType != .none && apiKey.isEmpty)
    def _update_add_enabled(self):
        auth = _AUTH_TYPES[self._auth_seg.selected()]
        disabled = (self._name_edit.text() == "" or self._base_edit.text() == ""
                    or (auth != AuthType.none and self._api_edit.text() == ""))
        self._add_btn.setEnabled(not disabled)

    def _on_add(self):
        api = self._api_edit.text()
        model = self._model_edit.text()
        config = ProviderConfig(
            name=self._name_edit.text(),
            providerType=self._type_combo._types[self._type_combo.currentIndex()],
            baseURL=self._base_edit.text(),
            apiKey=api if api != "" else None,
            authType=_AUTH_TYPES[self._auth_seg.selected()],
            customHeaders=parse_headers(self._headers_edit.toPlainText())
            if self._headers_toggle.is_checked() else None,
            enabled=True,
            defaultModel=model if model != "" else None,
        )
        self._manager.add_provider(config)
        self.accept()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self.refresh_bg()
        refresh_text_button(self._cancel_btn, self._theme)
        refresh_text_button(self._add_btn, self._theme)
        for card in self._cards:
            card.refresh(self._theme)
        for lbl in self._row_labels:
            lbl.setStyleSheet(f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)};"
                              f" background: transparent;")
        for e in self._line_edits:
            style_line_edit(e, sc)
        for ed in self._editors:
            style_editor(ed, sc)
        for t in self._toggles:
            t._accent = QColor(sc.accent)
            t.update()
        refresh_type_combo(self._type_combo, self._theme)
        self._auth_seg.update()


# ---------------------------------------------------------------------------
# 编辑（原版 EditProviderView）
# ---------------------------------------------------------------------------
class EditProviderView(_ThemedDialog):
    """编辑提供商: 450x550；类型只读；API Key 留空保持不变；启用/保存/删除。"""

    def __init__(self, provider_manager, provider: ProviderConfig, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = provider_manager
        self._provider = provider
        self.setWindowTitle("编辑提供商")
        self.setFixedSize(450, 550)
        self.setModal(True)

        self._cards: list = []
        self._row_labels: list = []
        self._line_edits: list = []
        self._editors: list = []
        self._toggles: list = []
        self._caption_labels: list = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)

        top = QHBoxLayout()
        self._cancel_btn = make_text_button("取消", theme)
        self._cancel_btn.clicked.connect(self.accept)
        top.addWidget(self._cancel_btn)
        top.addStretch(1)
        outer.addLayout(top)

        scroll, form = make_scroll_area(theme)
        outer.addWidget(scroll, 1)

        # Section 基本信息
        card = _FormCard("基本信息", theme)
        self._cards.append(card)

        self._name_edit = make_line_edit(theme)
        self._name_edit.setText(provider.name)
        self._line_edits.append(self._name_edit)
        row = _FormRow("名称", theme, self._name_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        # 类型: {display_name}（caption secondary，不可改）
        type_lbl = QLabel(f"类型: {provider.providerType.display_name()}")
        type_lbl.setFont(font("caption"))
        self._caption_labels.append(type_lbl)
        card.add_widget(type_lbl)

        self._base_edit = make_line_edit(theme)
        self._base_edit.setText(provider.baseURL)
        self._line_edits.append(self._base_edit)
        row = _FormRow("Base URL", theme, self._base_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._model_edit = make_line_edit(theme)
        self._model_edit.setText(provider.defaultModel or "")
        self._line_edits.append(self._model_edit)
        row = _FormRow("默认模型 (可选)", theme, self._model_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)
        form.addWidget(card)

        # Section 认证（API Key 显示为空，留空保持不变）
        card = _FormCard("认证", theme)
        self._cards.append(card)

        self._auth_seg = SegmentedControl([t.value for t in _AUTH_TYPES],
                                          _AUTH_TYPES.index(provider.authType))
        self._auth_seg.setFixedWidth(240)
        self._auth_seg.selection_changed.connect(self._on_auth_changed)
        row = _FormRow("认证方式", theme, self._auth_seg)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._api_edit = make_line_edit(theme, "API Key (留空保持不变)", password=True)
        self._line_edits.append(self._api_edit)
        self._api_row = _FormRow("API Key", theme, self._api_edit)
        self._row_labels.append(self._api_row.label_widget)
        card.add_widget(self._api_row)

        self._headers_toggle = Toggle(provider.customHeaders is not None,
                                      theme.effective_accent_color)
        self._toggles.append(self._headers_toggle)
        self._headers_toggle.toggled_sig.connect(self._on_headers_toggled)
        row = _FormRow("自定义请求头", theme, self._headers_toggle, right_aligned=True)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._headers_edit = make_headers_editor(theme)
        self._headers_edit.setPlainText(_headers_text(provider.customHeaders))
        self._headers_edit.setVisible(provider.customHeaders is not None)
        self._editors.append(self._headers_edit)
        card.add_widget(self._headers_edit)
        form.addWidget(card)

        # Section: 启用 / 保存 / 删除
        card = _FormCard(None, theme)
        self._cards.append(card)

        self._enabled_toggle = Toggle(provider.enabled, theme.effective_accent_color)
        self._toggles.append(self._enabled_toggle)
        row = _FormRow("启用", theme, self._enabled_toggle, right_aligned=True)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._save_btn = make_text_button("保存", theme)
        self._save_btn.clicked.connect(self._on_save)
        card.add_widget(self._save_btn)

        self._delete_btn = make_text_button("删除", theme, destructive=True)
        self._delete_btn.clicked.connect(self._on_delete)
        card.add_widget(self._delete_btn)
        form.addWidget(card)

        form.addStretch(1)

        self._name_edit.textChanged.connect(self._update_save_enabled)
        self._base_edit.textChanged.connect(self._update_save_enabled)
        self._on_auth_changed(_AUTH_TYPES.index(provider.authType))
        self._update_save_enabled()

        theme.changed.connect(self.refresh_theme)

    def _on_auth_changed(self, i: int):
        self._api_row.setVisible(_AUTH_TYPES[i] != AuthType.none)

    def _on_headers_toggled(self, on: bool):
        self._headers_edit.setVisible(on)

    def _update_save_enabled(self):
        self._save_btn.setEnabled(self._name_edit.text() != ""
                                  and self._base_edit.text() != "")

    def _on_save(self):
        api = self._api_edit.text()
        model = self._model_edit.text()
        updated = ProviderConfig(
            id=self._provider.id,
            name=self._name_edit.text(),
            providerType=self._provider.providerType,
            baseURL=self._base_edit.text(),
            apiKey=api if api != "" else self._provider.apiKey,
            authType=_AUTH_TYPES[self._auth_seg.selected()],
            customHeaders=parse_headers(self._headers_edit.toPlainText())
            if self._headers_toggle.is_checked() else None,
            enabled=self._enabled_toggle.is_checked(),
            defaultModel=model if model != "" else None,
            customModels=self._provider.customModels,
        )
        self._manager.update_provider(updated)
        self.accept()

    def _on_delete(self):
        self._manager.remove_provider(self._provider.id)
        self.accept()

    def refresh_theme(self):
        sc = self._theme.semantic_colors
        self.refresh_bg()
        refresh_text_button(self._cancel_btn, self._theme)
        refresh_text_button(self._save_btn, self._theme)
        refresh_text_button(self._delete_btn, self._theme, destructive=True)
        for card in self._cards:
            card.refresh(self._theme)
        for lbl in self._row_labels:
            lbl.setStyleSheet(f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)};"
                              f" background: transparent;")
        for lbl in self._caption_labels:
            lbl.setStyleSheet(f"color: {sc.secondary_text.name(QColor.NameFormat.HexRgb)};"
                              f" background: transparent;")
        for e in self._line_edits:
            style_line_edit(e, sc)
        for ed in self._editors:
            style_editor(ed, sc)
        for t in self._toggles:
            t._accent = QColor(sc.accent)
            t.update()
        self._auth_seg.update()
