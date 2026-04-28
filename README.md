# ⌨️ ZhType — 打中文，出英文 / 法文

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文（或 Quebec 法文），直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

设计文档：[Notion](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

---

## 当前状态：Phase 0 + C personalization + L4 tray + M1 双语 ✅（2026-04-28）

- 全局键盘监听检测句末键（`。？！?!.`，Enter 已移除以保留中文段落换行） → **Ctrl+A 抓当前 block / 整文** → 代码层切分 `(prefix, 中文段, suffix)` → ollama 翻译中文段（前文作为 document context 喂给 LLM）→ 拼回 `prefix + 译文 + suffix` → Ctrl+V 粘贴
- **用户画像 prompt**：`user_profile.md`（gitignore，本地填）启动时拼进 SYSTEM_PROMPT，含个人上下文 + 翻译偏好 + 专名词典；前文绝不经 LLM，杜绝已成稿英文被改写
- **EN / FR 切换**：托盘菜单切换目标语言，运行时实时生效（`user_profile.md` 用 `## EN ` / `## FR ` 章节标签隔离，启动时构建两份 SYSTEM_PROMPT 缓存）。FR 默认 Quebec 标准书面体（français standard d'ici）
- **系统托盘**：`pythonw + pystray` 后台静默，右键菜单含 ON/OFF、英/法切换、退出。左键单击 = 翻转 ON/OFF
- 后台 2s 心跳 ping 维持 Ollama fast path（实测平均延迟 ~360ms，加 profile 后 ~500-650ms）
- toggle 热键 `Ctrl+Alt+Z`：临时关闭翻译，正常输入中文
- 退出热键 `Ctrl+Alt+Q`：干净退出（Ctrl+C 被 pynput 钩子吃掉）

---

## 启动步骤

### 1. 安装 ollama 和模型

下载 [ollama for Windows](https://ollama.com/download) 并安装，然后：

```bash
& "C:\Users\yehao\AppData\Local\Programs\Ollama\ollama.exe" pull qwen2.5:7b
```

ollama 默认监听 `localhost:11434`。如果加进 PATH 可以直接用 `ollama` 命令。验证：

```bash
curl http://localhost:11434/api/generate -d "{\"model\":\"qwen2.5:7b\",\"prompt\":\"翻译为自然英文：今天天气真好。\",\"stream\":false}"
```

### 2. 装 Python 依赖

本机 `python` 不在 PATH（Microsoft Store stub）。用 Anaconda 全路径：

```bash
cd C:\Users\yehao\Documents\04Interest\ZhType
conda create -y -n zhtype python=3.13 pip
conda activate zhtype
pip install -e .
```

或者复用锁定的 conda 环境：

```bash
conda env create -f environment.yml
conda activate zhtype
```

### 3. 配 user_profile.md（个人化，可选但强烈建议）

```bash
cp user_profile.example.md user_profile.md
# 然后编辑 user_profile.md，填上你的身份 / 翻译偏好 / 专名词典
```

`user_profile.md` 是 gitignore 的，不会进 git。空白也能跑（fallback 到通用 prompt），但加上后翻译质量明显上一档（专名不会乱猜、风格匹配）。改完要重启进程才生效。

### 4. 启动

**日常使用（托盘静默）**：双击 `start_zhtype.bat`。任务栏右下角出现「中」字图标，右键菜单可切换 ON/OFF、目标语言、退出。无 console 黑窗。

如果 `pythonw.exe` 路径变了，编辑 `start_zhtype.bat` 里的 `ZHTYPE_PYTHONW`。

**开机自启**：`Win+R` → `shell:startup` 打开启动文件夹 → 把 `start_zhtype.bat` 的快捷方式拖进去。

**调试 / 看日志**：

```bash
python -m zhtype.main             # 带托盘，日志走 console（如有）
python -m zhtype.main --no-tray   # 不要托盘，纯命令行（旧 Phase 0 行为）
```

启动日志：

```
ZhType running. Toggle: <ctrl>+<alt>+z. Quit: <ctrl>+<alt>+q. Mode: tray.
keepalive ping started (interval=2.0s)
system prompt for lang=en: base 1024 + profile 3800 chars
system prompt for lang=fr: base 1300 + profile 4400 chars
```

打开记事本（或 Notion / Claude prompt），开中文输入法，敲一句中文 + 句号，看英文是否替换上来。要法文就右键托盘 → 选 `Français (Québec)`。**`Ctrl+Alt+Q` 退出**（不是 Ctrl+C）。

---

## 验证清单

- [x] `ollama list` 显示 `qwen2.5:7b` 已下载
- [x] `pytest tests/` 通过（需要 ollama 在跑）
- [x] 记事本里"今天天气真好。" → 自动换成 "The weather is really nice today." 之类
- [x] `Ctrl+Alt+Z` 切换 ON/OFF 生效
- [x] `Ctrl+Alt+Q` 干净退出
- [x] 端到端延迟 < 500ms（实测平均 ~360ms）
- [x] 双击 `start_zhtype.bat` 静默启动，托盘出现「中」字图标
- [x] 托盘菜单切换 EN ↔ Français (Québec) 实时生效，无需重启

---

## 已知限制

- Electron 系 App（VS Code、Slack、Discord）注入可能不稳定 → Phase 1/2 处理
- 跨窗口缓冲区不区分 → Phase 2 处理
- 触发键英文 `.?!` 在文件名/域名/版本号场景会误触发（如 `main.py`、`1.0.5`） → D4 候选
- Notion 多 block 编辑：Ctrl+A 只抓当前 block，跨多个 block 的中文需要分段触发
- 仅 Windows 测过；macOS 留给 Phase 1（espanso）

---

## 模块结构

| 文件 | 作用 |
|------|------|
| `zhtype/main.py` | 入口 + argparse(`--no-tray`) + Win32 ctypes + `_split_last_chinese_run(text) -> (prefix, segment, suffix)` + handle_trigger 主流程（剪贴板序列号防空选 + injecting flag 全程覆盖） |
| `zhtype/listener.py` | pynput 句末键检测（不缓冲 CJK，IME 钩子拿不到） |
| `zhtype/translator.py` | ollama HTTP + 2s 心跳 ping + `translate(*, prefix_context=..., target_lang='en'\|'fr')` |
| `zhtype/state.py` | 全局 `enabled` 标志 + `target_lang`（thread-safe，托盘菜单/handle_trigger 共享） |
| `zhtype/prompts.py` | 启动时按 `## EN ` / `## FR ` 章节标签拆 `user_profile.md`，构建两份 SYSTEM_PROMPT；`build_prompt(*, prefix_context=, target_lang=)` |
| `zhtype/tray.py` | pystray + PIL 程序化生成「中」字图标，菜单 = ON/OFF + 语言 radio + Quit |
| `start_zhtype.bat` | 双击启动 launcher（用 `pythonw.exe` 静默后台） |
| `config.toml` | 模型、触发标点、热键 |
| `user_profile.md` | **gitignore**：`## Who I am` 共享章节 + `## EN ...` / `## FR ...` 标签章节；启动时一次性读 |
| `user_profile.example.md` | 脱敏模板，进 git 供参考 |
| `tests/test_translator.py` | ollama smoke test |
| `tests/test_segment.py` | split 算法 11 case 单测 |
| `tests/bench_models.py` | 模型 bench（5 候选 × 4 场景） |
| `tests/probe_latency.py` | Ollama fast/slow path 延迟探针 |
