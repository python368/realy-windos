# -*- coding: utf-8 -*-
"""采样具体坐标的颜色值，人工比对。"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImage

def info(path, points):
    img = QImage(path)
    print("==", path.split("\\")[-1], img.width(), "x", img.height())
    for (x, y, label) in points:
        c = img.pixelColor(x, y)
        print(f"  ({x},{y}) {label}: #{c.red():02X}{c.green():02X}{c.blue():02X}")

# 02 聊天浅色：找用户气泡（头像蓝右侧）
info(r"D:\realy windos版本\shots\02-chat-light.png", [
    (30, 30, "顶栏左(logo区)"), (430, 320, "中央背景"), (700, 180, "用户头像区"),
    (640, 180, "用户气泡区"), (60, 180, "助手气泡区"), (430, 615, "输入区"),
    (830, 20, "顶栏右"), (100, 45, "顶栏中(provider胶囊)"),
])
info(r"D:\realy windos版本\shots\03-chat-dark-purple.png", [
    (30, 30, "顶栏左(logo区)"), (430, 400, "中央背景"), (700, 180, "用户气泡区"),
    (60, 180, "助手气泡区"), (430, 615, "输入区"),
])
info(r"D:\realy windos版本\shots\01-empty-light.png", [
    (430, 250, "空状态图标区"), (430, 340, "空状态标题区"), (430, 400, "芯片区"),
    (430, 500, "芯片下方背景"),
])
