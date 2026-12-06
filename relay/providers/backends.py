# -*- coding: utf-8 -*-
"""模型后端 —— 1:1 移植自原版 CloudBackends.swift + LocalBackends.swift。

包括:
- OpenAICompatibleBackend（含 Groq/DeepSeek 子类，SSE 流解析与原版逐行一致）
- GoogleBackend / AnthropicBackend（原版为占位实现，按原样复刻：返回占位文本）
- LocalBackend 基类 + MLX/llama.cpp/Ollama/LM Studio/MLC/其他本地
"""
from __future__ import annotations

import json
import uuid

import httpx

from ..models import (Capability, ChatMessage, ChatOptions, Model, ProviderConfig,
                      ProviderType, Response, StreamEvent, StreamEventType, ToolCall)

# ---------------------------------------------------------------------------
# 云后端基类（OpenAI 兼容）—— 原版 OpenAICompatibleBackend
# ---------------------------------------------------------------------------
class OpenAICompatibleBackend:
    def __init__(self, config: ProviderConfig):
        self.name = config.name
        self.provider_type = config.providerType
        self._config = config
        self._session = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=15.0))
        self.supported_capabilities = [Capability.chat, Capability.toolCalling, Capability.streaming]

    def _url(self, path: str) -> str:
        # 原版 baseURL.appendingPathComponent(path)
        return self._config.baseURL.rstrip("/") + "/" + path

    def _auth_headers(self, headers: dict):
        # 原版 addAuthHeaders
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

    async def models(self) -> list:
        url = self._url("models")
        headers = {}
        self._auth_headers(headers)
        resp = await self._session.get(url, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return [Model(id=m.get("id", ""), name=m.get("id", ""), provider=self.name,
                      capabilities=self.supported_capabilities,
                      contextWindow=None, maxTokens=None) for m in data.get("data", [])]

    async def chat(self, messages, attachments, tools, options: ChatOptions):
        url = self._url("chat/completions")
        headers = {"Content-Type": "application/json"}
        self._auth_headers(headers)

        # 原版请求体构建
        msgs = []
        for msg in messages:
            m = {"role": msg.role.value, "content": msg.content}
            if msg.toolCalls:
                m["tool_calls"] = [{"id": tc.id, "type": "function",
                                    "function": {"name": tc.name, "arguments": tc.arguments}}
                                   for tc in msg.toolCalls]
            if msg.toolCallId:
                m["tool_call_id"] = msg.toolCallId
            msgs.append(m)

        body = {
            "model": self._config.defaultModel or "gpt-3.5-turbo",
            "messages": msgs,
            "temperature": options.temperature if options.temperature is not None else 0.7,
            "top_p": options.topP if options.topP is not None else 1.0,
            "stream": options.stream,
        }
        if options.maxTokens is not None:
            body["max_tokens"] = options.maxTokens
        if options.stop is not None:
            body["stop"] = options.stop
        if tools:
            body["tools"] = [{"type": "function",
                              "function": {"name": t.name, "description": t.description,
                                           "parameters": t.parameters.to_dict()}} for t in tools]
        if options.systemPrompt is not None:
            body["messages"] = [{"role": "system", "content": options.systemPrompt}] + body["messages"]

        req = self._session.build_request("POST", url, headers=headers, json=body)
        resp = await self._session.send(req, stream=True)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"ModelBackend HTTP {resp.status_code}")

        async for ev in self._parse_openai_sse(resp, self._config.defaultModel or ""):
            yield ev

    async def _parse_openai_sse(self, resp, model_name):
        # 原版逐字节 SSE 解析：按行切分，trim 后以 "data: " 开头
        buffer = ""
        async for chunk in resp.aiter_bytes():
            buffer += chunk.decode("utf-8", errors="replace")
            lines = buffer.split("\n")
            buffer = lines[-1]
            for line in lines[:-1]:
                trimmed = line.strip()
                if trimmed.startswith("data: "):
                    payload = trimmed[6:]
                    if payload.strip() == "[DONE]":
                        continue
                    try:
                        data = json.loads(payload)
                    except ValueError:
                        continue
                    choices = data.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            yield StreamEvent(type=StreamEventType.token, token=content)
                        for tc in delta.get("tool_calls") or []:
                            func = tc.get("function") or {}
                            name = func.get("name")
                            args = func.get("arguments")
                            if name and args is not None:
                                yield StreamEvent(
                                    type=StreamEventType.toolCall,
                                    toolCall=ToolCall(id=tc.get("id") or str(uuid.uuid4()),
                                                      name=name, arguments=args))
        yield StreamEvent(type=StreamEventType.complete,
                          response=Response(id=str(uuid.uuid4()), model=model_name,
                                            content="", toolCalls=None, usage=None,
                                            finishReason="stop"))

    def supports(self, capability: Capability) -> bool:
        return capability in self.supported_capabilities


class GroqBackend(OpenAICompatibleBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.groq


class DeepSeekBackend(OpenAICompatibleBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.deepseek


# ---------------------------------------------------------------------------
# Google (Gemini) —— 原版为占位实现，按原样复刻
# ---------------------------------------------------------------------------
class GoogleBackend:
    name: str
    provider_type = ProviderType.google
    supported_capabilities = [Capability.chat, Capability.vision, Capability.streaming]

    def __init__(self, config: ProviderConfig):
        self.name = config.name
        self._config = config

    async def models(self) -> list:
        return [Model(id="gemini-pro", name="Gemini Pro", provider=self.name,
                      capabilities=self.supported_capabilities, contextWindow=32768,
                      maxTokens=8192)]

    async def chat(self, messages, attachments, tools, options: ChatOptions):
        yield StreamEvent(type=StreamEventType.complete,
                          response=Response(id=str(uuid.uuid4()), model="gemini-pro",
                                            content="[Google backend placeholder]",
                                            toolCalls=None, usage=None, finishReason="stop"))

    def supports(self, capability: Capability) -> bool:
        return capability in self.supported_capabilities


# ---------------------------------------------------------------------------
# Anthropic (Claude) —— 原版为占位实现，按原样复刻
# ---------------------------------------------------------------------------
class AnthropicBackend:
    name: str
    provider_type = ProviderType.anthropic
    supported_capabilities = [Capability.chat, Capability.toolCalling, Capability.streaming]

    def __init__(self, config: ProviderConfig):
        self.name = config.name
        self._config = config

    async def models(self) -> list:
        return [Model(id="claude-3-opus", name="Claude 3 Opus", provider=self.name,
                      capabilities=self.supported_capabilities, contextWindow=200000,
                      maxTokens=4096)]

    async def chat(self, messages, attachments, tools, options: ChatOptions):
        yield StreamEvent(type=StreamEventType.complete,
                          response=Response(id=str(uuid.uuid4()), model="claude-3-opus",
                                            content="[Anthropic backend placeholder]",
                                            toolCalls=None, usage=None, finishReason="stop"))

    def supports(self, capability: Capability) -> bool:
        return capability in self.supported_capabilities


# ---------------------------------------------------------------------------
# 本地后端基类 —— 原版 LocalBackend
# ---------------------------------------------------------------------------
class LocalBackend:
    def __init__(self, config: ProviderConfig):
        self.name = config.name
        self.provider_type = config.providerType
        self._config = config
        self._session = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=15.0))
        self.supported_capabilities = [Capability.chat, Capability.streaming]

    def _url(self, path: str) -> str:
        return self._config.baseURL.rstrip("/") + "/" + path

    async def models(self) -> list:
        # 原版: 尝试解析 OpenAI 兼容格式，兜底 customModels
        try:
            resp = await self._session.get(self._url("models"))
            data = resp.json()
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                return [Model(id=m.get("id", ""), name=m.get("id", ""), provider=self.name,
                              capabilities=self.supported_capabilities,
                              contextWindow=None, maxTokens=None)
                        for m in data["data"] if isinstance(m, dict) and "id" in m]
        except Exception:
            pass
        return self._config.customModels or []

    async def chat(self, messages, attachments, tools, options: ChatOptions):
        # 原版: URL 无效 -> 抛 "Invalid base URL"
        if not self._config.baseURL:
            raise RuntimeError("Invalid base URL")
        url = self._url("chat/completions")
        headers = {"Content-Type": "application/json"}

        msgs = []
        for msg in messages:
            m = {"role": msg.role.value, "content": msg.content}
            if msg.toolCalls:
                m["tool_calls"] = [{"id": tc.id, "type": "function",
                                    "function": {"name": tc.name, "arguments": tc.arguments}}
                                   for tc in msg.toolCalls]
            if msg.toolCallId:
                m["tool_call_id"] = msg.toolCallId
            msgs.append(m)

        body = {
            "model": self._config.defaultModel or "local-model",
            "messages": msgs,
            "temperature": options.temperature if options.temperature is not None else 0.7,
            "top_p": options.topP if options.topP is not None else 1.0,
            "stream": options.stream,
        }
        if options.maxTokens is not None:
            body["max_tokens"] = options.maxTokens
        if options.stop is not None:
            body["stop"] = options.stop
        if tools:
            body["tools"] = [{"type": "function",
                              "function": {"name": t.name, "description": t.description,
                                           "parameters": t.parameters.to_dict()}} for t in tools]
        if options.systemPrompt is not None:
            body["messages"] = [{"role": "system", "content": options.systemPrompt}] + body["messages"]

        req = self._session.build_request("POST", url, headers=headers, json=body)
        resp = await self._session.send(req, stream=True)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"LocalBackend HTTP {resp.status_code}")

        # 原版本地后端: 不 trim，直接检查 "data: " 前缀（与原版一致）
        buffer = ""
        async for chunk in resp.aiter_bytes():
            buffer += chunk.decode("utf-8", errors="replace")
            lines = buffer.split("\n")
            buffer = lines[-1]
            for line in lines[:-1]:
                if line.startswith("data: "):
                    payload = line[6:]
                    try:
                        data = json.loads(payload)
                    except ValueError:
                        continue
                    choices = data.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            yield StreamEvent(type=StreamEventType.token, token=content)
                        for tc in delta.get("tool_calls") or []:
                            func = tc.get("function") or {}
                            name = func.get("name")
                            args = func.get("arguments")
                            if name and args is not None:
                                yield StreamEvent(
                                    type=StreamEventType.toolCall,
                                    toolCall=ToolCall(id=tc.get("id") or str(uuid.uuid4()),
                                                      name=name, arguments=args))
        yield StreamEvent(type=StreamEventType.complete,
                          response=Response(id=str(uuid.uuid4()),
                                            model=self._config.defaultModel or "local",
                                            content="", toolCalls=None, usage=None,
                                            finishReason="stop"))

    def supports(self, capability: Capability) -> bool:
        return capability in self.supported_capabilities


class MLXBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.mlx


class LlamaCppBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.llamaCpp


class OllamaBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.ollama

    async def models(self) -> list:
        # 原版: GET /api/tags -> {"models":[{"name":...}]}
        try:
            resp = await self._session.get(self._url("api/tags"))
            data = resp.json()
            return [Model(id=m.get("name", ""), name=m.get("name", ""), provider=self.name,
                          capabilities=self.supported_capabilities,
                          contextWindow=None, maxTokens=None) for m in data.get("models", [])]
        except Exception:
            return self._config.customModels or []

    async def chat(self, messages, attachments, tools, options: ChatOptions):
        if not self._config.baseURL:
            raise RuntimeError("Invalid base URL")
        url = self._url("api/chat")
        headers = {"Content-Type": "application/json"}
        body = {
            "model": self._config.defaultModel or "llama2",
            "messages": [{"role": msg.role.value, "content": msg.content} for msg in messages],
            "stream": options.stream,
            "options": {"temperature": options.temperature if options.temperature is not None else 0.7,
                        "top_p": options.topP if options.topP is not None else 1.0},
        }
        if options.maxTokens is not None:
            body["options"]["num_predict"] = options.maxTokens

        req = self._session.build_request("POST", url, headers=headers, json=body)
        resp = await self._session.send(req, stream=True)
        if not (200 <= resp.status_code < 300):
            raise RuntimeError(f"OllamaBackend HTTP {resp.status_code}")

        # 原版: 每行整体解析 JSON（无 "data: " 前缀）
        buffer = ""
        async for chunk in resp.aiter_bytes():
            buffer += chunk.decode("utf-8", errors="replace")
            lines = buffer.split("\n")
            buffer = lines[-1]
            for line in lines[:-1]:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                message = data.get("message") or {}
                content = message.get("content")
                if isinstance(content, str) and content:
                    yield StreamEvent(type=StreamEventType.token, token=content)
        yield StreamEvent(type=StreamEventType.complete,
                          response=Response(id=str(uuid.uuid4()),
                                            model=self._config.defaultModel or "ollama",
                                            content="", toolCalls=None, usage=None,
                                            finishReason="stop"))


class LMStudioBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.lmStudio


class MLCBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.mlc


class LocalOtherBackend(LocalBackend):
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.provider_type = ProviderType.localOther
