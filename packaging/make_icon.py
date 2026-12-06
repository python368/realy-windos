# -*- coding: utf-8 -*-
"""从内置矢量图标渲染应用图标（Relay 品牌色: 蓝->紫渐变箭头）。"""
import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QBuffer, QByteArray
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QApplication

from relay.icons import draw_icon

app = QGuiApplication(sys.argv)

SIZES = [16, 24, 32, 48, 64, 128, 256]


def render_png(size: int) -> bytes:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # 圆形渐变底 + 白色箭头（macOS 图标风格）
    from PySide6.QtGui import QLinearGradient
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0.0, QColor("#007AFF"))
    g.setColorAt(1.0, QColor("#AF52DE"))
    p.setPen(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(0, 0, size, size, size * 0.225, size * 0.225)
    draw_icon(p, "arrow.uturn.forward",
              __import__("PySide6.QtCore", fromlist=["QRectF"]).QRectF(
                  size * 0.16, size * 0.16, size * 0.68, size * 0.68),
              QColor("#FFFFFF"))
    p.end()
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def build_ico(pngs: dict) -> bytes:
    """手工组装 ICO（PNG 内嵌条目，Vista+ 通用）。"""
    out = bytearray()
    out += struct.pack("<HHH", 0, 1, len(pngs))          # 头部
    offset = 6 + 16 * len(pngs)
    entries = b""
    blobs = b""
    for size, data in sorted(pngs.items()):
        b = size if size < 256 else 0
        entries += struct.pack("<BBBBHHII", b, b, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    out += entries
    out += blobs
    return bytes(out)


pngs = {s: render_png(s) for s in SIZES}
ico = build_ico(pngs)
out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
with open(out_path, "wb") as f:
    f.write(ico)
print("icon.ico written:", len(ico), "bytes, sizes:", sorted(pngs.keys()))
