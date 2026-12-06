# 01 分析文档：Provider 系统 / 搜索系统 / Agent 引擎 / 自动化层

> 分析对象：Jarvis-Swift（macOS 原版）中 Providers、Search、Agent、Automation 四组共 9 个源文件。
> 目标：为 Realy（Jarvis-Swift）Windows 版 PySide6 移植提供 1:1 功能、UI、交互、数据格式依据。
> 约定：本文件为唯一的交付文档；所有用户可见字符串（按钮、标签、提示、错误信息）均逐字原文引用，不翻译、不改写。

---

# 一、Provider 系统

## 1.1 核心数据类型（Sources\JarvisSwift\Providers\ModelBackend.swift）

### 1.1.1 Capability（模型能力，行 5-11）

Swift enum，String rawValue + Codable + CaseIterable。JSON 序列化时值为 rawValue 字符串。

| 枚举 case | rawValue（= JSON 值） | 含义 |
|---|---|---|
| chat | "chat" | 对话 |
| vision | "vision" | 视觉 |
| audio | "audio" | 音频 |
| toolCalling | "toolCalling" | 工具调用 |
| streaming | "streaming" | 流式输出 |

### 1.1.2 MessageRole（消息角色，行 14-19）

| case | rawValue（= JSON 值） |
|---|---|
| system | "system" |
| user | "user" |
| assistant | "assistant" |
| tool | "tool" |

### 1.1.3 Attachment（统一附件，行 22-36）

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| id | UUID | UUID()（随机） | 唯一标识 |
| type | String | 无默认（必填） | 注释说明取值：image, audio, file |
| mimeType | String? | nil | MIME 类型 |
| data | Data | 无默认（必填） | 二进制内容 |
| url | URL? | nil | 可选 URL |

Codable 为合成实现：JSON 键 = 属性名（id,type,mimeType,data,url），无自定义 CodingKeys。Data 默认按 base64 编码为字符串，UUID 编码为 UUID 字符串，URL 编码为绝对 URL 字符串。

### 1.1.4 Model（统一模型信息，行 39-46）

| 字段 | 类型 | 默认值 |
|---|---|---|
| id | String | 无默认（必填） |
| name | String | 无默认 |
| provider | String | 无默认 |
| capabilities | [Capability] | 无默认 |
| contextWindow | Int? | 无默认 |
| maxTokens | Int? | 无默认 |

### 1.1.5 Tool / ToolParameters / ToolProperty / ToolCall（工具定义，行 49-81）

| 类型 | 字段 | 类型 | 备注 |
|---|---|---|---|
| Tool | id | String | |
| | name | String | |
| | description | String | |
| | parameters | ToolParameters | |
| ToolParameters | type | String | 注释："object" |
| | properties | [String: ToolProperty] | 字典 |
| | required | [String]? | 可选 |
| ToolProperty | type | String | |
| | description | String? | |
| | enumValues | [String]? | ⚠️ 唯一有自定义 CodingKeys 的类型：JSON 键为 "enum"（行 70-73），其余键为 type/description/items |
| | items | [ToolProperty]? | |
| ToolCall | id | String | |
| | name | String | |
| | arguments | String | 注释：JSON string（字符串形式的 JSON） |

### 1.1.6 StreamEvent（统一事件流，行 84-89）

Swift 关联值枚举，Codable 为合成实现（Swift 默认 enum 编码格式，如 {"token":{"_0":"..."}} 之类）。4 种事件：

1. token(String) — 增量文本 token
2. toolCall(ToolCall) — 工具调用
3. complete(Response) — 完成
4. error(String) — 错误

> 移植注意：StreamEvent 通常只在线程内传递、不落盘（本批文件中无任何持久化它），可简化为 Python 事件对象；若跨端兼容需按 Swift 默认格式复刻，请与其他团队确认。

### 1.1.7 Response / Usage（响应与用量，行 92-106）

| Response 字段 | 类型 | Usage 字段 | 类型 |
|---|---|---|---|
| id | String | promptTokens | Int |
| model | String | completionTokens | Int |
| content | String | totalTokens | Int |
| toolCalls | [ToolCall]? | | |
| usage | Usage? | | |
| finishReason | String? | | |

JSON 键 = 属性名，无自定义 CodingKeys。

### 1.1.8 ChatOptions（聊天选项，行 125-141）

| 字段 | 类型 | 默认值 |
|---|---|---|
| temperature | Double? | 0.7 |
| topP | Double? | 1.0 |
| maxTokens | Int? | nil |
| stop | [String]? | nil |
| stream | Bool | true |
| systemPrompt | String? | nil |

### 1.1.9 ProviderType（Provider 类型，行 144-158）

13 个 case，rawValue 即 JSON 值：openai、google、groq、deepseek、anthropic、openaiCompatible、custom、mlx、llamaCpp、ollama、lmStudio、mlc、localOther。其中 custom（.custom = "custom"）在 ProviderManager.createBackend 中走 OpenAICompatibleBackend。

### 1.1.10 ProviderConfig（Provider 配置，可持久化，行 161-185）

| 字段 | 类型 | 默认值 | JSON 键（合成 Codable，=属性名） |
|---|---|---|---|
| id | UUID | UUID() | id（UUID 字符串） |
| name | String | 必填 | name |
| providerType | ProviderType | 必填 | providerType（rawValue） |
| baseURL | String | 必填 | baseURL |
| apiKey | String? | nil | apiKey |
| authType | AuthType | .bearer | authType |
| customHeaders | [String: String]? | nil | customHeaders |
| enabled | Bool | true | enabled |
| defaultModel | String? | nil | defaultModel |
| customModels | [Model]? | nil | customModels |

### 1.1.11 AuthType（认证类型，行 188-193）

⚠️ rawValue 是首字母大写的显示文案，同时用作分段选择器的标签与 JSON 值：

| case | rawValue（= 分段标签 = JSON 值） |
|---|---|
| bearer | "Bearer" |
| apiKey | "ApiKey" |
| custom | "Custom" |
| none | "None" |

### 1.1.12 ProviderManager（Provider 管理器，行 196-317）

@MainActor final class ProviderManager: ObservableObject。移植到 PySide6 时对应一个 QObject 单例（信号驱动）。

- 发布属性：@Published var providers: [ProviderConfig] = []；@Published var selectedProviderID: UUID?。
- 持久化路径：Application Support/Relay/Providers.json（行 211-214），即 {用户 Application Support 目录}/Relay/Providers.json，目录不存在时自动创建。
- **持久化时机**：$providers.sink { persist() }（行 208）——providers 数组任何一次变化都立即全量重写 JSON。
- 数据格式：顶层是 [ProviderConfig] JSON 数组（非包壳对象）。
- load()（行 283-299）：文件存在则 JSONDecoder().decode([ProviderConfig].self)；解码成功后为每个 enabled == true 的配置创建 backend；selectedProviderID = 第一个 enabled 的 provider。解码失败仅 print 错误："⚠️ Provider 加载失败: \(error)"（无用户可见弹窗，providers 保持空数组）。
- persist() 失败仅 print："⚠️ Provider 持久化失败: \(error)"。
- addProvider(_:)（行 224-228）：append → 设为选中 → createBackend。
- updateProvider(_:)（行 230-236）：按 id 替换；先置 backends[id] = nil；若 enabled 再重建 backend（= 配置变更后强制重建连接）。
- removeProvider(id:)（行 238-242）：删除配置与 backend；若删除的是当前选中项，选中项回落为 providers.first。
- selectProvider(id:)（行 244-246）：仅更新 selectedProviderID。
- createBackend(for:)（行 248-272）：enabled == false 时置空 backend 直接返回。类型映射：
  - openai / groq / deepseek / openaiCompatible / custom → OpenAICompatibleBackend
  - google → GoogleBackend
  - anthropic → AnthropicBackend
  - mlx → MLXBackend；llamaCpp → LlamaCppBackend；ollama → OllamaBackend；lmStudio → LMStudioBackend；mlc → MLCBackend；localOther → LocalOtherBackend
- getBackend(for:)（行 274-281）：缓存未命中时惰性重建。

## 1.2 云端后端（Sources\JarvisSwift\Providers\CloudBackends.swift）

### 1.2.1 OpenAICompatibleBackend（行 4-119）—— 云端主力实现

- 能力集：[.chat, .toolCalling, .streaming]（无 vision、audio）。
- models()（行 19-29）：GET {baseURL}/models，加认证头；解析 OpenAI 格式 {"data":[{"id","object"}]}（本地定义 ModelsResponse/ModelData）；映射为 Model(id: $0.id, name: $0.id, provider: config.name, capabilities: supportedCapabilities, contextWindow: nil, maxTokens: nil)。
- chat()（行 31-102）：POST {baseURL}/chat/completions，请求头 Content-Type: application/json。请求体（[String: Any] 字典）：
  - model: config.defaultModel ?? "gpt-3.5-turbo"（默认模型兜底字面量 "gpt-3.5-turbo"）
  - messages: 每条 {"role": msg.role.rawValue, "content": msg.content}；有 toolCalls 时附加 tool_calls（{"id","type":"function","function":{"name","arguments"}}）；有 toolCallId 时附加 tool_call_id
  - temperature: options.temperature ?? 0.7；top_p: options.topP ?? 1.0；stream: options.stream
  - 可选：max_tokens、stop、tools（{"type":"function","function":{"name","description","parameters"}}）
  - 有 systemPrompt 时在 messages 头部前插 {"role":"system","content":systemPrompt}（行 59-61）
- **HTTP 错误处理**：状态码不在 200...299 → throw NSError(domain: "ModelBackend", code: statusCode ?? -1)（无用户可见文案，错误码 = HTTP 状态码）。
- **SSE 流解析**（行 70-101）：逐字节 buffer.append(Character(UnicodeScalar(byte))) 累积，按换行分行；仅处理以 "data: " 开头（trimmed.hasPrefix("data: ")，dropFirst(6)）的行；解析 choices[0].delta.content 非空 → yield(.token(content))；choices[0].delta.tool_calls → 每条 yield(.toolCall(ToolCall(id: tc["id"] ?? UUID().uuidString, name, arguments)))；JSON 解析失败静默跳过该行。
  - ⚠️ 三个解析缺陷（原样行为，移植时必须知道）：(a) 逐字节转 Character 会破坏多字节 UTF-8（中文会乱码）；(b) 不处理 "data:"（无空格）前缀与 "[DONE]" 结束标记；(c) tool_calls 分片参数未做跨 chunk 拼接（每片独立 yield）。
- 流结束：yield(.complete(Response(id: UUID(), model: config.defaultModel ?? "", content: "", toolCalls: nil, usage: nil, finishReason: "stop"))) 后 finish()。
- addAuthHeaders（行 108-118）：
  - .bearer：Authorization: Bearer \(key)（仅 apiKey 非空时）
  - .apiKey：请求头名 = config.customHeaders?["X-API-Key"] ?? "X-API-Key"，值为 apiKey
  - .custom：全部 customHeaders 逐条 setValue
  - .none：不加任何认证头

### 1.2.2 GoogleBackend（行 122-149）—— 占位实现

- 能力集：[.chat, .vision, .streaming]。
- models()：不调用 API，固定返回 Model(id: "gemini-pro", name: "Gemini Pro", provider: name, capabilities: ..., contextWindow: 32768, maxTokens: 8192)。
- chat()：注释「简化实现，实际需适配 Gemini API」；直接完成流并 yield .complete(Response(model: "gemini-pro", content: "[Google backend placeholder]", finishReason: "stop"))——即任何对话都返回占位文本 "[Google backend placeholder]"，**无真实网络请求**。

### 1.2.3 AnthropicBackend（行 152-178）—— 占位实现

- 能力集：[.chat, .toolCalling, .streaming]。
- models()：固定返回 Model(id: "claude-3-opus", name: "Claude 3 Opus", provider: name, contextWindow: 200000, maxTokens: 4096)。
- chat()：注释「Anthropic API 实现省略」；yield .complete(content: "[Anthropic backend placeholder]")。

### 1.2.4 GroqBackend / DeepSeekBackend（行 181-194）

均为 OpenAICompatibleBackend 的子类，仅覆写 init 设置 providerType。**注意**：ProviderManager.createBackend 实际并未实例化这两个类（groq/deepseek 直接走 OpenAICompatibleBackend），二者在当前代码路径中不可达，行为与 OpenAI 兼容后端完全一致。

## 1.3 本地后端（Sources\JarvisSwift\Providers\LocalBackends.swift）

### 1.3.1 LocalBackend 基类（行 4-120）

- 能力集：[.chat, .streaming]（无 toolCalling）。
- models()（行 30-44）：GET {baseURL}/models（无认证头）；优先解析 OpenAI 兼容格式 {"data":[{"id"...}]}；解析失败或 URL 无效时**兜底返回 config.customModels ?? []**。
- chat()（行 46-115）：POST {baseURL}/chat/completions，请求体与 OpenAI 兼容后端相同，model 兜底为 "local-model"。
  - baseURL 无法解析 → 流立即以错误结束：NSError(domain: "LocalBackend", code: -1, userInfo: ["Invalid base URL"])。
  - 非 2xx → throw NSError(domain: "LocalBackend", code: statusCode ?? -1)。
  - SSE 解析与云端相同（同样的 UTF-8/"data: " 前缀缺陷）。
  - 完成事件 model 兜底 "local"。

### 1.3.2 OllamaBackend（行 139-205）

- models()：GET {baseURL}/api/tags；解析 OllamaTags { models: [OllamaModel{name, size: Int64?, digest: String?}] }；失败兜底 customModels。
- chat()：POST {baseURL}/api/chat。请求体：
  - model: config.defaultModel ?? "llama2"
  - messages: [{"role","content"}]（无 tool_calls/tool_call_id）
  - stream: options.stream
  - options: {"temperature": ?? 0.7, "top_p": ?? 1.0}；有 maxTokens 时 merge "num_predict": maxTokens
  - **不支持 tools/systemPrompt**
  - URL 无效 → 错误 "Invalid base URL"（domain "OllamaBackend"）；非 2xx → NSError domain "OllamaBackend"。
- 流解析（行 191-198）：每行直接整行解析 JSON（无 "data: " 前缀），取 json["message"]["content"] 非空 → yield token；完成事件 model 兜底 "ollama"。

### 1.3.3 其余本地子类

MLXBackend（123-128）、LlamaCppBackend（131-136）、LMStudioBackend（208-213）、MLCBackend（216-221）、LocalOtherBackend（224-229）：全部直接继承 LocalBackend，仅覆写 init 设置 providerType，无任何差异化行为。

## 1.4 RelayProviderConfigView 完整 UI（Sources\JarvisSwift\Providers\RelayProviderConfigView.swift）

### 1.4.1 主视图 RelayProviderConfigView（行 4-65）

层级：NavigationView → List。窗口固定 frame(width: 500, height: 500)。

- 列表为空时（行 13-20）：
  - EmptyStateView(title: "暂无模型提供商", systemImage: "cpu", description: "添加你的第一个 AI 模型提供商")（EmptyStateView 定义在 RelaySearchConfigView.swift 行 4-24：VStack spacing 16；图标 .system(size: 48) 48pt 灰色 .secondary；标题 .title2.weight(.medium)（macOS ≈ 17pt 加粗）；描述 .body（≈ 13pt）.secondary 居中；整块 maxWidth/maxHeight = .infinity）
  - 行背景 Color.clear，listRowSeparator(.hidden)
- 列表非空时（行 22-42）：ForEach 渲染 ProviderRow（见下），点击回调 selectProvider；编辑回调设 editingProvider 弹 sheet；删除回调 removeProvider；Toggle 回调构造一份 enabled 取反的新 ProviderConfig 调 updateProvider（原样复制其余全部字段）。
- 导航栏：navigationTitle("模型提供商")。
- 工具栏：
  - .cancellationAction（左侧）：Button("完成") { dismiss() }
  - .primaryAction（右上）：Label("添加", systemImage: "plus") → 弹 AddProviderView sheet
- 两个 sheet：AddProviderView（新增）、EditProviderView（编辑，sheet(item:) 绑定 editingProvider）。

### 1.4.2 行视图 ProviderRow（行 67-150）

HStack(spacing: 12)，垂直内边距 .padding(.vertical, 6)，整行 contentShape(Rectangle()) 可点击：

1. 图标：Image(systemName: provider.providerType.icon)，字体 .title3（macOS ≈ 15pt），前景色 provider.providerType.color，固定 frame(width: 36, height: 36)，背景 color.opacity(0.15)，圆角矩形 clipShape(RoundedRectangle(cornerRadius: 8))。
2. 左列 VStack(alignment: .leading, spacing: 4)：
   - 第一行 HStack：
     - 名称 Text(provider.name) 字体 .body.weight(.medium)（≈ 13pt 中粗）
     - 若选中：Image(systemName: "checkmark.circle.fill") 绿色 .green 字号 .caption
     - 若禁用：Text("已禁用") 字号 .caption2，内边距 horizontal: 6, vertical: 1，背景 Color.orange.opacity(0.2)，文字 .orange，Capsule() 胶囊形
   - 第二行 HStack(spacing: 10)（整行 .caption 字号、.secondary 灰色）：
     - Label(provider.providerType.displayName, systemImage: "tag")
     - 若有 defaultModel：Label(model, systemImage: "cpu")
     - 若为本地类型：Label("本地", systemImage: "desktopcomputer")
3. Spacer()。
4. 开关：Toggle("", isOn:)，.toggleStyle(.switch)，.labelsHidden()；get 为 provider.enabled，set 忽略值、调 onToggle()（即由外部重建配置）。
5. 菜单按钮：Menu 内含 Button("设为默认")（=onTap 选中）、Button("编辑")、Divider()、Button("删除", role: .destructive)；触发控件为 Image(systemName: "ellipsis") 字号 .caption 灰色 .secondary，frame(width: 32, height: 32)，.menuStyle(.borderlessButton)。
6. 交互：整行 onTapGesture 仅当未选中时执行 onTap（选中行点击无效果）；选中行背景 RoundedRectangle(cornerRadius: 10).fill(Color.accentColor.opacity(0.12))，未选中 .clear。

> 主题说明：本视图**未引用 RelayTheme**，使用 SwiftUI 系统语义色（.green/.orange/.accentColor/.secondary）。Windows 移植时系统强调色按 RelayTheme.swift 的 RelayAccentColor（默认 blue = RGB(0.0, 0.48, 1.0)）映射；Color.accentColor.opacity(0.12) 即主题色 12% 透明度。

### 1.4.3 新增表单 AddProviderView（行 152-240）

NavigationView → Form，窗口 frame(width: 450, height: 550)，navigationTitle("添加提供商")，工具栏左侧 Button("取消") { dismiss() }。

**Section "基本信息"（依次）：**
1. TextField("名称", text: $name) — 占位符 "名称"
2. Picker("提供商类型", selection: $providerType)，.pickerStyle(.menu)；13 个 ProviderType，每项 Label(type.displayName, systemImage: type.icon)；默认 .openai
3. TextField("Base URL", text: $baseURL)，.autocorrectionDisabled()（关闭自动纠正）— 占位符 "Base URL"
4. TextField("默认模型 (可选)", text: $defaultModel) — 占位符 "默认模型 (可选)"

**Section "认证"（依次）：**
1. Picker("认证方式", selection: $authType)，.pickerStyle(.segmented)；4 个 AuthType，每项 Text(type.rawValue)，即显示 "Bearer" "ApiKey" "Custom" "None"；默认 .bearer
2. 仅当 authType != .none：SecureField("API Key", text: $apiKey) — 密码掩码输入框，占位符 "API Key"
3. Toggle("自定义请求头", isOn: $showCustomHeaders)
4. 仅当开关打开：TextEditor(text: $customHeaders)，高度 80，字体 .system(.caption, design: .monospaced)（等宽小字），描边 overlay(RoundedRectangle(cornerRadius: 4).stroke(Color.secondary.opacity(0.3)))

**Section（无标题，行 203-220）：**
- Button("添加")，.frame(maxWidth: .infinity)（占满整行宽）
  - 构建 ProviderConfig：apiKey 为空 → nil；customHeaders 仅在开关打开时 parseHeaders；enabled: true；defaultModel 为空 → nil；调 addProvider 后 dismiss()
  - **禁用条件**：name.isEmpty || baseURL.isEmpty || (authType != .none && apiKey.isEmpty) — 即名称为空、Base URL 为空、或非 None 认证方式下 API Key 为空时按钮灰置
- parseHeaders（行 232-239）：按行拆分，每行按第一个 ":" 拆分（maxSplits: 1），两侧 trim，恰好 2 段才收入字典；格式错误的行静默忽略。

### 1.4.4 编辑表单 EditProviderView（行 242-341）

结构同新增，frame(width: 450, height: 550)，navigationTitle("编辑提供商")。差异：

- 初始值从 provider 灌入；customHeaders 序列化为每行 "key: value" 文本；showCustomHeaders = (provider.customHeaders != nil)（行 256-267）。
- "基本信息" Section：名称输入框后多一行 Text("类型: \(provider.providerType.displayName)")，.font(.caption) .foregroundStyle(.secondary)（类型不可改，纯展示）。
- 认证 Section：SecureField 占位符为 "API Key (留空保持不变)"。
- 末尾 Section：Toggle("启用", isOn: $enabled)；Button("保存") 禁用条件仅 name.isEmpty || baseURL.isEmpty；**保存逻辑**：apiKey 输入为空 → **保留原值**（apiKey.isEmpty ? provider.apiKey : apiKey）；defaultModel 空 → nil；customHeaders 仅开关打开时解析；调 updateProvider 后 dismiss。另有一行 Button("删除", role: .destructive) 红色破坏性样式 → removeProvider + dismiss。

### 1.4.5 ProviderType 展示扩展（行 344-405）

| ProviderType | icon（SF Symbol） | color（SwiftUI） | displayName | isLocal |
|---|---|---|---|---|
| openai | "brain" | .green | "OpenAI" | 否 |
| google | "sparkles" | .blue | "Google (Gemini)" | 否 |
| groq | "bolt" | .orange | "Groq" | 否 |
| deepseek | "magnifyingglass" | .purple | "DeepSeek" | 否 |
| anthropic | "quote.bubble" | .orange | "Anthropic (Claude)" | 否 |
| openaiCompatible | "link" | .cyan | "OpenAI 兼容" | 否 |
| custom | "gear" | .gray | "自定义" | 否 |
| mlx | "cpu" | .mint | "MLX" | 是 |
| llamaCpp | "terminal" | .brown | "llama.cpp" | 是 |
| ollama | "server.rack" | .indigo | "Ollama" | 是 |
| lmStudio | "macwindow" | .teal | "LM Studio" | 是 |
| mlc | "microchip" | .pink | "MLC" | 是 |
| localOther | "desktopcomputer" | .gray | "其他本地" | 是 |

---

# 二、搜索系统

## 2.1 数据类型（Sources\JarvisSwift\Search\RelaySearchProvider.swift）

### 2.1.1 SearchResult（行 5-12）

| 字段 | 类型 | JSON 键 |
|---|---|---|
| id | UUID | id |
| title | String | title |
| snippet | String | snippet |
| url | String | url |
| source | String | source |
| timestamp | Date | timestamp（Swift 默认 Date 编码 = 距 2001-01-01 的 Double 秒数） |

### 2.1.2 SearchOptions（行 15-27）

| 字段 | 类型 | 默认值 |
|---|---|---|
| maxResults | Int | 10 |
| language | String? | nil |
| region | String? | nil |
| safeSearch | Bool | true |

### 2.1.3 SearchProviderType（行 30-36）

rawValue = JSON 值："web"、"news"、"images"、"deep"、"custom"。

### 2.1.4 SearchProviderConfig（行 39-61）

| 字段 | 类型 | 默认值 | JSON 键 |
|---|---|---|---|
| id | UUID | UUID() | id |
| name | String | 必填 | name |
| providerType | SearchProviderType | 必填 | providerType |
| baseURL | String | 必填 | baseURL |
| apiKey | String? | nil | apiKey |
| authType | AuthType | .bearer | authType |
| customHeaders | [String: String]? | nil | customHeaders |
| enabled | Bool | true | enabled |
| defaultOptions | SearchOptions | SearchOptions() | defaultOptions |

### 2.1.5 SearchProvider 协议（行 64-71）与 SearchManager（行 74-185）

- 协议：name、providerType、supportedTypes、search(query:options:) async throws -> [SearchResult]、supports(_:)。
- SearchManager 结构与 ProviderManager 完全同构：
  - 存储文件：Application Support/Relay/SearchProviders.json（顶层 JSON 数组）
  - 变更即持久化；加载失败仅 print "⚠️ SearchProvider 加载失败: \(error)"；持久化失败 print "⚠️ SearchProvider 持久化失败: \(error)"
  - createBackend 映射：web→WebSearchBackend、news→NewsSearchBackend、images→ImageSearchBackend、deep→DeepSearchBackend、custom→CustomSearchBackend
  - search(query:options:)（行 144-149）：无选中 backend → throw NSError(domain: "SearchManager", code: -1, userInfo: ["未选择搜索 Provider"])；options 缺省链：options ?? selectedProvider?.defaultOptions ?? SearchOptions()。

## 2.2 搜索后端（Sources\JarvisSwift\Search\SearchBackends.swift）

### 2.2.1 SearchBackend 基类（行 4-56）

- supportedTypes = [config.providerType]。
- search() 直接 fatalError("子类必须实现")（纯虚方法，不可达）。
- buildRequest：设 Content-Type: application/json + 认证头。
- addAuthHeaders（行 34-44）：与模型后端相同（bearer → Authorization: Bearer \(key)；apiKey → 头名 customHeaders?["X-API-Key"] ?? "X-API-Key"；custom → 全部头；none → 无）。
- makeComponents(path:)：baseURL.appendingPathComponent(path) 转 URLComponents。

### 2.2.2 WebSearchBackend（行 59-97）——「Brave Search / SerpAPI 兼容」

- 请求：GET {baseURL}/search，query 参数：
  - q=query、count=options.maxResults、safesearch="moderate"（safeSearch=true）或 "off"（false）
  - 可选 lang=options.language、country=options.region（注意：region 映射到参数名 country）
- HTTP 非 2xx → throw NSError(domain: "WebSearch", code: statusCode ?? -1)（**唯一做状态码检查的搜索后端**）。
- 解析 BraveResponse { web: WebResults?, results: [BraveResult]? }，WebResults { results: [BraveResult] }，BraveResult { title, description, url, age: String? }；取 web?.results ?? results。
- **截断逻辑（重要）**：results.prefix(config.defaultOptions.maxResults) —— 用的是**配置里 defaultOptions.maxResults**，而不是本次查询传入的 options.maxResults（两者可能不一致）。
- 映射：SearchResult(snippet: description, source: name, timestamp: Date())。
- 解析失败/结构不符 → **返回 []，不抛错**。

### 2.2.3 NewsSearchBackend（行 100-131）

- GET {baseURL}/news，参数：q、count、freshness="week"（固定值）+ 可选 lang、country。
- **无 HTTP 状态码检查**；解析 {results: [{title, description, url, age: String?, source: String?}]}；source 为空时用 provider name；同样 prefix(config.defaultOptions.maxResults)；失败返回 []。

### 2.2.4 ImageSearchBackend（行 134-164）

- GET {baseURL}/images，参数：q、count、safesearch（moderate/off）+ 可选 lang（无 country）。
- 解析 {results: [{title, url, thumbnail: String?, source: String?}]}；snippet = thumbnail ?? url；失败返回 []；同样 prefix 截断。

### 2.2.5 DeepSearchBackend（行 167-195）

- GET {baseURL}/deep，参数：q、depth="comprehensive"（固定值）；不使用 maxResults/lang/region/safeSearch。
- 解析 {results: [{title, summary, url, sources: [String]?}]}；snippet = summary；prefix 截断；失败返回 []。

### 2.2.6 CustomSearchBackend（行 198-228）

- 直接在 baseURL 本身上加 query：q、limit=options.maxResults（参数名是 limit 不是 count）。
- ⚠️ 行 205：URLComponents(url: baseURL ?? URL(string: "")!, ...) —— baseURL 无效时对 URL(string: "")! 强制解包（现代 Foundation 中 URL(string:"") 返回 nil），存在崩溃风险。
- 解析通用格式 {"results":[{"title","snippet","url"}]}，compactMap 丢弃缺字段条目；失败返回 []。

## 2.3 RelaySearchConfigView 完整 UI（Sources\JarvisSwift\Search\RelaySearchConfigView.swift）

### 2.3.1 EmptyStateView（行 4-24，被 Provider 视图复用）

VStack(spacing: 16)：图标（.system(size: 48)、.secondary）→ 标题（.title2.weight(.medium)）→ 描述（.body、.secondary、居中）；整体撑满（maxWidth/maxHeight .infinity）+ .padding()。

### 2.3.2 主视图 SearchConfigView（行 27-87）

⚠️ 类型名是 SearchConfigView，但 ContentView.swift 行 89 引用的是 RelaySearchConfigView（原仓库存在编译级命名不一致）。

- NavigationView → List，frame(width: 500, height: 500)。
- 空列表：EmptyStateView(title: "暂无搜索引擎", systemImage: "magnifyingglass", description: "添加搜索提供商以启用联网搜索")，行背景 Color.clear + listRowSeparator(.hidden)。
- 非空：SearchProviderRow 列表；onTap=select、onEdit=弹编辑 sheet、onDelete=remove、onToggle=用 enabled 取反的新配置调 updateProvider。
- navigationTitle("搜索引擎")；工具栏左侧 Button("完成")、右上 Label("添加", systemImage: "plus")；两个 sheet 分别弹出 AddSearchProviderView / EditSearchProviderView。

### 2.3.3 行视图 SearchProviderRow（行 89-153）—— ⚠️ 未完成桩代码

- 布局：HStack：图标（.title3、providerType.color、frame(width: 32)，无背景块）→ VStack(alignment: .leading, spacing: 2)：名称（.body.weight(.medium)）+ 选中标记 "checkmark.circle.fill"（.green、.caption）；第二行 HStack(spacing: 8)：Label(displayName, systemImage: "tag")（.caption、.secondary）→ Spacer() → Toggle("")（switch、labelsHidden）→ Menu（"ellipsis" 图标，.caption、.secondary、32×32、borderlessButton）。
- .padding(.vertical, 4)；contentShape(Rectangle())。
- **交互缺陷（原样记录）**：
  - Toggle 的 set 闭包是空桩（行 126-131）：内部注释「这里需要通过 SearchManager 更新，但为了简化直接返回」——开关点击**不产生任何效果**。
  - Menu 三项 Button("设为默认") { }、Button("编辑") { }、Button("删除", role: .destructive) { } 全部空实现。
  - onTapGesture { } 空实现。
  - 对比 ProviderRow 是完整实现——移植时需向团队确认：1:1 复刻该桩（不可用）还是按 ProviderRow 补全（推荐后者，但需总负责人裁决并记录差异）。

### 2.3.4 新增表单 AddSearchProviderView（行 155-244）

NavigationView → Form，frame(width: 450, height: 600)，navigationTitle("添加搜索引擎")，工具栏 Button("取消")。

**Section "基本信息"：**
1. TextField("名称", text: $name)
2. Picker("搜索类型", selection: $providerType)，.pickerStyle(.menu)，Label(displayName, systemImage: icon)，默认 .web
3. TextField("Base URL", text: $baseURL) + .autocorrectionDisabled()

**Section "搜索选项"：**
1. Stepper("最大结果数: \(maxResults)", value: $maxResults, in: 1...50) — 步进器，范围 1–50，标签实时显示当前值（如 "最大结果数: 10"）；默认 10
2. TextField("语言代码 (如: zh-CN)", text: $language)
3. TextField("地区代码 (如: CN)", text: $region)
4. Toggle("安全搜索", isOn: $safeSearch)，默认 true

**Section "认证"：** 与 Provider 新增表单一致：分段 Picker "认证方式"（"Bearer"/"ApiKey"/"Custom"/"None"）→ 非 none 时 SecureField("API Key") → Toggle("自定义请求头") → 开关打开时 TextEditor（80 高、等宽 caption、圆角 4 描边 Color.secondary.opacity(0.3)）。

**Section（按钮）：** Button("添加") 全宽。构建 SearchProviderConfig：apiKey 空→nil；customHeaders 调 parseHeaders（⚠️ 此处**无** showCustomHeaders 守卫——即使开关关闭也会解析，但文本为空时结果为空字典）；enabled=true；defaultOptions 由四个字段生成（空串→nil）。**禁用条件**：name.isEmpty || baseURL.isEmpty（与 Provider 版不同：不要求 API Key）。成功后 addProvider + dismiss。

### 2.3.5 编辑表单 EditSearchProviderView（行 246-351）

同新增，差异：
- 名称后加 Text("类型: \(provider.providerType.displayName)")（caption、secondary）。
- "搜索选项" Section 中语言/地区输入框占位符简化为 "语言代码" / "地区代码"（无示例后缀）。
- SecureField 占位符 "API Key (留空保持不变)"。
- 末尾 Section：Toggle("启用") + Button("保存")（禁用条件 name/baseURL 空；apiKey 空则保留原值；customHeaders 仅开关打开时解析）+ Button("删除", role: .destructive)。
- navigationTitle("编辑搜索引擎")；frame 450×600。

### 2.3.6 SearchProviderType 展示扩展（行 354-384）

| 类型 | icon（SF Symbol） | color | displayName |
|---|---|---|---|
| web | "globe" | .blue | "网页搜索" |
| news | "newspaper" | .orange | "新闻搜索" |
| images | "photo" | .purple | "图片搜索" |
| deep | "magnifyingglass.circle" | .indigo | "深度搜索" |
| custom | "gear" | .gray | "自定义" |

---

# 三、Agent 引擎（Sources\JarvisSwift\Agent\RelayAgentEngine.swift）

⚠️ 文件内类名是 AgentEngine，但 ContentView.swift 行 9 引用 RelayAgentEngine（原仓库编译级命名不一致）。

## 3.1 状态与数据结构

### 3.1.1 AgentState（行 4-24）

枚举：idle、observing、planning、acting、verifying、recovering、completed、failed(String)（携带错误信息）；自定义 ==（failed 比较关联值）。

### 3.1.2 AgentAction（行 27-44）

| 字段 | 类型 | 默认值 |
|---|---|---|
| id | UUID | UUID() |
| type | ActionType | 必填 |
| description | String | 必填 |
| parameters | [String: String] | [:] |
| timestamp | Date | Date() |
| status | ActionStatus | .pending |
| result | String? | nil |
| error | String? | nil |

### 3.1.3 ActionType（行 47-61）

rawValue 即 JSON 值：observe、click、type、keyPress、scroll、openApp、closeApp、openFile、saveFile、runCommand、search、wait、custom（13 种）。

### 3.1.4 ActionStatus（行 64-70）

pending / executing / completed / failed / skipped。

### 3.1.5 AgentTask（行 73-95）

| 字段 | 类型 | 默认值 |
|---|---|---|
| id | UUID | UUID() |
| goal | String | 必填 |
| state | AgentState | .idle |
| actions | [AgentAction] | [] |
| currentActionIndex | Int | 0 |
| createdAt | Date | Date() |
| updatedAt | Date | Date() |
| context | [String: String] | [:] |

计算属性：currentAction（越界返回 nil）、isCompleted、hasFailed。

### 3.1.6 Observation（行 98-119）—— 观察快照

| 字段 | 类型 |
|---|---|
| timestamp | Date |
| screenSnapshot | Data?（屏幕截图 PNG） |
| activeApp | String? |
| openWindows | [WindowInfo] |
| clipboardContent | String? |
| selectedText | String? |
| systemInfo | SystemInfo |

WindowInfo：appName: String、windowTitle: String、bounds: CGRect、isActive: Bool。
SystemInfo：cpuUsage: Double、memoryUsage: Double、diskSpace: Int64。

## 3.2 AgentEngine（行 122-338）

@MainActor final class AgentEngine: ObservableObject。发布属性：currentTask: AgentTask?、state: AgentState（默认 .idle）、observations: [Observation]、errorMessage: String?。
依赖：MemoryStore、ProviderManager、SearchManager、AutomationLayer（构造注入，行 135-140）。

### 3.2.1 启动 / 停止

- startTask(goal:)（行 143-148）：新建 AgentTask(goal:) 赋给 currentTask，state = .observing，异步启动 executeTaskLoop()。**不校验 goal 是否为空。**
- stopTask()（行 151-156）：currentTask 置 nil、state 置 .idle、resume taskContinuation。**注意**：并不会真正取消正在运行的循环 Task，只是让"等待循环结束"的 continuation 返回；循环体内的 guard self.currentTask?.id == task?.id（行 179）会在 stop 后中断动作循环——存在竞态（正在执行的动作不被打断，只阻止下一个动作）。

### 3.2.2 核心循环 executeTaskLoop()（行 159-209）—— Observe → Plan → Act → Verify → Recover

伪代码：

- while task 未完成且未失败:
  1. state = .observing；观察并 append 到 observations
  2. state = .planning；调用 plan() 得到动作列表；task.actions = plan；currentActionIndex = 0
  3. 对 plan 中每个 action（enumerated）:
     - 若 currentTask?.id != task.id 则 break（stopTask 后的退出点）
     - task.currentActionIndex = index
     - state = .acting；act(action) → status = .completed；result = 返回值
     - state = .verifying；verify(action, expectedResult: result)
     - 若验证失败: state = .recovering；recover(action, error: "验证失败")
       - 若 recover 返回 false → throw NSError(domain: "AgentEngine", code: -1, userInfo: ["恢复失败"])
  4. state = .completed；task.state = .completed
- catch: state = .failed(error.localizedDescription)；currentTask.state = .failed(...)
- 循环结束后 resume taskContinuation

关键行为细节（必须 1:1 复刻或按团队决策修正）：
- **observe() 被调用两次**（行 168 与行 173）：一次 append 进 observations，另一次作为 plan 的入参再执行一遍——每次循环实际截两张屏。
- var task = self.currentTask 是 struct 值拷贝：task?.actions = plan、task?.state = .completed 等只改副本，@Published currentTask 不会收到这些变更（UI 观察不到动作列表/状态演进）。while 判断的是副本，循环靠副本的 state 收敛终止。
- 行 202-204 if let t = self.currentTask { t.state = .failed(...) } 中 t 是 let 常量，赋值在 Swift 下不可编译（原仓库缺陷，移植时需定夺语义：应写回 currentTask）。
- plan() 内 guard let backend = providerManager.selectedBackend，否则错误 "未配置模型 Provider"（NSError domain "AgentEngine" code -1）。

### 3.2.3 observe()（行 212-229）

调用 AutomationLayer：captureScreen()（try? 失败给 nil）、getOpenWindows()、getActiveApplication()、getClipboard()、getSelectedText()；systemInfo 为**占位零值**：cpuUsage: 0, memoryUsage: 0, diskSpace: 0（未实现真实采集）。

### 3.2.4 plan()（行 232-265）—— 模型输出实际未接入

- 系统提示词（逐字原文，行 238-245）：

You are Relay, an AI agent that controls macOS. Generate a sequence of actions to achieve the user's goal.
Available action types: observe, click, type, keyPress, scroll, openApp, closeApp, openFile, saveFile, runCommand, search, wait, custom
Current observation: Active app: \(observation.activeApp ?? "none"), Windows: \(observation.openWindows.map { "\($0.appName): \($0.windowTitle)" }.joined(separator: ", "))
History: \(history.map { "\($0.type.rawValue): \($0.description)" }.joined(separator: "; "))
Goal: \(goal)
Return JSON array of actions with: type, description, parameters.

（注：其中插值部分 Active app / Windows / History / Goal 为运行时数据；"none" 为无活动应用时的字面量。）
- 消息：[Message(role: .system, content: systemPrompt), Message(role: .user, content: goal)]（⚠️ 该 Message(role:content:) 类型在仓库中并不存在——Message.swift 只有 text/isUser；属缺失类型，需在移植中定义带 role/content/toolCalls/toolCallId 的统一聊天消息结构）。
- 调用 backend.chat(messages:attachments:[]tools:nil, options: ChatOptions())（全默认：temperature 0.7 / topP 1.0 / stream true / 无 systemPrompt——提示词已并入消息）。
- **流式 token 只被丢弃**：if case .token(let token) = event { } 内注释「// 解析流式输出的 JSON」，未做任何累积与解析。
- **实际返回硬编码示例计划**（行 260-264）：
  1. AgentAction(type: .observe, description: "观察当前屏幕状态")
  2. AgentAction(type: .openApp, description: "打开目标应用", parameters: ["appName": "Finder"])
  3. AgentAction(type: .click, description: "点击目标按钮", parameters: ["x": "100", "y": "200"])
  - 即无论用户 goal 是什么，引擎都执行"观察 → 打开 Finder → 点击 (100,200)"。

### 3.2.5 act()（行 268-323）—— 动作分发

参数键与默认值（全部字符串，缺失键回退字面量）：

| ActionType | 参数字典键 | 缺失默认 | 行为 | 返回字符串（逐字） |
|---|---|---|---|---|
| observe | — | — | 再调一次 observe() | "观察完成: \(obs.activeApp ?? "无活动应用")" |
| click | x,y | 各 "0" | automation.click(x:y:) | "点击完成 (\(x), \(y))" |
| type | text | "" | automation.type(text:) | "输入完成: \(text)" |
| keyPress | key | "" | automation.pressKey(_:) | "按键完成: \(key)" |
| scroll | dx,dy | 各 "0" | automation.scroll(dx:dy:) | "滚动完成" |
| openApp | appName | "" | automation.openApplication(named:) | "打开应用: \(app)" |
| closeApp | appName | "" | automation.closeApplication(named:) | "关闭应用: \(app)" |
| openFile | path | "" | automation.openFile(at:) | "打开文件: \(path)" |
| saveFile | path,content | 各 "" | automation.saveFile(at:content:) | "保存文件: \(path)" |
| runCommand | command | "" | automation.runShellCommand(_:) | "命令执行完成: \(output)" |
| search | query | "" | searchManager.search(query:)（用默认选项） | "搜索完成，找到 \(results.count) 个结果" |
| wait | seconds | "1" | Task.sleep(秒 × 10 亿纳秒) | "等待完成" |
| custom | — | — | 什么都不做 | "自定义动作执行" |

### 3.2.6 verify() / recover()（行 326-337）

- 验证（行 326-329）：**纯字符串启发式**——返回 !expectedResult.contains("失败") && !expectedResult.contains("错误")。即结果文本含"失败"或"错误"两字即验证不过。
- 恢复（行 332-337）：仅 print "🔄 恢复动作: \(action.description), 错误: \(error)"，**恒返回 false**（「简化：不自动恢复」）。=> 任何一次 verify 失败必然导致任务以 "恢复失败" 异常结束（state = .failed）。
- 验证失败的触发文案：recover(action, error: "验证失败")。

### 3.2.7 错误与取消总览

- 错误来源：(1) 未选模型 provider → "未配置模型 Provider"；(2) verify 失败且 recover 恒 false → "恢复失败"；(3) 动作执行本身抛错（如打开应用失败 "找不到应用: \(name)"）→ catch 后 state = .failed(错误描述)。
- 失败时：state = .failed(error.localizedDescription)，并尝试写 currentTask.state（有编译缺陷）。
- 取消：stopTask() 置 currentTask = nil + resume；循环内动作间隙通过 id 比对退出；无取消标志传入底层网络流（chat 流若在途不会中断）。
- 无加载状态 UI 字段：引擎只暴露 state；ContentView 以 agentEngine.state == .acting || agentEngine.state == .planning 判定输入栏 isProcessing（不属本批文件，但为上下文）。

---

# 四、自动化层（Sources\JarvisSwift\Automation\RelayAutomationLayer.swift）

@MainActor final class AutomationLayer: ObservableObject，全部能力及精确行为：

## 4.1 屏幕捕获 captureScreen()（行 12-39）

- ScreenCaptureKit：SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)；取 displays.first；无显示器 → throw NSError(domain: "Automation", code: -1, userInfo: ["无可用显示器"])。
- SCContentFilter(display:excludingWindows: [])；SCStreamConfiguration：宽高 = 显示器像素宽高、minimumFrameInterval = CMTime(value: 1, timescale: 30)（30fps）、queueDepth = 5。
- 创建 SCStream + FrameCaptureDelegate，startCapture()；**取到第一帧即返回**（continuation），PNG 编码（NSBitmapImageRep.representation(using: .png)）。
- ⚠️ 行为注意：(a) 帧到达后**不调用 stopCapture()**（流泄漏）；(b) macOS 首次使用需要用户授予"屏幕录制"权限（TCC）；(c) 注释「捕获主屏幕」，多显示器只取第一块。

## 4.2 窗口管理

- getOpenWindows()（行 43-63）：CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements])；逐窗口要求 kCGWindowOwnerName、kCGWindowName、kCGWindowBounds（X/Y/Width/Height）、kCGWindowLayer == 0 全部存在才收入；isActive = (kCGWindowAlpha ?? 1.0) > 0.5（⚠️ 用透明度当活跃度代理，非真实焦点判断）；bounds 转 CGRect。
- getActiveApplication()（行 65-67）：NSWorkspace.shared.frontmostApplication?.localizedName → 最前应用**本地化显示名**字符串（无则 nil）。

## 4.3 剪贴板与选中文本

- getClipboard()（行 71-73）：NSPasteboard.general.string(forType: .string) → 文本内容或 nil。
- setClipboard(_:)（行 105-109）：clearContents() 后 setString(text, forType: .string)。
- getSelectedText()（行 75-103）：Accessibility API。AXUIElementCreateSystemWide() → kAXFocusedUIElementAttribute 取焦点元素；先试 kAXSelectedTextAttribute 直接拿字符串；失败则走 kAXSelectedTextRangeAttribute（AXValue 转 CFRange）→ kAXValueAttribute 取全文 → 按 range 截子串；全部失败返回 nil。**需要 macOS"辅助功能"权限**。

## 4.4 鼠标操作（行 113-158）

| 方法 | 行为 |
|---|---|
| click(x:y:) | CGEvent(leftMouseDown) post .cghidEventTap → 睡 50ms → leftMouseUp post |
| doubleClick(x:y:) | click → 睡 100ms → click |
| rightClick(x:y:) | rightMouseDown/Up，间隔 50ms |
| moveMouse(to:) | 单个 mouseMoved 事件 |
| drag(from:to:) | leftMouseDown@from → 睡 100ms → mouseMoved@to → 睡 100ms → leftMouseUp@to |
| scroll(dx:dy:) | CGEvent(scrollWheelEvent2Source:units:.pixel, wheelCount: 2, wheel1: dy, wheel2: dx, wheel3: 0) |

坐标系为 CoreGraphics 全局坐标（原点在主屏左上，y 向下——**与 AppKit 默认视图坐标相反**）。

## 4.5 键盘操作（行 162-189）

- type(text:)：逐字符 keyCodeForCharacter → down/up 两个 CGEvent（.cghidEventTap），**每字符间隔 10ms**。⚠️ 无 Shift 修饰：大写字母会按小写键码输出；非 ASCII 字符（中文）键码表查不到 → 回退键码 0（即"a"键）。
- pressKey(_:)：keyCodeForSpecialKey 特殊键 down/up（无间隔睡眠）。
- pressHotKey(modifiers:key:)：down/up 均带 CGEventFlags 修饰键（如组合快捷键）。

## 4.6 应用控制（行 193-211）

- openApplication(named:)：NSWorkspace.shared.urlForApplication(withName: name) 找不到 → throw NSError(domain: "Automation", code: -1, userInfo: ["找不到应用: \(name)"])；找到则 openApplication(at:url, configuration:)。⚠️ 入参语义是**应用名**（如 "Finder"）。
- closeApplication(named:)：⚠️ 入参语义变成 **Bundle Identifier**：NSRunningApplication.runningApplications(withBundleIdentifier: name) 逐一致 terminate()。与 open 的语义不对称（原版缺陷）。
- activateApplication(named:)：同样按 bundleIdentifier 查找，activate(options: .activateIgnoringOtherApps)。

## 4.7 文件操作（行 215-228）

- openFile(at:)：NSWorkspace.shared.open(URL(fileURLWithPath: path))（用默认应用打开）。
- saveFile(at:content:)：UTF-8、原子写入。
- readFile(at:)：UTF-8 读入，失败抛错。

## 4.8 Shell 命令（行 232-246）

- runShellCommand(_:)：Process，executableURL = /bin/zsh，arguments = ["-c", command]；stdout 与 stderr **共用同一 Pipe**；run() → waitUntilExit()（阻塞等待）→ 读尽 pipe → UTF-8 解码（失败回退 ""）。

## 4.9 键码表（行 250-272）

- keyCodeForCharacter（macOS 虚拟键码）：a=0, b=11, c=8, d=2, e=14, f=3, g=5, h=4, i=34, j=38, k=40, l=37, m=46, n=45, o=31, p=35, q=12, r=15, s=1, t=17, u=32, v=9, w=13, x=7, y=16, z=6；数字 0=29, 1=18, 2=19, 3=20, 4=21, 5=23, 6=22, 7=26, 8=28, 9=25；空格=49、换行=36、Tab=48。未知字符 → 0（a 键）。
- keyCodeForSpecialKey：enter/return=36, tab=48, space=49, escape=53, left=123, right=124, down=125, up=126, f1=122, f2=120, f3=99, f4=118, f5=96, f6=97, f7=98, f8=100, f9=101, f10=109, f11=103, f12=111, delete/backspace=51, home=115, end=119, pageup=116, pagedown=121。未知 → 0。

## 4.10 帧捕获代理 FrameCaptureDelegate（行 276-293）

NSObject, SCStreamOutput；stream(_:didOutputSampleBuffer:of:) 仅在 type == .screen 时取 imageBuffer → CIImage(cvImageBuffer:) → CIContext().createCGImage → continuation resume(returning: cgImage)；失败 resume(throwing: NSError(domain: "FrameCapture", code: -1))。

---

# 五、macOS 专属 API 清单（含 Windows 等价实现建议——仅建议，不改变产品行为）

> 本批文件中**未使用** AppleScript 与 EventKit；macOS 专属依赖集中在 AppKit / CoreGraphics / ApplicationServices / ScreenCaptureKit / Foundation（Process）。

| # | macOS API | 所在文件:行 | 做什么 / 触发场景 | Windows 等价建议（供参考） |
|---|---|---|---|---|
| 1 | ScreenCaptureKit（SCShareableContent / SCContentFilter / SCStreamConfiguration / SCStream / SCStreamOutput / CMTime / CMSampleBuffer / CIImage / CIContext / NSBitmapImageRep） | RelayAutomationLayer.swift 12-39, 276-293 | 截取主屏单帧 PNG；Agent observe 与「观察」动作时触发 | mss / Pillow ImageGrab / Qt QScreen.grabWindow → PNG bytes；无需逐帧流（原版也只要第一帧），但 1:1 需保留"取第一帧即返回"语义 |
| 2 | CGWindowListCopyWindowInfo（optionOnScreenOnly + excludeDesktopElements、kCGWindowOwnerName/Name/Bounds/Layer/Alpha） | RelayAutomationLayer.swift 43-63 | Agent observe 枚举在屏窗口 | win32gui EnumWindows + GetWindowText；Layer==0 过滤对应普通应用窗口（排除桌面元素）；isActive 用 GetForegroundWindow 比对（比原版的 alpha>0.5 更准，但若严格 1:1 需评估是否保留原启发式） |
| 3 | NSWorkspace.frontmostApplication?.localizedName | RelayAutomationLayer.swift 65-67 | 获取最前应用显示名 | GetForegroundWindow → 进程名 → 应用显示名（Exe 元数据） |
| 4 | NSPasteboard.general（读/写字符串） | RelayAutomationLayer.swift 71-73, 105-109 | 剪贴板读写 | ctypes + GetClipboardData(CF_UNICODETEXT) / pyperclip / QGuiApplication.clipboard() |
| 5 | Accessibility API（AXUIElementCreateSystemWide、kAXFocusedUIElementAttribute、kAXSelectedTextAttribute、kAXSelectedTextRangeAttribute、AXValue） | RelayAutomationLayer.swift 75-103 | 取当前焦点控件选中文本；Agent observe 触发 | UIAutomation TextPattern.GetSelection() / GetGUIThreadInfo + SendMessage(WM_GETTEXT)；权限：macOS「辅助功能」信任 → Windows UIA 需进程以 UI Access/同会话运行 |
| 6 | CGEvent（leftMouseDown/Up、rightMouseDown/Up、mouseMoved、scrollWheelEvent2Source；post .cghidEventTap） | RelayAutomationLayer.swift 113-158 | 点击/双击/右键/移动/拖拽/滚动；Agent 动作触发 | SendInput（ctypes，MOUSEEVENTF_*，绝对/相对坐标 + 分辨率换算）/ pyautogui；滚动 MOUSEEVENTF_WHEEL/HWHEEL（注意 dx→HWHEEL、dy→WHEEL 的对应） |
| 7 | CGEvent(keyboardEventSource:virtualKey:keyDown:) + macOS 虚拟键码表 | RelayAutomationLayer.swift 162-189, 250-272 | 打字/按键/组合键 | SendInput（KEYBDINPUT，VK 码表需逐键映射）；大写需补 Shift（原版没有，1:1 需按"原版行为"复刻）；中文输入建议 KEYEVENTF_UNICODE 但属于**行为增强**，须经负责人裁决 |
| 8 | NSWorkspace.urlForApplication(withName:) + openApplication(at:configuration:) | RelayAutomationLayer.swift 193-199 | 按应用名打开应用；未找到报 "找不到应用: \(name)" | os.startfile / subprocess / 开始菜单 App Paths 注册表查找；保持"按名查找→失败抛同名错误"语义 |
| 9 | NSRunningApplication.runningApplications(withBundleIdentifier:) / terminate() / activate(.activateIgnoringOtherApps) | RelayAutomationLayer.swift 201-211 | 关闭/激活应用（按 bundle id） | taskkill /IM 或 psutil 按进程名/路径终止；SetForegroundWindow 激活。⚠️ 原版 open 按名、close 按 bundle id 的不对称需在移植前定夺（1:1 复刻 vs 统一修正） |
| 10 | NSWorkspace.shared.open(URL) | RelayAutomationLayer.swift 215-218 | 用默认关联程序打开文件 | os.startfile |
| 11 | Process（/bin/zsh -c，stdout+stderr 合并） | RelayAutomationLayer.swift 232-246 | Agent runCommand 动作 | subprocess.run(["powershell.exe","-NoProfile","-Command", cmd], capture_output=True) 或 cmd /c（行为差异：zsh 语法 ≠ PowerShell 语法，**需团队决策**默认 shell；1:1 数据格式上应保留"合并 stdout/stderr、UTF-8 解码、失败回退空串"） |
| 12 | FileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask) | ModelBackend.swift 211-214；RelaySearchProvider.swift 89-92 | Providers.json / SearchProviders.json 存储路径 | %APPDATA%\Relay\Providers.json、%APPDATA%\Relay\SearchProviders.json（建议；JSON 内部格式必须逐字段兼容，见第六章） |
| 13 | URLSession（data/bytes、AsyncThrowingStream） | CloudBackends/LocalBackends/SearchBackends 全部 | 全部 HTTP 通信与 SSE 流 | httpx/aiohttp + SSE 手动解析；与 Qt 事件循环集成用 qasync 或工作线程 + 信号 |
| 14 | NSApplication.shared.appearance（RelayTheme.applyAppearance） | RelayTheme.swift 131-141（辅助引用） | 深色/浅色跟随系统 | Qt 调色板 / QStyleFactory（本批视图未直接用主题色，仅作全局参考） |
| 15 | UserDefaults（RelayTheme/RelayDefaults） | RelayTheme.swift 88-114, 228-260（辅助引用） | 主题偏好持久化 | QSettings（Windows 注册表），键名 relay.* 建议原样保留 |
| 16 | 屏幕录制 TCC 权限 | 运行时（ScreenCaptureKit 触发） | 首次截屏前 macOS 弹权限 | Windows 无等价每应用录屏授权（Win10+ 一般静默允许）——权限交互流程无法 1:1，需在文档中记录差异 |
| 17 | 辅助功能（AX）信任 | 运行时（getSelectedText 触发） | 取选中文本前需授权 | Windows UIA 同会话可读，无需用户授权——差异记录 |

---

# 六、移植到 PySide6 的关键点与风险

## 6.1 数据格式 / 迁移兼容（最高优先级）

1. **JSON 文件必须逐字段兼容**：Providers.json、SearchProviders.json 均为顶层 JSON 数组；所有键为 Swift 属性名（camelCase）：id,name,providerType,baseURL,apiKey,authType,customHeaders,enabled,defaultModel,customModels / defaultOptions。唯一自定义键：ToolProperty.enumValues → JSON 键 "enum"。
2. **标量编码规则**：UUID → 大写 UUID 字符串；Date → 距 2001-01-01 00:00:00 UTC 的 Double 秒数（Swift JSONEncoder 默认 .deferredToDate）；Data → base64 字符串；枚举 → rawValue 字符串（ProviderType/SearchProviderType 均为小写 rawValue，唯独 AuthType 的 rawValue 是 "Bearer"/"ApiKey"/"Custom"/"None" 首字母大写）。Python 侧用 pydantic/custom encoder 精确复刻，否则旧数据（macOS 用户数据迁移到 Windows）解析失败。
3. **默认值语义**：新增 Provider 时 enabled: true；authType 默认 .bearer；ChatOptions 默认 temperature 0.7、topP 1.0、stream true；SearchOptions 默认 maxResults 10、safeSearch true。
4. **持久化时机**：数组每次变更立即全量写盘（不是退出时保存）——PySide6 用信号槽在 setter 内落盘，与崩溃恢复行为一致。
5. apiKey **明文存 JSON**（无 Keychain/DPAPI）——1:1 复刻，安全风险原样保留并记录。

## 6.2 网络层

6. **SSE 解析的 1:1 与修正权衡**：原版逐字节 Character(UnicodeScalar(byte)) 会破坏 UTF-8 中文、不支持 data:（无空格）与 [DONE]。若严格 1:1 复刻，中文模型输出必乱码——建议：解析框架按原版（data: 前缀、delta.content/tool_calls），但用增量 UTF-8 解码器替换逐字节转字符（**行为差异需在移植记录中备案**）。
7. **错误语义**：非 2xx → 异常，错误码 = HTTP 状态码（无用户文案）；解析失败 → 搜索后端返回 []（不抛错）；模型列表解析失败 → OpenAI 后端抛解码错误、本地后端兜底 customModels。Google/Anthropic 为占位后端（固定文本 "[Google backend placeholder]" / "[Anthropic backend placeholder]"）——1:1 初期可原样移植占位，但要向产品确认是否补全。
8. 工具调用 SSE 分片：原版每片独立 yield ToolCall（无聚合）——复刻时注意 Agent 侧目前根本不用 tools（tools: nil）。

## 6.3 UI（PySide6 映射）

9. 窗口尺寸：Provider/Search 主视图 500×500；Provider 新增/编辑 450×550；Search 新增/编辑 450×600（Qt 逻辑像素直接对应）。
10. 控件映射：Form→QFormLayout；List+空态→QListWidget/QListView + 空态页（图标 48pt + 标题 + 描述，间距 16）；Picker(.menu)→QComboBox；Picker(.segmented)→分段按钮组（Qt 无原生分段控件，需自绘或用 QButtonGroup + 样式，标签按 "Bearer"/"ApiKey"/"Custom"/"None" 顺序）；SecureField→QLineEdit(EchoMode.Password)；Toggle(.switch)→QCheckBox 自绘开关或 QStyle 开关；Stepper→QSpinBox（1–50）；TextEditor→QPlainTextEdit（高 80，等宽字体，圆角 4、30% 灰描边）；Menu→QMenu（"设为默认"/"编辑"/分隔线/"删除"红色）。
11. 字体字号（macOS 动态字体近似值，需在 Windows 上标定）：.title2≈17pt 加粗、.title3≈15pt、.body≈13pt（medium 加粗用于名称）、.caption≈10pt、.caption2≈10pt、空态图标固定 48pt、TextEditor 用等宽 caption。行高/间距：ProviderRow HStack 12、VStack 4、标签行 10、垂直 padding 6、图标块 36×36 圆角 8；SearchRow：VStack 2、标签行 8、垂直 padding 4、图标宽 32。
12. 图标：SF Symbols 名称必须 1:1 映射为位图/SVG 资源（列出全部：cpu、plus、checkmark.circle.fill、tag、desktopcomputer、ellipsis、brain、sparkles、bolt、magnifyingglass、quote.bubble、link、gear、terminal、server.rack、macwindow、microchip、globe、newspaper、photo、magnifyingglass.circle 等）。Windows 版没有 SF Symbols 运行时，需打包同视觉图标集。
13. 颜色：行视图用系统语义色（.green/.orange/.purple/.cyan/.mint/.brown/.indigo/.teal/.pink/.gray + accentColor 12% 选中底 + color 15% 图标底 + orange 20% "已禁用"胶囊底）；主题强调色按 RelayTheme.swift（默认 blue RGB(0, 0.48, 1.0)，可切换 8 色）映射到 QPalette/样式表。
14. **SearchProviderRow 是未完成桩**（Toggle 无效、菜单空、点击无效）：移植决策点——严格 1:1（不可用）或按 ProviderRow 补全。建议补全并记录偏差，由总负责人裁决。
15. 空输入校验逻辑必须逐条复刻：Provider 新增禁用条件含 API Key 必填（非 None 认证时）；Search 新增不要求 API Key；编辑保存时 API Key 留空 = 保留旧值。

## 6.4 Agent 引擎

16. **Message(role:content:) 类型在原仓库不存在**（Message.swift 只有 text/isUser）——移植须先定义统一 ChatMessage（role: MessageRole / content: String / toolCalls: [ToolCall]? / toolCallId: String?），字段与后端请求体序列化规则一致。
17. 类型名不一致：RelayAgentEngine.swift 内类是 AgentEngine，ContentView 用 RelayAgentEngine；RelaySearchConfigView.swift 内结构是 SearchConfigView，ContentView 用 RelaySearchConfigView。原仓库不可编译，Windows 版需选定最终名（不影响数据格式）。
18. 原版 plan() 忽略模型输出、执行硬编码计划（打开 "Finder"、点击 (100,200)）。Finder 在 Windows 不存在 → 行为自然退化为 openApplication 抛 "找不到应用: Finder" → 任务 failed。1:1 初期可保留硬编码计划（字符串原样），但该路径最终必须由模型输出驱动——属明确的功能缺口，需排期。
19. 状态机与错误字符串逐字保留："验证失败"、"恢复失败"、"未配置模型 Provider"、动作返回文本（"观察完成: ..." 等 13 条）、recover 的 print "🔄 恢复动作: ..."。verify 用 contains("失败"/"错误") 的启发式必须同语义实现。
20. 竞态/缺陷处理：observe 每次循环调两次（双截图）、currentTask 值拷贝导致 @Published 不更新、if let t = self.currentTask { t.state = ... } 编译错误——移植时需决定"修正为写回 currentTask"（推荐）还是按字面复刻，并记录。

## 6.5 自动化层

21. macOS 虚拟键码表 → Windows VK 码逐键映射；原版无 Shift 处理（大写打小写、非 ASCII 打"a"键）——1:1 需复刻该缺陷还是修正，须总负责人裁决（建议修正 + 记录）。
22. openApplication 按名 vs closeApplication 按 bundle id 的不对称（原版缺陷）——建议 Windows 版统一按"名称/进程名"，并在移植记录中标注差异。
23. Shell：原版 /bin/zsh -c → Windows 需选 powershell.exe -NoProfile -Command（默认）或 cmd /c；这是无法 1:1 的点，必须文档化。
24. 屏幕捕获流不停止的泄漏、TCC 权限弹窗流程（macOS 特有）→ Windows 用 mss/QScreen 一次性抓帧即可，权限交互差异记录。
25. 睡眠间隔精确值：click 50ms、doubleClick 100ms、drag 100ms+100ms、type 10ms/字符、wait 动作按秒换算纳秒——移植保留相同延迟以保证交互时序一致。

## 6.6 总体风险

26. 原仓库存在多处不可编译/占位代码（命名不一致、Message 类型缺失、搜索行桩、Google/Anthropic 占位、Agent 硬编码计划）——"1:1 一致"应定义为"可运行的、意图一致的复刻"，任何修正点均需单列《行为差异登记表》由总负责人审批。
27. 中文输入/输出链路风险最大：SSE UTF-8 解析 + 键码表无中文 → Windows 版必须用 Unicode 输入 API，否则 Agent"打字"与流式回复双失效。
28. 建议以 pytest 金样本驱动移植：将 Providers.json/SearchProviders.json 样例、SSE 样本流（含中文、data: 无空格、[DONE]、tool_calls 分片）、各搜索后端响应样本固化为测试用例。

---

# 七、分析文件清单与行号

| 文件（相对 reference\Jarvis-Swift） | 分析行号范围 |
|---|---|
| Sources\JarvisSwift\Providers\ModelBackend.swift | 1-317（全文） |
| Sources\JarvisSwift\Providers\CloudBackends.swift | 1-194（全文） |
| Sources\JarvisSwift\Providers\LocalBackends.swift | 1-229（全文） |
| Sources\JarvisSwift\Providers\RelayProviderConfigView.swift | 1-405（全文） |
| Sources\JarvisSwift\Search\RelaySearchProvider.swift | 1-185（全文） |
| Sources\JarvisSwift\Search\SearchBackends.swift | 1-228（全文） |
| Sources\JarvisSwift\Search\RelaySearchConfigView.swift | 1-384（全文） |
| Sources\JarvisSwift\Agent\RelayAgentEngine.swift | 1-338（全文） |
| Sources\JarvisSwift\Automation\RelayAutomationLayer.swift | 1-293（全文） |

辅助参考（非交付范围，仅作交叉引用）：
- Sources\JarvisSwift\Message.swift 1-16（确认 Message 实际定义为 text/isUser，无 role/content）
- Sources\JarvisSwift\RelayTheme.swift 1-274（主题色/动效/UserDefaults）
- Sources\JarvisSwift\ContentView.swift 1-120（集成点：行 6-14 实例化、行 86/89 弹窗引用、行 112 占位回复）
- Sources\JarvisSwift\Memory\MemoryStore.swift（AgentEngine 构造依赖）
