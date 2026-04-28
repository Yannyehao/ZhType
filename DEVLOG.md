# ZhType 开发日志

> 追加式日志，最新在最上方。格式固定：`## YYYY-MM-DD / 做了什么 / 遇到问题 / 下次从哪开始`
> 完整规划在 [Notion 主页](https://www.notion.so/yehaoyan/ZhType-34c69ddcefcd80b3b647f91a39eb511a)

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
