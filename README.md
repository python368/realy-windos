# Relay for Windows（realy-windos）

> **Relay** 的 Windows 版 —— macOS 原版 [Jarvis-Swift](https://github.com/python368/Jarvis-Swift.git) 的 **1:1 跨平台移植**。
>
> 原版产品定位：一个原生、开源、模型自由、面向普通用户的 AI Computer Agent。
> **你只管说你想要什么，剩下的交给 Relay。**

## 1:1 移植承诺

Windows 版与 macOS 原版是**同一个产品、同一个标准、同一套完整功能体系**，只是运行在不同的操作系统上：

| 维度 | 要求 |
|------|------|
| 功能 | 原版全部功能一一对应，不删减、不合并、不虚构 |
| UI | 布局、控件、字体字号、颜色、间距、圆角、阴影与原版逐项一致 |
| 交互 | 相同操作产生相同结果；动画、反馈、错误提示一致 |
| 数据 | JSON 结构与键名逐字一致，macOS ↔ Windows 可直接迁移数据 |

**对照文档**（逐项验证的依据）：

- [移植决策基准](docs/checklists/移植决策基准.md) —— 全部关键裁决 D-1 ~ D-34
- [总对照清单](docs/checklists/总对照清单.md) —— 功能/页面/UI组件/交互/数据结构/设置项/平台专属 七大清单
- 原版分析：[01 Provider/搜索/Agent/自动化](docs/analysis/01-providers-search-agent.md)、[02 记忆/聊天](docs/analysis/02-memory-chat.md)、[03 应用/设置/主题](docs/analysis/03-app-settings-theme.md)

## 技术栈

| 原版 (macOS) | Windows 版 |
|--------------|-----------|
| Swift + SwiftUI | Python + PySide6 |
| ScreenCaptureKit | QScreen 截屏 |
| Accessibility API / CGEvent | Win32 SendInput / EnumWindows |
| NSPasteboard | QClipboard |
| NSWorkspace / Process(zsh) | subprocess / os.startfile |
| UserDefaults | QSettings（同键名） |
| SF Symbols | 内置矢量图标（同图标名索引） |

## 功能总览

- **聊天界面**：消息气泡、时间戳、头像、空状态示例、流式占位回复（与原版行为一致）
- **Agent 面板**：目标输入 → Observe → Plan → Act → Verify → Recover 循环与状态指示
- **模型 Provider**：OpenAI / Google / Groq / DeepSeek / Anthropic / OpenAI 兼容 / 自定义 / MLX / llama.cpp / Ollama / LM Studio / MLC / 其他本地，共 13 类；Bearer/ApiKey/Custom/None 认证；自定义请求头；启用/禁用、设为默认
- **搜索 Provider**：网页 / 新闻 / 图片 / 深度 / 自定义，安全搜索、语言、地区、最大结果数
- **记忆系统**：对话存储 + 长期记忆 + 检索索引（词元/3-gram/子串评分，算法与原版一致）；查看/删除/清空/导入/导出
- **个性化**：外观（跟随系统/浅色/深色）、9 种强调色（含自定义）、动效模式、减少透明度、主题实时预览
- **隐私与数据**：隐私原则说明、全量导出/导入、一键清空
- **自动化层**：屏幕捕获、窗口枚举、鼠标/键盘操作、剪贴板、应用/文件/Shell 控制（Windows 等价实现）

## 运行

```bash
pip install -r requirements.txt
python main.py
```

## 数据位置与迁移兼容

| 原版 (macOS) | Windows 版 |
|--------------|-----------|
| ~/Library/Application Support/Relay/MemoryStore.json | %APPDATA%\\Relay\\MemoryStore.json |
| ~/Library/Application Support/Relay/Providers.json | %APPDATA%\\Relay\\Providers.json |
| ~/Library/Application Support/Relay/SearchProviders.json | %APPDATA%\\Relay\\SearchProviders.json |

JSON 结构完全一致（Date = 距 2001-01-01 的秒数、UUID = 大写字符串、可选字段省略），
**直接拷贝目录即可在 macOS 与 Windows 之间迁移数据**。

## 测试

```bash
python -m pytest tests/ -v
```

## 许可证

本仓库：[Apache License 2.0](LICENSE)。

> 说明：应用「关于」页显示「GPL-3.0-only License」是 macOS 原版 UI 文案的 1:1 保留
> （原版 AboutView 逐字原文，见 [D-34 之前的裁决记录](docs/checklists/移植决策基准.md)），
> 本仓库的实际许可证以根目录 LICENSE（Apache-2.0）为准。
