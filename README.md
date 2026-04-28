# ⌨️ ZhType — 打中文，出英文

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文，直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

设计文档：[Notion](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

---

## 当前状态：Phase 0 ✅ 完成（2026-04-28）

- 全局键盘监听检测句末键（。？！?!. + Enter）→ Shift+Home + Ctrl+C 抓当前行 → ollama 翻译 → Shift+Home + Ctrl+V 粘贴
- 后台 2s 心跳 ping 维持 Ollama fast path（实测平均延迟 ~360ms）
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

### 3. 启动

```bash
python -m zhtype.main
```

启动日志：

```
ZhType running. Toggle: <ctrl>+<alt>+z. Quit: <ctrl>+<alt>+q.
keepalive ping started (interval=2.0s)
```

打开记事本，开中文输入法，敲一句中文 + 句号，看英文是否替换上来。**`Ctrl+Alt+Q` 退出**（不是 Ctrl+C）。

---

## 验证清单

- [x] `ollama list` 显示 `qwen2.5:7b` 已下载
- [x] `pytest tests/` 通过（需要 ollama 在跑）
- [x] 记事本里"今天天气真好。" → 自动换成 "The weather is really nice today." 之类
- [x] `Ctrl+Alt+Z` 切换 ON/OFF 生效
- [x] `Ctrl+Alt+Q` 干净退出
- [x] 端到端延迟 < 500ms（实测平均 ~360ms）

---

## 已知限制（Phase 0 范围）

- Electron 系 App（VS Code、Slack、Discord）注入可能不稳定 → Phase 1/2 处理
- 跨窗口缓冲区不区分 → Phase 2 处理
- 触发键英文 `.?!` 在文件名/域名/版本号场景会误触发（如 `main.py`）
- 中英混合输入翻译质量不稳（混合模式 prompt 待调优）
- 专名错译（模型世界知识有限，如蒙特利尔→McGill） → 待 personalization 喂上下文
- 仅 Windows 测过；macOS 留给 Phase 1（espanso）

---

## 模块结构

| 文件 | 作用 |
|------|------|
| `zhtype/main.py` | 入口 + Win32 ctypes 绑定 + handle_trigger 主流程（含剪贴板序列号防误触、injecting flag 全程覆盖） |
| `zhtype/listener.py` | pynput 句末键检测（不缓冲 CJK，IME 钩子拿不到） |
| `zhtype/translator.py` | ollama HTTP + 2s 心跳 ping daemon（共享单一 httpx.Client） |
| `zhtype/state.py` | 全局 enabled 标志 |
| `zhtype/prompts.py` | 翻译 prompt 模板 |
| `config.toml` | 模型、触发标点、热键 |
| `tests/test_translator.py` | smoke test |
| `tests/bench_models.py` | 模型 bench（5 候选 × 4 场景） |
| `tests/probe_latency.py` | Ollama fast/slow path 延迟探针 |
