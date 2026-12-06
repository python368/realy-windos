# -*- coding: utf-8 -*-
"""Relay 主题系统 —— 1:1 移植自原版 RelayTheme.swift。

原版文件: reference/Jarvis-Swift/Sources/JarvisSwift/RelayTheme.swift
所有颜色值、默认值、持久化键名均与原版逐字对应。
"""
from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QObject, QSettings, QEasingCurve, Signal, Qt
from PySide6.QtGui import QColor

# ---------------------------------------------------------------------------
# 强调色（原版 RelayAccentColor: 蓝/紫/绿/橙/红/粉/黄/系统/自定义）
# ---------------------------------------------------------------------------
class RelayAccentColor(str, Enum):
    blue = "blue"
    purple = "purple"
    green = "green"
    orange = "orange"
    red = "red"
    pink = "pink"
    yellow = "yellow"
    system = "system"
    custom = "custom"

    # 原版 color: 精确 RGB（iOS/macOS 标准色）
    def color(self) -> QColor:
        return {
            RelayAccentColor.blue: QColor.fromRgbF(0.0, 0.48, 1.0),
            RelayAccentColor.purple: QColor.fromRgbF(0.69, 0.32, 0.87),
            RelayAccentColor.green: QColor.fromRgbF(0.20, 0.78, 0.35),
            RelayAccentColor.orange: QColor.fromRgbF(1.0, 0.58, 0.0),
            RelayAccentColor.red: QColor.fromRgbF(1.0, 0.23, 0.19),
            RelayAccentColor.pink: QColor.fromRgbF(1.0, 0.18, 0.33),
            RelayAccentColor.yellow: QColor.fromRgbF(1.0, 0.8, 0.0),
            RelayAccentColor.system: QColor.fromRgbF(0.0, 0.48, 1.0),  # 由 customColor 决定
            RelayAccentColor.custom: QColor.fromRgbF(0.0, 0.48, 1.0),
        }[self]

    # 原版 label
    def label(self) -> str:
        return {
            RelayAccentColor.blue: "蓝色",
            RelayAccentColor.purple: "紫色",
            RelayAccentColor.green: "绿色",
            RelayAccentColor.orange: "橙色",
            RelayAccentColor.red: "红色",
            RelayAccentColor.pink: "粉色",
            RelayAccentColor.yellow: "黄色",
            RelayAccentColor.system: "跟随系统",
            RelayAccentColor.custom: "自定义",
        }[self]

    @property
    def is_custom(self) -> bool:
        return self == RelayAccentColor.custom


# ---------------------------------------------------------------------------
# 外观模式（原版 RelayAppearance: 跟随系统/浅色/深色）
# ---------------------------------------------------------------------------
class RelayAppearance(str, Enum):
    system = "system"
    light = "light"
    dark = "dark"

    def label(self) -> str:
        return {
            RelayAppearance.system: "跟随系统",
            RelayAppearance.light: "浅色",
            RelayAppearance.dark: "深色",
        }[self]

    # 原版 icon (SF Symbol)，Windows 由 icons 模块绘制
    def icon_name(self) -> str:
        return {
            RelayAppearance.system: "circle.lefthalf.filled",
            RelayAppearance.light: "sun.max",
            RelayAppearance.dark: "moon",
        }[self]


# ---------------------------------------------------------------------------
# 动效偏好（原版 MotionPreference）
# ---------------------------------------------------------------------------
class MotionPreference(str, Enum):
    standard = "standard"
    reduced = "reduced"

    def label(self) -> str:
        return {
            MotionPreference.standard: "标准",
            MotionPreference.reduced: "减少动态效果",
        }[self]

    def icon_name(self) -> str:
        return {
            MotionPreference.standard: "hare",
            MotionPreference.reduced: "tortoise",
        }[self]


def _is_dark_color(c: QColor) -> bool:
    return c.lightness() < 128


def _over(base: QColor, fg: QColor) -> QColor:
    """将带 alpha 的前景合成到不透明背景上（模拟 SwiftUI 半透明合成）。"""
    a = fg.alphaF()
    if a >= 1.0:
        return QColor(fg.red(), fg.green(), fg.blue())
    if a <= 0.0:
        return QColor(base.red(), base.green(), base.blue())
    r = int(base.red() * (1 - a) + fg.red() * a)
    g = int(base.green() * (1 - a) + fg.green() * a)
    b = int(base.blue() * (1 - a) + fg.blue() * a)
    return QColor(r, g, b)


class _C:
    """颜色工具：与 SwiftUI Color.white.opacity(x) 等表达对应。"""
    def __init__(self, r, g, b, a=1.0):
        self._c = QColor.fromRgbF(r, g, b, a)

    def at(self, opacity: float) -> QColor:
        c = QColor(self._c)
        c.setAlphaF(opacity)
        return c

    def solid(self) -> QColor:
        c = QColor(self._c)
        c.setAlphaF(1.0)
        return c


# ---------------------------------------------------------------------------
# 语义化颜色系统（原版 SemanticColors）
# ---------------------------------------------------------------------------
class SemanticColors:
    """原版 SemanticColors：以强调色 + 外观 + 透明度选项驱动全部语义颜色。"""

    def __init__(self, accent: QColor, appearance: RelayAppearance,
                 reduce_transparency: bool, effective_dark: bool):
        self.accent = QColor(accent)
        self.appearance = appearance
        self.reduce_transparency = reduce_transparency
        self._dark = effective_dark

        white = _C(1, 1, 1)
        black = _C(0, 0, 0)
        bg = QColor.fromRgbF(0.08, 0.08, 0.08) if self._dark else QColor.fromRgbF(0.97, 0.97, 0.97)
        self._bg = bg

        # 基础材质（Liquid Glass）
        if reduce_transparency:
            gb = QColor.fromRgbF(0.15, 0.15, 0.15) if self._dark else QColor.fromRgbF(0.95, 0.95, 0.95)
        elif self._dark:
            gb = _over(bg, QColor.fromRgbF(0.1, 0.1, 0.1, 0.8))
        else:
            gb = _over(bg, QColor.fromRgbF(1.0, 1.0, 1.0, 0.8))
        self.glass_background = gb
        self.glass_border = _over(bg, white.at(0.12) if self._dark else black.at(0.08))

        if reduce_transparency:
            eg = QColor.fromRgbF(0.18, 0.18, 0.18) if self._dark else QColor.fromRgbF(0.98, 0.98, 0.98)
        elif self._dark:
            eg = _over(bg, QColor.fromRgbF(0.12, 0.12, 0.12, 0.85))
        else:
            eg = _over(bg, QColor.fromRgbF(1.0, 1.0, 1.0, 0.85))
        self.elevated_glass = eg

        # 强调色驱动的语义色
        self.primary_button = QColor(self.accent)
        self.primary_button_hover = self._alpha(self.accent, 0.85)
        self.primary_button_pressed = self._alpha(self.accent, 0.7)
        self.focus_ring = self._alpha(self.accent, 0.5)
        self.glass_tint = self._alpha(self.accent, 0.15)
        self.glow = self._alpha(self.accent, 0.4)
        self.selection = self._alpha(self.accent, 0.2)
        self.agent_thinking = self._alpha(self.accent, 0.6)
        self.agent_executing = QColor(self.accent)
        self.agent_completed = QColor.fromRgbF(0.20, 0.78, 0.35)
        self.agent_failed = QColor.fromRgbF(1.0, 0.23, 0.19)

        # 文本层级
        self.primary_text = _over(bg, white.at(1.0)) if self._dark else _over(bg, black.at(1.0))
        self.secondary_text = _over(bg, white.at(0.7) if self._dark else black.at(0.7))
        self.tertiary_text = _over(bg, white.at(0.5) if self._dark else black.at(0.5))

        # 背景层级
        self.background = bg
        self.surface = QColor.fromRgbF(0.12, 0.12, 0.12) if self._dark else QColor.fromRgbF(0.98, 0.98, 0.98)
        self.card = QColor.fromRgbF(0.15, 0.15, 0.15) if self._dark else QColor.fromRgbF(1.0, 1.0, 1.0)
        self.elevated = QColor.fromRgbF(0.18, 0.18, 0.18) if self._dark else QColor.fromRgbF(1.0, 1.0, 1.0)

        # 分隔线
        self.divider = _over(bg, white.at(0.1) if self._dark else black.at(0.06))

    @staticmethod
    def _alpha(c: QColor, a: float) -> QColor:
        out = QColor(c)
        out.setAlphaF(a)
        return out


# ---------------------------------------------------------------------------
# 动画配置（原版 AnimationConfig / Motion Hierarchy 4 层级）
# ---------------------------------------------------------------------------
class AnimationConfig:
    """原版 AnimationConfig：4 层动效 + 减少动态效果支持。"""

    def __init__(self, motion: MotionPreference):
        self.motion = motion
        self._reduced = motion == MotionPreference.reduced

    # Layer 1: 即时反馈 < 100ms
    def instant(self):  # spring(0.15, 0.8) -> Qt 近似
        return 0 if self._reduced else 150, QEasingCurve.OutCubic

    def instant_fast(self):  # spring(0.08, 0.7)
        return 0 if self._reduced else 80, QEasingCurve.OutCubic

    # Layer 2: 状态变化 200-300ms
    def state_change(self):  # spring(0.25, 0.85)
        return 0 if self._reduced else 250, QEasingCurve.OutCubic

    def state_change_slow(self):  # spring(0.35, 0.9)
        return 0 if self._reduced else 350, QEasingCurve.OutCubic

    # Layer 3: 环境动画 400-600ms
    def ambient(self):  # easeInOut(0.5)
        return 0 if self._reduced else 500, QEasingCurve.InOutSine

    def ambient_slow(self):  # easeInOut(0.8)
        return 0 if self._reduced else 800, QEasingCurve.InOutSine

    # Layer 4: 静态内容
    def static_content(self):
        return 0, QEasingCurve.Linear

    def list_insertion(self):  # spring(0.3, 0.8)
        return 0 if self._reduced else 300, QEasingCurve.OutCubic

    def list_removal(self):  # spring(0.2, 0.7)
        return 0 if self._reduced else 200, QEasingCurve.OutCubic

    # 交互反馈
    @property
    def press_scale(self) -> float:
        return 1.0 if self._reduced else 0.96

    @property
    def hover_scale(self) -> float:
        return 1.0 if self._reduced else 1.02

    @property
    def hover_lift(self) -> float:
        return 0 if self._reduced else 2

    # 环境动画参数
    @property
    def glass_shimmer_duration(self) -> float:
        return 0 if self._reduced else 3.0

    @property
    def agent_pulse_duration(self) -> float:
        return 0 if self._reduced else 1.5

    @property
    def background_breath_duration(self) -> float:
        return 0 if self._reduced else 8.0


# ---------------------------------------------------------------------------
# 默认值持久化（原版 RelayDefaults；键名与原版 UserDefaults 一致）
# ---------------------------------------------------------------------------
class RelayDefaults:
    ORG = "Relay"
    APP = "Relay"

    @staticmethod
    def _settings() -> QSettings:
        return QSettings(RelayDefaults.ORG, RelayDefaults.APP)

    @staticmethod
    def accent() -> RelayAccentColor:
        raw = RelayDefaults._settings().value("relay.accent", "")
        try:
            return RelayAccentColor(raw) if raw else RelayAccentColor.blue
        except ValueError:
            return RelayAccentColor.blue

    @staticmethod
    def set_accent(v: RelayAccentColor):
        RelayDefaults._settings().setValue("relay.accent", v.value)

    @staticmethod
    def custom_accent_color() -> QColor:
        raw = RelayDefaults._settings().value("relay.customAccentColor", "")
        if raw:
            c = QColor(raw)
            if c.isValid():
                return c
        return QColor.fromRgbF(0.0, 0.48, 1.0)

    @staticmethod
    def set_custom_accent_color(c: QColor):
        RelayDefaults._settings().setValue("relay.customAccentColor", c.name())

    @staticmethod
    def appearance() -> RelayAppearance:
        raw = RelayDefaults._settings().value("relay.appearance", "")
        try:
            return RelayAppearance(raw) if raw else RelayAppearance.system
        except ValueError:
            return RelayAppearance.system

    @staticmethod
    def set_appearance(v: RelayAppearance):
        RelayDefaults._settings().setValue("relay.appearance", v.value)

    @staticmethod
    def motion() -> MotionPreference:
        raw = RelayDefaults._settings().value("relay.motion", "")
        try:
            return MotionPreference(raw) if raw else MotionPreference.standard
        except ValueError:
            return MotionPreference.standard

    @staticmethod
    def set_motion(v: MotionPreference):
        RelayDefaults._settings().setValue("relay.motion", v.value)

    @staticmethod
    def reduce_transparency() -> bool:
        return RelayDefaults._settings().value("relay.reduceTransparency", False, type=bool)

    @staticmethod
    def set_reduce_transparency(v: bool):
        RelayDefaults._settings().setValue("relay.reduceTransparency", v)


# ---------------------------------------------------------------------------
# 主题对象（原版 RelayTheme）
# ---------------------------------------------------------------------------
class RelayTheme(QObject):
    accent_changed = Signal()
    custom_accent_changed = Signal()
    appearance_changed = Signal()
    motion_changed = Signal()
    reduce_transparency_changed = Signal()
    changed = Signal()  # 任一属性变化（供全局刷新）

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        # 从持久化恢复（原版 init 行为）
        self._accent: RelayAccentColor = RelayDefaults.accent()
        self._custom_accent: QColor = RelayDefaults.custom_accent_color()
        self._appearance: RelayAppearance = RelayDefaults.appearance()
        self._motion: MotionPreference = RelayDefaults.motion()
        self._reduce_transparency: bool = RelayDefaults.reduce_transparency()

    # -- 属性（setter 持久化，与原版 $accent.sink 一致） --
    @property
    def accent(self) -> RelayAccentColor:
        return self._accent

    @accent.setter
    def accent(self, v: RelayAccentColor):
        if v == self._accent:
            return
        self._accent = v
        RelayDefaults.set_accent(v)
        self.accent_changed.emit()
        self.changed.emit()

    @property
    def custom_accent_color(self) -> QColor:
        return QColor(self._custom_accent)

    @custom_accent_color.setter
    def custom_accent_color(self, v: QColor):
        if v == self._custom_accent:
            return
        self._custom_accent = QColor(v)
        RelayDefaults.set_custom_accent_color(v)
        self.custom_accent_changed.emit()
        self.changed.emit()

    @property
    def appearance(self) -> RelayAppearance:
        return self._appearance

    @appearance.setter
    def appearance(self, v: RelayAppearance):
        if v == self._appearance:
            return
        self._appearance = v
        RelayDefaults.set_appearance(v)
        self.appearance_changed.emit()
        self.changed.emit()

    @property
    def motion(self) -> MotionPreference:
        return self._motion

    @motion.setter
    def motion(self, v: MotionPreference):
        if v == self._motion:
            return
        self._motion = v
        RelayDefaults.set_motion(v)
        self.motion_changed.emit()
        self.changed.emit()

    @property
    def reduce_transparency(self) -> bool:
        return self._reduce_transparency

    @reduce_transparency.setter
    def reduce_transparency(self, v: bool):
        if v == self._reduce_transparency:
            return
        self._reduce_transparency = v
        RelayDefaults.set_reduce_transparency(v)
        self.reduce_transparency_changed.emit()
        self.changed.emit()

    # -- 当前有效的强调色（原版 effectiveAccentColor） --
    @property
    def effective_accent_color(self) -> QColor:
        if self._accent == RelayAccentColor.custom:
            return QColor(self._custom_accent)
        return self._accent.color()

    # -- 系统深色检测（原版 applyAppearance(.system) 交由系统） --
    @staticmethod
    def system_is_dark() -> bool:
        try:
            from PySide6.QtGui import QGuiApplication
            app = QGuiApplication.instance()
            if app is not None:
                return app.styleHints().colorScheme() == Qt.ColorScheme.Dark
        except Exception:
            pass
        return False

    def effective_dark(self) -> bool:
        if self._appearance == RelayAppearance.dark:
            return True
        if self._appearance == RelayAppearance.light:
            return False
        return self.system_is_dark()

    # -- 语义化颜色 / 动画配置（原版计算属性） --
    @property
    def semantic_colors(self) -> SemanticColors:
        return SemanticColors(self.effective_accent_color, self._appearance,
                              self._reduce_transparency, self.effective_dark())

    @property
    def animation_config(self) -> AnimationConfig:
        return AnimationConfig(self._motion)
