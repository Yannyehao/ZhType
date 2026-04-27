# ZhType — 完整规划

> 这是项目的主规划文件。进度更新写 DEVLOG.md，代码实现看各模块，架构决策和阶段目标在这里。

---

## 项目定位

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文，直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

**目标用户**：BBBoy —— 思维习惯中文，但大量场景需要输出英文（代码注释、邮件、文档、聊天）

**核心 UX 原则**：流畅式体验，不是工具感。用户继续打字，句子自动翻转成英文；`Ctrl+Alt+Z` 是唯一需要知道的热键（开关翻译）。

---

## 技术架构

```
用户在任意 App 输入中文（IME committed chars）
        ↓
pynput.Listener on_press → 缓冲 CJK 字符
        ↓
检测到句末标点（。？！\n . ! ?） → 触发
        ↓
后台 worker 线程：httpx → ollama localhost:11434 → Qwen3-14B Q4_K_M
        ↓
KeystrokeListener.set_injecting(True)
        ↓
pynput.Controller：backspace × N，type(英文译文)
        ↓
set_injecting(False)，恢复监听
```

### 硬件

- RTX 4090，Qwen3-14B Q4_K_M ~9GB VRAM，推理延迟 ~80ms
- 与「中文视频转英文语音克隆系统」共用同一份模型，不重复部署

### 模型选项

| 模型 | 量化 | VRAM | 延迟 | 备注 |
|------|------|------|------|------|
| **Qwen3-14B** | Q4_K_M | ~9GB | ~80ms | 首选 |
| Qwen3-8B | Q4_K_M | ~5GB | ~50ms | 更快备选 |
| Qwen2.5-14B | Q4_K_M | ~9GB | ~80ms | Qwen3 unavailable 时回退 |

---

## 开发路线图

### ✅ Phase 0 — Python MVP（Windows，~半天）

**目标**：在 Windows 上跑通端到端，验证模型质量和 pynput 注入稳定性。

**触发方式**：句末标点自动触发（`。？！?!.` 及 Enter）

**工程结构**：

```
ZhType/
├── pyproject.toml          # 依赖：pynput, httpx, pydantic
├── config.toml             # 模型、触发标点、热键、延迟参数
├── README.md               # 快速启动
├── DEVLOG.md               # 进度日志（追加式）
├── PLAN.md                 # 本文件
├── .gitignore
├── zhtype/
│   ├── main.py             # 入口
│   ├── listener.py         # pynput 全局键盘监听 + CJK 缓冲 + 触发
│   ├── translator.py       # ollama HTTP 封装（非流式，超时 5s）
│   ├── injector.py         # 退格 N 次 + 注入译文
│   ├── state.py            # 线程安全 enabled 标志 + 缓冲区
│   └── prompts.py          # 翻译 prompt 模板
└── tests/
    └── test_translator.py  # pytest smoke test（ollama 不在跑则 skip）
```

**启动步骤**：

1. 安装 ollama → `ollama pull qwen3:14b`（回退：`qwen2.5:14b`，改 config.toml）
2. `C:\Users\yehao\anaconda3\python.exe -m venv .venv`
3. `.venv\Scripts\activate` + `pip install -e .`
4. `pytest tests/ -v -s` — smoke test，记录延迟
5. `python -m zhtype.main` — 开记事本，手打中文 + 句号，看替换效果

**完成标志**：

- [ ] 4 类场景（代码注释 / 邮件 / 聊天 / 文档）翻译质量主观接受
- [ ] 端到端延迟 < 200ms
- [ ] 在记事本 / Chrome 地址栏 / Word 三个 App 里都能正常替换
- [ ] `Ctrl+Alt+Z` toggle 稳定
- [ ] DEVLOG 记录所有踩坑

**已知限制**（留给后续 Phase）：

- Electron App（VS Code、Slack、Discord）注入可能不稳定
- 缓冲区不区分当前窗口（切窗口时 Esc 清空）
- 无上下文感知（代码 vs 邮件用同一个 prompt）

---

### Phase 1 — espanso 跨平台（~1-2 天）

**目标**：用 espanso 替换 pynput 方案，实现 macOS + Windows 配置共享。

**核心变化**：

- espanso 负责触发词检测（配置文件声明式，无需 Python keyboard hook）
- shell script 或 Python 脚本接收 espanso 触发，调 ollama，返回译文
- 配置文件跨平台共享（espanso 原生支持 macOS + Windows）

**额外任务**：

- [ ] 安装 espanso（macOS + Windows）
- [ ] 写 espanso trigger 配置（前缀触发 or 句末触发）
- [ ] 双平台测试
- [ ] Menubar 状态图标（可选，PyQt6 / rumps）

**完成标志**：macOS 和 Windows 同一份配置都能跑通。

---

### Phase 2 — 系统级实时注入（~4-7 天）

**目标**：用 Accessibility API 拦截 IME，实现真正的流式实时替换（无感延迟）。

**核心变化**：

- macOS：pyobjc / Swift，监听 NSTextInputClient
- Windows：pywin32 / TSF（Text Services Framework）
- 流式输出 + 防抖逻辑（边翻译边替换）
- 上下文感知 prompt profile（代码 / 邮件 / 聊天 自动切换）
- 打包为 .app + .exe

**风险**：开发复杂度高（⭐⭐⭐⭐），两套平台代码；IME 拦截不稳定。

---

### Phase 3 — 魔改 RIME（~2-4 周）

**目标**：在 RIME 输入法内嵌入 LLM，候选词直接出英文。

最高保真度，但开发成本极高。远期 / 可选。

---

## 技术风险 & 缓解

| 风险 | 缓解方案 |
|------|----------|
| IME 提交字符 pynput 捕获不稳定 | 备选：`keyboard` 库；或剪贴板模式（Ctrl+A, Ctrl+C, 翻译, Ctrl+V） |
| Electron App 注入失败 | Phase 0 已知，Phase 2 用 Accessibility API 解决 |
| 缓冲区跨窗口污染 | 监听 active window 切换事件，切换即清空 |
| 误触发（打了句号但不想翻译） | `Ctrl+Alt+Z` toggle；Esc 清空缓冲 |
| Qwen3-14B 在 ollama 尚未上架 | 回退 Qwen2.5-14B Q4_K_M，改 config.toml 一行 |
| 输出英文再次被监听器捕获 | `is_injecting` flag 在注入期间屏蔽 listener |

---

## 开发环境

- **OS**：Windows 11 Pro（主），macOS（Phase 1 加入）
- **Python**：`C:\Users\yehao\anaconda3\python.exe`（Anaconda 3.13.9）
  - `python` 不在 PATH，是 Microsoft Store stub（exit 49）
- **模型推理**：ollama `localhost:11434`
- **GPU**：RTX 4090（24GB VRAM）
