# -*- coding: utf-8 -*-
"""Provider 管理器 —— 1:1 移植自原版 ModelBackend.swift 的 ProviderManager。

存储路径: %APPDATA%\\Relay\\Providers.json（JSON 数组，与原版一致）
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..models import ProviderConfig
from ..swiftjson import swift_dumps


def default_store_url() -> Path:
    base = os.environ.get("APPDATA")
    if not base:
        base = str(Path.home())
    return Path(base) / "Relay" / "Providers.json"


class ProviderManager(QObject):
    providers_changed = Signal()
    selected_provider_changed = Signal()

    def __init__(self, store_url: str | Path | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._providers: list[ProviderConfig] = []
        self._selected_provider_id: uuid.UUID | None = None
        self._backends: dict = {}
        self._store_url = Path(store_url) if store_url else default_store_url()
        self._load()

    @property
    def providers(self) -> list:
        return self._providers

    @property
    def selected_provider_id(self) -> uuid.UUID | None:
        return self._selected_provider_id

    @property
    def selected_provider(self) -> ProviderConfig | None:
        if self._selected_provider_id is None:
            return None
        for p in self._providers:
            if p.id == self._selected_provider_id:
                return p
        return None

    @property
    def selected_backend(self):
        if self._selected_provider_id is None:
            return None
        return self._backends.get(self._selected_provider_id)

    # -- 原版 addProvider: 追加、选中、建后端 --
    def add_provider(self, config: ProviderConfig):
        self._providers.append(config)
        self._selected_provider_id = config.id
        self._create_backend(config)
        self._persist()
        self.providers_changed.emit()
        self.selected_provider_changed.emit()

    # -- 原版 updateProvider: 原位更新、重建后端 --
    def update_provider(self, config: ProviderConfig):
        for i, p in enumerate(self._providers):
            if p.id == config.id:
                self._providers[i] = config
                self._backends.pop(config.id, None)
                if config.enabled:
                    self._create_backend(config)
                self._persist()
                self.providers_changed.emit()
                self.selected_provider_changed.emit()
                return

    # -- 原版 removeProvider: 移除、若为选中项则选第一个 --
    def remove_provider(self, id: uuid.UUID):
        self._providers = [p for p in self._providers if p.id != id]
        self._backends.pop(id, None)
        if self._selected_provider_id == id:
            self._selected_provider_id = self._providers[0].id if self._providers else None
        self._persist()
        self.providers_changed.emit()
        self.selected_provider_changed.emit()

    def select_provider(self, id: uuid.UUID):
        self._selected_provider_id = id
        self.selected_provider_changed.emit()

    def _create_backend(self, config: ProviderConfig):
        from ..backends_factory import create_model_backend
        if not config.enabled:
            self._backends.pop(config.id, None)
            return
        self._backends[config.id] = create_model_backend(config)

    def get_backend(self, provider_id: uuid.UUID):
        if provider_id in self._backends:
            return self._backends[provider_id]
        for p in self._providers:
            if p.id == provider_id:
                self._create_backend(p)
                return self._backends.get(provider_id)
        return None

    # -- 持久化（原版 load/persist） --
    def _load(self):
        try:
            if self._store_url.exists():
                data = json.loads(self._store_url.read_text(encoding="utf-8"))
                self._providers = [ProviderConfig.from_swift_dict(d) for d in data]
                for config in self._providers:
                    if config.enabled:
                        self._create_backend(config)
                # 原版: selectedProviderID = 第一个启用项
                for p in self._providers:
                    if p.enabled:
                        self._selected_provider_id = p.id
                        break
                else:
                    self._selected_provider_id = None
        except Exception as e:
            print(f"⚠️ Provider 加载失败: {e}")

    def _persist(self):
        self._store_url.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._store_url.write_bytes(swift_dumps([p.to_swift_dict() for p in self._providers]))
        except Exception as e:
            print(f"⚠️ Provider 持久化失败: {e}")
