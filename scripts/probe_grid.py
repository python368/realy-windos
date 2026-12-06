# -*- coding: utf-8 -*-
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImage
img = QImage(r"D:\realy windos版本\shots\03-chat-dark-purple.png")
print("size", img.width(), img.height())
for y in range(60, 640, 60):
    row = []
    for x in range(40, 860, 100):
        c = img.pixelColor(x, y)
        row.append(f"({x},{y})#{c.red():02X}{c.green():02X}{c.blue():02X}")
    print("  ".join(row))
