**简体中文** · [English](README.en.md)

# ⌨️ ZhType

> **打中文，出英文 / 法文** —— 桌面端本地 LLM 翻译输入工具。
> 用中文思考和打字，系统自动把句子转换为自然英文（或 Quebec 法文），直接替换光标位置。无需切换输入法、无需复制粘贴、无网络依赖。

![status](https://img.shields.io/badge/status-experimental-orange) ![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.13%2B-blue) ![license](https://img.shields.io/badge/license-Apache%202.0-green) ![local](https://img.shields.io/badge/inference-100%25%20local-success)

---

## 演示

<!-- TODO: 插入 demo gif / 截图 -->

> _截图 / GIF 待补。运行后任务栏右下角出现「中」字图标，记事本里输入"今天天气真好。"即自动替换为"The weather is really nice today."_

---

## 是什么 / 不是什么

**是什么**

- 输入法**之上**的一层"翻译层"——你照常用拼音输入法打中文，按句末键（`。？！?!.`）自动触发翻译，光标位置直接替换为英文 / 法文
- **完全本地**：Ollama + qwen3:14b（默认）跑在你自己的 GPU 上，所有内容不出本机
- **个性化**：[`user_profile.md`](user_profile.example.md) 注入 SYSTEM prompt（你的身份、风格、专名词典），翻译质量随你用得越久越准
- **双语**：英 / Quebec 法，托盘菜单 radio 实时切换，下一句立即生效
- **流畅式 UX**：不是"选中 + 快捷键"工具感，是 IME-like 自动 flow

**不是什么**

- 不是输入法本身（不替换 Microsoft Pinyin / RIME，仅在它们之上工作）
- 不是云服务（无 OpenAI / Claude API 调用，无遥测）
- 不是 macOS / Linux 工具（仅 Windows 验证；macOS 路线在 [PLAN.md](PLAN.md)）
- 不是 production-grade（实验性原型，作者日常自用，欢迎友善 fork / issue）

---

## 系统要求

| 项目 | 推荐 | 最低 |
|------|------|------|
| OS | Windows 11 | Windows 10 |
| GPU | NVIDIA 24GB+ VRAM (跑 14b 模型) | NVIDIA 6GB+ VRAM (回退 7b) |
| Python | Anaconda 3.13+ | Python 3.10+ |
| Ollama | 最新版 | — |
| 输入法 | Microsoft Pinyin / RIME / 任意主流 IME | — |

---

## 🚀 快速开始

### 1. 安装 Ollama 和模型

下载 [Ollama for Windows](https://ollama.com/download) 并安装，然后：

```bash
ollama pull qwen3:14b
```

> 6-8GB VRAM 可改用 `qwen2.5:7b`（速度更快，FR 词典容量略低），并把 [config.toml](config.toml) 里的 `model` 字段同步改掉。

验证：

```bash
curl http://localhost:11434/api/generate -d "{\"model\":\"qwen3:14b\",\"prompt\":\"翻译为自然英文：今天天气真好。\",\"stream\":false}"
```

### 2. 装 Python 依赖

Windows 默认 `python` 命令是 Microsoft Store stub（exit 49 不可用）。请用 Anaconda：

```bash
conda create -y -n zhtype python=3.13 pip
conda activate zhtype
pip install -e .
```

或者复用锁定的 conda 环境：

```bash
conda env create -f environment.yml
conda activate zhtype
```

### 3. 配置个人画像（强烈建议）

```bash
cp user_profile.example.md user_profile.md
# 编辑 user_profile.md：填上你的身份 / 翻译偏好 / 专名词典
```

`user_profile.md` 是 gitignore 的，**不会进 git**。空白也能跑（fallback 到通用 prompt），加上后翻译质量明显上一档（专名不会乱猜、风格匹配你写作习惯）。**改完要重启进程才生效**（启动时一次性载入并缓存）。

### 4. 启动

**日常使用（托盘静默）**：双击 `start_zhtype.bat`。任务栏右下角出现「中」字图标，右键菜单可切换 ON/OFF、目标语言、退出。无 console 黑窗。

> 如果 `pythonw.exe` 路径与默认（`%USERPROFILE%\anaconda3\envs\zhtype\pythonw.exe`）不一致，编辑 `start_zhtype.bat` 里的 `ZHTYPE_PYTHONW` 路径。

**开机自启**：`Win+R` → `shell:startup` 打开启动文件夹 → 把 `start_zhtype.bat` 的快捷方式拖进去。

**调试 / 看日志**：

```bash
python -m zhtype.main             # 带托盘，日志走 console
python -m zhtype.main --no-tray   # 纯命令行，无托盘（旧 Phase 0 行为）
```

启动日志参考：

```
ZhType running. Toggle: <ctrl>+<alt>+z. Quit: <ctrl>+<alt>+q. Mode: tray.
keepalive ping started (interval=2.0s)
system prompt for lang=en: base 1024 + profile 3800 chars
system prompt for lang=fr: base 1300 + profile 4400 chars
```

### 5. 试一试

打开记事本（或 Notion / Claude prompt），开中文输入法，敲一句中文 + 句号，看英文是否替换上来。要法文就右键托盘 → 选 `Français (Québec)`。**`Ctrl+Alt+Q` 退出**（不是 Ctrl+C，会被 pynput 钩子吃掉）。

---

## 🧠 记忆 / 个性化（Memory & Personalization）

`user_profile.md` 不是普通配置文件——它是 ZhType 的**长期记忆层**。这是项目的核心架构选择，不是可选 add-on。

### 为什么需要

通用翻译模型不知道：
- 你叫什么、住哪、做什么工作 → 翻译没法贴你的真实语境
- 你常提的人和地名 → 容易把"蒙特利尔"翻成"McGill"，把"habit tracker"翻成"habitant tracker"
- 你写英文 / 法文的风格偏好 → 出来的可能是教科书式直译，不是你的语气

### 怎么工作

启动时 ZhType 按 markdown 章节标签 parse `user_profile.md`，构建 EN / FR 两份 SYSTEM prompt 一次性缓存：

```markdown
## Who I am                           ← 共享章节，两个语种都注入
[谁、做什么、住哪、常提的人和地名]

## EN Translation preferences         ← 仅 EN 模式生效
- Length: match input
- Spelling: American
- Mixed input: translate Chinese, keep proper nouns as-is

## FR Translation preferences         ← 仅 FR 模式生效
- Variant: français standard d'ici (Quebec)
- Register: neutral, formal-leaning
- Mixed input: Quebec-style anglicisms allowed

## EN Proper-noun glossary            ← EN 词典：常错中文 → 标准英文
| 中文 / 常拼错 | 标准英文 |
|---|---|
| 蒙特利尔 | Montreal |

## FR Proper-noun glossary            ← FR 词典：常错中文 → 标准法文
| 中文 / 常拼错 | 标准法文 |
|---|---|
| 加拿大国家银行, BNC | Banque Nationale du Canada |
```

### 关键设计：LLM 不接触前文

工作流程是这样的：

1. 用户输入 `今天的工作总结：完成了 onboarding 流程，明天继续。`
2. 代码层切分：`prefix="今天的工作总结："`、`segment="完成了 onboarding 流程，明天继续。"`、`suffix=""`
3. LLM 拿到的是：SYSTEM prompt + `Document context: <<<今天的工作总结：>>>` + `Translate this segment: 完成了 onboarding 流程，明天继续。`
4. LLM 输出：`Finished the onboarding flow, will continue tomorrow.`
5. **代码层拼回**：`final = prefix + LLM输出 + suffix`

LLM 只翻译 segment，前文（含已成稿英文）由代码原样拼回。即使 personalization prompt 让 LLM"理解"了上下文风格，**结构上不可能改写已定稿的英文**——因为它根本拿不到 prefix 的写权限。

详细模板见 [user_profile.example.md](user_profile.example.md)。

---

## 🏗️ 架构

```
[启动: pythonw -m zhtype.main 或双击 start_zhtype.bat]
        ↓
prompts.py 启动时按 ## EN / ## FR 标签拆 user_profile.md，
构建 SYSTEM_PROMPTS["en"] / ["fr"] 两份缓存
        ↓
main thread = pystray icon.run()（Windows GUI 必须主线程）
后台并行启动: KeystrokeListener + GlobalHotKeys + Translator ping
        ↓
[运行时]
用户在任意 App 输入中文（IME 在 App 里直接 commit）
        ↓
pynput.Listener on_press → 检测句末键（。？！?!.）
        ↓ （触发）
handle_trigger 同步 set_injecting(True)，spawn worker thread
        ↓
worker: GetClipboardSequenceNumber 快照
        ↓
Ctrl+A 抓取（Notion=block 内文字 / Notepad=全文 / 文本框=全部）
        ↓
Ctrl+C 复制 → 比对 sequence number（没变 = 空选，skip）
        ↓
读剪贴板 → _split_last_chinese_run(text) -> (prefix, 中文段, suffix)
        ↓
translator.translate(中文段, prefix_context=prefix,
                     target_lang=state.target_lang)   ← 托盘 radio 实时改
        ↓
prompts.build_prompt 拼:
  SYSTEM_PROMPTS[target_lang] + Document context + Translate segment
        ↓
httpx → ollama localhost:11434 → qwen3:14b → 英文 / 法文译文
        ↓
final = prefix + 译文 + suffix              ← LLM 不接触 prefix/suffix
        ↓
SetClipboardData(final) → Ctrl+V (复用第一次 Ctrl+A 的选区)
        ↓
finally: set_injecting(False)
```

**为什么这样设计**

| 决策 | 原因 |
|------|------|
| **剪贴板抓取**（不是 keyboard buffer） | Windows 低级钩子 `WH_KEYBOARD_LL` 拿不到 IME 合成的汉字，必须通过 OS clipboard 拿到已 commit 的文本 |
| **写剪贴板 + Ctrl+V**（不是 keyboard inject） | IME 中文模式下 `WM_CHAR` 注入的英文字母被 IME 反向解析成拼音（"The weather" → "T 和 weatheris 你 ce today"） |
| **2s 心跳 ping** 维持 Ollama fast path | Ollama 的 fast path 是 per HTTP 连接的，间隔超 3s 就掉到 ~2s 冷启动延迟；ping 必须和 translate 共享 `httpx.Client(max_connections=1)` |
| **代码层拼接 prefix/suffix** | LLM 只翻译当前段，结构上不可能改写已成稿英文 |
| **托盘必须主线程**（pystray on Windows） | `pystray.Icon.run()` 占 main，listener / hotkey / ping 全推到后台 |

详细技术决策史见 [DEVLOG.md](DEVLOG.md)。

### 模型对比

实测延迟（带 2s 心跳 ping，详见 DEVLOG）：

| 模型 | 量化 | VRAM | 实机延迟 | 备注 |
|------|------|------|---------|------|
| **qwen3:14b** ✅ | Q4_K_M | ~9GB | ~425-700ms | **当前默认**，FR 词典容量足够 |
| qwen2.5:7b | Q4_K_M | ~5GB | ~250-450ms | EN 场景质量与 14b 相当，FR 偶尔过翻译 |
| qwen2.5:3b | Q4_K_M | ~3GB | ~150-300ms | 更快但 chat 翻译质量下降 |
| qwen3:1.7b | Q4_K_M | ~2GB | ~100-200ms | 不推荐（chat 翻车） |

---

## 📁 模块结构

| 文件 | 作用 |
|------|------|
| [zhtype/main.py](zhtype/main.py) | 入口 + argparse(`--no-tray`) + Win32 ctypes + `_split_last_chinese_run(text) -> (prefix, segment, suffix)` + `handle_trigger` 主流程 |
| [zhtype/listener.py](zhtype/listener.py) | pynput 句末键检测（不缓冲 CJK，IME 钩子拿不到） |
| [zhtype/translator.py](zhtype/translator.py) | Ollama HTTP + 2s 心跳 ping + `translate(*, prefix_context=, target_lang='en'\|'fr')` |
| [zhtype/state.py](zhtype/state.py) | 全局 `enabled` 标志 + `target_lang`（thread-safe） |
| [zhtype/prompts.py](zhtype/prompts.py) | 启动按 `## EN ` / `## FR ` 标签拆 `user_profile.md`，构建两份 SYSTEM_PROMPT |
| [zhtype/tray.py](zhtype/tray.py) | pystray + PIL 程序化生成「中」字图标 |
| [start_zhtype.bat](start_zhtype.bat) | 双击启动 launcher（用 `pythonw.exe` 静默后台） |
| [config.toml](config.toml) | 模型、触发标点、热键 |
| [user_profile.md](user_profile.example.md) | **gitignore**：你的个性化 prompt（启动时一次性读） |
| [user_profile.example.md](user_profile.example.md) | 脱敏模板，进 git 供参考 |
| [tests/test_translator.py](tests/test_translator.py) | Ollama smoke test |
| [tests/test_segment.py](tests/test_segment.py) | split 算法 11 case 单测 |
| [tests/bench_models.py](tests/bench_models.py) | 模型 bench（5 候选 × 4 场景） |
| [tests/probe_latency.py](tests/probe_latency.py) | Ollama fast/slow path 延迟探针 |

---

## ✅ 验证清单

- [x] `ollama list` 显示 `qwen3:14b` 或 `qwen2.5:7b` 已下载
- [x] `pytest tests/` 通过（需要 ollama 在跑）
- [x] 记事本里 "今天天气真好。" → 自动换成 "The weather is really nice today." 之类
- [x] `Ctrl+Alt+Z` 切换 ON/OFF 生效
- [x] `Ctrl+Alt+Q` 干净退出
- [x] 端到端延迟 < 1s（实测 425-700ms / 14b，250-450ms / 7b）
- [x] 双击 `start_zhtype.bat` 静默启动，托盘出现「中」字图标
- [x] 托盘菜单切换 EN ↔ Français (Québec) 实时生效，无需重启

---

## ⚠️ 已知限制

- **Electron 系 App**（VS Code、Slack、Discord）注入可能不稳定 → Phase 1/2 处理
- **跨窗口缓冲不区分** → Phase 2 处理
- **触发键英文 `.?!`** 在文件名/域名/版本号场景会误触发（如 `main.py`、`1.0.5`） → D4 候选
- **Notion 多 block 编辑**：Ctrl+A 只抓当前 block，跨多 block 的中文需要分段触发
- **macOS / Linux** 未支持：仅 Windows 验证；macOS 路线（MacBook → Tailscale → 远端 4090 ollama）见 [PLAN.md](PLAN.md)

---

## 🗺️ 路线图

完整规划见 [PLAN.md](PLAN.md)，进度日志在 [DEVLOG.md](DEVLOG.md)。

- ✅ **Phase 0** Python MVP（Windows，剪贴板架构 + Ollama 心跳 ping）
- ✅ **C personalization** 整段抓取 + user_profile.md 文档上下文
- ✅ **L4 系统托盘** pythonw + pystray 静默后台 + 开机自启
- ✅ **M1 双语** EN / Quebec FR 运行时切换
- ⏳ **D4** 触发键收紧（修文件名 / 版本号误触发）
- ⏳ **Phase 1** espanso 跨平台
- ⏳ **macOS Path B** Tailscale 转发到 Windows ollama

---

## 🤝 贡献

实验性项目，欢迎友善 fork。开 issue 时请说明 OS / GPU / 输入法 / 撞到的具体场景。

---

## 致谢

- [Ollama](https://ollama.com/) 本地 LLM 推理
- [Qwen](https://github.com/QwenLM) 阿里通义千问开源模型
- [pynput](https://github.com/moses-palmer/pynput) / [pystray](https://github.com/moses-palmer/pystray) Python 桌面集成

---

## 📜 License

[Apache License 2.0](LICENSE) © 2026 BBBoy

包含专利授权条款。详细见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。
