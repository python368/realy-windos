# -*- coding: utf-8 -*-
"""核心逻辑测试 —— 验证与原版 Swift 行为/格式的逐项一致性。"""
import datetime as dt
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from relay import swiftjson
from relay.models import (AuthType, Conversation, MemoryCategory, MemoryEntry,
                          Message, ProviderConfig, ProviderType, SearchOptions,
                          SearchProviderConfig, SearchProviderType)


def test_swift_date_roundtrip():
    d = dt.datetime(2026, 12, 6, 2, 30, 0, tzinfo=dt.timezone.utc)
    v = swiftjson.encode_date(d)
    # Swift: Date() 自 2001-01-01 起秒数
    assert isinstance(v, float)
    back = swiftjson.decode_date(v)
    assert (back - d).total_seconds() < 0.001


def test_swift_uuid_uppercase():
    u = uuid.UUID("12345678-1234-5678-1234-567812345678")
    assert swiftjson.encode_uuid(u) == "12345678-1234-5678-1234-567812345678"


def test_message_swift_dict_exact_keys():
    m = Message(text="hi", isUser=True,
                timestamp=dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))
    d = m.to_swift_dict()
    # 原版 Message: id, text, isUser, timestamp（无自定义 CodingKeys）
    assert set(d.keys()) == {"id", "text", "isUser", "timestamp"}
    assert d["text"] == "hi" and d["isUser"] is True
    assert isinstance(d["timestamp"], float)


def test_memory_entry_optional_key_omitted():
    e = MemoryEntry(content="用户偏好深色", category=MemoryCategory.userPreference)
    d = e.to_swift_dict()
    # 原版 Optional nil 键省略
    assert "sourceConversationID" not in d
    assert d["category"] == "userPreference"
    assert d["importance"] == 0.5
    e2 = MemoryEntry(content="x", sourceConversationID=uuid.uuid4())
    d2 = e2.to_swift_dict()
    assert "sourceConversationID" in d2
    assert d2["sourceConversationID"].isupper()


def test_provider_config_swift_format():
    cfg = ProviderConfig(name="OpenAI", providerType=ProviderType.openai,
                         baseURL="https://api.openai.com/v1",
                         apiKey=None, authType=AuthType.bearer)
    d = cfg.to_swift_dict()
    # 原版 ProviderConfig 键序与键名
    assert list(d.keys()) == ["id", "name", "providerType", "baseURL",
                              "authType", "enabled"]
    assert d["providerType"] == "openai"
    assert d["authType"] == "Bearer"


def test_search_provider_swift_format():
    cfg = SearchProviderConfig(name="Brave", providerType=SearchProviderType.web,
                               baseURL="https://api.search.brave.com/res/v1",
                               defaultOptions=SearchOptions(maxResults=20,
                                                            language="zh-CN",
                                                            safeSearch=False))
    d = cfg.to_swift_dict()
    assert d["providerType"] == "web"
    assert d["defaultOptions"]["maxResults"] == 20
    assert d["defaultOptions"]["language"] == "zh-CN"
    assert d["defaultOptions"]["safeSearch"] is False


def test_swift_compact_json():
    # 原版 JSONEncoder 默认紧凑输出（无空格）
    m = Message(text="t", isUser=False)
    raw = swiftjson.swift_dumps(m.to_swift_dict()).decode()
    assert " " not in raw


def test_retrieval_scoring_matches_original():
    # 原版算法: token 交叠/max + 3gram 交叠/max + 整句子串 +1.0
    from relay.memory_index import RetrievalIndex
    from relay.models import IndexedMemory, MemorySource
    idx = RetrievalIndex()
    a = IndexedMemory(uuid.uuid4(), "把桌面整理一下", MemorySource.memory)
    b = IndexedMemory(uuid.uuid4(), "打开 Final Cut 导入视频", MemorySource.conversation)
    idx.add(a)
    idx.add(b)
    items = [a, b]
    # 空查询 -> 按 uuidString 降序、score 1.0（原版怪癖）
    r = idx.retrieve("", limit=5, from_items=items)
    assert len(r) == 2
    assert all(x.score == 1.0 for x in r)
    assert str(r[0].id).upper() >= str(r[1].id).upper()
    # 子串命中 +1.0
    r2 = idx.retrieve("整理", limit=5, from_items=items)
    assert r2 and r2[0].content == "把桌面整理一下"
    assert r2[0].score >= 1.0


def test_tokenize_chinese():
    # 原版正则 [\p{Alphabetic}]+|\p{Nd}+ 使中文整段成单 token
    from relay.models import _tokenize
    toks = _tokenize("hello 世界 123")
    assert "hello" in toks and "世界" in toks and "123" in toks


def test_memory_store_persistence_roundtrip():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance() or QCoreApplication([])
    from relay.memory_store import MemoryStore
    with tempfile.TemporaryDirectory() as td:
        url = Path(td) / "Relay" / "MemoryStore.json"
        store = MemoryStore(store_url=url)
        msg = Message(text="第一条消息", isUser=True)
        store.add_message(msg)
        store.add_memory(content="长期记忆条目", category=MemoryCategory.importantFact,
                         importance=0.9, tags=["tag1"])
        # 重新加载
        store2 = MemoryStore(store_url=url)
        assert len(store2.conversations) == 1
        assert store2.conversations[0].messages[0].text == "第一条消息"
        assert len(store2.memories) == 1
        assert store2.memories[0].category == MemoryCategory.importantFact
        # JSON 键与 Swift StoredMemoryData 一致
        raw = json.loads(url.read_text(encoding="utf-8"))
        assert set(raw.keys()) == {"conversations", "memories", "activeConversationID"}


def test_provider_manager_persistence_roundtrip():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance() or QCoreApplication([])
    from relay.providers.manager import ProviderManager
    with tempfile.TemporaryDirectory() as td:
        url = Path(td) / "Providers.json"
        mgr = ProviderManager(store_url=url)
        mgr.add_provider(ProviderConfig(name="DeepSeek", providerType=ProviderType.deepseek,
                                        baseURL="https://api.deepseek.com/v1",
                                        apiKey="sk-test", authType=AuthType.bearer))
        mgr2 = ProviderManager(store_url=url)
        assert len(mgr2.providers) == 1
        assert mgr2.providers[0].name == "DeepSeek"
        assert mgr2.selected_provider_id == mgr2.providers[0].id
        # 顶层为数组（原版格式）
        raw = json.loads(url.read_text(encoding="utf-8"))
        assert isinstance(raw, list) and len(raw) == 1


def test_agent_plan_hardcoded():
    # D-11: plan 返回硬编码示例计划
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance() or QCoreApplication([])
    from relay.agent import RelayAgentEngine
    from relay.automation import AutomationLayer
    from relay.memory_store import MemoryStore
    from relay.providers.manager import ProviderManager
    from relay.search.manager import SearchManager
    from relay.models import ActionType
    ms = MemoryStore()
    pm = ProviderManager()
    sm = SearchManager()
    am = AutomationLayer()
    engine = RelayAgentEngine(ms, pm, sm, am)
    plan = engine._sample_plan()
    assert [a.type for a in plan] == [ActionType.observe, ActionType.openApp, ActionType.click]
    assert plan[1].parameters["appName"] == "Finder"
    assert plan[2].parameters == {"x": "100", "y": "200"}
