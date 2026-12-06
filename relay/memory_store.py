# -*- coding: utf-8 -*-
"""记忆存储 —— 1:1 移植自原版 MemoryStore.swift + RetrievalIndex.swift。

存储路径（与原版 Application Support/Relay/MemoryStore.json 对应）:
Windows: %APPDATA%\\Relay\\MemoryStore.json
JSON 结构与原版 StoredMemoryData 完全一致，保证数据迁移兼容。
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .models import (Conversation, IndexedMemory, MemoryCategory, MemoryEntry,
                     MemorySource, Message, RetrievalResult)
from .swiftjson import swift_dumps, decode_uuid
from .memory_index import RetrievalIndex


def default_store_url() -> Path:
    base = os.environ.get("APPDATA")
    if not base:
        base = str(Path.home())
    return Path(base) / "Relay" / "MemoryStore.json"


class MemoryStore(QObject):
    """原版 MemoryStore：对话 + 长期记忆 + 检索索引 + JSON 持久化。"""

    conversations_changed = Signal()
    memories_changed = Signal()
    is_enabled_changed = Signal(bool)
    is_paused_changed = Signal(bool)

    def __init__(self, store_url: str | Path | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._conversations: list[Conversation] = []
        self._memories: list[MemoryEntry] = []
        self._is_enabled: bool = True
        self._is_paused: bool = False
        self._active_conversation_id: uuid.UUID | None = None
        self._index = RetrievalIndex()
        self._store_url = Path(store_url) if store_url else default_store_url()
        self._load()

    # -- UI 状态（原版 @Published） --
    @property
    def conversations(self) -> list:
        return self._conversations

    @property
    def memories(self) -> list:
        return self._memories

    @property
    def is_enabled(self) -> bool:
        return self._is_enabled

    @is_enabled.setter
    def is_enabled(self, v: bool):
        if v == self._is_enabled:
            return
        self._is_enabled = v
        self._persist()
        self.is_enabled_changed.emit(v)

    @property
    def is_paused(self) -> bool:
        return self._is_paused

    @is_paused.setter
    def is_paused(self, v: bool):
        if v == self._is_paused:
            return
        self._is_paused = v
        self._persist()
        self.is_paused_changed.emit(v)

    # -- 对话管理（原版逻辑逐行对应） --
    def start_new_conversation(self, title: str = "新对话") -> uuid.UUID:
        cid = uuid.uuid4()
        conv = Conversation(id=cid, title=title, messages=[], createdAt=None, updatedAt=None)
        self._conversations.append(conv)
        self._active_conversation_id = cid
        self._persist()
        self.conversations_changed.emit()
        return cid

    def add_message(self, message: Message):
        if self._active_conversation_id is None:
            self.start_new_conversation()
        cid = self._active_conversation_id
        for conv in self._conversations:
            if conv.id == cid:
                conv.messages.append(message)
                conv.updatedAt = _now()
                if self._is_enabled and not self._is_paused:
                    self._index.add(IndexedMemory(id=message.id, content=message.text,
                                                  metadata=MemorySource.conversation))
                self._persist()
                self.conversations_changed.emit()
                return

    def delete_conversation(self, id: uuid.UUID):
        self._conversations = [c for c in self._conversations if c.id != id]
        if self._active_conversation_id == id:
            self._active_conversation_id = None
        self._memories = [m for m in self._memories if m.sourceConversationID != id]
        self._index = self._build_index()
        self._persist()
        self.conversations_changed.emit()
        self.memories_changed.emit()

    # -- 记忆管理（原版逻辑逐行对应） --
    def add_memory(self, content: str, category: MemoryCategory = MemoryCategory.other,
                   importance: float = 0.5, tags: list | None = None,
                   source_conversation_id: uuid.UUID | None = None):
        if not (self._is_enabled and not self._is_paused):
            return
        entry = MemoryEntry(content=content, category=category, importance=importance,
                            tags=tags or [], sourceConversationID=source_conversation_id)
        self._memories.append(entry)
        self._index.add(IndexedMemory(id=entry.id, content=content, metadata=MemorySource.memory))
        self._persist()
        self.memories_changed.emit()

    def delete_memory(self, id: uuid.UUID):
        self._memories = [m for m in self._memories if m.id != id]
        self._index = self._build_index()
        self._persist()
        self.memories_changed.emit()

    def clear_all(self):
        self._conversations = []
        self._memories = []
        self._active_conversation_id = None
        self._index = RetrievalIndex()
        self._persist()
        self.conversations_changed.emit()
        self.memories_changed.emit()

    def pause(self, paused: bool):
        self.is_paused = paused

    # -- 检索（原版 retrieve: 关闭时返回空） --
    def retrieve(self, query: str, limit: int = 5) -> list:
        if not self._is_enabled:
            return []
        return self._index.retrieve(query=query, limit=limit, from_items=self._build_indexed_items())

    # -- 持久化（原版 StoredMemoryData） --
    def _load(self):
        try:
            if self._store_url.exists():
                data = json.loads(self._store_url.read_text(encoding="utf-8"))
                self._conversations = [Conversation.from_swift_dict(c) for c in data.get("conversations", [])]
                self._memories = [MemoryEntry.from_swift_dict(m) for m in data.get("memories", [])]
                self._active_conversation_id = decode_uuid(data.get("activeConversationID"))
                self._index = self._build_index()
        except Exception as e:
            print(f"⚠️ 记忆存储加载失败: {e}")
            self._reset()

    def _persist(self):
        self._store_url.parent.mkdir(parents=True, exist_ok=True)
        data = {"conversations": [c.to_swift_dict() for c in self._conversations],
                "memories": [m.to_swift_dict() for m in self._memories]}
        if self._active_conversation_id is not None:
            data["activeConversationID"] = str(self._active_conversation_id).upper()
        try:
            self._store_url.write_bytes(swift_dumps(data))
        except Exception as e:
            print(f"⚠️ 记忆存储持久化失败: {e}")

    def _reset(self):
        self._conversations = []
        self._memories = []
        self._active_conversation_id = None
        self._index = RetrievalIndex()

    # -- 索引 --
    def _build_index(self) -> RetrievalIndex:
        idx = RetrievalIndex()
        for mem in self._memories:
            idx.add(IndexedMemory(id=mem.id, content=mem.content, metadata=MemorySource.memory))
        for conv in self._conversations:
            for msg in conv.messages:
                idx.add(IndexedMemory(id=msg.id, content=msg.text, metadata=MemorySource.conversation))
        return idx

    def _build_indexed_items(self) -> list:
        items = []
        for mem in self._memories:
            items.append(IndexedMemory(id=mem.id, content=mem.content, metadata=MemorySource.memory))
        for conv in self._conversations:
            for msg in conv.messages:
                items.append(IndexedMemory(id=msg.id, content=msg.text, metadata=MemorySource.conversation))
        return items

    # -- 存储大小估算（原版 estimatedStorageSize: 序列化字节数之和） --
    @property
    def estimated_storage_size(self) -> int:
        c = len(json.dumps([c.to_swift_dict() for c in self._conversations], ensure_ascii=False).encode("utf-8"))
        m = len(json.dumps([m.to_swift_dict() for m in self._memories], ensure_ascii=False).encode("utf-8"))
        return c + m

    # -- 导出/导入（原版 exportData/importData，用于备份/迁移） --
    def export_data(self) -> bytes | None:
        data = {"conversations": [c.to_swift_dict() for c in self._conversations],
                "memories": [m.to_swift_dict() for m in self._memories]}
        if self._active_conversation_id is not None:
            data["activeConversationID"] = str(self._active_conversation_id).upper()
        try:
            return swift_dumps(data)
        except Exception:
            return None

    def import_data(self, data: bytes):
        try:
            d = json.loads(data.decode("utf-8"))
            self._conversations = [Conversation.from_swift_dict(c) for c in d.get("conversations", [])]
            self._memories = [MemoryEntry.from_swift_dict(m) for m in d.get("memories", [])]
            self._active_conversation_id = decode_uuid(d.get("activeConversationID"))
            self._index = self._build_index()
            self._persist()
            self.conversations_changed.emit()
            self.memories_changed.emit()
        except Exception as e:
            print(f"⚠️ 记忆导入失败: {e}")


def _now():
    import datetime as dt
    return dt.datetime.now(dt.timezone.utc)
