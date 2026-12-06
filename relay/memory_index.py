# -*- coding: utf-8 -*-
"""检索索引 —— 1:1 移植自原版 RetrievalIndex.swift。

算法与原版逐行一致：
- 词元（字母序列/数字序列，小写）重叠得分
- 字符 3-gram 重叠得分
- 精确子串 +1.0 加成
- 空查询返回「uuidString 降序」的最新条目（原版注释 'not ideal but works'，照搬）
"""
from __future__ import annotations

import re
import uuid

from .models import IndexedMemory, RetrievalResult


class RetrievalIndex:
    def __init__(self):
        self._token_index: dict[str, set] = {}
        self._ngram_index: dict[str, set] = {}
        self._entries: dict[uuid.UUID, IndexedMemory] = {}

    def add(self, entry: IndexedMemory):
        self._entries[entry.id] = entry
        for token in entry.tokens:
            self._token_index.setdefault(token, set()).add(entry.id)
        for ng in entry.ngrams:
            self._ngram_index.setdefault(ng, set()).add(entry.id)

    def remove(self, id: uuid.UUID):
        entry = self._entries.pop(id, None)
        if entry is None:
            return
        for token in entry.tokens:
            s = self._token_index.get(token)
            if s is not None:
                s.discard(id)
                if not s:
                    del self._token_index[token]
        for ng in entry.ngrams:
            s = self._ngram_index.get(ng)
            if s is not None:
                s.discard(id)
                if not s:
                    del self._ngram_index[ng]

    def retrieve(self, query: str, limit: int = 5, from_items: list | None = None) -> list:
        items = from_items if from_items is not None else []
        # 空查询：返回最新条目（原版按 uuidString 降序排序）
        if not query.strip():
            sorted_items = sorted(items, key=lambda i: str(i.id).upper(), reverse=True)
            return [RetrievalResult(id=item.id, content=item.content, score=1.0,
                                    source=item.metadata) for item in sorted_items[:limit]]

        query_lower = query.lower()
        query_tokens = set(_tokenize(query_lower))
        query_ngrams = set(_ngrams(query_lower, 3))

        scored = []
        for item in items:
            score = 0.0
            token_overlap = float(len(item.tokens & query_tokens))
            if item.tokens:
                score += token_overlap / float(max(len(item.tokens), len(query_tokens)))
            ngram_overlap = float(len(item.ngrams & query_ngrams))
            if item.ngrams:
                score += ngram_overlap / float(max(len(item.ngrams), len(query_ngrams)))
            if query_lower in item.content.lower():
                score += 1.0
            if score > 0:
                scored.append((item, score))

        scored.sort(key=lambda t: t[1], reverse=True)
        out = []
        for item, score in scored[:limit]:
            out.append(RetrievalResult(id=item.id, content=item.content, score=score,
                                       source=item.metadata))
        return out

    def rebuild(self, items: list):
        self._token_index.clear()
        self._ngram_index.clear()
        self._entries.clear()
        for item in items:
            self.add(item)


def _tokenize(text: str) -> list:
    # 原版: [\p{Alphabetic}]+|\p{Nd}+  -> 字母序列或数字序列，小写
    return [m.group(0).lower() for m in re.finditer(r"[^\W\d_]+|\d+", text, re.UNICODE)]


def _ngrams(text: str, length: int) -> list:
    if len(text) < length:
        return []
    return [text[i:i + length] for i in range(0, len(text) - length + 1)]
