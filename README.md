# ⌨️ ZhType — 打中文，出英文

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文，直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

设计文档：[Notion](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

---

## 当前状态：Phase 0 + C personalization ✅（2026-04-28）

- 全局键盘监听检测句末键（`。？！?!.`，Enter 已移除以保留中文段落换行） → **Ctrl+A 抓当前 block / 整文** → 代码层切分 `(prefix, 中文段, suffix)` → ollama 翻译中文段（前文作为 document context 喂给 LLM）→ 拼回 `prefix + 译文 + suffix` → Ctrl+V 粘贴
- **用户画像 prompt**：`user_profile.md`（gitignore，本地填）启动时拼进 SYSTEM_PROMPT，含个人上下文 + 翻译偏好 + 专名词典；前文绝不经 LLM，杜绝已成稿英文被改写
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

```bash
python -m zhtype.main
```

启动日志：

```
ZhType running. Toggle: <ctrl>+<alt>+z. Quit: <ctrl>+<alt>+q.
keepalive ping started (interval=2.0s)
loaded user_profile.md (XXXX chars)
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
| `zhtype/main.py` | 入口 + Win32 ctypes + `_split_last_chinese_run(text) -> (prefix, segment, suffix)` + handle_trigger 主流程（剪贴板序列号防空选 + injecting flag 全程覆盖） |
| `zhtype/listener.py` | pynput 句末键检测（不缓冲 CJK，IME 钩子拿不到） |
| `zhtype/translator.py` | ollama HTTP + 2s 心跳 ping + `translate(*, prefix_context=...)` 接 document context |
| `zhtype/state.py` | 全局 enabled 标志 |
| `zhtype/prompts.py` | 启动时读 `user_profile.md` 拼 SYSTEM_PROMPT，`build_prompt(*, prefix_context=...)` |
| `config.toml` | 模型、触发标点、热键 |
| `user_profile.md` | **gitignore**：个人上下文 + 翻译偏好 + 专名词典；启动时一次性读 |
| `user_profile.example.md` | 脱敏模板，进 git 供参考 |
| `tests/test_translator.py` | ollama smoke test |
| `tests/test_segment.py` | split 算法 11 case 单测 |
| `tests/bench_models.py` | 模型 bench（5 候选 × 4 场景） |
| `tests/probe_latency.py` | Ollama fast/slow path 延迟探针 |
