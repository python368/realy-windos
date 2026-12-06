# -*- coding: utf-8 -*-
"""搜索后端 —— 1:1 移植自原版 SearchBackends.swift。

Web/News/Images/Deep/Custom 五种后端，请求参数、解析格式、认证头与原版一致。
"""
from __future__ import annotations

import json
import uuid
from urllib.parse import urlencode, quote

import httpx

from ..models import (SearchOptions, SearchProviderConfig, SearchProviderType,
                      SearchResult)
from ..models import SearchOptions, SearchProviderConfig, SearchProviderType, SearchResult
from ..models import now as _now


class SearchBackend:
    def __init__(self, config: SearchProviderConfig):
        self.name = config.name
        self.provider_type = config.providerType
        self._config = config
        self._session = httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=15.0))
        self.supported_types = [config.providerType]

    def supports(self, type: SearchProviderType) -> bool:
        return type in self.supported_types

    def _build_request(self, url: str) -> dict:
        # 原版 buildRequest: Content-Type + 认证头
        headers = {"Content-Type": "application/json"}
        cfg = self._config
        if cfg.authType.value == "Bearer":
            if cfg.apiKey:
                headers["Authorization"] = f"Bearer {cfg.apiKey}"
        elif cfg.authType.value == "ApiKey":
            if cfg.apiKey:
                key_header = (cfg.customHeaders or {}).get("X-API-Key", "X-API-Key")
                headers[key_header] = cfg.apiKey
        elif cfg.authType.value == "Custom":
            for k, v in (cfg.customHeaders or {}).items():
                headers[k] = v
        return headers

    def _base_path(self, path: str) -> str:
        # 原版 base.appendingPathComponent(path)
        return self._config.baseURL.rstrip("/") + "/" + path

    @staticmethod
    def _query(params: dict) -> str:
        return urlencode(params, quote_via=quote)

    def _mk_result(self, title: str, snippet: str, url: str, source: str) -> SearchResult:
        return SearchResult(title=title, snippet=snippet, url=url, source=source, timestamp=_now())


class WebSearchBackend(SearchBackend):
    def __init__(self, config: SearchProviderConfig):
        super().__init__(config)
        self.provider_type = SearchProviderType.web

    async def search(self, query: str, options: SearchOptions) -> list:
        params = {"q": query, "count": str(options.maxResults),
                  "safesearch": "moderate" if options.safeSearch else "off"}
        if options.language:
            params["lang"] = options.language
        if options.region:
            params["country"] = options.region
        url = self._base_path("search") + "?" + self._query(params)
        headers = self._build_request(url)
        resp = await self._session.get(url, headers=headers)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"WebSearch HTTP {resp.status_code}")
        data = resp.json()
        results = (data.get("web") or {}).get("results") or data.get("results") or []
        out = []
        for r in results[:self._config.defaultOptions.maxResults]:
            out.append(self._mk_result(r.get("title", ""), r.get("description", ""),
                                       r.get("url", ""), self.name))
        return out


class NewsSearchBackend(SearchBackend):
    def __init__(self, config: SearchProviderConfig):
        super().__init__(config)
        self.provider_type = SearchProviderType.news

    async def search(self, query: str, options: SearchOptions) -> list:
        params = {"q": query, "count": str(options.maxResults), "freshness": "week"}
        if options.language:
            params["lang"] = options.language
        if options.region:
            params["country"] = options.region
        url = self._base_path("news") + "?" + self._query(params)
        headers = self._build_request(url)
        resp = await self._session.get(url, headers=headers)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"NewsSearch HTTP {resp.status_code}")
        data = resp.json()
        out = []
        for r in (data.get("results") or [])[:self._config.defaultOptions.maxResults]:
            out.append(self._mk_result(r.get("title", ""), r.get("description", ""),
                                       r.get("url", ""), r.get("source") or self.name))
        return out


class ImageSearchBackend(SearchBackend):
    def __init__(self, config: SearchProviderConfig):
        super().__init__(config)
        self.provider_type = SearchProviderType.images

    async def search(self, query: str, options: SearchOptions) -> list:
        params = {"q": query, "count": str(options.maxResults),
                  "safesearch": "moderate" if options.safeSearch else "off"}
        if options.language:
            params["lang"] = options.language
        url = self._base_path("images") + "?" + self._query(params)
        headers = self._build_request(url)
        resp = await self._session.get(url, headers=headers)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"ImageSearch HTTP {resp.status_code}")
        data = resp.json()
        out = []
        for r in (data.get("results") or [])[:self._config.defaultOptions.maxResults]:
            out.append(self._mk_result(r.get("title", ""), r.get("thumbnail") or r.get("url", ""),
                                       r.get("url", ""), r.get("source") or self.name))
        return out


class DeepSearchBackend(SearchBackend):
    def __init__(self, config: SearchProviderConfig):
        super().__init__(config)
        self.provider_type = SearchProviderType.deep

    async def search(self, query: str, options: SearchOptions) -> list:
        params = {"q": query, "depth": "comprehensive"}
        url = self._base_path("deep") + "?" + self._query(params)
        headers = self._build_request(url)
        resp = await self._session.get(url, headers=headers)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"DeepSearch HTTP {resp.status_code}")
        data = resp.json()
        out = []
        for r in (data.get("results") or [])[:self._config.defaultOptions.maxResults]:
            out.append(self._mk_result(r.get("title", ""), r.get("summary", ""),
                                       r.get("url", ""), self.name))
        return out


class CustomSearchBackend(SearchBackend):
    def __init__(self, config: SearchProviderConfig):
        super().__init__(config)
        self.provider_type = SearchProviderType.custom

    async def search(self, query: str, options: SearchOptions) -> list:
        params = {"q": query, "limit": str(options.maxResults)}
        url = self._config.baseURL.rstrip("/") + "?" + self._query(params)
        headers = self._build_request(url)
        resp = await self._session.get(url, headers=headers)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"CustomSearch HTTP {resp.status_code}")
        data = resp.json()
        results = data.get("results") if isinstance(data, dict) else None
        if not results:
            return []
        out = []
        for r in results[:self._config.defaultOptions.maxResults]:
            title, snippet, u = r.get("title"), r.get("snippet"), r.get("url")
            if title is None or snippet is None or u is None:
                continue
            out.append(self._mk_result(title, snippet, u, self.name))
        return out
