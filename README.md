# ⌨️ ZhType — 打中文，出英文

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文，直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

设计文档：[Notion](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

---

## 当前 Phase：Phase 0 MVP（Windows）

- 全局键盘监听 → 缓冲中文 → 句末标点（。？！\n）触发 → ollama 翻译 → 退格替换为英文
- toggle 热键 `Ctrl+Alt+Z`：临时关闭翻译，正常输入中文

---

## 启动步骤

### 1. 安装 ollama 和模型

下载 [ollama for Windows](https://ollama.com/download) 并安装，然后：

```bash
& "C:\Users\yehao\AppData\Local\Programs\Ollama\ollama.exe" pull qwen3:14b
# 如果 registry 暂未收录 Qwen3，回退到：
# & "C:\Users\yehao\AppData\Local\Programs\Ollama\ollama.exe" pull qwen2.5:14b
```

ollama 默认监听 `localhost:11434`。如果你已经把它加进 PATH，也可以直接用 `ollama` 命令。验证：

```bash
curl http://localhost:11434/api/generate -d "{\"model\":\"qwen3:14b\",\"prompt\":\"翻译为自然英文：今天天气真好。\",\"stream\":false}"
```

### 2. 装 Python 依赖

本机 `python` 不在 PATH（是 Microsoft Store stub）。用 Anaconda 全路径：

```bash
cd C:\Users\yehao\Documents\04Interest\ZhType
conda create -y -n zhtype python=3.13 pip
conda activate zhtype
pip install -e .
```

### 3. 调整 config.toml（可选）

如果用了 qwen2.5 fallback，把 `[ollama].model` 改成 `qwen2.5:14b`。

### 4. 启动

```bash
python -m zhtype.main
```

输出 `ZhType running. Toggle with <ctrl>+<alt>+z. Ctrl+C to quit.` 即就绪。

打开记事本，开中文输入法，敲一句中文 + 句号，看英文是否替换上来。

---

## 验证清单

- [ ] `ollama list` 显示 14B 模型已下载
- [ ] `pytest tests/` 通过（需要 ollama 在跑）
- [ ] 记事本里"今天天气真好。" → 自动换成 "The weather is really nice today." 之类
- [ ] `Ctrl+Alt+Z` 切换 ON/OFF 生效
- [ ] 端到端延迟 < 200ms

---

## 已知限制（Phase 0 范围）

- Electron 系 App（VS Code、Slack、Discord）注入可能不稳定
- 跨窗口缓冲区不区分（切换窗口时建议手动 Esc 清空）
- 仅 Windows 测过；macOS 留给 Phase 1（espanso）

---

## 模块结构

| 文件 | 作用 |
|------|------|
| `zhtype/main.py` | 入口：装 config，启动 listener + hotkey + 翻译 worker |
| `zhtype/listener.py` | pynput 监听键盘，缓冲中文，检测句末触发 |
| `zhtype/translator.py` | ollama HTTP 封装 |
| `zhtype/injector.py` | 退格 N 次 + 注入译文 |
| `zhtype/state.py` | 全局开关 + 线程安全缓冲区 |
| `zhtype/prompts.py` | 翻译 prompt 模板 |
| `config.toml` | 模型、触发标点、热键、延迟参数 |
