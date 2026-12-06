# 02 · 记忆、消息与输入区（Memory / Message / Composer）深度分析

> 分析对象（原版 macOS Swift 工程 D:\realy windos版本\reference\Jarvis-Swift）：
> - Sources\JarvisSwift\Memory\MemoryModels.swift（106 行）
> - Sources\JarvisSwift\Memory\MemoryStore.swift（239 行）
> - Sources\JarvisSwift\Memory\RetrievalIndex.swift（129 行）
> - Sources\JarvisSwift\Memory\MemoryExportDocument.swift（26 行）
> - Sources\JarvisSwift\Message.swift（16 行）
> - Sources\JarvisSwift\MessageBubble.swift（93 行）
> - Sources\JarvisSwift\RelayComposer.swift（191 行）
>
> 为准确描述「触发场景/实际行为」，本文还**引用**了 RelayTheme.swift（主题色值）以及 ContentView.swift、RelaySettingsView.swift、RelayAgentEngine.swift 中的调用点（均以「引用上下文」标注并给出行号，不属于本文分析范围，仅作行为佐证）。
>
> ⚠️ 重要总体结论：本参考树是一份**进行中的重构快照，当前无法编译**。已发现两处硬性不一致（见 §6.8、§3.7）与若干「半成品/死代码」（§9）。移植前必须先确定「1:1 基准」：以哪个版本为准、不一致处如何裁决。

---

# 一、记忆数据模型（MemoryModels.swift）

全部模型均使用 Swift **合成 Codable**（synthesized Codable），**没有任何自定义 CodingKeys**——JSON 键名 = 属性名。共 5 个类型：1 个枚举 MemoryCategory、3 个结构体（Conversation、MemoryEntry、RetrievalResult）、1 个内部结构体 IndexedMemory。

## 1.1 MemoryCategory —— 记忆分类（L4–L11）

~~~
enum MemoryCategory: String, Codable, CaseIterable
~~~

| case | rawValue（= JSON 值） |
|---|---|
| userPreference | "userPreference" |
| projectDecision | "projectDecision" |
| importantFact | "importantFact" |
| longTermTask | "longTermTask" |
| conversation | "conversation" |
| other | "other" |

- 以 String 原始值编解码；CaseIterable（可遍历 6 个分类，按声明顺序）。
- 源码中**没有**任何用户可见的中文标签映射（设置界面里显示什么由 RelaySettingsView 决定，不在本文件）。

## 1.2 Conversation —— 对话记录（L14–L28）

~~~
struct Conversation: Identifiable, Codable, Equatable
~~~

| 字段 | 类型 | 默认值（init 参数） | JSON 键 | 说明 |
|---|---|---|---|---|
| id | UUID | UUID()（随机 v4） | id | 唯一标识 |
| title | String | "新对话" | title | 对话标题 |
| createdAt | Date | Date()（当前时刻） | createdAt | 创建时间 |
| updatedAt | Date | Date() | updatedAt | 最后更新时间 |
| messages | [Message] | [] | messages | 消息数组（元素见 §5） |

- 自定义成员构造器（L21–L27），所有参数有默认值；字段中 title/createdAt/updatedAt/messages 为 var，id 为 let。
- Equatable：合成实现按全部 5 个字段比较。

## 1.3 MemoryEntry —— 长期记忆条目（L31–L51）

~~~
struct MemoryEntry: Identifiable, Codable, Equatable
~~~

| 字段 | 类型 | 默认值 | JSON 键 | 说明 |
|---|---|---|---|---|
| id | UUID | UUID() | id | 唯一标识 |
| content | String | 无默认（必填） | content | 记忆内容 |
| category | MemoryCategory | .other | category | 分类，编码为 rawValue 字符串 |
| createdAt | Date | Date() | createdAt | 创建时间 |
| updatedAt | Date | Date() | updatedAt | 更新时间 |
| importance | Double | 0.5 | importance | 重要度（0–1 语义，源码未强制范围） |
| tags | [String] | [] | tags | 标签数组 |
| sourceConversationID | UUID? | nil | sourceConversationID | 来源对话；**nil 时该键在 JSON 中被省略**（合成 Codable 对 Optional 用 encodeIfPresent） |

- 初始化器（L41–L50）：content 必填，其余有默认值。
- 重要度 importance 目前**只存储不参与检索评分**（RetrievalIndex L76–L78 有注释明确说明 "ignore for now"）。

## 1.4 RetrievalResult / MemorySource —— 检索结果（L54–L64）

~~~
struct RetrievalResult: Identifiable, Equatable   // 注意：NOT Codable
~~~

| 字段 | 类型 | 说明 |
|---|---|---|
| id | UUID | 条目 id |
| content | String | 命中内容 |
| score | Double | 相关度得分（算法见 §3.4） |
| source | MemorySource | 来源 |

嵌套枚举：

~~~
enum MemorySource: String, Codable, Equatable {
    case memory = "memory"
    case conversation = "conversation"
}
~~~

- RetrievalResult 本身**不 Codable**（仅 MemorySource 是），即检索结果不参与持久化。
- 合成成员构造器，无自定义 init。

## 1.5 IndexedMemory —— 检索索引内部结构（L67–L106）

~~~
struct IndexedMemory: Equatable    // NOT Codable，不落盘
~~~

| 字段 | 类型 | 说明 |
|---|---|---|
| id | UUID | 条目 id（消息 id 或记忆 id） |
| content | String | 原始内容 |
| tokens | Set<String> | 词元集合（小写） |
| ngrams | Set<String> | 3 字符 n-gram 集合（小写） |
| metadata | RetrievalResult.MemorySource | 来源标记 |

- 自定义 init（L74–L81）：对 content.lowercased() 调用 tokenize 与 ngrams(from:length:3)，结果去重存入 Set。
- 静态分词函数：
  - tokenize（L83–L95）：正则 "[\p{Alphabetic}]+|\p{Nd}+"，用 NSRegularExpression 在 **utf16 坐标系**上枚举匹配，取子串并 lowercased()。连续字母/文字构成一个 token，数字（Nd 类）构成一个 token。
  - ngrams(from:length:)（L97–L105）：把文本转成 **Character 数组**（字素簇），滑窗取连续 3 字符；文本长度 < 3 返回空。

## 1.6 JSON 编解码全局约定（数据迁移兼容的关键）

MemoryStore 全程使用**默认配置**的 JSONEncoder / JSONDecoder（未设置任何 strategy），因此落盘格式为：

| 类型 | 编码结果 |
|---|---|
| Date | **Double：自 2001-01-01T00:00:00Z（Apple 参考纪元）起的秒数**（.deferredToDate 默认策略）。例：2026-12-06 约 818208000 |
| UUID | **大写** UUID 字符串，如 "1A2B3C4D-…-…-…-ABCDEF012345" |
| Optional = nil | **该键整体省略**（合成 Codable 用 encodeIfPresent） |
| enum（String rawValue） | rawValue 字符串 |
| 输出格式 | 默认紧凑单行（未设 .prettyPrinted/.sortedKeys）；键按属性声明顺序 |
| 解码端 | 同样默认：Date 按参考纪元 Double 解码、缺失键视为 nil；必填键缺失则整体解码失败 |

→ Windows 版若要与 macOS 版**双向数据迁移**，必须逐字节兼容上述约定（详见 §9 第 1 条）。

---

# 二、记忆存储（MemoryStore.swift）

## 2.1 类声明与发布状态（L4–L18）

~~~
@MainActor
final class MemoryStore: ObservableObject
~~~

| 成员 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| conversations | @Published private(set) [Conversation] | [] | 全部对话 |
| memories | @Published private(set) [MemoryEntry] | [] | 全部长期记忆 |
| isEnabled | @Published Bool | **true** | 「启用长期记忆」开关 |
| isPaused | @Published Bool | **false** | 「暂停记忆记录」开关 |
| activeConversationID | private UUID? | nil | 当前活动对话 |
| index | private RetrievalIndex | RetrievalIndex() | 内存索引（运行期构建） |
| storeURL | private URL | 见 §2.2 | 存储文件 |
| cancellables | private Set<AnyCancellable> | [] | Combine 订阅 |

- 全部逻辑跑在主线程（@MainActor），**无任何并发保护**。
- conversations / memories 外部只读（private(set)），只能通过方法修改。

## 2.2 存储路径（L34–L40）

~~~
static func defaultStoreURL() -> URL {
    let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
        ?? FileManager.default.temporaryDirectory
    return support
        .appendingPathComponent("Relay", isDirectory: true)
        .appendingPathComponent("MemoryStore.json")
}
~~~

- 实际路径（macOS）：~/Library/Application Support/Relay/MemoryStore.json。
- 取不到 ApplicationSupport 时降级到临时目录。
- → Windows 对应位置建议 %APPDATA%\Relay\MemoryStore.json（见 §9）。

## 2.3 初始化与加载逻辑（L22–L32、L124–L140、L157–L166）

1. init(storeURL:)：保存路径 → 新建空 RetrievalIndex → **同步调用 load()** → 订阅 $isEnabled、$isPaused，每次变化都触发 persist()。
2. load()：
   - 文件存在 → 读 Data → JSONDecoder().decode(StoredMemoryData.self) → 还原 conversations/memories/activeConversationID → **全量重建索引** index = buildIndex()。
   - **加载失败**（任何解码错误）→ print("⚠️ 记忆存储加载失败: \(error)")（仅控制台，无 UI 提示）→ 调 reset()（清空三数组与索引，**不写盘**；坏文件保留在磁盘上，下次启动会再次失败再次 reset）。
   - 文件不存在 → 只 createDirectoryIfNeeded()（递归创建 Relay 目录），保持空状态。
3. reset()（L161–L166）：conversations=[]、memories=[]、activeConversationID=nil、index=新空索引。**不触发 persist、不删除磁盘文件。**

## 2.4 保存时机（persist，L142–L159）

persist() 为**全量同步重写**：先 createDirectoryIfNeeded()，把三个字段打包成 StoredMemoryData → JSONEncoder().encode → json.write(to: storeURL)（**直接覆盖写，非原子写**）。失败仅 print("⚠️ 记忆存储持久化失败: \(error)")。

触发 persist 的每一个时机：

| 时机 | 代码位置 |
|---|---|
| 启动后 isEnabled 每次变化 | L26–L28 sink |
| 启动后 isPaused 每次变化 | L29–L31 sink |
| 新建对话 | L49 |
| 追加消息 | L64 |
| 删除对话 | L74 |
| 新增记忆 | L93 |
| 删除记忆 | L99 |
| clearAll 清空 | L107 |
| importData 导入成功后 | L234 |

⚠️ **注意**：StoredMemoryData（L198–L202）只含 conversations/memories/activeConversationID **三个字段**，isEnabled/isPaused 虽然每次变化都触发 persist，却**根本不会被写入文件**——这两个开关**不持久化**，每次启动都回到默认值 true/false（原版缺陷，见 §9）。

## 2.5 对话管理行为

### startNewConversation（L44–L51）
- 签名：func startNewConversation(title: String = "新对话") -> UUID。
- 新建 Conversation（messages 空、createdAt=updatedAt=now）→ append → activeConversationID = id → persist → 返回 id。
- **整个工程除内部调用外无人调用此方法**（见 §2.10），活动对话的实际来源是 addMessage 的自动创建。

### addMessage（L53–L65）
1. 若 activeConversationID == nil → 先 startNewConversation()（默认标题"新对话"）。
2. 找不到对应对话则静默 return。
3. 追加消息、updatedAt = Date()。
4. **仅当 isEnabled && !isPaused** 才把消息加入索引：index.add(IndexedMemory(id: message.id, content: message.text, metadata: .conversation))（索引按消息 id，而非对话 id）。
5. persist。
- 边界：记忆被暂停/关闭时，消息**仍然落盘**（写进 conversation.messages），只是不进入检索索引。

### deleteConversation（L67–L75）
- 从 conversations 删除；若删的是活动对话则 activeConversationID = nil。
- **级联删除**：memories = memories.filter { $0.sourceConversationID != id }（该对话来源的记忆一并删除）。
- **全量重建索引** index = buildIndex()（因为被删对话的消息也被索引）。
- persist。

## 2.6 记忆管理行为

### addMemory（L79–L94）
- 签名：func addMemory(content:category:importance:tags:sourceConversationID:)，默认 category=.other、importance=0.5、tags=[]、sourceConversationID=nil。
- **守卫：isEnabled && !isPaused 不满足直接 return**（与 addMessage 不同——记忆在暂停时连落盘都不做）。
- 新建 MemoryEntry（createdAt=updatedAt=now）→ append → 加入索引（metadata=.memory）→ persist。
- **没有任何去重/合并逻辑**（同内容重复添加产生多条）。

### deleteMemory（L96–L100）
- memories.removeAll { $0.id == id } → **全量重建索引** → persist。

### clearAll（L102–L108）
- 清空 conversations、memories、activeConversationID=nil、index=新空索引 → persist。
- **不重置** isEnabled/isPaused（这两个开关值保留在内存中）。

### pause（L110–L112）
- 仅 isPaused = paused；后续靠 isPaused 的 sink 触发 persist。**工程内无外部调用者。**

## 2.7 检索入口（L116–L120）

~~~
func retrieve(query: String, limit: Int = 5) -> [RetrievalResult] {
    guard isEnabled else { return [] }
    let allItems = buildIndexedItems()
    return index.retrieve(query: query, limit: limit, from: allItems)
}
~~~

- isEnabled == false 时**不检索**直接返回空数组（isPaused 不影响检索，只影响新内容入索引）。
- buildIndexedItems()（L183–L194）：现场把**全部** memories + 全部 conversations 的所有 messages 重新组装成 [IndexedMemory]（O(N) 全量重建列表；注意这不是 index 成员变量本身）。
- **工程内无外部调用者**（死 API，见 §2.10）。

## 2.8 持久化结构 StoredMemoryData 与文件示例（L196–L202）

~~~
private struct StoredMemoryData: Codable {
    var conversations: [Conversation]
    var memories: [MemoryEntry]
    var activeConversationID: UUID?
}
~~~

MemoryStore.json 示例（键名/类型/编码规则见 §1.6）：

~~~json
{
  "conversations": [
    {
      "id": "1A2B3C4D-5678-90AB-CDEF-0123456789AB",
      "title": "新对话",
      "createdAt": 818208000.123456,
      "updatedAt": 818217180.654321,
      "messages": [
        { "id": "F1E2D3C4-5678-90AB-CDEF-0123456789AB", "text": "I want to clean my desktop.", "isUser": true, "timestamp": 818217100.0 },
        { "id": "A1B2C3D4-5678-90AB-CDEF-0123456789AB", "text": "好的，我正在处理：「I want to clean my desktop.」。", "isUser": false, "timestamp": 818217100.4 }
      ]
    }
  ],
  "memories": [
    {
      "id": "9F8E7D6C-5678-90AB-CDEF-0123456789AB",
      "content": "用户偏好暗色主题",
      "category": "userPreference",
      "createdAt": 818208000.0,
      "updatedAt": 818208000.0,
      "importance": 0.8,
      "tags": ["偏好"],
      "sourceConversationID": "1A2B3C4D-5678-90AB-CDEF-0123456789AB"
    },
    {
      "id": "11111111-2222-3333-4444-555555555555",
      "content": "记住：会议在周五下午三点",
      "category": "other",
      "createdAt": 818209000.0,
      "updatedAt": 818209000.0,
      "importance": 0.5,
      "tags": []
    }
  ],
  "activeConversationID": "1A2B3C4D-5678-90AB-CDEF-0123456789AB"
}
~~~

- 第 2 条记忆 sourceConversationID 为 nil → 该键省略（示例中未出现）。
- activeConversationID 为 nil 时同样省略。

## 2.9 单例、大小估算、导出/导入

- **单例**：static let shared = MemoryStore()（L206），使用默认路径。
- **estimatedStorageSize**（L210–L214）：分别对 conversations 与 memories 做 JSON 编码，取编码后字节数之和（Int64）。注：这是"编码后大小"而非磁盘占用。
- **exportData()**（L218–L225）：返回当前三字段打包的 JSON Data（与 MemoryStore.json 同构），供备份/迁移。
- **importData(_:)**（L227–L238）：解码 StoredMemoryData → **整体替换** conversations/memories/activeConversationID（**覆盖式导入，不合并、不去重**）→ 重建索引 → persist。失败仅 print("⚠️ 记忆导入失败: \(error)")，现有数据不受影响。

## 2.10 外部实际调用点（引用上下文）

| 调用 | 位置 | 场景 |
|---|---|---|
| MemoryStore.shared 单例注入 | ContentView.swift:5、:10、:41、:51 | 应用主体持有 |
| memoryStore.addMessage(userMessage) / addMessage(relayMessage) | ContentView.swift:105、:116 | sendMessage 流程（用户消息立即落库；助手回复延迟 400ms 后落库） |
| Toggle("启用长期记忆", isOn: $memoryStore.isEnabled) | RelaySettingsView.swift:454 | 设置页开关 |
| Toggle("暂停记忆记录", isOn: $memoryStore.isPaused) | RelaySettingsView.swift:455 | 设置页开关 |
| memoryStore.memories.count / .conversations.count / formatBytes(memoryStore.estimatedStorageSize) | RelaySettingsView.swift:463、:469、:475 | 数据统计展示 |
| Button("清空", role: .destructive) { memoryStore.clearAll() } | RelaySettingsView.swift:501、:514、:588 | 清空按钮（destructive 红色角色） |
| MemoryExportDocument(data: exportData …) + memoryStore.exportData() | RelaySettingsView.swift:505、:521–522、:578 | 导出（见 §4.3） |
| MemoryStore.shared.importData(data) | RelaySettingsView.swift:509、:582 | 导入 |
| memoryStore.deleteMemory(id:) | RelaySettingsView.swift:865、:989 | 设置页删除单条记忆 |
| 列表 Section 标题 Section("长期记忆 (\(memoryStore.memories.count))") / Section("历史对话 (\(memoryStore.conversations.count))") | RelaySettingsView.swift:820、:842 | 按 createdAt / updatedAt 倒序排列展示 |
| 主界面记忆数徽标 Text("\(memoryStore.memories.count) 记忆") | ContentView.swift:199 | 顶部显示 |

**未被任何外部代码调用的 API（原版预留/死代码）**：startNewConversation（仅 addMessage 内部用）、deleteConversation、addMemory、pause、retrieve。RelayAgentEngine（RelayAgentEngine.swift:129–136）只是持有引用，从未调用任何记忆方法——**长期记忆的自动写入/检索链路在 Agent 引擎中尚未接线**。

---

# 三、检索索引（RetrievalIndex.swift）

## 3.1 数据结构（L4–L7）

~~~
struct RetrievalIndex {
    private var tokenIndex: [String: Set<UUID>] = [:]   // token → 条目 id 集合
    private var ngramIndex: [String: Set<UUID>] = [:]   // 3-gram → 条目 id 集合
    private var entries: [UUID: IndexedMemory] = [:]    // id → 条目原文
}
~~~

**纯内存倒排索引，不落盘**（每次启动/删除/导入时全量重建）。无向量、无 TF-IDF、无 BM25——最简单的集合交叠打分。

## 3.2 索引构建（add/remove/rebuild）

- add(_:)（L9–L17）：存条目 → 每个 token、每个 ngram 分别登记到倒排表（default: [] 惰性建集）。
- remove(_:)（L19–L33）：按条目记录回删其全部 token/ngram 映射，集合空则删键。
- rebuild(from:)（L97–L104）：清空三个结构后逐个 add。
  - ⚠️ **编译错误**：rebuild 声明为 func（非 mutating），却调用 removeAll() 修改自身——struct 上这是非法写法，本文件按当前内容无法编译（工程内也没有任何调用者）。
- 分词/ngram 静态函数（L106–L128）与 MemoryModels.swift 中的实现**完全重复**（两处拷贝，移植时只需实现一份）。

## 3.3 分词与 n-gram 的实际效果（对中文尤其重要）

- 正则 [\p{Alphabetic}]+|\p{Nd}+：Unicode 属性类。**汉字（Han）属于 Alphabetic**，且相邻汉字连在一起 → **一整段连续中文（中间无标点）只会切成一个超长 token**，token 级匹配对中文基本失效；真正的中文匹配能力来自 3-gram（字符三元组，如"我的桌"、"的桌面"）。
- 数字串（Nd 类）整体成一个 token；中英文混排会按「字母段/数字段」切分。
- 全部小写化后索引（大小写不敏感）。
- ngram 在 **Character（字素簇）**上切片：Array(text) 按 Swift Character 而非码点——emoji 组合序列（如带肤色 emoji、国旗）在 Swift 是一个 Character，在 Python 里默认按码点切片会切出不同结果（§9）。

## 3.4 检索流程与相关度计算（L35–L95）

1. **空查询分支**（L37–L47）：query 去掉首尾空白后为空 →
   - 将全部条目按 id.uuidString **字典序降序**排列（源码注释自认 "not ideal but works"——UUID v4 随机，这并非真正的时间顺序）；
   - 取前 limit 条，**score 统一 1.0**，source 照搬。
2. **正常查询**：
   - 查询串小写 → 生成 queryTokens、queryNGrams（同一套分词/ngram）；
   - **线性遍历所有条目**（不是走倒排索引！倒排表建了但检索没用）逐个打分：
     - ① Token 交叠：tokenOverlap / max(item.tokens.count, queryTokens.count)，且仅当 item.tokens 非空；
     - ② Ngram 交叠：ngramOverlap / max(item.ngrams.count, queryNGrams.count)，且仅当 item.ngrams 非空；
     - ③ **子串奖励**：item.content.lowercased().contains(queryLower) 命中整句包含 → **+1.0**（权重最高）；
     - 重要度 importance 不参与评分（L76–L78 注释明确放弃）。
   - **score > 0 才进入候选**；
   - 按 score **降序**排序（同分保持遍历顺序）；prefix(limit) 截断；
   - 映射回 RetrievalResult 时 content 取自索引内部的 entries（entries[tuple.id]?.content ?? ""）。

## 3.5 边界情况

| 情况 | 行为 |
|---|---|
| query 空白 | 返回 uuidString 降序前 N 条，score=1.0（§3.4.1） |
| isEnabled=false | MemoryStore.retrieve 直接返回 []（不进索引层） |
| 条目内容长度 < 3 | ngrams 为空 → 只有 token 项参与（子串奖励仍可能命中） |
| 查询命中多条、limit=5 | 取分最高的 5 条 |
| 空库 | 返回 [] |
| 停用词 | **无停用词表**，所有 token 一视同仁 |

## 3.6 与 MemoryStore 的配合

- MemoryStore.index（成员变量）在 addMessage/addMemory 时增量 add，在 load/deleteConversation/deleteMemory/clearAll/importData 时 buildIndex() 全量重建（L170–L181，遍历全部 memories + 全部 messages）。
- MemoryStore.retrieve 实际传入的是 buildIndexedItems() 现场重建的列表（可能与 index.entries 状态错位；当前代码路径下两者内容一致，但 content 回查走的是 index.entries——移植时注意保持等价）。

---

# 四、记忆导出文档（MemoryExportDocument.swift）

## 4.1 类型声明（L6–L8）

~~~
struct MemoryExportDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.json] }
    static var writableContentTypes: [UTType] { [.json] }
    var data: Data
~~~

- 基于 SwiftUI 的 **FileDocument**（导出/导入文档包装），声明可读写内容类型均为 **UTType.json**（application/json，扩展名 .json）。
- 本身没有文件结构——它就是**一个 Data 字节包装**，具体字节即 MemoryStore.exportData() 的 JSON（§2.8 结构）。

## 4.2 FileDocument 协议实现

| 成员 | 代码 | 行为 |
|---|---|---|
| init(data: Data = Data()) | L12–L14 | 直接持有字节 |
| init(configuration: ReadConfiguration) throws | L16–L21 | 读文件字节；取不到 regularFileContents 则抛 CocoaError(.fileReadCorruptFile)（导入损坏文件时报错） |
| fileWrapper(configuration:) | L23–L25 | 写文件：FileWrapper(regularFileWithContents: data)，无文件名建议、无加密 |

## 4.3 使用场景（引用上下文，RelaySettingsView.swift）

| 场景 | 代码位置 | 逐字细节 |
|---|---|---|
| 记忆导出 | :505 | .fileExporter(isPresented: $showExportSheet, document: MemoryExportDocument(data: exportData ?? Data()), contentType: .json, defaultFilename: "RelayMemory_\(Date().formatted(date: .numeric, time: .omitted)).json") —— 默认文件名如 "RelayMemory_2026年12月6日.json"（日期本地化、不含时间） |
| 全量数据导出 | :578 | 同上，默认文件名 "RelayAllData_\(Date().formatted(date: .numeric, time: .omitted)).json" |
| 导出数据来源 | :521–522 | if let data = memoryStore.exportData() { exportData = data } |
| 导入 | :509、:582 | .fileImporter 回调中 MemoryStore.shared.importData(data) |

- **导出的字节内容 = MemoryStore.json 的完整信封**（conversations + memories + activeConversationID），因此导出文件可被 importData 原样读回，也可直接覆盖到 ApplicationSupport 目录当作存储文件使用。

## 4.4 导出文件示例

见 §2.8 的 JSON 示例——导出文件与磁盘存储文件**同构、同编码规则**。

---

# 五、消息模型（Message.swift）

## 5.1 结构（L4–L15）

~~~
struct Message: Identifiable, Codable, Equatable {
    let id: UUID
    let text: String
    let isUser: Bool
    let timestamp: Date
}
~~~

| 字段 | 类型 | 默认值 | JSON 键 | 说明 |
|---|---|---|---|---|
| id | UUID | UUID() | id | 消息唯一标识 |
| text | String | 无默认（必填） | text | 消息正文 |
| isUser | Bool | 无默认（必填） | isUser | **角色唯一表达**：true=用户，false=助手/Relay |
| timestamp | Date | Date() | timestamp | 发送/产生时间 |

- 自定义成员构造器（L10–L15）；合成 Codable，无 CodingKeys；JSON 编码规则同 §1.6（timestamp 为参考纪元 Double、id 为大写 UUID 字符串）。

## 5.2 任务书期望字段 vs 实际（重要差异）

| 期望 | 实际 | 结论 |
|---|---|---|
| 角色 role | 只有 isUser: Bool | 无独立 role 枚举（如 user/assistant/system/tool） |
| 状态（发送中/流式/失败） | **无任何状态字段** | 流式光标、错误、重试等状态都不存在于此模型 |
| 内容类型（文本/图片/附件） | 只有 text: String | 不支持多模态消息 |
| 模型标识、token 用量 | 无 | 无 |

## 5.3 JSON 示例（消息元素）

~~~json
{ "id": "3F2E1D0C-9B8A-7654-3210-FEDCBA987654", "text": "I want to clean my desktop.", "isUser": true, "timestamp": 818217100.0 }
~~~

## 5.4 使用行为（引用上下文，ContentView.swift:99–119）

- 发送流程 sendMessage()：输入 trimmingCharacters(in: .whitespacesAndNewlines) 后为空则直接 return；否则构造用户 Message（isUser=true）→ 追加到 UI messages → memoryStore.addMessage → 清空输入框 → Task 中 sleep 400ms（400_000_000 纳秒）后追加固定模板回复 Message(text: "好的，我正在处理：「\(text)」。", isUser: false) 并同样 addMessage。
- 该模板回复是当前唯一的"助手回复"来源（AgentEngine 尚未接入此流程）。

---

# 六、消息气泡 UI（MessageBubble.swift）

## 6.0 版本事实（先读这条）

本文件当前定义 MessageBubble(message:) **只接受一个参数**，内部用 @Environment(\.colorScheme) + **硬编码颜色**，**完全不使用 RelayTheme**；而 ContentView.swift:306 却以 MessageBubble(message: message, theme: theme) 两个参数调用——**参考树当前无法编译**（见 §6.8）。下文以本文件实际代码为准逐项描述，同时标注与主题系统对应值的映射关系。

## 6.1 整体布局（L7–L23）

层级（由外到内）：

1. **HStack** alignment: .bottom，spacing: 8（头像与气泡水平间距 8pt，底边对齐）。
   - 用户消息（isUser=true）顺序：Spacer(minLength: 40) → 气泡 → 头像（**右侧布局**）；
   - 助手消息顺序：头像 → 气泡 → Spacer(minLength: 40)（左侧布局）。
   - 对侧 Spacer 最小 40pt → 气泡最大宽度被隐式限制为「可用宽度 − 40 − 头像 32 − 间距」（**无显式 maxWidth**）。
2. **transition**（L19–L22）：不对称转场——插入 scale(0.9).combined(with: .opacity) + spring(response: 0.3, dampingFraction: 0.8)；移除 scale(0.9)+opacity + easeIn(duration: 0.15)。（数值与 RelayTheme.animationConfig 的 listInsertion/listRemoval 相同，但此处是硬编码；ContentView.swift:308–311 在外层又叠加了一层用 theme 配置的转场。）

## 6.2 气泡内容（L26–L55）

气泡本体是 VStack(alignment: user ? .trailing : .leading, spacing: 4)，两个子元素：

1. **消息文本** Text(message.text)：
   - 字体 .body（平台正文）；颜色：用户 .white，助手 Color.primary；
   - .textSelection(.enabled)：文本**可选可复制**（鼠标拖选后 Cmd+C）；
   - .fixedSize(horizontal: false, vertical: true)：宽度可压缩换行、高度随内容；
   - .padding(.horizontal, 16)、.padding(.vertical, 12)；
   - **背景**：UnevenRoundedRectangle（四角可独立圆角，见下）+ .shadow。
2. **时间戳** Text(message.timestamp, style: .time)：
   - 只显示**时间**（如 "10:33"，本地化，无日期）；
   - .font(.caption2)、Color.secondary.opacity(0.7)、.padding(.horizontal, 4)；
   - 位于**气泡圆角背景之外**（VStack 的第二个元素，在气泡下方、对齐侧）。

## 6.3 气泡形状 / 颜色 / 阴影对照（L37–L47、L57–L63）

圆角（UnevenRoundedRectangle cornerRadii）：

| 角 | 用户气泡 | 助手气泡 |
|---|---|---|
| topLeading | 20 | 4（"尾巴"角） |
| topTrailing | 4（"尾巴"角） | 20 |
| bottomLeading | 20 | 20 |
| bottomTrailing | 20 | 4（"尾巴"角） |

- 即：用户气泡左/下 20、右上 4；助手气泡右/下 20、左上+右下 4（不对称"引线"造型）。

填充色（**硬编码，仅跟随系统深浅色**，不跟随 RelayTheme.accent/RelayAppearance）：

| 元素 | 深色（colorScheme==.dark） | 浅色 |
|---|---|---|
| 用户气泡 bubbleColor（L57–L59） | Color(red: 0.0, green: 0.48, blue: 1.0)（=RelayTheme 蓝） | Color(red: 0.0, green: 0.35, blue: 0.85)（更深的蓝） |
| 助手气泡 assistantBubbleColor（L61–L63） | Color(white: 0.18) | Color(white: 0.95) |

阴影（.shadow 施加在气泡背景上）：

| | 颜色 | radius | x | y |
|---|---|---|---|---|
| 用户气泡 | Color.black.opacity(0.15) | 12 | 0 | 4 |
| 助手气泡 | Color.black.opacity(0.08) | 8 | 0 | 2 |

## 6.4 头像 AvatarView（L66–L80）

ZStack：底层 Circle().frame(width: 32, height: 32)（直径 **32pt** 圆形），上层 Image(systemName:)。

| | 用户 | 助手 |
|---|---|---|
| 圆底填充 | Color(red: 0.0, green: 0.48, blue: 1.0)（固定蓝，不分深浅色） | Color.gray.opacity(0.3) |
| SF Symbol | "person.fill" | "arrow.uturn.forward" |
| 图标字体 | .system(size: 14, weight: .medium) | 同左 |
| 图标颜色 | .white | .gray |

## 6.5 不存在的能力（任务书逐项核对，结论：均未实现）

| 任务书条目 | 实际 | 说明 |
|---|---|---|
| Markdown 渲染 | ❌ 无 | 纯 Text 明文展示，**加粗**、# 标题等会原样显示 |
| 代码块渲染 | ❌ 无 | 无语法高亮、无代码背景块 |
| 复制/操作菜单 | ❌ 无 contextMenu/按钮 | 仅靠 textSelection 手动选中复制 |
| 加载/流式光标 | ❌ 无 | Message 模型无状态字段，气泡无任何动画指示 |
| 错误状态 | ❌ 无 | 无失败重试样式 |
| 头像点击交互 | ❌ 无 | 纯装饰 |

## 6.6 Preview 内容（逐字，L82–L93）

~~~
MessageBubble(message: Message(id: UUID(), text: "Hello, Relay! 这是一个测试消息，包含多行内容来测试气泡的自适应高度和宽度。", isUser: false))
MessageBubble(message: Message(id: UUID(), text: "I want to clean my desktop.", isUser: true))
MessageBubble(message: Message(id: UUID(), text: "短消息", isUser: false))
MessageBubble(message: Message(id: UUID(), text: "这是一条很长的用户消息，用来测试用户气泡在右侧对齐以及长文本的换行处理是否正确工作。", isUser: true))
~~~

Preview 容器 VStack(spacing: 16).padding().background(Color(NSColor.windowBackgroundColor))。

## 6.7 与 RelayTheme 的对应关系（引用 RelayTheme.swift）

- 用户气泡深色 = RelayTheme.blue 的 RGB（0.0, 0.48, 1.0）（RelayTheme.swift:10）；浅色用的 (0.0, 0.35, 0.85) 在主题中无对应值。
- 气泡未使用 semanticColors 的任何语义色；主题系统里与之语义最近的是 surface（深 0.12/浅 0.98）、glassBackground、glassBorder 等（RelayTheme.swift:150–192）。
- 深色判断仅 @Environment(\.colorScheme)：若用户手动把 RelayAppearance 设为深色而系统仍浅色，气泡仍按浅色渲染（不一致点）。
- 动画数值与 AnimationConfig.listInsertion/listRemoval（RelayTheme.swift:213–214）一致，但未读取 motion（减少动态效果）偏好。

## 6.8 ContentView 调用签名不一致（关键缺陷）

- ContentView.swift:306：MessageBubble(message: message, theme: theme)。
- 本文件 L3–L5：struct MessageBubble: View { let message: Message; @Environment(\.colorScheme) var colorScheme } —— **没有 theme 参数**。
- 结论：参考树处于「ContentView 已主题化改造、MessageBubble 未同步」的中间状态，**无法编译**。移植前必须确认目标基准（例如：以 ContentView 的调用为准，将 MessageBubble 主题化；或反之）。

---

# 七、输入区 RelayComposer（RelayComposer.swift）

## 7.1 顶层结构与控件清单（按层级/出现顺序，L3–L83）

~~~
struct RelayComposer: View {
    @Binding var text: String          // 输入文本（父级持有）
    let onSend: () -> Void             // 发送回调
    var accentColor: Color             // 强调色（由父级传入）
    var isProcessing: Bool = false     // 处理中标记
    @Environment(\.colorScheme) var colorScheme
    @State private var isHovering = false
    @FocusState private var isFocused: Bool
    @State private var buttonScale: CGFloat = 1.0   // 死状态：从未被修改（见 §7.4）
}
~~~

1. **HStack** spacing: 12（输入框与发送按钮间距 12），.padding(.horizontal, 16)、.padding(.vertical, 12)。
   - ① **输入框 ZStack**（alignment: .trailing，L16–L44）：
     - TextField("告诉 Relay 你的目标…", text: $text, axis: .vertical) —— **placeholder 原文："告诉 Relay 你的目标…"**（含中文省略号"…"）。
       - .textFieldStyle(ComposerTextFieldStyle(...))（§7.2）；
       - .lineLimit(1...6)：**自动增高**，1 行起步、最多 6 行，超过后内部滚动；
       - .submitLabel(.send)：回车键显示为"发送"语义；
       - .onSubmit(onSend)：**回车即触发发送回调**；
       - .disabled(isProcessing)：处理中禁用输入。
     - 处理中指示（L34–L43，仅 isProcessing 时出现，叠在输入框**右内侧**）：
       - HStack(spacing: 4)：ProgressView().controlSize(.mini)（迷你转圈）+ Text("思考中…").font(.caption2).foregroundStyle(.secondary)（**文案原文："思考中…"**），.padding(.trailing, 8)。
   - ② **发送按钮 Button**（L47–L64）：
     - action: onSend；
     - 图标：Image(systemName: isProcessing ? "hourglass" : "paperplane.fill") —— 正常 "paperplane.fill"（纸飞机），处理中变 "hourglass"（沙漏）；
     - 图标 .font(.title3.weight(.semibold))、.foregroundStyle(.white)；
     - .frame(width: 44, height: 44) 圆形按钮 44×44；
     - 背景 Circle()：可发送且非处理中时填 accentColor，否则 Color.secondary.opacity(0.3)；阴影：可发送时 accentColor.opacity(0.4)（radius 8, x 0, y 2），否则 .clear；
     - .scaleEffect(buttonScale)——buttonScale 恒为 1.0（死代码）；
     - .disabled(!canSend || isProcessing)；
     - .buttonStyle(ComposerButtonStyle(pressScale: 0.92, hoverScale: 1.05))（§7.4）；
     - .animation(.spring(response: 0.15, dampingFraction: 0.7), value: canSend)（可发送状态切换动画）。
2. 外容器背景 ComposerBackground(...)（L68–L75，§7.5）。

canSend（L78–L80）：!text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty —— **纯空白不可发送**（按钮禁用）。

## 7.2 文本框样式 ComposerTextFieldStyle（L94–L119）

主题参数 ComposerThemeColors（L87–L92）：background / border / focusRing / placeholder 四个颜色。本视图传入两组：

| 参数 | 输入框（L21–L26） | 外容器（L69–L74） |
|---|---|---|
| background | 深色 Color(white: 0.12)；浅色 Color(white: 0.98) | Color(NSColor.windowBackgroundColor).opacity(0.9) |
| border | 深色 Color.white.opacity(0.12)；浅色 Color.black.opacity(0.06) | Color.primary.opacity(0.06) |
| focusRing | accentColor.opacity(0.4) | accentColor.opacity(0.4) |
| placeholder | Color.secondary（实际未用于自定义渲染，仅存值） | Color.secondary |

样式体（_body）：
- .font(.body)、.foregroundStyle(Color.primary)；
- .padding(.horizontal, 16)、.padding(.vertical, 12)；
- 背景 RoundedRectangle(cornerRadius: 14, style: .continuous) 填 background；
- 描边 overlay 同形圆角矩形：
  - 聚焦：focusRing、线宽 **2**；
  - 悬停（未聚焦）：border.opacity(0.5)、线宽 1；
  - 默认：border、线宽 1；
- .onHover：悬停状态变化用 withAnimation(.easeInOut(duration: 0.15)) 更新 isHovering；
- .focused(isFocused)：把焦点状态写回 @FocusState；
- .textSelection(.enabled)：可选中复制。

→ 与 RelayTheme 对照（RelayTheme.swift:157–158 glassBorder 深白 0.12/浅黑 0.08；:161–165 elevatedGlass 深 0.12@0.85/浅 1.0@0.85；:171 focusRing accent.opacity(0.5)）：本视图数值近似但**不完全相同**（浅色 border 0.06 vs 0.08、focusRing 0.4 vs 0.5），即 Composer 与主题系统也是平行硬编码。

## 7.3 处理中指示（L34–L43）

- 仅在 isProcessing == true 时显示：迷你 ProgressView + "思考中…"（.caption2、次要色），靠输入框右内边 8pt。
- 同时输入框与发送按钮均被禁用。
- isProcessing 由父级 ContentView.swift:60 传入：agentEngine.state == .acting || agentEngine.state == .planning。

## 7.4 发送按钮样式 ComposerButtonStyle（L169–L178）

~~~
struct ComposerButtonStyle: ButtonStyle {
    let pressScale: CGFloat   // 0.92
    let hoverScale: CGFloat   // 1.05
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? pressScale : hoverScale)
            .animation(.spring(response: 0.12, dampingFraction: 0.7), value: configuration.isPressed)
    }
}
~~~

- **行为怪癖**：未按下时恒为 hoverScale 1.05（样式内没有悬停检测），即按钮**常驻 1.05 倍**，按下缩到 0.92；无真实 hover 放大。
- 外层 .scaleEffect(buttonScale) 的 buttonScale 恒 1.0（死代码）。

## 7.5 外容器背景 ComposerBackground（L121–L167）

- UnevenRoundedRectangle **四角全 20**（topLeading/topTrailing/bottomLeading/bottomTrailing 均 20）；
- 填充 LinearGradient（.top → .bottom）：background → background.opacity(0.95)（windowBackgroundColor 0.9 的纵向渐变）；
- 描边：聚焦 focusRing（accent 0.4）线宽 2；悬停 border.opacity(0.6) 线宽 1；默认 border 线宽 1；
- 双层阴影：Color.black.opacity(0.08), radius: 16, x: 0, y: 8 + Color.black.opacity(0.04), radius: 4, x: 0, y: 2。

## 7.6 交互行为汇总

| 交互 | 行为 | 依据 |
|---|---|---|
| 回车发送 | ✅ .onSubmit(onSend)；submitLabel(.send) | L29–L30 |
| Shift+Enter 换行 | ❌ **未实现/未自定义**。macOS SwiftUI 多行 TextField（axis:.vertical）默认：Return=提交、**Option+Return=换行**。源码没有任何键盘自定义 | L17–L30 |
| 空/纯空白文本 | 按钮禁用（canSend=false） | L59、L78–L80 |
| 处理中 | 输入框禁用、按钮禁用、图标变 "hourglass"、显示 "思考中…" 转圈 | L31、L34–L43、L48、L59 |
| 自动增高 | 1–6 行（lineLimit(1...6)），第 7 行起框内滚动 | L28 |
| 悬停 | 输入框边框变亮（border.opacity(0.5)，0.15s easeInOut）；外框边框 border.opacity(0.6) | L110、L113–L115、L154 |
| 聚焦 | 输入框/外框描边变 focusRing（accent 40%）、线宽 2 | L110、L154 |
| 发送后 | 由父级清空（ContentView.swift:107 inputText = ""）；本视图不管清空 | — |
| 焦点策略 | 无默认聚焦（无 defaultFocus/focused 触发修饰），打开即不聚焦 | — |

## 7.7 任务书核对：不存在的能力（❌ 均无）

附件/图片按钮、录音按钮、模型选择器、自定义快捷键（除回车提交外）、表情/工具条、发送中断按钮——**本视图均未实现**。输入框只有纯文本、单占位符"告诉 Relay 你的目标…"。

## 7.8 实际接入（引用上下文，ContentView.swift:56–63）

~~~
RelayComposer(
    text: $inputText,
    onSend: sendMessage,
    accentColor: theme.semanticColors.accent,
    isProcessing: agentEngine.state == .acting || agentEngine.state == .planning
)
.padding(.horizontal, 20)
.padding(.bottom, 20)
~~~

## 7.9 Preview 内容（L181–L190）

~~~
@State var text = ""
VStack {
    RelayComposer(text: $text, onSend: {}, accentColor: .blue, isProcessing: false)
    RelayComposer(text: $text, onSend: {}, accentColor: .purple, isProcessing: true)
}
.padding()
.frame(width: 500)
~~~

---

# 八、macOS 专属 API 清单

| # | API | 位置 | 作用 | 触发场景 | Windows/PySide6 替代 |
|---|---|---|---|---|---|
| 1 | FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask) | MemoryStore.swift:35 | 定位 ~/Library/Application Support/Relay/MemoryStore.json | 存储初始化 | %APPDATA%（QStandardPaths.AppDataLocation）+ Relay\MemoryStore.json |
| 2 | NSColor.windowBackgroundColor | RelayComposer.swift:70；MessageBubble.swift:91（Preview） | 取系统窗口背景色做 Composer 底/Preview 底 | 渲染 | 平台主题色（palette().window()） |
| 3 | FileDocument + FileWrapper + ReadConfiguration/WriteConfiguration + UTType.json | MemoryExportDocument.swift 全部 | 文件导出/导入包装（系统文件面板联动） | 设置页 .fileExporter/.fileImporter（RelaySettingsView.swift:505/509/578/582） | QFileDialog + UTF-8 字节读写；MIME application/json |
| 4 | NSRegularExpression + Unicode 属性类 \p{Alphabetic}、\p{Nd} | MemoryModels.swift:85；RetrievalIndex.swift:108 | 分词（ICU 正则） | 索引构建/每次检索 | Python re 不支持 \p{…}：用第三方 regex 模块或按 unicodedata.category（L*/Nl=Alphabetic；Nd=数字）自实现 |
| 5 | Swift Character（字素簇）切片 | MemoryModels.swift:100–103；RetrievalIndex.swift:123–126 | 3-gram 按用户感知字符切 | 索引/检索 | Python 需按字素簇切（emoji ZWJ/组合字符），不能按码点 |
| 6 | @MainActor + ObservableObject/@Published + AnyCancellable（Combine sink） | MemoryStore.swift:4–5、26–31 | 主线程状态 + 响应式持久化 | 所有数据变更 | Qt 信号槽/QObject property notify；单线程执行即可 |
| 7 | JSONEncoder/JSONDecoder 默认策略（Date→参考纪元 Double、UUID→大写串、nil 键省略） | MemoryStore.swift:127–128、150 | 落盘格式 | 每次 persist/load/导入导出 | 自定义 json 编解码层，逐字节兼容（§9.1） |
| 8 | @FocusState / FocusState<Bool>.Binding | RelayComposer.swift:11、95、116 | 焦点状态驱动描边 | 输入框聚焦 | focusInEvent/focusOutEvent |
| 9 | TextField(axis: .vertical) + .lineLimit(1...6) + .submitLabel(.send) + .onSubmit | RelayComposer.swift:17、28–30 | 自动增高多行输入、回车提交 | 每次输入 | QTextEdit/QPlainTextEdit 自实现高度策略 + keyPressEvent（Enter=发送，换行快捷键按平台惯例） |
| 10 | Text(date, style: .time) | MessageBubble.swift:50 | 本地化时间显示 | 每条消息渲染 | QLocale().toString(time) |
| 11 | UnevenRoundedRectangle / RectangleCornerRadii | MessageBubble.swift:37–43；RelayComposer.swift:127–133 | 四角独立圆角 | 渲染 | QPainterPath 自绘 |
| 12 | SwiftUI spring 动画 response/dampingFraction | MessageBubble.swift:20–21；RelayComposer.swift:64、176 | 弹性动画曲线 | 气泡进出、按钮缩放 | QEasingCurve 近似（OutBack/OutCubic） |
| 13 | ProgressView().controlSize(.mini) | RelayComposer.swift:36–37 | 处理中转圈 | isProcessing | QProgressBar(busy) 或自绘 spinner |
| 14 | Date().formatted(date: .numeric, time: .omitted) | RelaySettingsView.swift:505/578（引用上下文） | 导出默认文件名日期 | 导出 | QDate::currentDate().toString(locale) |
| 15 | SF Symbols 图标字体 | MessageBubble.swift:75 "person.fill"/"arrow.uturn.forward"；RelayComposer.swift:48 "paperplane.fill"/"hourglass" | 图标 | 渲染 | 图标库映射（见 §9） |
| 16 | SwiftUI Text 自动换行/fixedSize 布局 | MessageBubble.swift:29–33 | 气泡宽高自适应 | 渲染 | QLabel wordWrap + sizePolicy |

---

# 九、移植到 PySide6 的关键点与风险

**数据兼容（最高优先级）**
1. **落盘格式逐字节兼容**：保持信封 {conversations, memories, activeConversationID}；Date 必须编码为**自 2001-01-01T00:00:00Z 起的秒数 Double**（不是 ISO8601、不是 Unix 时间戳）；UUID 用**大写**字符串；Optional 为 None 时**省略键**。Python 侧需自定义 encoder/decoder（读旧 macOS 文件、写出可被 macOS 读回的文件）。
2. 键名/顺序：合成 Codable 键 = 属性名、按声明顺序输出紧凑 JSON——JSON 解析按键读取即可，但**输出侧**为保持一致性应照此生成。
3. importData 是**整体覆盖**、无合并去重；addMemory 无查重——移植时 1:1 保持（若加去重即破坏行为一致性）。

**检索算法 1:1**
4. 复制评分公式：token 交叠/max + ngram 交叠/max + 子串 +1.0；score>0 过滤；降序；prefix(limit)。空查询按 uuidString 字典序降序、score=1.0（UUID v4 随机序，非时间序——1:1 移植应保留这个"怪行为"或在基准裁决时修正）。
5. 中文：token 是整段连续汉字（\p{Alphabetic} 连续匹配），**真正有效的是 3-gram**；Python 需实现 Unicode Alphabetic/Nd 判断（unicodedata.category：L* 与 Nl → Alphabetic，Nd → 数字），并注意 Swift Character=字素簇，Python 按码点切 emoji 会不一致。
6. 倒排索引在检索时**实际未被使用**（线性遍历打分），移植可先照搬线性实现；索引仅用于 entries 回查 content。

**原版缺陷/半成品——移植前必须裁决（列出全部已知项）**
7. 参考树**无法编译**：① ContentView.swift:306 以 MessageBubble(message:theme:) 调用而定义只有 message（§6.8）；② RetrievalIndex.rebuild 缺 mutating（§3.2）。→ 先定 1:1 基准版本。
8. isEnabled/isPaused 开关不落盘（StoredMemoryData 无此二字段），重启回默认值——移植保留该行为还是修复？
9. 死 API：addMemory/retrieve/startNewConversation/deleteConversation/pause 全工程无调用；记忆自动写入/检索未接入 Agent 引擎。
10. ComposerButtonStyle 未按下恒 1.05 缩放、buttonScale 死状态；MessageBubble 硬编码颜色、不用 RelayTheme、只认系统深浅色——若基准按 ContentView 的"主题化"方向，UI 需按 theme 参数重构。
11. 加载失败只 print 到控制台并静默 reset（不清盘、不提示用户）；persist 失败同样只 print。1:1 移植需保留控制台日志语义（用户可见行为=无提示）。
12. 消息模型无状态/无角色枚举/无流式——与任务书期望的"流式光标/错误状态"不符，需在基准裁决时确认是否扩展。

**UI 像素级对照**
13. 四角独立圆角（气泡 20/4、输入框 14、外框 20）需 QPainterPath 自绘；阴影规格照抄（0.15@12/y4、0.08@8/y2、0.08@16/y8、0.04@4/y2）。
14. 颜色换算：RGB（0.0, 0.48, 1.0）→ (0, 122, 255)；浅色用户气泡 (0, 89, 217)；助手气泡深 (46, 46, 46)/浅 (242, 242, 242)；白/黑 opacity 用 QColor alpha 对应。
15. 字体映射：.body≈13pt 系统、.caption2≈11pt、.title3≈15pt semibold（按平台字体替换，需视觉核对）。
16. SF Symbols → 图标资源映射：person.fill、arrow.uturn.forward、paperplane.fill、hourglass（及上下文引用的 slider.horizontal.3、cpu、magnifyingglass、brain、ellipsis.circle）。
17. 回车/换行：原版 macOS 是 Return=发送、Option+Return=换行；Windows 惯例 Shift+Enter=换行——交互等价性需用户裁决（功能 1:1 vs 平台惯例）。
18. 时间戳只显示时分（.time），用 QLocale 本地化格式。

**行为逻辑清单（易漏）**
19. addMessage：无活动对话时自动创建标题"新对话"的对话；关闭/暂停时消息仍落盘但不入索引；addMemory 在关闭/暂停时**直接拒绝写入**。
20. deleteConversation 级联删除 sourceConversationID 匹配的记忆 + 全量重建索引；deleteMemory/导入/加载后同样全量重建。
21. 每次变更**同步全量重写** MemoryStore.json（非原子）——大库有性能与断电损坏风险；1:1 先照搬，可用原子写优化（不改变格式）。
22. 400ms 延迟的模板回复 "好的，我正在处理：「\(text)」。" 在 ContentView（非本批文件）中，属聊天流程行为，移植需保留。
23. 空查询检索的 uuidString 排序、limit 默认 5、isEnabled=false 时 retrieve 返回 []——逐一保留。

**测试建议**
24. 用 macOS 原版生成的 MemoryStore.json 做迁移金样（含中文、emoji、nil 字段、大写 UUID、参考纪元 Double），Python 读写双向验证。
25. 检索评分用固定语料做单元对拍（中文 3-gram、大小写、子串奖励、空查询分支）。

---

# 十、分析文件清单与行号

| 文件（相对 Jarvis-Swift） | 总行数 | 分析行号范围 | 核心内容 |
|---|---|---|---|
| Sources\JarvisSwift\Memory\MemoryModels.swift | 106 | 1–106 | MemoryCategory L4–11；Conversation L14–28；MemoryEntry L31–51；RetrievalResult+MemorySource L54–64；IndexedMemory L67–106（tokenize L83–95、ngrams L97–105） |
| Sources\JarvisSwift\Memory\MemoryStore.swift | 239 | 1–239 | 状态 L4–18；init L22–32；defaultStoreURL L34–40；startNewConversation L44–51；addMessage L53–65；deleteConversation L67–75；addMemory L79–94；deleteMemory L96–100；clearAll L102–108；pause L110–112；retrieve L116–120；load L124–140；persist L142–155；createDirectoryIfNeeded L157–159；reset L161–166；buildIndex L170–181；buildIndexedItems L183–194；StoredMemoryData L198–202；shared L206；estimatedStorageSize L210–214；exportData L218–225；importData L227–238 |
| Sources\JarvisSwift\Memory\RetrievalIndex.swift | 129 | 1–129 | 倒排结构 L5–7；add L9–17；remove L19–33；retrieve L35–95；rebuild L97–104；tokenize L106–118；ngrams L120–128 |
| Sources\JarvisSwift\Memory\MemoryExportDocument.swift | 26 | 1–26 | UTType L7–8；init(data:) L12–14；ReadConfiguration L16–21；fileWrapper L23–25 |
| Sources\JarvisSwift\Message.swift | 16 | 1–16 | Message 结构 L4–15 |
| Sources\JarvisSwift\MessageBubble.swift | 93 | 1–93 | 布局 L7–23；气泡 L26–55；配色 L57–63；AvatarView L66–80；Preview L82–93 |
| Sources\JarvisSwift\RelayComposer.swift | 191 | 1–191 | 主体 L3–83；ComposerThemeColors L87–92；TextFieldStyle L94–119；ComposerBackground L121–167；ButtonStyle L169–178；Preview L181–190 |
| Sources\JarvisSwift\RelayTheme.swift（引用） | 274 | 引用 4–37、80–142、145–193、195–225 | 主题色/动效对照值 |
| Sources\JarvisSwift\ContentView.swift（引用） | — | 引用 5、41、48–63、95、99–119、199、290–327 | 调用点/发送流程 |
| Sources\JarvisSwift\RelaySettingsView.swift（引用） | — | 引用 454–455、463–475、497–522、578–588、820、842、865、989 | 设置页触发场景 |
| Sources\JarvisSwift\Agent\RelayAgentEngine.swift（引用） | — | 引用 129–136 | 持有 MemoryStore 但未调用 |
