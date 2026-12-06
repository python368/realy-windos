# -*- coding: utf-8 -*-
"""搜索 Provider 管理器 —— 1:1 移植自原版 RelaySearchProvider.swift 的 SearchManager。

存储路径: %APPDATA%\\Relay\\SearchProviders.json
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..models import SearchOptions, SearchProviderConfig
from ..swiftjson import swift_dumps


def default_store_url() -> Path:
    base = os.environ.get("APPDATA")
    if not base:
        base = str(Path.home())
    return Path(base) / "Relay" / "SearchProviders.json"


class SearchManager(QObject):
    providers_changed = Signal()
    selected_provider_changed = Signal()

    def __init__(self, store_url: str | Path | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._providers: list[SearchProviderConfig] = []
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
    def selected_provider(self) -> SearchProviderConfig | None:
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

    def add_provider(self, config: SearchProviderConfig):
        self._providers.append(config)
        self._selected_provider_id = config.id
        self._create_backend(config)
        self._persist()
        self.providers_changed.emit()
        self.selected_provider_changed.emit()

    def update_provider(self, config: SearchProviderConfig):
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

    def _create_backend(self, config: SearchProviderConfig):
        from ..backends_factory import create_search_backend
        if not config.enabled:
            self._backends.pop(config.id, None)
            return
        self._backends[config.id] = create_search_backend(config)

    # -- 原版 search: 未选择时抛「未选择搜索 Provider」 --
    async def search(self, query: str, options: SearchOptions | None = None):
        backend = self.selected_backend
        if backend is None:
            raise RuntimeError("未选择搜索 Provider")
        opts = options
        if opts is None and self.selected_provider is not None:
            opts = self.selected_provider.defaultOptions
        if opts is None:
            opts = SearchOptions()
        return await backend.search(query=query, options=opts)

    def _load(self):
        try:
            if self._store_url.exists():
                data = json.loads(self._store_url.read_text(encoding="utf-8"))
                self._providers = [SearchProviderConfig.from_swift_dict(d) for d in data]
                for config in self._providers:
                    if config.enabled:
                        self._create_backend(config)
                for p in self._providers:
                    if p.enabled:
                        self._selected_provider_id = p.id
                        break
                else:
                    self._selected_provider_id = None
        except Exception as e:
            print(f"⚠️ SearchProvider 加载失败: {e}")

    def _persist(self):
        self._store_url.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._store_url.write_bytes(swift_dumps([p.to_swift_dict() for p in self._providers]))
        except Exception as e:
            print(f"⚠️ SearchProvider 持久化失败: {e}")
