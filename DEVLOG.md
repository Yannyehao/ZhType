# ZhType 开发日志

> 追加式日志。最新在最上方。完整规划在 [Notion 主页](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)，本日志只记进度、决策和踩坑。

---

## 2026-04-27 — Phase 0 项目启动

**完成**

- 在空目录中搭起 Phase 0 MVP 工程骨架（pyproject.toml / config.toml / .gitignore / README.md）
- 实现 7 个核心模块：
  - `zhtype/translator.py` — ollama HTTP 封装（非流式，超时 5s）
  - `zhtype/prompts.py` — 单一翻译 prompt（明确禁止加引号、加解释）
  - `zhtype/state.py` — 线程安全的 enabled 标志 + 中文缓冲区
  - `zhtype/listener.py` — pynput 全局键盘监听，CJK 范围检测，句末标点触发
  - `zhtype/injector.py` — 退格 N 次 + 注入译文
  - `zhtype/main.py` — 装 config，串起 listener / hotkey / 翻译 worker
  - `tests/test_translator.py` — pytest smoke test，ollama 不在跑就自动 skip
- 8 个 Python 文件全部 `ast.parse` 通过

**决策**

- **触发体验定为"流畅式"**：用户明确选择"边打字边变英文，像 IME 一样"，不要选中+快捷键。结论：句末标点（。？！?!.\n）自动触发，`Ctrl+Alt+Z` 留作 toggle 开关。
- **路线**：先 Phase 0（Python MVP）快速验证 ollama + Qwen3-14B 的延迟和翻译质量，再演进到 Phase 1（espanso 跨平台）。
- **平台优先级**：Windows 优先（用户当前主力机），macOS 推到 Phase 1。
- **模型选择**：默认 `qwen3:14b`，如 ollama registry 暂未收录则回退 `qwen2.5:14b` Q4_K_M（~9GB，4090 ~80ms 推理）。

**踩坑**

- `python` 不在 PATH（指向的是 Microsoft Store 的 stub，exit 49）。实际有 Anaconda 3.13.9 在 `C:\Users\yehao\anaconda3\python.exe`。后续命令统一用全路径。

**下一步**

1. 装 ollama for Windows，pull `qwen3:14b`（或回退 `qwen2.5:14b`）
2. 在 ZhType 目录建 venv：`C:\Users\yehao\anaconda3\python.exe -m venv .venv`
3. `pip install -e .` 安装依赖
4. `pytest tests/ -v -s` 跑 smoke test，记录端到端延迟
5. `python -m zhtype.main` 启动，在记事本里打中文 + 句号验证替换
6. Prompt 调优 1 小时，覆盖代码注释 / 邮件 / 聊天 / 技术文档 4 类场景

**验证清单进度**

- [ ] ollama list 显示 14B 模型
- [ ] curl 验证 ollama 翻译能跑
- [ ] pytest smoke test 通过
- [ ] 记事本端到端跑通
- [ ] toggle 热键生效
- [ ] 端到端延迟 < 200ms 并记录
