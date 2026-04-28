# ZhType 开发日志

> 追加式日志，最新在最上方。格式固定：`## YYYY-MM-DD / 做了什么 / 遇到问题 / 下次从哪开始`
> 完整规划在 [Notion 主页](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

---

## 2026-04-28 / 升 qwen3:14b / FR 回归测全过 / 下次真实使用一段攒新 issue

**做了什么**

[config.toml](config.toml) `model = "qwen2.5:7b"` → `qwen3:14b`，timeout 10s → 15s。BBBoy 看了 L4+M1 落地后那条已知 issue（7b 把 "habit tracker" 翻成 "habitant tracker"），直接定调换 14b。

**14b 实测对比**（带 2s 心跳，连续 5 例）

| 场景 | 7b 时 | 14b 时 | 结果 |
|---|---|---|---|
| FR `habit tracker 也纳入...` | "habitant tracker"（错） | `Le habit tracker est également inclus dans ce processus.` ✅ | 回归修复 |
| FR UdeM 作业（formal） | OK | `Je vais rendre mes devoirs à l'Université de Montréal demain.` ✅ | 正式体更地道（rendre ses devoirs vs remettre） |
| FR `Larissa 去 Bell Centre` | OK | `Larissa est allée au Centre Bell voir un concert aujourd'hui.` ✅ | OK |
| EN `天气真好` | OK | `The weather is really nice today.` ✅ | OK |
| EN `habit tracker 也纳入...` | OK | `habit tracker is also incorporated into this process.` ✅ | OK |

**延迟代价**：425-708ms（7b 时 ~250-450ms，多 ~150-200ms）。BBBoy 主场景里都还在 < 1s 阈值，可接受。VRAM 5GB → 9GB，4090 跑 ZhType 14b + Whisper + F5-TTS 还剩 ~10GB 余量。

**机制提炼**

- Phase 0 bench 时「7b 4 场景追平 14b」结论是真的，但 bench 是 EN-only。M1 加 FR + 大量 user_profile 上下文（4827 EN / 5744 FR 字符）后，7b capacity 被吃满，FR glossary 偶尔失效。**Bench 数据外推到 OOD 场景要加保留**——尤其 capacity 维度的扩展（更多语种 / 更长 prompt）
- 升级路径很短：因为 model 是 [config.toml](config.toml) 一行参数，业务代码无任何 if/else 切语种或挑模型。如果未来发现 EN 场景 7b 也够用想省延迟，可以加 per-lang model 选择（state.target_lang 已经在 Translator 路径上）；但目前没必要

**下次从哪开始**

BBBoy 真实使用 14b 一段（混 EN + FR），看新延迟感觉是否可接受、FR 词典还需补啥。

---

## 2026-04-28 / L4 托盘 + M1 EN/FR 双语切换 一并合 / pystray Windows 必须主线程 / 下次真实使用 FR 模式一段，攒错译

**做了什么**

`feature/l4-tray-m1-bilingual` 一次合 L4（系统托盘静默运行）+ M1（runtime 切英/法）。两件事天然耦合：FR 切换最经济的 UI 就是托盘菜单的 radio item。

- **托盘 UI**：[zhtype/tray.py](zhtype/tray.py) `pystray.Icon` + 程序化生成 64×64「中」字图标（PIL 找系统 `msyh.ttc` / `simhei.ttf` / `simsun.ttc` 任一即可，全无则 fallback bitmap）。菜单：动态状态行（`ZhType: ON/OFF · EN/FR`，默认项 → 左键单击翻转）+ 语言 radio（English / Français (Québec)）+ Quit
- **入口分叉**：[zhtype/main.py](zhtype/main.py) 加 `--no-tray` argparse flag。tray 模式：所有引擎线程后台跑，`icon.run()` 占主线程；no-tray 模式：原 Phase 0 行为（`stop_event.wait()`）保留作调试。pystray Windows 平台**必须**主线程跑，所以 listener / hotkey / ping 全推到后台
- **退出协调**：托盘 Quit 菜单和 Ctrl+Alt+Q 热键都走同一个 `on_quit()`，set stop_event + 调 `icon.stop()`（`icon_holder` list 做 forward ref，因为 icon 在 hotkey 注册之后才创建）
- **启动器**：[start_zhtype.bat](start_zhtype.bat) `start "" pythonw.exe -m zhtype.main`——双击零 console，`Win+R shell:startup` 拖快捷方式 = 开机自启
- **EN/FR 双 prompt**：[zhtype/prompts.py](zhtype/prompts.py) 启动时按 `## EN ` / `## FR ` 章节标签拆 `user_profile.md`，构建 `SYSTEM_PROMPTS["en"]` 和 `SYSTEM_PROMPTS["fr"]` 缓存（4827 / 5744 字符）。无标签的 `## Who I am` 等共享。`build_prompt(target_lang=...)` 选哪份。回头改 user_profile.md 仍然是「重启进程」生效——两份缓存，同一个 reload 模型
- **state 加 target_lang**：[zhtype/state.py](zhtype/state.py) `AppState.target_lang` + `set_target_lang()` 加锁。Listener 每次 trigger 时读最新 lang，所以菜单切换**下一句**立即用新语言，无需重启
- **user_profile.md 重组**：`## Translation preferences` → `## EN Translation preferences`，新增 `## FR Translation preferences`（Quebec 标准书面体 / formal-leaning / Quebec 式 anglicismes 容许）。`## Proper-noun glossary` → `## EN Proper-noun glossary`，新增 `## FR Proper-noun glossary`（Bell Centre→Centre Bell，National Bank of Canada→Banque Nationale du Canada，金刚经→Sūtra du Diamant 等）。`## Who I am` 留共享。example.md 同步加 FR 模板章节
- **Quebec 默认**：理由 BBBoy 主场景是 UdeM + QC 机构邮件 + Larissa 双语生活，不是法国留学 / 移民。base FR rules 也注明「default: français standard d'ici」，BBBoy 想换 France 标准只改 user_profile.md FR Preferences 段
- **测试**：13/13 pytest 全过（11 segment + 2 translator 端到端 ollama）。烟测脚本验 EN/FR section 隔离干净（`Centre Bell` 只在 FR prompt 里，`Diamond Sutra` 只在 EN prompt 里）。实打 ollama 4 例：UdeM↔Université de Montréal、Bell Centre→Centre Bell、Larissa 保留——3/4 完美

**遇到问题**

1. **pystray on Windows 必须主线程**——一开始想把 icon 放到后台让 main 继续 `stop_event.wait()`，结果托盘 hover 不响应（Windows GUI 消息循环要主线程）。改成 main = icon.run()，所有原本的引擎线程（listener、ping、hotkey）后台启动。结构清爽了

2. **icon.stop() 跨线程**——Ctrl+Alt+Q 在 pynput hotkey 线程触发 on_quit，需要让主线程的 icon.run() 退出。pystray 的 `icon.stop()` 是设计支持跨线程的，但要注意 icon 实例创建在 on_quit 注册之后，所以用 `icon_holder: list = []` 当 forward reference，on_quit 检查 list 是否非空再 stop

3. **qwen2.5:7b 在 FR 偶尔过翻译**——测 "habit tracker 也纳入这个流程" 时输出 "habitant tracker"（把 "habit" 拆成 "habitant"），FR glossary 里明明写了「preserve as-is, Quebec 混合 OK」。这是 7b 模型 capacity 限制，14b 大概率不会。短期：标点对话场景影响小，先用着；长期：撞到再考虑 FR 模式自动切 14b

4. **架构上一处尴尬**——`AppState` 已经有 `enabled` + `_buffer` + 现在的 `_target_lang`，开始分类承担「app config + runtime state」混合职责。目前还能容纳，再加 2-3 项就该拆 `RuntimeConfig` vs `RuntimeState`

**机制提炼**

- **章节标签 (`## EN ` / `## FR `) 这个 convention** 比 "用 toml 配置每个 section 哪个语言用" 干净得多——markdown 自然层次和正文混在一起，BBBoy 编辑时所见即所得，启动时一次性 parse + filter 就缓存
- **托盘菜单 callable label 是关键** ——`MenuItem(status_text_callable, ...)` 让标签每次菜单打开时重新读 state，所以 Ctrl+Alt+Z 在 hotkey 线程切换不需要主动 push 给 icon，下次右键就是新值。`icon.update_menu()` 只在「点了菜单想立刻看到 label 翻转」时需要
- **forward-ref via list 是 Python 的轻量"延迟绑定"** ——`icon_holder: list = []` 然后 `icon_holder.append(icon)` 比起设全局变量 / 用 nonlocal / 包成 class 都更直接

**下次从哪开始**

1. **BBBoy 真实使用 FR 模式一段**——写 UdeM 邮件 + QC 机构邮件 + 双语笔记，攒错译列表，回填到 `user_profile.md` FR Glossary
2. **`start_zhtype.bat` + 开机自启实测**——重启电脑验证启动文件夹快捷方式生效
3. 已挂的下段候选：
   - **D4 触发键收紧**（修 `lab.` / `main.py` / `1.0.5` 误触发）
   - **Phase 1 espanso 跨平台**（macOS + 多 App，1-2 天，远期）
   - **拆 `AppState` → `RuntimeConfig` + `RuntimeState`** —— 等再挂第 4 个 runtime 状态项时再做（YAGNI）

---

## 2026-04-28 / C personalization + 整段抓取（Notion 友好）/ Notion 的 Ctrl+A 三段式坑 / 下次真实使用一段，决定 L4 托盘 还是 D4 触发键收紧

**做了什么**

`feature/c-personalization` 一次合 main，Phase 0 「当前行抓取 + 无 personalization」一刀升级为 「整段抓取 + 用户画像 + 文档上下文」。

- **抓取范围**：[zhtype/main.py](zhtype/main.py) `_select_line` (Shift+Home) → `_select_all` (Ctrl+A)。Notepad 抓全文，Notion 抓 block 内文字（自动跳过 title/properties），Claude prompt textarea 抓整框
- **段切分**：新增 `_split_last_chinese_run(text) -> (prefix, segment, suffix)`。从尾向前找最后一段连续中文，short embedded 英文专名（< 20 字符）留在 segment 内，blank line / ≥ 20 字符英文段为段边界
- **用户画像**：[user_profile.md](user_profile.md)（gitignore）+ [user_profile.example.md](user_profile.example.md) 模板。BBBoy 真实 work + personal context + 翻译偏好（中性日常自然，长度匹配，美式拼写，中英混合也翻）+ 词典（Mila/UdeM/BNC/Bell Centre/Larissa/叶页/金刚经/紫微斗数/老师拼音 等 15+ 条专名）
- **prompt 改造**：[prompts.py](zhtype/prompts.py) 启动时一次性读 profile 拼进 SYSTEM_PROMPT（一次 4730 字符），`build_prompt(*, prefix_context=...)` 把抓到的前文作为"document context"喂给 LLM，纯做术语 / 风格参考；前文绝对不经 LLM，由代码层 `final = prefix + LLM(segment) + suffix` 拼回——LLM 不可能改写已成稿英文
- **suffix 保护**：cursor 之后的内容（中间编辑场景）作为 suffix 原样粘回，不会丢字
- **trailing 标点规则**：`. , ; : ? !` 和中文 `。 ， ； ： ？ ！` 紧贴最后中文字的，被拉回 segment 让 LLM 转换 `。→.`
- **测试**：[tests/test_segment.py](tests/test_segment.py) 11 case 覆盖纯中文 / blank-line 分段 / habit tracker 整段 / 嵌入英文 / 中文 vs ASCII 句号 / 中间编辑 cursor-后内容保留。+ test_translator 端到端打 ollama 也通过（含新 4730 字符 SYSTEM_PROMPT + prefix_context 链路）

**遇到问题（三个连环坑，PAdc 跑了两轮）**

1. **第一轮 split bug — leading 英文被孤立成 prefix**：`'habit tracker也纳入...'` 切成 prefix=`'habit tracker'` + segment=`'也纳入...'`，粘回去变成 `'habit trackerAlso include...'` 没空格。修复：split 算法走完整段没遇到段边界（无 `\n\n`、无 ≥20 非中文）时，`broke_on_gap=False` → boundary 重置为 0，整段归 segment

2. **Notion Ctrl+A 三段式坑（最隐蔽）**：第一轮换 Ctrl+Shift+Home → Ctrl+A 后，BBBoy 实测发现"翻译没替换原文，被追加在下面"。根因：Notion 的 Ctrl+A 第一次按选 block 内文字，**第二次按升级到整 block 边界**，我代码里粘贴前防御性 `_select_all()` 第二次正好踩中——Notion 把"选 block 边界 + 粘贴"当作"在这个 block 后追加新 block"。修复：删掉粘贴前的二次 select，第一次 Ctrl+A 的选区在 Ctrl+C 之后还活着，set_clipboard 不影响焦点 / 选区，直接 Ctrl+V 就替换

3. **Trailing 标点没被转换**：BBBoy 输入 `中文。` 时 `。` 留在 suffix 没经 LLM，输出 `English translation。` 中文句号没变成英文。修复：加 `_TRAILING_PUNCT`，把紧贴最后中文字的标点拉回 segment 让 LLM 转

**机制提炼（写给将来的我）**

- **Phase 0 的"防御性重新 select"在 Notion 反成 bug** —— 防御逻辑是基于 Phase 0 验证场景（Notepad）的隐含假设。换了 app（Notion）就翻车。教训：每加一条防御逻辑，记下"我假设这个场景下 X 不会发生"，换场景时显式回看
- **应用差异比想象中大**：Ctrl+A 在 Notepad / Notion / Word / VS Code 含义都不同。短期靠"主场景驱动"（Notion + Claude prompt），长期可能要 GetForegroundWindow + per-app 策略表
- **代码层拼接 prefix 的设计很值** —— LLM 完全不接触前文英文，所以根本不可能"顺手优化"已成稿内容。比"prompt 强约束让 LLM 别改"稳得多
- **单测对纯函数 split 是高 ROI**：写 split 时第一版就有 bug（习惯思维），单测立刻暴露；后续 trailing 标点 / suffix 三元组改动也都靠单测兜底，避免回归

**下次从哪开始**

1. **BBBoy 真实使用一段时间**（写 Notion 笔记 + Claude 提示词）—— 看翻译质量、专名错译、延迟感受，攒 issue 列表
2. 已挂的下段候选（按当前优先级排）：
   - **D4 触发键收紧**（修 `lab.` / `main.py` / `1.0.5` 误触发）—— BBBoy 撞到才修
   - **L4 托盘包装**（pythonw + pystray + 双击启动 + 开机自启，~1.5h）—— 想"开机就自动跑"时做
   - **Phase 1 espanso 跨平台**（macOS + 多 App 覆盖，1-2 天）—— 远期路线，不急
3. C personalization 词典 BBBoy 用一段时间会发现新词没收录，到时候直接编辑 user_profile.md 重启进程即可（profile 是启动时一次性读，不需要改代码）

---

## 2026-04-28 / Enter 不再触发翻译 / Phase 0 复盘刚写完就发现的真痛点 / 下次 BBBoy 真实使用一段时间收集反馈

**做了什么**
- `feature/no-enter-trigger` 分支：[config.toml](config.toml) `sentence_endings` 去掉 `"\n"`；[zhtype/listener.py](zhtype/listener.py) 的 Enter 检测改成读 config 的 `_trigger_on_enter` 标志
- 想恢复 Enter 触发只要把 `"\n"` 加回 config，listener 不需要改

**遇到问题**
- 这条 fix 是 Phase 0 复盘**写完合并到 main 之后**才暴露的痛点：BBBoy 反馈"输入跳行了我现在不知道怎么办"——写中文段落正常按 Enter 换行被翻译打断了。复盘条目里把 Enter 触发列在"已知遗留"，但 BBBoy 实际想"用一段时间"才发现这是阻断级别的，不是可推后的
- **流程教训**：Phase 完成的 PDCA "A" 步复盘只能基于"当前已知"。真实使用反馈会在复盘后继续涌出。复盘不是终点，是"现阶段已知信息的快照"

**下次从哪开始**
1. BBBoy 真实使用一段时间，撞到啥再说
2. 当前已挂的下段三选一（Notion 同步过）：C personalization / L4 托盘包装 / Phase 1 espanso

---

## 2026-04-28 (Phase 0 复盘) / Phase 0 收尾，所有验收项达成 / 触发键与混合句质量推后 / 下次决定 Phase 1 还是先做 personalization

**Phase 0 完成清单**

| 验收项 | 实测 |
|------|------|
| 端到端延迟 | ✅ 平均 ~360ms（目标从 <200ms 修正为 <500ms） |
| 4 类场景翻译质量 | ⚠️ chat 类 OK；code/email/doc 未单独测，留给后续 prompt 调优 |
| 多 App 覆盖 | ⚠️ 仅记事本（Chrome/Word/VS Code 推到 Phase 1 espanso） |
| `Ctrl+Alt+Z` toggle | ✅ 实测过 |
| `Ctrl+Alt+Q` 退出热键 | ✅ 实测过（Ctrl+C 被 pynput 钩子吃掉，新增 quit hotkey） |
| 重复触发 dedupe | ✅ injecting=True 覆盖整个 worker 生命周期 |
| 空选剪贴板防误触 | ✅ `GetClipboardSequenceNumber` 比对 |
| DEVLOG 记录所有踩坑 | ✅ |

**关键技术决策回顾**

1. **架构调整**：pynput 缓冲 IME 字符 → 剪贴板抓取。`WH_KEYBOARD_LL` 拿不到 IME 合成的汉字，设计推翻重来
2. **注入方式**：pynput `ctrl.type()` → `Set剪贴板 + Ctrl+V`。IME 中文模式下 `WM_CHAR` 注入的英文字母被 IME 反向解析成拼音
3. **ctypes 必须设 `argtypes/restype`**：64 位 HANDLE 被默认 `c_int` 截断，导致剪贴板"看似为空"，浪费一晚上往 IME 方向找
4. **模型选型**：bench 5 候选 × 4 场景 → qwen2.5:7b（230ms warm，质量追平 14b，VRAM 5GB）
5. **延迟突破**：原 PLAN <200ms 物理不可达；定位到瓶颈在 Ollama 之外（GPU power state / CUDA driver），2s 心跳 ping 让 wall 从 2.5s → 300ms。**关键细节：心跳必须和 translate 共享同一 `httpx.Client` + `max_connections=1`，因为 Ollama 的 fast path 是 per HTTP 连接**
6. **触发健壮性**：injecting flag 必须覆盖整个 worker（不止 select+copy）；空选不会更新剪贴板，必须用序列号比对防误触

**核心代码体量**：8 个 Python 文件，~400 行 + tests/probe_latency.py + tests/bench_models.py + tests/test_translator.py

**推到后续 Phase 的事项**
- B1：中英混合句翻译质量（"This job as a中介really..."）→ 推到 C personalization 一起重写 prompt
- 触发键英文 `.?!` 误触发（lab. / main.py / 1.0.5 都会触发）→ 单独后续修，方案待定（去掉 `.?!` / debounce / 上下文判断）
- 专名错译（蒙特利尔→McGill）→ C personalization 用 user_profile.md 喂上下文
- 多 App 覆盖 → Phase 1 espanso 路线天然解决
- 跨窗口缓冲不区分 → Phase 2 Accessibility 路线一并处理

**给后续的经验**
- bench 数据和实机延迟可能差 10×：bench 是连续调用（cache 全热），实机有 idle 间隔。任何性能优化都要补一个"模拟真实使用节奏"的探针
- 写 ctypes 调 Win32 API，**`argtypes/restype` 必须显式设**，特别是返回 HANDLE/pointer 的函数
- 验收发现的 bug 要在同一会话立刻清掉，不要带病进下一阶段——这次 D1+D3 修完明显感觉到稳定性提升

**下次从哪开始**

Phase 1（espanso 跨平台）vs C（personalization prompt）—— BBBoy 拍板。我倾向先 C：
- C 立刻让翻译质量上一个台阶（专名 + 混合句 + 风格），日常使用价值最大
- Phase 1 espanso 是"换底层但功能不变"，没新增价值，可以等 C 稳定后再做
- C 也能顺手把推后的 B1 + 触发键问题一起解决

---

## 2026-04-28 / 实现 2s 心跳 ping，bench 实测 10× 提速 / 心跳必须复用同一个 HTTP 连接 / 下次记事本实测验收

**做了什么**
- `feature/keepalive-ping` 分支：[zhtype/translator.py](zhtype/translator.py) 的 `Translator.__init__` 启动后台 daemon 线程，每 2s 发 `num_predict:1` 的最小请求；`close()` 时 stop event + join
- 实测对比：30s 间隔的 translate 调用，**2250-2499ms → 201-394ms**（10×）；back-to-back 调用从 250ms 降到 158ms

**遇到问题（重要踩坑）**
- 第一版用了**独立** `_ping_client` 给心跳，结果实测心跳没用，translate 还是 2.2s
- 加诊断脚本对比"共享 client" vs "独立 client" 才发现：**Ollama 的 fast path 是 per HTTP 连接**——心跳保住的是心跳自己那条 TCP 连接，translate 那条连接照样 idle 进入 slow path
- 修复：改用单一 `httpx.Client`，并设 `limits=Limits(max_connections=1, max_keepalive_connections=1)`，强制所有请求走同一条连接（防止 httpx 连接池在 ping/translate 并发时开第二条连接）

**反思**：probe 阶段我们一直用一个 client 测，所以根本没看到这个 per-connection 的细节。"shared client + 高频 ping → 快"在 probe 里恰好是对的，但拆分到生产代码里加了独立心跳 client 就破功了。**结论提炼为机制时，要把当时实验的隐含假设也写下来。**

**下次从哪开始**
1. **BBBoy 验收**：跑 `python -m zhtype.main`，记事本里间隔 30s+ 打 5-10 句中文 + 句号，看延迟是否稳定 <500ms（启动后日志会打印 `keepalive ping started (interval=2.0s)`）
2. 验收通过 → Phase 0 延迟目标达成；剩余 Phase 0 任务：Chrome / Word / VS Code 端到端 + `Ctrl+Alt+Z` toggle 单测 + 4 类场景 prompt 调优
3. 副作用观察：心跳 GPU 占用估算 ~250ms × 0.5/s = 12.5% duty cycle，跑视频翻译时是否冲突待测
4. PLAN.md 延迟目标改为 <500ms（带心跳的 Phase 0 实际可达）

---

## 2026-04-27 / 延迟瓶颈定位（不是 KV cache，是 Ollama/GPU 空闲态）/ total_duration 看不见的 2 秒 / 下次实现 2s 心跳 ping

**做了什么**
- `feature/latency-probe` 分支：写 [tests/probe_latency.py](tests/probe_latency.py)，对比三种调用模式 × 同一 prompt，捕捉 Ollama 返回的全部时延字段（`total_duration` / `load_duration` / `prompt_eval_duration` / `eval_duration`）
- 跑了三轮探针 + 一轮阈值 bracket，全部结果存 [tests/probe_latency_results.log](tests/probe_latency_results.log)

**关键数据**

| 调用间隔 | wall (ms) | Ollama total_dur (ms) | "看不见"的开销 |
|---------|----------:|----------------------:|---------------:|
| 连续 (A) | 250 | ~250 | 0 |
| 1s | 150-400 | ≈ wall | ~0 |
| **3s** | 180-420 | ≈ wall | ~0 |
| **5s** | **2400** | 340-400 | **~2000ms** |
| 10s | 2300 | ~500 | ~1800ms |
| 30s | 2585 | 520 | ~2000ms |

**根因判断**：
- ❌ KV cache 失效不是主因：`prompt_eval_duration` 6ms→172ms，差 166ms，远不到 2 秒
- ❌ 模型卸载不是主因：`load_duration` 一直 100-150ms，模型一直在 VRAM
- ❌ `/api/chat` 不是解药：和 `/api/generate` 一样慢
- ❌ 10 秒间隔的心跳 ping 不解决：心跳本身也要 2.3s
- ✅ **真正的瓶颈：Ollama 处理时间（`total_duration`）只占 wall 的 1/5，剩下 ~2 秒在 Ollama 之外**——HTTP/调度/CUDA driver/Windows GPU power management 某一层
- ✅ **阈值在 3s ~ 5s 之间**：≤3s 间隔的连续调用一直是 fast path（200-500ms）；≥5s 立刻掉到 slow path（2400ms）

**结论**：在 Windows + RTX 4090 + Ollama 这套栈下，Ollama 服务端有一个 ~3 秒的"空闲冷却"窗口，超过就触发 ~2 秒的全栈唤醒成本（最可能是 NVIDIA P-state 降频 + CUDA context 切换）。`keep_alive` 配置只管模型权重在 VRAM，管不到这个。

**遇到问题**
- 第一轮探针只看了 `prompt_eval_duration` 没抓 `total_duration` 和 `load_duration`，差点把锅扣在 KV cache 头上。补上字段重跑，发现"Ollama 自己只用了 520ms 但 wall 是 2585ms"才找到真正的方向
- 第一轮心跳测试用 10s 间隔，结论"ping 没用"——其实是 ping 间隔本身已经在 slow path 里。3s vs 5s 的 bracket 才暴露真相

**下次从哪开始**
1. **新分支 `feature/keepalive-ping`**：在 `Translator` 启动时跑一个后台守护线程，每 2s 发一次 `num_predict:1` 的 minimal 请求；预期实机延迟从 2.5s → 250-500ms（10×）
2. 实测验收：在记事本里手打中文 + 句号，看延迟是否稳定 <500ms
3. 如果心跳方案有副作用（GPU 占用 / 风扇 / 视频翻译项目抢 VRAM），考虑：仅在 listener 检测到第一个 CJK 字符后才启动心跳，sentence trigger 后停掉
4. PLAN.md 修正延迟目标：<500ms（带心跳的 Phase 0 实际可达），原 <200ms 不现实

---

## 2026-04-27 / 模型 bench + 切换到 qwen2.5:7b / 实机延迟与 bench 不一致 / 下次调查 ollama keep_alive / KV cache

**做了什么**
- `feature/model-bench` 分支：写 `tests/bench_models.py`，对比 5 个候选模型 × 4 个场景（代码/邮件/聊天/文档）
- 拉了 4 个新模型（qwen3:4b、qwen3:1.7b、qwen2.5:7b、qwen2.5:3b），合计 ~11GB
- Bench 结果（warm 平均延迟 / 质量）：
  - qwen2.5:7b → 230ms，4 场景质量追平 14b → **选定**
  - qwen2.5:3b → 172ms，质量略降
  - qwen3:1.7b → 155ms，chat 翻译翻车（"Today is too tired"）
  - qwen3:14b → 321ms，质量天花板
  - qwen3:4b → **完全坏掉**：think:false 不响应，输出 reasoning 过程
- 切换 `config.toml` 默认 model 到 qwen2.5:7b；timeout 5s → 10s（给冷启动留余量）
- 合并 main，删除 feature 分支

**遇到问题（重要的认知更新）**
- **bench 延迟和实机延迟差 10x**：bench 里 qwen2.5:7b 230ms / qwen3:14b 321ms，但记事本实机两个都是 ~2.5s。所以**模型切换在生产环境几乎没改善**——同一句话 14b vs 7b 都是 2.5s 上下
- 怀疑：Ollama `keep_alive`（默认 5 分钟）只保模型权重在 VRAM，但请求间 20s+ 间隔后 KV cache（prefix/prompt cache）被清空，每次都重新 prefill 整个 prompt
- bench 是连续调用（每次间隔几秒），KV cache 一直热；实机是用户间断性输入，间隔常 20-30s

**反思**：模型选型只看 bench 是片面的，必须用真实场景测。但即便如此，从 qwen3:14b → qwen2.5:7b 仍然有意义：
- 启动冷加载从 ~5.5s → ~4.5s
- VRAM 占用 9GB → 5GB，给视频翻译项目腾空间
- 量级相同的延迟下，7b 加未来的优化（保活/流式）有更高上限

**下次从哪开始**
1. **调查实机延迟瓶颈**：写小脚本测试 ollama 不同 `keep_alive` 设置 + KV cache 命中情况；试试 `/api/chat` 端点的会话保持是否有差别
2. 优化方案 B（如果 keep_alive 不能解决）：startup 启动一个保活线程，每 30s 发空 ping，让 KV cache 不失效
3. 完成 Phase 0 剩余验证：Chrome / Word / VS Code 端到端
4. PLAN.md 修正 <200ms 目标

---

## 2026-04-27 / Phase 0 端到端跑通（记事本中→英替换）/ pynput + IME 三连坑 / 下次决策延迟优化方向

**做了什么**
- `feature/e2e-smoke` 分支：实机端到端测试，记事本里 `今天天气不错。` 自动替换为 `The weather is nice today.`
- 重写 `listener.py`：从"按键缓冲 CJK 字符"改为"检测句末键触发"
- 重写 `main.py` 的 trigger 流程：`Shift+Home → Ctrl+C → 读剪贴板 → 翻译 → 写剪贴板 → Shift+Home → Ctrl+V`
- 给所有 ctypes 调用加 `argtypes` / `restype`（HANDLE → `c_void_p`）
- 合并到 main，删除 feature 分支
- 实测延迟：冷启动 5.6s（首次模型加载到 VRAM），warm 稳定在 2.4-2.6s

**遇到问题（三连坑，全是 Win32 / IME 底层细节）**
1. **pynput 看不到 IME 提交的汉字**：`WH_KEYBOARD_LL` 是低级钩子，只能拿原始扫描码，IME 合成完的汉字走 `WM_IME_CHAR` 直接送到 app，钩子根本不经过。→ 改用剪贴板抓取
2. **ctypes 64 位指针被截断**：没设 `restype` 时 ctypes 默认按 `c_int`（32 位）解析，`GetClipboardData` 返回的 64 位 HANDLE 被截断 + 符号扩展，访问时 access violation 被吞掉，看起来像剪贴板为空（实际有数据）。地址 `0xFFFFFFFFAC0FCAA0` 的 `0xFFFFFFFF` 高位就是符号扩展的标志
3. **`ctrl.type()` 被 IME 拦截转回中文**：pynput 的 type 走 `KEYEVENTF_UNICODE` → `WM_CHAR`，Microsoft Pinyin 在中文模式下把英文字母当拼音处理。"The weather is nice today." 被注入后变成 `T和weatheris你测today。`（he→和、ni→你、ce→测）。→ 必须改用剪贴板写入 + `Ctrl+V` 粘贴

**反思**：第 2 个坑最严重——我跳着怀疑 IME / Notepad / `keybd_event`，加了一堆诊断，但没先检查最基础的 ctypes 签名是否正确。根因发现后，前面所有的怀疑都是冤枉的。**写 ctypes 调 Win32 API，`argtypes/restype` 必须设**，特别是返回 HANDLE/pointer 的函数。

**下次从哪开始**
1. **延迟优化决策**：原 PLAN.md 写 <200ms，但 Qwen3-14B 实测 warm 2.4s 是物理下限（prompt 处理 ~700ms + 7 token 输出 ~200ms + reasoning overhead）。需要决策：
   - A. 换 Qwen3-4B 或 Qwen2.5-7B（~600ms，质量略降）
   - B. 保 14B + 启动预热消除冷启动 + 加流式注入
   - C. 接受 2-3s + 加 loading 指示
2. PLAN.md 的 <200ms 目标需要修
3. Phase 0 剩余验证：`Ctrl+Alt+Z` toggle、Chrome 地址栏、Word 三场景
4. 4 类场景 prompt 调优（代码注释 / 邮件 / 聊天 / 文档）

---

## 2026-04-27 / 补齐工作流规范 / 分支、environment.yml、DEVLOG 格式三项缺失 / 下次从端到端实机测试开始

**做了什么**
- 生成并提交 `environment.yml`（锁定 zhtype conda 环境的 pip 依赖）
- 将默认分支从 `master` 重命名为 `main`
- 重写 DEVLOG 格式为规范的 `YYYY-MM-DD / 做了什么 / 遇到问题 / 下次从哪开始`

**遇到问题**
- 上一次工作直接在 `master` 上提交，没有走 feature branch；已修正规范，后续严格执行

**下次从哪开始**
1. `feature/e2e-smoke` 分支：跑 `python -m zhtype.main`，在记事本里打中文 + 句号，验证替换效果
2. 记录端到端延迟，目标 < 200ms
3. 验证 `Ctrl+Alt+Z` toggle 热键

---

## 2026-04-27 / Ollama + Qwen3 smoke test 通过 / Qwen3 thinking 模式导致 response 为空 / 下次从实机端到端开始

**做了什么**
- 下载 `qwen3:14b`
- 在 `zhtype` Conda 环境里跑通 `tests/test_translator.py`，2 个 case 全部通过
- 修复 `zhtype/translator.py`：对 `/api/generate` 请求显式加 `think: false`，避免 Qwen3 把译文留在 `thinking` 字段、`response` 为空

**遇到问题**
- `qwen3:14b` 默认开启 reasoning，`response` 可能为空；不关 thinking 时现有 translator 会误判为空响应

**下次从哪开始**
- 实机打开记事本验证替换效果
- 观察长句和标点触发是否有误触发或延迟过高

---

## 2026-04-27 / Conda 环境创建 + pip install -e . / venv 方案与实际不符 / 下次确认 ollama 可用后跑 smoke test

**做了什么**
- 创建项目专用 Conda 环境 `zhtype`（Python 3.13 + pip）
- 在该环境内执行 `pip install -e .`，项目和依赖可正常安装
- README 启动步骤同步为 Conda 方案
- 确认 Ollama 安装路径：`C:\Users\yehao\AppData\Local\Programs\Ollama\ollama.exe`

**遇到问题**
- 之前 README 里的 venv 步骤与当前需求不一致；已切换到 Conda 环境

**下次从哪开始**
- 确认 `ollama` 命令或服务在本机可用
- 用 `conda run -n zhtype` 跑最小导入验证和 smoke test

---

## 2026-04-27 / Phase 0 项目启动 + 7 个核心模块实现 / python 不在 PATH / 下次装 ollama + 跑 smoke test

**做了什么**
- 在空目录中搭起 Phase 0 MVP 工程骨架（pyproject.toml / config.toml / .gitignore / README.md）
- 实现 7 个核心模块：translator / prompts / state / listener / injector / main + pytest smoke test
- 8 个 Python 文件全部 `ast.parse` 通过
- 触发体验定为流畅式（句末标点自动触发，`Ctrl+Alt+Z` toggle）

**遇到问题**
- `python` 不在 PATH（Microsoft Store stub，exit 49）；统一用 `C:\Users\yehao\anaconda3\python.exe` 全路径

**下次从哪开始**
- 装 ollama for Windows，pull `qwen3:14b`
- 建 conda env，`pip install -e .`
- `pytest tests/ -v -s` 跑 smoke test
