# -*- coding: utf-8 -*-
"""Relay 数据模型 —— 1:1 移植自原版 Swift Codable 结构。

对应原版文件:
- Sources/JarvisSwift/Message.swift
- Sources/JarvisSwift/Memory/MemoryModels.swift
- Sources/JarvisSwift/Providers/ModelBackend.swift (统一模型层)
- Sources/JarvisSwift/Search/RelaySearchProvider.swift
- Sources/JarvisSwift/Agent/RelayAgentEngine.swift
字段名/JSON 键名与原版完全一致，保证 macOS <-> Windows 数据迁移兼容。
"""
from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass, field
from enum import Enum

from .swiftjson import encode_date, decode_date, encode_uuid, decode_uuid


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


# ---------------------------------------------------------------------------
# 聊天消息（原版 Message.swift）
# ---------------------------------------------------------------------------
@dataclass
class Message:
    id: uuid.UUID
    text: str
    isUser: bool
    timestamp: dt.datetime

    def __init__(self, id: uuid.UUID | None = None, text: str = "", isUser: bool = False,
                 timestamp: dt.datetime | None = None):
        self.id = id or new_id()
        self.text = text
        self.isUser = isUser
        self.timestamp = timestamp or now()

    def to_swift_dict(self) -> dict:
        return {"id": encode_uuid(self.id), "text": self.text, "isUser": self.isUser,
                "timestamp": encode_date(self.timestamp)}

    @staticmethod
    def from_swift_dict(d: dict) -> "Message":
        return Message(id=decode_uuid(d.get("id")), text=d.get("text", ""),
                       isUser=bool(d.get("isUser", False)),
                       timestamp=decode_date(d.get("timestamp")))


# ---------------------------------------------------------------------------
# 记忆系统（原版 MemoryModels.swift）
# ---------------------------------------------------------------------------
class MemoryCategory(str, Enum):
    userPreference = "userPreference"
    projectDecision = "projectDecision"
    importantFact = "importantFact"
    longTermTask = "longTermTask"
    conversation = "conversation"
    other = "other"


@dataclass
class Conversation:
    id: uuid.UUID
    title: str
    createdAt: dt.datetime
    updatedAt: dt.datetime
    messages: list

    def __init__(self, id: uuid.UUID | None = None, title: str = "新对话",
                 createdAt: dt.datetime | None = None, updatedAt: dt.datetime | None = None,
                 messages: list | None = None):
        self.id = id or new_id()
        self.title = title
        self.createdAt = createdAt or now()
        self.updatedAt = updatedAt or now()
        self.messages = messages if messages is not None else []

    def to_swift_dict(self) -> dict:
        return {"id": encode_uuid(self.id), "title": self.title,
                "createdAt": encode_date(self.createdAt), "updatedAt": encode_date(self.updatedAt),
                "messages": [m.to_swift_dict() for m in self.messages]}

    @staticmethod
    def from_swift_dict(d: dict) -> "Conversation":
        return Conversation(id=decode_uuid(d.get("id")), title=d.get("title", "新对话"),
                            createdAt=decode_date(d.get("createdAt")),
                            updatedAt=decode_date(d.get("updatedAt")),
                            messages=[Message.from_swift_dict(m) for m in d.get("messages", [])])


@dataclass
class MemoryEntry:
    id: uuid.UUID
    content: str
    category: MemoryCategory
    createdAt: dt.datetime
    updatedAt: dt.datetime
    importance: float
    tags: list
    sourceConversationID: uuid.UUID | None

    def __init__(self, id: uuid.UUID | None = None, content: str = "",
                 category: MemoryCategory = MemoryCategory.other,
                 createdAt: dt.datetime | None = None, updatedAt: dt.datetime | None = None,
                 importance: float = 0.5, tags: list | None = None,
                 sourceConversationID: uuid.UUID | None = None):
        self.id = id or new_id()
        self.content = content
        self.category = category
        self.createdAt = createdAt or now()
        self.updatedAt = updatedAt or now()
        self.importance = importance
        self.tags = tags if tags is not None else []
        self.sourceConversationID = sourceConversationID

    def to_swift_dict(self) -> dict:
        d = {"id": encode_uuid(self.id), "content": self.content,
             "category": self.category.value,
             "createdAt": encode_date(self.createdAt), "updatedAt": encode_date(self.updatedAt),
             "importance": self.importance, "tags": list(self.tags)}
        if self.sourceConversationID is not None:
            d["sourceConversationID"] = encode_uuid(self.sourceConversationID)
        return d

    @staticmethod
    def from_swift_dict(d: dict) -> "MemoryEntry":
        return MemoryEntry(
            id=decode_uuid(d.get("id")), content=d.get("content", ""),
            category=MemoryCategory(d.get("category", "other")),
            createdAt=decode_date(d.get("createdAt")), updatedAt=decode_date(d.get("updatedAt")),
            importance=float(d.get("importance", 0.5)), tags=list(d.get("tags", [])),
            sourceConversationID=decode_uuid(d.get("sourceConversationID")))


class MemorySource(str, Enum):
    memory = "memory"
    conversation = "conversation"


@dataclass
class RetrievalResult:
    id: uuid.UUID
    content: str
    score: float
    source: MemorySource


@dataclass
class IndexedMemory:
    id: uuid.UUID
    content: str
    tokens: set
    ngrams: set
    metadata: MemorySource

    def __init__(self, id: uuid.UUID, content: str, metadata: MemorySource):
        self.id = id
        self.content = content
        self.metadata = metadata
        lower = content.lower()
        self.tokens = set(_tokenize(lower))
        self.ngrams = set(_ngrams(lower, 3))


# 原版 tokenize: [\p{Alphabetic}]+|\p{Nd}+ (字母序列或数字序列，全部小写)
def _tokenize(text: str) -> list:
    import re
    return [m.group(0).lower() for m in re.finditer(r"[^\W\d_]+|\d+", text, re.UNICODE)]


# 原版 ngrams: 字符级 3-gram
def _ngrams(text: str, length: int) -> list:
    if len(text) < length:
        return []
    return [text[i:i + length] for i in range(0, len(text) - length + 1)]


# ---------------------------------------------------------------------------
# 统一模型层（原版 ModelBackend.swift）
# ---------------------------------------------------------------------------
class Capability(str, Enum):
    chat = "chat"
    vision = "vision"
    audio = "audio"
    toolCalling = "toolCalling"
    streaming = "streaming"


class MessageRole(str, Enum):
    system = "system"
    user = "user"
    assistant = "assistant"
    tool = "tool"


@dataclass
class Attachment:
    id: uuid.UUID
    type: str            # image, audio, file
    mimeType: str | None
    data: bytes
    url: str | None

    def __init__(self, id: uuid.UUID | None = None, type: str = "", mimeType: str | None = None,
                 data: bytes = b"", url: str | None = None):
        self.id = id or new_id()
        self.type = type
        self.mimeType = mimeType
        self.data = data
        self.url = url


@dataclass
class Model:
    id: str
    name: str
    provider: str
    capabilities: list
    contextWindow: int | None
    maxTokens: int | None

    def to_swift_dict(self) -> dict:
        d = {"id": self.id, "name": self.name, "provider": self.provider,
             "capabilities": [c.value for c in self.capabilities]}
        if self.contextWindow is not None:
            d["contextWindow"] = self.contextWindow
        if self.maxTokens is not None:
            d["maxTokens"] = self.maxTokens
        return d

    @staticmethod
    def from_swift_dict(d: dict) -> "Model":
        return Model(id=d.get("id", ""), name=d.get("name", ""), provider=d.get("provider", ""),
                     capabilities=[Capability(c) for c in d.get("capabilities", [])],
                     contextWindow=d.get("contextWindow"), maxTokens=d.get("maxTokens"))


@dataclass
class Tool:
    id: str
    name: str
    description: str
    parameters: "ToolParameters"

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "description": self.description,
                "parameters": self.parameters.to_dict()}


@dataclass
class ToolParameters:
    type: str = "object"
    properties: dict | None = None
    required: list | None = None

    def to_dict(self) -> dict:
        d = {"type": self.type}
        if self.properties:
            d["properties"] = {k: v.to_dict() for k, v in self.properties.items()}
        if self.required:
            d["required"] = list(self.required)
        return d


@dataclass
class ToolProperty:
    type: str
    description: str | None = None
    enumValues: list | None = None
    items: list | None = None

    def to_dict(self) -> dict:
        d = {"type": self.type}
        if self.description:
            d["description"] = self.description
        if self.enumValues:
            d["enum"] = list(self.enumValues)
        if self.items:
            d["items"] = [i.to_dict() for i in self.items]
        return d


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON string


@dataclass
class Usage:
    promptTokens: int
    completionTokens: int
    totalTokens: int


@dataclass
class Response:
    id: str
    model: str
    content: str
    toolCalls: list | None
    usage: Usage | None
    finishReason: str | None


# 统一事件流（原版 StreamEvent）
class StreamEventType(str, Enum):
    token = "token"
    toolCall = "toolCall"
    complete = "complete"
    error = "error"


@dataclass
class StreamEvent:
    type: StreamEventType
    token: str | None = None
    toolCall: ToolCall | None = None
    response: Response | None = None
    error: str | None = None


# 统一后端消息（原版 Agent/Backends 使用的 role/content 消息）
@dataclass
class ChatMessage:
    role: MessageRole
    content: str
    toolCalls: list | None = None
    toolCallId: str | None = None


@dataclass
class ChatOptions:
    temperature: float | None
    topP: float | None
    maxTokens: int | None
    stop: list | None
    stream: bool
    systemPrompt: str | None

    def __init__(self, temperature: float | None = 0.7, topP: float | None = 1.0,
                 maxTokens: int | None = None, stop: list | None = None,
                 stream: bool = True, systemPrompt: str | None = None):
        self.temperature = temperature
        self.topP = topP
        self.maxTokens = maxTokens
        self.stop = stop
        self.stream = stream
        self.systemPrompt = systemPrompt


# ---------------------------------------------------------------------------
# Provider（原版 ModelBackend.swift）
# ---------------------------------------------------------------------------
class ProviderType(str, Enum):
    openai = "openai"
    google = "google"
    groq = "groq"
    deepseek = "deepseek"
    anthropic = "anthropic"
    openaiCompatible = "openaiCompatible"
    custom = "custom"
    mlx = "mlx"
    llamaCpp = "llamaCpp"
    ollama = "ollama"
    lmStudio = "lmStudio"
    mlc = "mlc"
    localOther = "localOther"

    def display_name(self) -> str:
        return {
            ProviderType.openai: "OpenAI",
            ProviderType.google: "Google (Gemini)",
            ProviderType.groq: "Groq",
            ProviderType.deepseek: "DeepSeek",
            ProviderType.anthropic: "Anthropic (Claude)",
            ProviderType.openaiCompatible: "OpenAI 兼容",
            ProviderType.custom: "自定义",
            ProviderType.mlx: "MLX",
            ProviderType.llamaCpp: "llama.cpp",
            ProviderType.ollama: "Ollama",
            ProviderType.lmStudio: "LM Studio",
            ProviderType.mlc: "MLC",
            ProviderType.localOther: "其他本地",
        }[self]

    # 原版 icon (SF Symbol 名称)，Windows 端由 icons 模块绘制对应图形
    def icon_name(self) -> str:
        return {
            ProviderType.openai: "brain",
            ProviderType.google: "sparkles",
            ProviderType.groq: "bolt",
            ProviderType.deepseek: "magnifyingglass",
            ProviderType.anthropic: "quote.bubble",
            ProviderType.openaiCompatible: "link",
            ProviderType.custom: "gear",
            ProviderType.mlx: "cpu",
            ProviderType.llamaCpp: "terminal",
            ProviderType.ollama: "server.rack",
            ProviderType.lmStudio: "macwindow",
            ProviderType.mlc: "microchip",
            ProviderType.localOther: "desktopcomputer",
        }[self]

    # 原版 color (SwiftUI 系统色)
    def color_name(self) -> str:
        return {
            ProviderType.openai: "green",
            ProviderType.google: "blue",
            ProviderType.groq: "orange",
            ProviderType.deepseek: "purple",
            ProviderType.anthropic: "orange",
            ProviderType.openaiCompatible: "cyan",
            ProviderType.custom: "gray",
            ProviderType.mlx: "mint",
            ProviderType.llamaCpp: "brown",
            ProviderType.ollama: "indigo",
            ProviderType.lmStudio: "teal",
            ProviderType.mlc: "pink",
            ProviderType.localOther: "gray",
        }[self]

    @property
    def is_local(self) -> bool:
        return self in (ProviderType.mlx, ProviderType.llamaCpp, ProviderType.ollama,
                        ProviderType.lmStudio, ProviderType.mlc, ProviderType.localOther)


class AuthType(str, Enum):
    bearer = "Bearer"
    apiKey = "ApiKey"
    custom = "Custom"
    none = "None"


@dataclass
class ProviderConfig:
    id: uuid.UUID
    name: str
    providerType: ProviderType
    baseURL: str
    apiKey: str | None
    authType: AuthType
    customHeaders: dict | None
    enabled: bool
    defaultModel: str | None
    customModels: list | None

    def __init__(self, id: uuid.UUID | None = None, name: str = "",
                 providerType: ProviderType = ProviderType.openai, baseURL: str = "",
                 apiKey: str | None = None, authType: AuthType = AuthType.bearer,
                 customHeaders: dict | None = None, enabled: bool = True,
                 defaultModel: str | None = None, customModels: list | None = None):
        self.id = id or new_id()
        self.name = name
        self.providerType = providerType
        self.baseURL = baseURL
        self.apiKey = apiKey
        self.authType = authType
        self.customHeaders = customHeaders
        self.enabled = enabled
        self.defaultModel = defaultModel
        self.customModels = customModels

    def to_swift_dict(self) -> dict:
        d = {"id": encode_uuid(self.id), "name": self.name,
             "providerType": self.providerType.value, "baseURL": self.baseURL,
             "authType": self.authType.value, "enabled": self.enabled}
        if self.apiKey is not None:
            d["apiKey"] = self.apiKey
        if self.customHeaders is not None:
            d["customHeaders"] = dict(self.customHeaders)
        if self.defaultModel is not None:
            d["defaultModel"] = self.defaultModel
        if self.customModels is not None:
            d["customModels"] = [m.to_swift_dict() for m in self.customModels]
        return d

    @staticmethod
    def from_swift_dict(d: dict) -> "ProviderConfig":
        return ProviderConfig(
            id=decode_uuid(d.get("id")), name=d.get("name", ""),
            providerType=ProviderType(d.get("providerType", "openai")),
            baseURL=d.get("baseURL", ""), apiKey=d.get("apiKey"),
            authType=AuthType(d.get("authType", "Bearer")),
            customHeaders=d.get("customHeaders"), enabled=bool(d.get("enabled", True)),
            defaultModel=d.get("defaultModel"),
            customModels=[Model.from_swift_dict(m) for m in d.get("customModels", [])]
            if d.get("customModels") is not None else None)


# ---------------------------------------------------------------------------
# 搜索系统（原版 RelaySearchProvider.swift）
# ---------------------------------------------------------------------------
@dataclass
class SearchResult:
    id: uuid.UUID
    title: str
    snippet: str
    url: str
    source: str
    timestamp: dt.datetime

    def __init__(self, id: uuid.UUID | None = None, title: str = "", snippet: str = "",
                 url: str = "", source: str = "", timestamp: dt.datetime | None = None):
        self.id = id or new_id()
        self.title = title
        self.snippet = snippet
        self.url = url
        self.source = source
        self.timestamp = timestamp or now()


@dataclass
class SearchOptions:
    maxResults: int
    language: str | None
    region: str | None
    safeSearch: bool

    def __init__(self, maxResults: int = 10, language: str | None = None,
                 region: str | None = None, safeSearch: bool = True):
        self.maxResults = maxResults
        self.language = language
        self.region = region
        self.safeSearch = safeSearch

    def to_swift_dict(self) -> dict:
        d = {"maxResults": self.maxResults, "safeSearch": self.safeSearch}
        if self.language is not None:
            d["language"] = self.language
        if self.region is not None:
            d["region"] = self.region
        return d

    @staticmethod
    def from_swift_dict(d: dict) -> "SearchOptions":
        return SearchOptions(maxResults=int(d.get("maxResults", 10)),
                             language=d.get("language"), region=d.get("region"),
                             safeSearch=bool(d.get("safeSearch", True)))


class SearchProviderType(str, Enum):
    web = "web"
    news = "news"
    images = "images"
    deep = "deep"
    custom = "custom"

    def display_name(self) -> str:
        return {
            SearchProviderType.web: "网页搜索",
            SearchProviderType.news: "新闻搜索",
            SearchProviderType.images: "图片搜索",
            SearchProviderType.deep: "深度搜索",
            SearchProviderType.custom: "自定义",
        }[self]

    def icon_name(self) -> str:
        return {
            SearchProviderType.web: "globe",
            SearchProviderType.news: "newspaper",
            SearchProviderType.images: "photo",
            SearchProviderType.deep: "magnifyingglass.circle",
            SearchProviderType.custom: "gear",
        }[self]

    def color_name(self) -> str:
        return {
            SearchProviderType.web: "blue",
            SearchProviderType.news: "orange",
            SearchProviderType.images: "purple",
            SearchProviderType.deep: "indigo",
            SearchProviderType.custom: "gray",
        }[self]


@dataclass
class SearchProviderConfig:
    id: uuid.UUID
    name: str
    providerType: SearchProviderType
    baseURL: str
    apiKey: str | None
    authType: AuthType
    customHeaders: dict | None
    enabled: bool
    defaultOptions: SearchOptions

    def __init__(self, id: uuid.UUID | None = None, name: str = "",
                 providerType: SearchProviderType = SearchProviderType.web, baseURL: str = "",
                 apiKey: str | None = None, authType: AuthType = AuthType.bearer,
                 customHeaders: dict | None = None, enabled: bool = True,
                 defaultOptions: SearchOptions | None = None):
        self.id = id or new_id()
        self.name = name
        self.providerType = providerType
        self.baseURL = baseURL
        self.apiKey = apiKey
        self.authType = authType
        self.customHeaders = customHeaders
        self.enabled = enabled
        self.defaultOptions = defaultOptions if defaultOptions is not None else SearchOptions()

    def to_swift_dict(self) -> dict:
        d = {"id": encode_uuid(self.id), "name": self.name,
             "providerType": self.providerType.value, "baseURL": self.baseURL,
             "authType": self.authType.value, "enabled": self.enabled,
             "defaultOptions": self.defaultOptions.to_swift_dict()}
        if self.apiKey is not None:
            d["apiKey"] = self.apiKey
        if self.customHeaders is not None:
            d["customHeaders"] = dict(self.customHeaders)
        return d

    @staticmethod
    def from_swift_dict(d: dict) -> "SearchProviderConfig":
        return SearchProviderConfig(
            id=decode_uuid(d.get("id")), name=d.get("name", ""),
            providerType=SearchProviderType(d.get("providerType", "web")),
            baseURL=d.get("baseURL", ""), apiKey=d.get("apiKey"),
            authType=AuthType(d.get("authType", "Bearer")),
            customHeaders=d.get("customHeaders"), enabled=bool(d.get("enabled", True)),
            defaultOptions=SearchOptions.from_swift_dict(d.get("defaultOptions", {})))


# ---------------------------------------------------------------------------
# Agent（原版 RelayAgentEngine.swift）
# ---------------------------------------------------------------------------
class AgentStateKind(str, Enum):
    idle = "idle"
    observing = "observing"
    planning = "planning"
    acting = "acting"
    verifying = "verifying"
    recovering = "recovering"
    completed = "completed"
    failed = "failed"

    # 原版 stateText
    def state_text(self) -> str:
        return {
            AgentStateKind.idle: "就绪",
            AgentStateKind.observing: "观察中",
            AgentStateKind.planning: "规划中",
            AgentStateKind.acting: "执行中",
            AgentStateKind.verifying: "验证中",
            AgentStateKind.recovering: "恢复中",
            AgentStateKind.completed: "完成",
            AgentStateKind.failed: "失败",
        }[self]


class ActionType(str, Enum):
    observe = "observe"
    click = "click"
    type = "type"
    keyPress = "keyPress"
    scroll = "scroll"
    openApp = "openApp"
    closeApp = "closeApp"
    openFile = "openFile"
    saveFile = "saveFile"
    runCommand = "runCommand"
    search = "search"
    wait = "wait"
    custom = "custom"


class ActionStatus(str, Enum):
    pending = "pending"
    executing = "executing"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


@dataclass
class AgentAction:
    id: uuid.UUID
    type: ActionType
    description: str
    parameters: dict
    timestamp: dt.datetime
    status: ActionStatus
    result: str | None
    error: str | None

    def __init__(self, id: uuid.UUID | None = None, type: ActionType = ActionType.custom,
                 description: str = "", parameters: dict | None = None,
                 timestamp: dt.datetime | None = None):
        self.id = id or new_id()
        self.type = type
        self.description = description
        self.parameters = dict(parameters) if parameters is not None else {}
        self.timestamp = timestamp or now()
        self.status = ActionStatus.pending
        self.result = None
        self.error = None


@dataclass
class AgentTask:
    id: uuid.UUID
    goal: str
    state: str            # AgentStateKind.value, failed 时携带错误文本（原版 .failed(String)）
    failedError: str | None
    actions: list
    currentActionIndex: int
    createdAt: dt.datetime
    updatedAt: dt.datetime
    context: dict

    def __init__(self, id: uuid.UUID | None = None, goal: str = ""):
        self.id = id or new_id()
        self.goal = goal
        self.state = AgentStateKind.idle.value
        self.failedError = None
        self.actions = []
        self.currentActionIndex = 0
        self.createdAt = now()
        self.updatedAt = now()
        self.context = {}

    @property
    def current_action(self):
        if self.currentActionIndex >= len(self.actions):
            return None
        return self.actions[self.currentActionIndex]

    @property
    def is_completed(self) -> bool:
        return self.state == AgentStateKind.completed.value

    @property
    def has_failed(self) -> bool:
        return self.state == AgentStateKind.failed.value


@dataclass
class WindowInfo:
    appName: str
    windowTitle: str
    bounds: dict   # {"x":..,"y":..,"width":..,"height":..}（原版 CGRect）
    isActive: bool


@dataclass
class SystemInfo:
    cpuUsage: float
    memoryUsage: float
    diskSpace: int


@dataclass
class Observation:
    timestamp: dt.datetime
    screenSnapshot: bytes | None
    activeApp: str | None
    openWindows: list
    clipboardContent: str | None
    selectedText: str | None
    systemInfo: SystemInfo
