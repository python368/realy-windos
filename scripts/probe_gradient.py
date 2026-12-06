# -*- coding: utf-8 -*-
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".qpa-fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtGui import QColor, QImage, QGuiApplication
app = QGuiApplication(sys.argv)
from relay.icons import gradient_pixmap
pm = gradient_pixmap("arrow.uturn.forward", 64, QColor("#007AFF"), QColor(0,122,255,128), dpr=1.0)
img = pm.toImage()
# 找图标像素: 扫描行找非透明像素
for y in (6, 30, 55):
    row = []
    for x in (6, 20, 32, 50, 60):
        c = img.pixelColor(x, y)
        row.append(f"({x},{y})a={c.alpha()} #{c.red():02X}{c.green():02X}{c.blue():02X}")
    print(" ".join(row))
