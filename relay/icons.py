# -*- coding: utf-8 -*-
"""Relay 矢量图标系统 —— SF Symbols 的 Windows 等价实现（D-8 裁决）。

图标以 100x100 坐标系定义，绘制时缩放到目标矩形。
线条风格对齐 SF Symbols：圆头圆角、线宽约为尺寸 6.5%。
图标名与原版 SF Symbol 名称逐字一致，便于对照。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

_LW = 6.5  # 100 单位下的线宽


def _pen(painter: QPainter, color: QColor, width: float):
    pen = QPen(color)
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)


def _seg(painter, pts, color, width=_LW):
    """折线（stroke）。"""
    path = QPainterPath()
    path.moveTo(pts[0][0], pts[0][1])
    for x, y in pts[1:]:
        path.lineTo(x, y)
    _pen(painter, color, width)
    painter.drawPath(path)


def _poly(painter, pts, color, close=True):
    """多边形（fill）。"""
    path = QPainterPath()
    path.moveTo(pts[0][0], pts[0][1])
    for x, y in pts[1:]:
        path.lineTo(x, y)
    if close:
        path.closeSubpath()
    painter.fillPath(path, color)


def _ellipse(painter, cx, cy, rx, ry, color, stroke=True, width=_LW):
    rect = QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry)
    if stroke:
        _pen(painter, color, width)
        painter.drawEllipse(rect)
    else:
        painter.fillRect(rect, Qt.BrushStyle.NoBrush)
        painter.fillPath(_ellipse_path(cx, cy, rx, ry), color)


def _ellipse_path(cx, cy, rx, ry):
    p = QPainterPath()
    p.addEllipse(QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry))
    return p


# ---------------------------------------------------------------------------
# 各图标绘制函数（(painter, color, filled_bg) -> None，100x100 坐标系）
# ---------------------------------------------------------------------------
def _arrow_uturn(p, c, bg):
    _seg(p, [(32, 80), (32, 50), (32, 28), (55, 28), (68, 28)], c)
    _seg(p, [(54, 18), (69, 28), (54, 38)], c)


def _cpu(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(32, 32, 36, 36), 6, 6)
    _seg(p, [(50, 22), (50, 32)], c, 5)
    _seg(p, [(50, 68), (50, 78)], c, 5)
    _seg(p, [(22, 50), (32, 50)], c, 5)
    _seg(p, [(68, 50), (78, 50)], c, 5)
    _seg(p, [(38, 28), (38, 38)], c, 5)
    _seg(p, [(62, 28), (62, 38)], c, 5)
    _seg(p, [(38, 62), (38, 72)], c, 5)
    _seg(p, [(62, 62), (62, 72)], c, 5)
    p.drawRoundedRect(QRectF(42, 42, 16, 16), 2.5, 2.5)


def _brain(p, c, bg):
    _pen(p, c, _LW)
    path = QPainterPath()
    path.moveTo(26, 47)
    path.cubicTo(26, 26, 40, 22, 49, 26)
    path.cubicTo(52, 28, 54, 30, 55, 34)
    path.cubicTo(50, 35, 48, 40, 49, 44)
    path.cubicTo(50, 47, 52, 48, 54, 47)
    path.cubicTo(56, 44, 57, 42, 59, 41)
    path.cubicTo(62, 40, 64, 40, 66, 42)
    path.cubicTo(73, 40, 76, 44, 76, 50)
    path.cubicTo(78, 60, 72, 70, 62, 72)
    path.cubicTo(60, 74, 58, 74, 56, 72)
    path.cubicTo(54, 66, 50, 66, 46, 70)
    path.cubicTo(44, 73, 40, 73, 38, 71)
    path.cubicTo(30, 69, 25, 60, 26, 52)
    path.closeSubpath()
    p.drawPath(path)
    # 内部纹路
    _seg(p, [(40, 42), (36, 52)], c, 4)
    _seg(p, [(60, 42), (64, 52)], c, 4)


def _magnifier(p, c, bg, scale=1.0):
    _ellipse(p, 40, 40, 23, 23, c)
    _seg(p, [(57, 57), (78, 78)], c, _LW * 1.2)


def _slider3(p, c, bg):
    _seg(p, [(22, 36), (38, 36)], c)
    _seg(p, [(58, 36), (78, 36)], c)
    _seg(p, [(22, 50), (52, 50)], c)
    _seg(p, [(72, 50), (78, 50)], c)
    _seg(p, [(22, 64), (30, 64)], c)
    _seg(p, [(50, 64), (78, 64)], c)
    p.fillPath(_ellipse_path(48, 36, 9, 9), c)
    p.fillPath(_ellipse_path(62, 50, 9, 9), c)
    p.fillPath(_ellipse_path(40, 64, 9, 9), c)


def _ellipsis_circle(p, c, bg):
    _ellipse(p, 50, 50, 32, 32, c)
    for x in (38, 50, 62):
        p.fillPath(_ellipse_path(x, 50, 4.5, 4.5), c)


def _ellipsis(p, c, bg):
    for x in (38, 50, 62):
        p.fillPath(_ellipse_path(x, 50, 4.5, 4.5), c)


def _folder(p, c, bg):
    _pen(p, c, _LW * 0.9)
    path = QPainterPath()
    path.moveTo(22, 32)
    path.lineTo(22, 72)
    path.lineTo(78, 72)
    path.lineTo(78, 40)
    path.lineTo(58, 40)
    path.lineTo(50, 32)
    path.closeSubpath()
    p.drawPath(path)


def _person_fill(p, c, bg):
    p.fillPath(_ellipse_path(50, 34, 14, 14), c)
    path = QPainterPath()
    path.moveTo(24, 82)
    path.cubicTo(24, 64, 35, 56, 50, 56)
    path.cubicTo(65, 56, 76, 64, 76, 82)
    path.closeSubpath()
    p.fillPath(path, c)


def _check_circle_fill(p, c, bg):
    p.fillPath(_ellipse_path(50, 50, 32, 32), c)
    _pen(p, QColor("#ffffff"), _LW * 0.9)
    path = QPainterPath()
    path.moveTo(34, 50)
    path.lineTo(45, 61)
    path.lineTo(66, 39)
    p.drawPath(path)


def _circle(p, c, bg):
    _ellipse(p, 50, 50, 30, 30, c)


def _paperplane(p, c, bg):
    _poly(p, [(82, 28), (26, 64), (44, 44), (26, 30)], c)


def _hourglass(p, c, bg):
    _pen(p, c, _LW)
    path = QPainterPath()
    path.moveTo(32, 24)
    path.lineTo(68, 24)
    path.lineTo(50, 50)
    path.lineTo(68, 76)
    path.lineTo(32, 76)
    path.lineTo(50, 50)
    path.closeSubpath()
    p.drawPath(path)


def _paintbrush(p, c, bg):
    _seg(p, [(30, 76), (56, 50)], c, _LW * 1.15)
    _seg(p, [(56, 50), (68, 38)], c, _LW * 1.15)
    _seg(p, [(56, 50), (72, 60)], c, _LW * 1.15)
    p.fillPath(_ellipse_path(24, 80, 7, 7), c)


def _lock_shield(p, c, bg):
    _pen(p, c, _LW)
    path = QPainterPath()
    path.moveTo(50, 20)
    path.lineTo(76, 32)
    path.lineTo(74, 62)
    path.cubicTo(68, 72, 58, 78, 50, 82)
    path.cubicTo(42, 78, 32, 72, 26, 62)
    path.lineTo(24, 32)
    path.closeSubpath()
    p.drawPath(path)
    _seg(p, [(42, 44), (58, 44)], c, 5)
    p.drawRoundedRect(QRectF(43, 44, 14, 12), 2, 2)
    _seg(p, [(50, 42), (50, 37)], c, 5)


def _info_circle(p, c, bg):
    _ellipse(p, 50, 50, 30, 30, c)
    p.fillPath(_ellipse_path(50, 38, 3.5, 3.5), c)
    _seg(p, [(50, 48), (50, 64)], c, 5)


def _circle_left_half(p, c, bg):
    _ellipse(p, 50, 50, 30, 30, c)
    path = QPainterPath()
    path.moveTo(50, 20)
    path.arcTo(QRectF(20, 20, 60, 60), 90, 180)
    path.closeSubpath()
    p.fillPath(path, c)


def _sun(p, c, bg):
    _ellipse(p, 50, 50, 13, 13, c)
    for ang in range(0, 360, 45):
        import math
        x1 = 50 + 20 * math.cos(math.radians(ang))
        y1 = 50 + 20 * math.sin(math.radians(ang))
        x2 = 50 + 29 * math.cos(math.radians(ang))
        y2 = 50 + 29 * math.sin(math.radians(ang))
        _seg(p, [(x1, y1), (x2, y2)], c, 5.5)


def _moon(p, c, bg):
    path = QPainterPath()
    path.moveTo(66, 78)
    path.arcTo(QRectF(20, 20, 60, 60), 30, 250)
    path.closeSubpath()
    p.fillPath(path, c)


def _hare(p, c, bg):
    # 简化兔子：长耳 + 头 + 前倾身体
    path = QPainterPath()
    path.moveTo(38, 26)
    path.cubicTo(34, 14, 46, 12, 46, 22)
    path.cubicTo(48, 10, 62, 12, 58, 24)
    path.cubicTo(66, 24, 72, 30, 72, 40)
    path.cubicTo(74, 46, 72, 52, 66, 56)
    path.cubicTo(62, 62, 52, 66, 44, 70)
    path.cubicTo(38, 72, 32, 70, 28, 64)
    path.cubicTo(24, 58, 24, 50, 26, 44)
    path.cubicTo(28, 34, 32, 30, 38, 26)
    path.closeSubpath()
    p.fillPath(path, c)
    p.fillPath(_ellipse_path(48, 40, 3.5, 3.5), bg)


def _tortoise(p, c, bg):
    # 乌龟：背壳 + 头 + 腿
    path = QPainterPath()
    path.moveTo(24, 62)
    path.cubicTo(20, 46, 38, 40, 52, 42)
    path.cubicTo(66, 40, 82, 48, 76, 62)
    path.cubicTo(72, 72, 56, 74, 44, 72)
    path.cubicTo(34, 70, 26, 70, 24, 62)
    path.closeSubpath()
    p.fillPath(path, c)
    _poly(p, [(76, 56), (88, 52), (76, 62)], c)
    _seg(p, [(32, 70), (30, 78)], c, 6)
    _seg(p, [(62, 70), (64, 78)], c, 6)
    # 壳纹
    _pen(p, bg, 4)
    p.drawRoundedRect(QRectF(40, 46, 20, 18), 6, 6)


def _plus(p, c, bg):
    _seg(p, [(50, 26), (50, 74)], c)
    _seg(p, [(26, 50), (74, 50)], c)


def _tag(p, c, bg):
    _pen(p, c, _LW)
    path = QPainterPath()
    path.moveTo(26, 26)
    path.lineTo(62, 26)
    path.lineTo(80, 44)
    path.lineTo(50, 74)
    path.lineTo(26, 74)
    path.closeSubpath()
    p.drawPath(path)
    _ellipse(p, 42, 50, 6, 6, c)


def _desktop(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(24, 30, 52, 36), 4, 4)
    _seg(p, [(40, 66), (40, 76)], c)
    _seg(p, [(60, 66), (60, 76)], c)
    _seg(p, [(34, 78), (66, 78)], c, 5)


def _trash(p, c, bg):
    _pen(p, c, _LW)
    _seg(p, [(28, 34), (72, 34)], c)
    _seg(p, [(38, 34), (36, 26), (64, 26), (62, 34)], c, _LW * 0.85)
    p.drawRoundedRect(QRectF(34, 40, 32, 38), 3, 3)
    _seg(p, [(44, 46), (44, 70)], c, 4.5)
    _seg(p, [(56, 46), (56, 70)], c, 4.5)


def _lightbulb(p, c, bg):
    _pen(p, c, _LW)
    path = QPainterPath()
    path.moveTo(50, 24)
    path.cubicTo(40, 24, 34, 32, 34, 40)
    path.cubicTo(34, 48, 38, 52, 42, 56)
    path.lineTo(42, 66)
    path.lineTo(58, 66)
    path.lineTo(58, 56)
    path.cubicTo(62, 52, 66, 48, 66, 40)
    path.cubicTo(66, 32, 60, 24, 50, 24)
    path.closeSubpath()
    p.drawPath(path)
    _seg(p, [(42, 72), (58, 72)], c, 5)
    _seg(p, [(45, 62), (45, 66)], c, 4)
    _seg(p, [(55, 62), (55, 66)], c, 4)
    # 光线
    _seg(p, [(50, 16), (50, 20)], c, 4.5)
    _seg(p, [(30, 30), (34, 34)], c, 4.5)
    _seg(p, [(70, 30), (66, 34)], c, 4.5)


def _gradcap(p, c, bg):
    _poly(p, [(24, 44), (50, 32), (76, 44), (50, 56)], c)
    _seg(p, [(24, 44), (24, 62), (40, 70)], c, 5)
    _seg(p, [(50, 56), (76, 44), (76, 62)], c, 5)
    _seg(p, [(70, 50), (70, 64), (58, 69)], c, 5)


def _repeat(p, c, bg):
    _pen(p, c, _LW)
    p.drawArc(QRectF(26, 26, 48, 48), 30 * 16, 230 * 16)
    p.drawArc(QRectF(32, 32, 36, 36), 20 * 16, 200 * 16)
    _seg(p, [(68, 42), (72, 30), (76, 38)], c)
    _seg(p, [(32, 58), (28, 70), (24, 62)], c)


def _lock(p, c, bg):
    _pen(p, c, _LW)
    _seg(p, [(32, 46), (32, 36), (32, 34)], c, 0)
    path = QPainterPath()
    path.moveTo(34, 46)
    path.cubicTo(34, 34, 66, 34, 66, 46)
    p.drawPath(path)
    p.drawRoundedRect(QRectF(28, 44, 44, 34), 5, 5)


def _arrows_circle(p, c, bg):
    _pen(p, c, _LW)
    p.drawArc(QRectF(24, 24, 52, 52), 60 * 16, 240 * 16)
    p.drawArc(QRectF(24, 24, 52, 52), 240 * 16, 60 * 16)
    _seg(p, [(78, 28), (70, 26), (74, 34)], c)
    _seg(p, [(22, 72), (30, 74), (26, 66)], c)


def _nosign(p, c, bg):
    _ellipse(p, 50, 50, 30, 30, c)
    _seg(p, [(32, 32), (68, 68)], c)


def _swift(p, c, bg):
    # 简化的雨燕剪影（两条翼）
    _poly(p, [(30, 34), (62, 62), (40, 66), (30, 52)], c)
    _poly(p, [(52, 30), (74, 44), (56, 50)], c)


def _cylinder(p, c, bg):
    _pen(p, c, _LW)
    _ellipse(p, 50, 32, 26, 9, c)
    _seg(p, [(24, 32), (24, 66)], c)
    _seg(p, [(76, 32), (76, 66)], c)
    path = QPainterPath()
    path.moveTo(24, 66)
    path.arcTo(QRectF(24, 57, 52, 18), 180, 180)
    p.drawPath(path)


def _network(p, c, bg):
    _ellipse(p, 26, 30, 8, 8, c)
    _ellipse(p, 74, 30, 8, 8, c)
    _ellipse(p, 50, 72, 8, 8, c)
    _seg(p, [(33, 35), (67, 35)], c, 4.5)
    _seg(p, [(27, 39), (43, 66)], c, 4.5)
    _seg(p, [(73, 39), (57, 66)], c, 4.5)


def _globe(p, c, bg):
    _ellipse(p, 50, 50, 30, 30, c)
    _pen(p, c, _LW * 0.8)
    p.drawEllipse(QRectF(36, 20, 28, 60))
    _seg(p, [(20, 50), (80, 50)], c, _LW * 0.8)
    _seg(p, [(20, 38), (80, 38)], c, 4)
    _seg(p, [(20, 62), (80, 62)], c, 4)


def _newspaper(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(24, 28, 52, 46), 4, 4)
    _seg(p, [(32, 40), (56, 40)], c, 5)
    _seg(p, [(32, 50), (56, 50)], c, 5)
    _seg(p, [(32, 60), (56, 60)], c, 5)
    _seg(p, [(32, 66), (46, 66)], c, 5)
    p.drawRoundedRect(QRectF(60, 40, 12, 12), 2, 2)


def _photo(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(24, 30, 52, 40), 4, 4)
    _seg(p, [(36, 68), (46, 56), (56, 64)], c, 4.5)
    _ellipse(p, 62, 44, 4, 4, c, width=4)


def _magnifier_circle(p, c, bg):
    _ellipse(p, 50, 50, 32, 32, c)
    _ellipse(p, 46, 46, 14, 14, c, width=5)
    _seg(p, [(56, 56), (64, 64)], c, 5)


def _number(p, c, bg):
    _seg(p, [(36, 34), (64, 34), (36, 66), (64, 66)], c, 5.5)
    _seg(p, [(36, 34), (36, 66)], c, 5.5)
    _seg(p, [(64, 34), (64, 66)], c, 5.5)


def _sparkles(p, c, bg):
    # 四角星 x2
    for cx, cy, r in ((40, 38, 16), (66, 64, 11)):
        path = QPainterPath()
        path.moveTo(cx, cy - r)
        path.quadTo(cx + r * 0.18, cy - r * 0.18, cx + r, cy)
        path.quadTo(cx + r * 0.18, cy + r * 0.18, cx, cy + r)
        path.quadTo(cx - r * 0.18, cy + r * 0.18, cx - r, cy)
        path.quadTo(cx - r * 0.18, cy - r * 0.18, cx, cy - r)
        path.closeSubpath()
        p.fillPath(path, c)


def _bolt(p, c, bg):
    _poly(p, [(54, 22), (28, 54), (48, 54), (44, 78), (72, 44), (50, 44)], c)


def _quote_bubble(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(24, 26, 52, 44), 12, 12)
    _seg(p, [(28, 56), (20, 70)], c, _LW * 0.8)
    p.fillPath(_ellipse_path(38, 42, 2.8, 2.8), c)
    p.fillPath(_ellipse_path(46, 42, 2.8, 2.8), c)
    _seg(p, [(38, 48), (46, 48)], c, 4)
    p.fillPath(_ellipse_path(56, 42, 2.8, 2.8), c)
    p.fillPath(_ellipse_path(64, 42, 2.8, 2.8), c)
    _seg(p, [(56, 48), (64, 48)], c, 4)


def _link(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(30, 38, 18, 24), 6, 6)
    p.drawRoundedRect(QRectF(52, 38, 18, 24), 6, 6)
    _seg(p, [(48, 46), (52, 46)], c, 6)
    _seg(p, [(48, 54), (52, 54)], c, 6)


def _gear(p, c, bg):
    import math
    _pen(p, c, _LW * 0.8)
    teeth = QPainterPath()
    for i in range(8):
        ang = math.radians(i * 45)
        cx = 50 + 24 * math.cos(ang)
        cy = 50 + 24 * math.sin(ang)
        teeth.moveTo(cx - 3, cy - 3)
        teeth.lineTo(cx + 3, cy + 3)
        teeth.moveTo(cx + 3, cy - 3)
        teeth.lineTo(cx - 3, cy + 3)
    p.drawPath(teeth)
    _ellipse(p, 50, 50, 22, 22, c)
    _ellipse(p, 50, 50, 9, 9, c, width=4.5)


def _terminal(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(22, 28, 56, 44), 5, 5)
    _seg(p, [(30, 40), (38, 50), (30, 60)], c, 5)
    _seg(p, [(42, 62), (56, 62)], c, 5)


def _server_rack(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(26, 28, 48, 20), 4, 4)
    p.drawRoundedRect(QRectF(26, 52, 48, 20), 4, 4)
    p.fillPath(_ellipse_path(34, 38, 2.6, 2.6), c)
    p.fillPath(_ellipse_path(34, 62, 2.6, 2.6), c)
    _seg(p, [(42, 36), (58, 36)], c, 4)
    _seg(p, [(42, 60), (58, 60)], c, 4)


def _macwindow(p, c, bg):
    _pen(p, c, _LW)
    p.drawRoundedRect(QRectF(22, 28, 56, 44), 8, 8)
    p.fillPath(_ellipse_path(32, 37, 3.2, 3.2), c)
    p.fillPath(_ellipse_path(42, 37, 3.2, 3.2), c)
    p.fillPath(_ellipse_path(52, 37, 3.2, 3.2), c)


def _microchip(p, c, bg):
    _pen(p, c, _LW * 0.85)
    p.drawRoundedRect(QRectF(34, 34, 32, 32), 4, 4)
    _seg(p, [(44, 24), (44, 34)], c, 4.5)
    _seg(p, [(56, 24), (56, 34)], c, 4.5)
    _seg(p, [(44, 66), (44, 76)], c, 4.5)
    _seg(p, [(56, 66), (56, 76)], c, 4.5)
    _seg(p, [(24, 44), (34, 44)], c, 4.5)
    _seg(p, [(24, 56), (34, 56)], c, 4.5)
    _seg(p, [(66, 44), (76, 44)], c, 4.5)
    _seg(p, [(66, 56), (76, 56)], c, 4.5)
    p.drawRoundedRect(QRectF(44, 44, 12, 12), 2, 2)


_ICONS = {
    "arrow.uturn.forward": _arrow_uturn,
    "cpu": _cpu,
    "brain": _brain,
    "magnifyingglass": _magnifier,
    "slider.horizontal.3": _slider3,
    "ellipsis.circle": _ellipsis_circle,
    "ellipsis": _ellipsis,
    "person.fill": _person_fill,
    "folder": _folder,
    "checkmark.circle.fill": _check_circle_fill,
    "circle": _circle,
    "paperplane.fill": _paperplane,
    "hourglass": _hourglass,
    "paintbrush": _paintbrush,
    "lock.shield": _lock_shield,
    "info.circle": _info_circle,
    "circle.lefthalf.filled": _circle_left_half,
    "sun.max": _sun,
    "moon": _moon,
    "hare": _hare,
    "tortoise": _tortoise,
    "plus": _plus,
    "tag": _tag,
    "desktopcomputer": _desktop,
    "trash": _trash,
    "lightbulb": _lightbulb,
    "graduationcap": _gradcap,
    "repeat": _repeat,
    "lock": _lock,
    "arrow.triangle.2.circlepath": _arrows_circle,
    "nosign": _nosign,
    "swift": _swift,
    "cylinder": _cylinder,
    "network": _network,
    "globe": _globe,
    "newspaper": _newspaper,
    "photo": _photo,
    "magnifyingglass.circle": _magnifier_circle,
    "number": _number,
    "sparkles": _sparkles,
    "bolt": _bolt,
    "quote.bubble": _quote_bubble,
    "link": _link,
    "gear": _gear,
    "terminal": _terminal,
    "server.rack": _server_rack,
    "macwindow": _macwindow,
    "microchip": _microchip,
}


def has_icon(name: str) -> bool:
    return name in _ICONS


def draw_icon(painter: QPainter, name: str, rect: QRectF, color: QColor,
              background: QColor | None = None):
    """在 rect 内绘制名为 name 的图标（100 单位坐标系缩放）。"""
    fn = _ICONS.get(name)
    if fn is None:
        # 未知图标：画空心圆占位（与原版未知 SF Symbol 的 ? 表现不同，但仅防御用）
        _ellipse(painter, 50, 50, 20, 20, color)
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = min(rect.width(), rect.height()) / 100.0
    painter.translate(rect.center().x() - 50 * s, rect.center().y() - 50 * s)
    painter.scale(s, s)
    bg = background if background is not None else QColor(0, 0, 0, 0)
    fn(painter, QColor(color), bg)
    painter.restore()


def icon_pixmap(name: str, size: int, color: QColor,
                background: QColor | None = None, dpr: float = 1.0):
    """渲染为 QPixmap（用于 QIcon）。"""
    from PySide6.QtGui import QPixmap
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_icon(p, name, QRectF(0, 0, size, size), color, background)
    p.end()
    return pm


def gradient_pixmap(name: str, size: int, c1: QColor, c2: QColor,
                    background: QColor | None = None, dpr: float = 1.0):
    """渐变图标（对应 SwiftUI LinearGradient [c1, c2] topLeading->bottomTrailing）。

    两种模式：
    - c2 半透明（如 accent -> accent.opacity(0.5)）：c1 图标，alpha 自 1.0 渐降到 c2.alphaF
    - c2 不透明（如 blue -> purple）：颜色自 c1 线性插值到 c2
    """
    from PySide6.QtGui import QPixmap, QLinearGradient, QPainter as _P
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_icon(p, name, QRectF(0, 0, size, size), c1, background)
    p.end()

    if c2.alphaF() < 1.0:
        # fade 模式：DestinationIn 渐变 alpha 1.0 -> c2.alphaF
        p2 = _P(pm)
        p2.setCompositionMode(_P.CompositionMode.CompositionMode_DestinationIn)
        g = QLinearGradient(0, 0, pm.width(), pm.height())
        g.setColorAt(0.0, QColor(255, 255, 255, 255))
        g.setColorAt(1.0, QColor(255, 255, 255, int(c2.alphaF() * 255)))
        p2.fillRect(pm.rect(), g)
        p2.end()
    else:
        # blend 模式：c2 图标以渐变 alpha 叠加到 c1 上
        pm2 = QPixmap(int(size * dpr), int(size * dpr))
        pm2.setDevicePixelRatio(dpr)
        pm2.fill(Qt.GlobalColor.transparent)
        p2 = _P(pm2)
        p2.setRenderHint(_P.RenderHint.Antialiasing)
        draw_icon(p2, name, QRectF(0, 0, size, size), c2, background)
        p2.end()
        p3 = _P(pm2)
        p3.setCompositionMode(_P.CompositionMode.CompositionMode_DestinationIn)
        g = QLinearGradient(0, 0, pm2.width(), pm2.height())
        g.setColorAt(0.0, QColor(255, 255, 255, 0))
        g.setColorAt(1.0, QColor(255, 255, 255, 255))
        p3.fillRect(pm2.rect(), g)
        p3.end()
        p4 = _P(pm)
        p4.drawPixmap(0, 0, pm2)
        p4.end()
    return pm
