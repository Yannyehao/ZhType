# ZhType — 完整规划

> 这是项目的主规划文件。进度更新写 DEVLOG.md，代码实现看各模块，架构决策和阶段目标在这里。

---

## 项目定位

桌面端本地 LLM 翻译输入工具：用中文思考和打字，系统自动将句子转换为自然英文，直接替换光标位置。无需切换输入法，无需复制粘贴，无网络依赖。

**目标用户**：BBBoy —— 思维习惯中文，但大量场景需要输出英文（代码注释、邮件、文档、聊天）

**核心 UX 原则**：流畅式体验，不是工具感。用户继续打字，句子自动翻转成英文；`Ctrl+Alt+Z` 切换翻译开关，`Ctrl+Alt+Q` 退出。

---

## 技术架构（当前实现，含 C personalization + L4 tray + M1 双语）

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
pynput.Listener on_press → 检测句末键（。？！?!.，Enter 已移除）
        ↓ （触发）
handle_trigger 同步 set_injecting(True)，spawn worker thread
        ↓
worker: GetClipboardSequenceNumber 快照
        ↓
Ctrl+A 抓取（Notion 第一次按 = block 内文字 / Notepad = 全文 / 文本框 = 全部）
        ↓
Ctrl+C 复制 → 比对 sequence number（没变 = 空选，skip）
        ↓
读剪贴板 → _split_last_chinese_run(text) -> (prefix, 中文段, suffix)
        ↓
translator.translate(中文段, prefix_context=prefix,
                     target_lang=state.target_lang)   ← 托盘 radio 实时改
        ↓
   prompts.build_prompt 拼:
     SYSTEM_PROMPTS[target_lang] (启动时缓存：base 规则 + filter 后的 profile 章节)
     + Document context: <<<prefix>>>      ← LLM 只读，不输出
     + Translate this segment: <中文段>
     + (English: | French:)
        ↓
httpx → ollama localhost:11434 → qwen2.5:7b → 英文 / 法文译文
        ↓
final = prefix + 译文 + suffix              ← LLM 不接触 prefix/suffix，杜绝改写
        ↓
SetClipboardData(final) → Ctrl+V (复用第一次 Ctrl+A 的选区)
        ↓
finally: set_injecting(False)
```

**Personalization 关键设计**：前文 prefix 由代码层拼回，绝不经 LLM。LLM 只做"翻译这段中文，参考上文风格/术语"一件事。即使 LLM 想优化前文也办不到。

**双语隔离**：`user_profile.md` 用 `## EN ` / `## FR ` 章节标签分语种，启动时一次性 parse + filter，构建 `SYSTEM_PROMPTS = {"en": ..., "fr": ...}`。无标签的 `## Who I am` 等共享章节同时进两份。改 profile 后必须重启进程（缓存模型）。

**FR 默认变体**：Quebec 标准书面体（français standard d'ici），中性偏正式。BBBoy 改 user_profile.md FR Translation preferences 段即可换成 France 标准或其它变体。

**后台 daemon 线程**：每 2s 发一个 `num_predict:1` 心跳 ping，**和 translate 共享同一 `httpx.Client(max_connections=1)`**，把 Ollama 维持在 per-connection fast path。

**托盘**：`pystray.Icon` 在主线程跑（Windows 必须）。menu callable label 让 ON/OFF 状态每次右键打开时重新读 `AppState`，所以 Ctrl+Alt+Z 在后台 hotkey 线程切换 → 下次右键即看新值，无需主动 sync。

### 硬件

- RTX 4090（24GB VRAM），qwen2.5:7b Q4_K_M 占 ~5GB
- 与「中文视频转英文语音克隆系统」共用同一份 Ollama 实例，剩余 ~19GB 给 Whisper/F5-TTS

### 模型选项

实测延迟（带 2s 心跳 ping，详见 DEVLOG 2026-04-27/28）：

| 模型 | 量化 | VRAM | 实机延迟 | 备注 |
|------|------|------|------|------|
| **qwen2.5:7b** ✅ | Q4_K_M | ~5GB | ~250-500ms | **Phase 0 选定**，质量追平 14b |
| qwen3:14b | Q4_K_M | ~9GB | ~400-600ms | 质量天花板，VRAM 占用大 |
| qwen2.5:3b | Q4_K_M | ~3GB | ~150-300ms | 更快但 chat 翻译质量下降 |
| qwen3:1.7b | Q4_K_M | ~2GB | ~100-200ms | chat 翻车（"Today is too tired"） |

注：bench 连续调用时所有模型快 10×（cache 全热），实机有用户停顿间隔需要心跳 ping 维持 fast path。

---

## 开发路线图

### ✅ Phase 0 — Python MVP（Windows，已完成 2026-04-28）

**目标**：在 Windows 上跑通端到端，验证模型质量和注入稳定性。

**实际触发方式**：句末键检测（`。？！?!.` 及 Enter）→ Shift+Home 选中当前行 → Ctrl+C 抓取 → 翻译 → 写剪贴板 → Shift+Home + Ctrl+V 粘贴。原计划的"pynput 缓冲 IME 字符"路线被推翻（`WH_KEYBOARD_LL` 拿不到 IME 合成的汉字），改用剪贴板架构。

**实际工程结构**：

```
ZhType/
├── pyproject.toml          # 依赖：pynput, httpx, pystray, Pillow, tomli(<3.11)
├── config.toml             # 模型、触发标点、热键
├── environment.yml         # conda 环境锁定
├── README.md               # 快速启动
├── DEVLOG.md               # 进度日志（追加式）
├── PLAN.md                 # 本文件
├── start_zhtype.bat        # 双击 launcher（pythonw 静默后台 + 开机自启用快捷方式）
├── .gitignore
├── user_profile.md         # gitignore：## Who I am + ## EN/FR 章节标签 + 词典（L4+M1 重组）
├── user_profile.example.md # 脱敏模板，进 git，含 EN+FR 双语章节
├── zhtype/
│   ├── main.py             # argparse(--no-tray) + Win32 ctypes + _split_last_chinese_run + handle_trigger（读 state.target_lang）
│   ├── listener.py         # pynput 句末键检测（不再缓冲 CJK）
│   ├── translator.py       # ollama HTTP + 2s 心跳 ping + translate(target_lang=)
│   ├── state.py            # 线程安全 enabled 标志 + target_lang
│   ├── prompts.py          # 启动按 ## EN/FR 标签 filter user_profile.md，构建 SYSTEM_PROMPTS["en"|"fr"] 两份
│   └── tray.py             # pystray「中」字图标 + 菜单（ON/OFF + 语言 radio + Quit）
└── tests/
    ├── test_translator.py  # pytest smoke test（ollama 不在跑则 skip）
    ├── test_segment.py     # split 算法 11 case 单测（C personalization 加）
    ├── bench_models.py     # 5 候选 × 4 场景模型 bench
    └── probe_latency.py    # Ollama fast/slow path 延迟探针
```

注：原 `injector.py` 已合并到 `main.py`（剪贴板 + Win32 keybd_event 全在 main 里方便共享 ctypes 绑定）。

**启动步骤**（详见 README.md）：

1. 安装 ollama → `ollama pull qwen2.5:7b`
2. `conda create -n zhtype python=3.13 pip` + `conda activate zhtype` + `pip install -e .`
3. `pytest tests/ -v -s` — smoke test
4. `python -m zhtype.main` — 开记事本，手打中文 + 句号，看替换效果

**完成标志**：

- [x] **端到端延迟 <500ms**（实测平均 ~360ms；原 <200ms 目标物理不可达，详见 DEVLOG 2026-04-27 延迟探针条目）
- [x] **记事本端到端**：中文 → 英文自动替换，稳定
- [x] **`Ctrl+Alt+Z` toggle**：实测过
- [x] **`Ctrl+Alt+Q` 退出热键**（新增）：Ctrl+C 被 pynput 钩子吃掉
- [x] **重复触发 dedupe**：injecting flag 覆盖整个 worker
- [x] **空选剪贴板防误触**：`GetClipboardSequenceNumber` 比对
- [x] **DEVLOG 记录所有踩坑**：完整
- [x] **段抓取 + 用户画像**（C personalization，2026-04-28）：Ctrl+A + split + user_profile.md
- [x] **L4 系统托盘**（2026-04-28）：pystray + 「中」字图标 + start_zhtype.bat + 开机自启文件夹
- [x] **M1 EN/FR 双语切换**（2026-04-28）：托盘菜单 radio + per-lang SYSTEM_PROMPTS + Quebec 默认
- [ ] ~~4 类场景翻译质量主观接受~~ → C personalization 后由 BBBoy 真实使用累积 issue
- [ ] ~~Chrome / Word / VS Code 三个 App 验证~~ → 推到 Phase 1 espanso

**当前已知遗留**：

- **触发键英文 `.?!` 误触发** — 文件名/域名/版本号里的 `.` 都会触发翻译（D4 候选，BBBoy 撞到再修）
- **Notion 多 block** — Ctrl+A 只抓当前 block；跨多 block 的中文需要分段触发（短期可接受）
- **Electron App 注入不稳定** — Phase 1 espanso 或 Phase 2 Accessibility 解决
- **跨窗口缓冲不区分** — Phase 2 Accessibility 解决

**核心技术决策回顾**（详见 DEVLOG 各条目）：

1. 架构：pynput 缓冲 → 剪贴板抓取（IME 钩子拿不到汉字）
2. 注入：ctrl.type() → 写剪贴板 + Ctrl+V（IME 反向解析）
3. ctypes 64 位：HANDLE/pointer 必须显式设 `argtypes/restype`
4. 模型选型：bench 5 候选 → qwen2.5:7b（质量追平 14b，VRAM 减半）
5. 延迟突破：2s 心跳 ping + 共享 `httpx.Client(max_connections=1)`，Ollama fast path 是 per HTTP 连接
6. Trigger 健壮性：injecting flag 全程覆盖 + `GetClipboardSequenceNumber` 防空选误触
7. **抓取范围**（C personalization）：Ctrl+A 替代 Shift+Home。Notion 第一次 Ctrl+A 选 block 内文字（跳过 title/properties），第二次升级到 block 边界——所以粘贴前不能再 select，否则 Notion 把替换变成"追加新 block"
8. **代码层拼接 prefix/suffix**：LLM 只翻 segment，前文（含已成稿英文）由代码原样拼回。结构上不可能让 LLM 改写已定稿内容
9. **托盘必须主线程**（L4，2026-04-28）：`pystray.Icon.run()` 占 main，原本 `stop_event.wait()` 路径推给 `--no-tray` flag 保留作调试。listener / hotkey / ping 全跑后台
10. **EN/FR 章节标签 convention**（M1，2026-04-28）：`user_profile.md` 用 `## EN ` / `## FR ` 区分语种章节，启动时一次 parse + filter 缓存两份 SYSTEM_PROMPT。比 toml 配置或前缀注释干净——markdown 自然层次和正文混在一起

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
- **Python**：Anaconda Python 3.13+（用全路径调用，例如 `C:\Users\<you>\anaconda3\python.exe`）
  - 注意：Windows 默认 `python` 可能是 Microsoft Store stub（exit 49），不可用
- **模型推理**：ollama `localhost:11434`
- **GPU**：RTX 4090（24GB VRAM）
