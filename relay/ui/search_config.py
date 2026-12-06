# -*- coding: utf-8 -*-
"""搜索引擎配置视图 —— 1:1 移植自原版 RelaySearchConfigView.swift。

原版文件: reference/Jarvis-Swift/Sources/JarvisSwift/Search/RelaySearchConfigView.swift
包含: RelaySearchConfigView / SearchProviderRow / AddSearchProviderView / EditSearchProviderView
      + SearchProviderType 的 icon/color/displayName（models.SearchProviderType 已内置）

D-16 裁决: SearchProviderRow 按 SearchProviderSettingsRow 的完整实现
    （开关 -> 启用/禁用、菜单 -> 设为默认/编辑/删除、点击 -> 选中）。
表单共用辅助复用 provider_config.py（_ThemedDialog/_FormCard/_FormRow/_HLine 等）。
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QToolButton,
                               QVBoxLayout, QWidget)

from ..models import AuthType, SearchOptions, SearchProviderConfig, SearchProviderType
from ..theme import RelayTheme
from .provider_config import (_AUTH_TYPES, _FormCard, _FormRow, _HLine, _ThemedDialog,
                              _headers_text, _meta_label, make_headers_editor,
                              make_icon_text_button, make_line_edit, make_scroll_area,
                              make_text_button, make_type_combo, parse_headers,
                              refresh_icon_text_button, refresh_text_button,
                              refresh_type_combo, style_editor, style_line_edit)
from .widgets import (EmptyStateView, IconButton, IconWidget, SegmentedControl, Toggle,
                      font, swift_color, with_alpha)

_SEARCH_TYPES = list(SearchProviderType)  # web/news/images/deep/custom（枚举定义顺序）


# ---------------------------------------------------------------------------
# 自定义 Stepper（原版 Stepper("最大结果数: n", in: 1...50)）
# ---------------------------------------------------------------------------
class _Stepper(QWidget):
    """行内小步进控件: [-] 值 [+]（caption 字体，1..50）。"""

    value_changed = Signal(int)

    def __init__(self, value: int, theme: RelayTheme, parent: QWidget | None = None):
        super().__init__(parent)
        self._value = max(1, min(50, int(value)))
        self._theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self._minus = self._make_btn("−")
        self._value_lbl = QLabel(str(self._value))
        self._value_lbl.setFont(font("caption", "medium"))
        self._value_lbl.setFixedWidth(24)
        self._value_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._plus = self._make_btn("+")
        lay.addWidget(self._minus)
        lay.addWidget(self._value_lbl)
        lay.addWidget(self._plus)
        self._minus.clicked.connect(lambda: self._step(-1))
        self._plus.clicked.connect(lambda: self._step(1))
        self._refresh_style()
        self._update_buttons()

    def _make_btn(self, text: str) -> QToolButton:
        b = QToolButton()
        b.setText(text)
        b.setFont(font("caption", "medium"))
        b.setFixedSize(24, 24)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setAutoRaise(True)
        return b

    def value(self) -> int:
        return self._value

    def _step(self, d: int):
        v = max(1, min(50, self._value + d))
        if v == self._value:
            return
        self._value = v
        self._value_lbl.setText(str(v))
        self._update_buttons()
        self.value_changed.emit(v)

    def _update_buttons(self):
        self._minus.setEnabled(self._value > 1)
        self._plus.setEnabled(self._value < 50)

    def _refresh_style(self):
        sc = self._theme.semantic_colors
        self.setStyleSheet(
            f"QToolButton {{ color: {sc.primary_text.name(QColor.NameFormat.HexRgb)};"
            f" background: {sc.surface.name(QColor.NameFormat.HexRgb)};"
            f" border: 1px solid {sc.divider.name(QColor.NameFormat.HexRgb)};"
            f" border-radius: 12px; }}"
            f"QToolButton:disabled {{ color: {sc.tertiary_text.name(QColor.NameFormat.HexRgb)};"
            f" background: transparent; border-color: transparent; }}")
        self._value_lbl.setStyleSheet(
            f"color: {sc.primary_text.name(QColor.NameFormat.HexRgb)}; background: transparent;")

    def refresh_theme(self):
        self._refresh_style()


# ---------------------------------------------------------------------------
# 列表行（原版 SearchProviderRow，D-16: 功能完整版）
# ---------------------------------------------------------------------------
class _SearchProviderRow(QWidget):
    """搜索行: 32px 图标 / 名称+选中绿勾 / 类型标签 / Toggle / 菜单。"""

    def __init__(self, provider: SearchProviderConfig, is_selected: bool,
                 theme: RelayTheme, on_select, on_edit, on_delete, on_toggle,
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
        self.setFixedHeight(48)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 8, 4)
        lay.setSpacing(12)

        # 左: 32px 图标（swift_color(type.color_name())）
        icon = IconWidget(provider.providerType.icon_name(), 20,
                          swift_color(provider.providerType.color_name()))
        icon.setFixedSize(32, 32)
        lay.addWidget(icon)

        # 中: 名称行 + 类型标签行
        mid = QVBoxLayout()
        mid.setSpacing(2)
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
        name_row.addStretch(1)
        mid.addLayout(name_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        meta_row.addWidget(_meta_label(provider.providerType.display_name(), "tag", sc))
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
# 主视图（原版 RelaySearchConfigView）
# ---------------------------------------------------------------------------
class RelaySearchConfigView(_ThemedDialog):
    """搜索引擎配置弹窗: 500x500；顶部右对齐「完成」+「添加」；列表/空状态。"""

    def __init__(self, search_manager, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = search_manager
        self.setWindowTitle("搜索引擎")
        self.setFixedSize(500, 500)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)

        header = QHBoxLayout()
        header.addStretch(1)
        self._done_btn = make_text_button("完成", theme)
        self._done_btn.clicked.connect(self.accept)
        self._add_btn = make_icon_text_button("添加", "plus", theme)
        self._add_btn.clicked.connect(self._show_add)
        header.addWidget(self._done_btn)
        header.addWidget(self._add_btn)
        outer.addLayout(header)

        self._content = QWidget()
        self._content.setStyleSheet("background: transparent;")
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(4)
        outer.addWidget(self._content, 1)

        search_manager.providers_changed.connect(self._rebuild)
        search_manager.selected_provider_changed.connect(self._rebuild)
        theme.changed.connect(self.refresh_theme)

        self._rebuild()

    # -- 原版 sheet 入口 --
    def _show_add(self):
        AddSearchProviderView(self._manager, self._theme, self).exec()

    def _edit_provider(self, provider: SearchProviderConfig):
        EditSearchProviderView(self._manager, provider, self._theme, self).exec()

    # -- 原版 onToggle: enabled 翻转 -> updateProvider --
    def _toggle_provider(self, provider: SearchProviderConfig):
        self._manager.update_provider(SearchProviderConfig(
            id=provider.id, name=provider.name, providerType=provider.providerType,
            baseURL=provider.baseURL, apiKey=provider.apiKey, authType=provider.authType,
            customHeaders=provider.customHeaders, enabled=not provider.enabled,
            defaultOptions=provider.defaultOptions))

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
            self._empty = EmptyStateView("暂无搜索引擎", "magnifyingglass",
                                         "添加搜索提供商以启用联网搜索")
            self._apply_empty_colors()
            self._content_layout.addWidget(self._empty, 1)
            return
        scroll, rows = make_scroll_area(self._theme)
        for i, p in enumerate(providers):
            if i > 0:
                rows.addWidget(_HLine(sc.divider))
            row = _SearchProviderRow(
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
# 添加（原版 AddSearchProviderView）
# ---------------------------------------------------------------------------
class AddSearchProviderView(_ThemedDialog):
    """添加搜索引擎: 450x600；基本信息 / 搜索选项 / 认证 / 添加按钮。"""

    def __init__(self, search_manager, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = search_manager
        self.setWindowTitle("添加搜索引擎")
        self.setFixedSize(450, 600)
        self.setModal(True)

        self._cards: list = []
        self._row_labels: list = []
        self._line_edits: list = []
        self._editors: list = []
        self._toggles: list = []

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
        self._line_edits.append(self._name_edit)
        row = _FormRow("名称", theme, self._name_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._type_combo = make_type_combo(_SEARCH_TYPES, theme)
        row = _FormRow("搜索类型", theme, self._type_combo)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._base_edit = make_line_edit(theme)
        self._line_edits.append(self._base_edit)
        row = _FormRow("Base URL", theme, self._base_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)
        form.addWidget(card)

        # Section 搜索选项
        card = _FormCard("搜索选项", theme)
        self._cards.append(card)

        self._stepper = _Stepper(10, theme)
        self._stepper_row = _FormRow(f"最大结果数: {self._stepper.value()}", theme,
                                     self._stepper, label_width=130, right_aligned=True)
        self._stepper.value_changed.connect(
            lambda v: self._stepper_row.set_label(f"最大结果数: {v}"))
        self._row_labels.append(self._stepper_row.label_widget)
        card.add_widget(self._stepper_row)

        self._lang_edit = make_line_edit(theme)
        self._line_edits.append(self._lang_edit)
        row = _FormRow("语言代码 (如: zh-CN)", theme, self._lang_edit, label_width=150)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._region_edit = make_line_edit(theme)
        self._line_edits.append(self._region_edit)
        row = _FormRow("地区代码 (如: CN)", theme, self._region_edit, label_width=150)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._safe_toggle = Toggle(True, theme.effective_accent_color)  # 默认开
        self._toggles.append(self._safe_toggle)
        row = _FormRow("安全搜索", theme, self._safe_toggle, right_aligned=True)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)
        form.addWidget(card)

        # Section 认证（同 Provider）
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
        self._update_add_enabled()

        theme.changed.connect(self.refresh_theme)

    def _on_auth_changed(self, i: int):
        self._api_row.setVisible(_AUTH_TYPES[i] != AuthType.none)

    def _on_headers_toggled(self, on: bool):
        self._headers_edit.setVisible(on)

    # 原版: name.isEmpty || baseURL.isEmpty
    def _update_add_enabled(self):
        self._add_btn.setEnabled(self._name_edit.text() != ""
                                 and self._base_edit.text() != "")

    def _on_add(self):
        api = self._api_edit.text()
        language = self._lang_edit.text()
        region = self._region_edit.text()
        config = SearchProviderConfig(
            name=self._name_edit.text(),
            providerType=self._type_combo._types[self._type_combo.currentIndex()],
            baseURL=self._base_edit.text(),
            apiKey=api if api != "" else None,
            authType=_AUTH_TYPES[self._auth_seg.selected()],
            customHeaders=parse_headers(self._headers_edit.toPlainText())
            if self._headers_toggle.is_checked() else None,
            enabled=True,
            defaultOptions=SearchOptions(
                maxResults=self._stepper.value(),
                language=language if language != "" else None,
                region=region if region != "" else None,
                safeSearch=self._safe_toggle.is_checked()),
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
        self._stepper.refresh_theme()
        refresh_type_combo(self._type_combo, self._theme)
        self._auth_seg.update()


# ---------------------------------------------------------------------------
# 编辑（原版 EditSearchProviderView）
# ---------------------------------------------------------------------------
class EditSearchProviderView(_ThemedDialog):
    """编辑搜索引擎: 450x600；类型只读；API Key 留空保持不变；启用/保存/删除。"""

    def __init__(self, search_manager, provider: SearchProviderConfig, theme: RelayTheme,
                 parent: QWidget | None = None):
        super().__init__(theme, parent)
        self._manager = search_manager
        self._provider = provider
        self.setWindowTitle("编辑搜索引擎")
        self.setFixedSize(450, 600)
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
        form.addWidget(card)

        # Section 搜索选项
        card = _FormCard("搜索选项", theme)
        self._cards.append(card)

        self._stepper = _Stepper(provider.defaultOptions.maxResults, theme)
        self._stepper_row = _FormRow(f"最大结果数: {self._stepper.value()}", theme,
                                     self._stepper, label_width=130, right_aligned=True)
        self._stepper.value_changed.connect(
            lambda v: self._stepper_row.set_label(f"最大结果数: {v}"))
        self._row_labels.append(self._stepper_row.label_widget)
        card.add_widget(self._stepper_row)

        # 语言/地区: 无 placeholder（原版 Edit 视图）
        self._lang_edit = make_line_edit(theme)
        self._lang_edit.setText(provider.defaultOptions.language or "")
        self._line_edits.append(self._lang_edit)
        row = _FormRow("语言代码", theme, self._lang_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._region_edit = make_line_edit(theme)
        self._region_edit.setText(provider.defaultOptions.region or "")
        self._line_edits.append(self._region_edit)
        row = _FormRow("地区代码", theme, self._region_edit)
        self._row_labels.append(row.label_widget)
        card.add_widget(row)

        self._safe_toggle = Toggle(provider.defaultOptions.safeSearch,
                                   theme.effective_accent_color)
        self._toggles.append(self._safe_toggle)
        row = _FormRow("安全搜索", theme, self._safe_toggle, right_aligned=True)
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
        language = self._lang_edit.text()
        region = self._region_edit.text()
        updated = SearchProviderConfig(
            id=self._provider.id,
            name=self._name_edit.text(),
            providerType=self._provider.providerType,
            baseURL=self._base_edit.text(),
            apiKey=api if api != "" else self._provider.apiKey,
            authType=_AUTH_TYPES[self._auth_seg.selected()],
            customHeaders=parse_headers(self._headers_edit.toPlainText())
            if self._headers_toggle.is_checked() else None,
            enabled=self._enabled_toggle.is_checked(),
            defaultOptions=SearchOptions(
                maxResults=self._stepper.value(),
                language=language if language != "" else None,
                region=region if region != "" else None,
                safeSearch=self._safe_toggle.is_checked()),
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
        self._stepper.refresh_theme()
        self._auth_seg.update()
