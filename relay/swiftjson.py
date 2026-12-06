# -*- coding: utf-8 -*-
"""Swift Codable JSON 兼容层 —— 实现 macOS <-> Windows 数据迁移兼容。

原版使用 Swift JSONEncoder/JSONDecoder:
- Date     -> Double（自 2001-01-01T00:00:00Z 起的秒数，Apple 参考日期）
- UUID     -> 大写十六进制字符串
- Optional -> nil 时省略键
- enum     -> rawValue 字符串
"""
from __future__ import annotations

import datetime as _dt
import math
import uuid

# Apple 参考日期: 2001-01-01T00:00:00Z
APPLE_REF = _dt.datetime(2001, 1, 1, tzinfo=_dt.timezone.utc)


def encode_date(d: _dt.datetime) -> float:
    """Swift JSONEncoder 的 Date 编码：相对 Apple 参考日期的秒数（Double）。"""
    if d.tzinfo is None:
        d = d.replace(tzinfo=_dt.timezone.utc)
    return (d - APPLE_REF).total_seconds()


def decode_date(v) -> _dt.datetime:
    """兼容解码：原版 Double 秒数，或 ISO8601 字符串（宽松迁移）。"""
    if isinstance(v, (int, float)):
        if math.isnan(v):
            return APPLE_REF
        return APPLE_REF + _dt.timedelta(seconds=float(v))
    if isinstance(v, str):
        try:
            return _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return APPLE_REF
    return APPLE_REF


def encode_uuid(u) -> str:
    return str(u).upper()


def decode_uuid(v) -> uuid.UUID | None:
    if v is None:
        return None
    try:
        return uuid.UUID(str(v))
    except (ValueError, TypeError):
        return None


def swift_dumps(obj) -> bytes:
    """与 Swift JSONEncoder 输出格式对齐：无空格分隔符、可选字段省略。"""
    import json
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
