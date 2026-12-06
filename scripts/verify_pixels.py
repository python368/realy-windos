# -*- coding: utf-8 -*-
"""像素级验证：在截图中查找原版规格颜色，输出命中统计。"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
sys.path.insert(0, r"D:\realy windos版本")
from PySide6.QtGui import QImage

def scan(path, targets):
    img = QImage(path)
    w, h = img.width(), img.height()
    counts = {k: 0 for k in targets}
    sample = {k: None for k in targets}
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            c = img.pixelColor(x, y)
            p = (c.red(), c.green(), c.blue())
            for name, (r, g, b, tol) in targets.items():
                if abs(p[0]-r) <= tol and abs(p[1]-g) <= tol and abs(p[2]-b) <= tol:
                    counts[name] += 1
                    if sample[name] is None:
                        sample[name] = (x, y)
    return counts, sample, (w, h)

cases = [
  ("01-empty-light.png", {
      "背景 #F7F7F7": (247, 247, 247, 2),
      "蓝色强调 #007AFF": (0, 122, 255, 20),
      "顶栏玻璃 ~#FCFCFD": (252, 252, 253, 3),
  }),
  ("02-chat-light.png", {
      "用户气泡 #0059D9": (0, 89, 217, 25),
      "助手气泡 #F2F2F2": (242, 242, 242, 2),
      "头像蓝 #007AFF": (0, 122, 255, 20),
  }),
  ("03-chat-dark-purple.png", {
      "深色背景 #141414": (20, 20, 20, 2),
      "深色用户气泡 #007AFF": (0, 122, 255, 25),
      "深色助手气泡 #2E2E2E": (46, 46, 46, 2),
      "紫色强调 #B052DE": (176, 82, 222, 30),
  }),
  ("04-chat-dark-opaque.png", {
      "深色背景 #141414": (20, 20, 20, 2),
      "不透明玻璃顶栏 ~#262626": (38, 38, 38, 4),
  }),
]
for fname, targets in cases:
    p = Path(r"D:\realy windos版本\shots") / fname
    if not p.exists():
        print(fname, "MISSING")
        continue
    counts, sample, (w, h) = scan(str(p), targets)
    print(f"{fname} ({w}x{h}):")
    for k, v in counts.items():
        print(f"  {k}: {v} hits, first at {sample[k]}")
