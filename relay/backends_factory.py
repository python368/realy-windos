# -*- coding: utf-8 -*-
"""后端工厂 —— 对应原版 ProviderManager.createBackend / SearchManager.createBackend 的 switch。"""
from __future__ import annotations

from .models import ProviderConfig, ProviderType, SearchProviderConfig, SearchProviderType


def create_model_backend(config: ProviderConfig):
    from .providers.backends import (AnthropicBackend, DeepSeekBackend, GoogleBackend,
                                     GroqBackend, LlamaCppBackend, LMStudioBackend,
                                     MLCBackend, MLXBackend, OllamaBackend,
                                     OpenAICompatibleBackend, LocalOtherBackend)
    t = config.providerType
    if t in (ProviderType.openai, ProviderType.groq, ProviderType.deepseek,
             ProviderType.openaiCompatible, ProviderType.custom):
        if t == ProviderType.groq:
            return GroqBackend(config)
        if t == ProviderType.deepseek:
            return DeepSeekBackend(config)
        return OpenAICompatibleBackend(config)
    if t == ProviderType.google:
        return GoogleBackend(config)
    if t == ProviderType.anthropic:
        return AnthropicBackend(config)
    if t == ProviderType.mlx:
        return MLXBackend(config)
    if t == ProviderType.llamaCpp:
        return LlamaCppBackend(config)
    if t == ProviderType.ollama:
        return OllamaBackend(config)
    if t == ProviderType.lmStudio:
        return LMStudioBackend(config)
    if t == ProviderType.mlc:
        return MLCBackend(config)
    if t == ProviderType.localOther:
        return LocalOtherBackend(config)
    raise ValueError(f"未知 Provider 类型: {t}")


def create_search_backend(config: SearchProviderConfig):
    from .search.backends import (CustomSearchBackend, DeepSearchBackend,
                                  ImageSearchBackend, NewsSearchBackend, WebSearchBackend)
    t = config.providerType
    if t == SearchProviderType.web:
        return WebSearchBackend(config)
    if t == SearchProviderType.news:
        return NewsSearchBackend(config)
    if t == SearchProviderType.images:
        return ImageSearchBackend(config)
    if t == SearchProviderType.deep:
        return DeepSearchBackend(config)
    if t == SearchProviderType.custom:
        return CustomSearchBackend(config)
    raise ValueError(f"未知搜索类型: {t}")
