[简体中文](README.md) · **English**

# ⌨️ ZhType

> **Type in Chinese, get English / French.** A desktop input tool powered by a local LLM.
> Think and type in Chinese; ZhType auto-converts each sentence into natural English (or Quebec French) and replaces it in place. No IME switching, no copy-paste, no network.

![status](https://img.shields.io/badge/status-experimental-orange) ![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.13%2B-blue) ![license](https://img.shields.io/badge/license-Apache%202.0-green) ![local](https://img.shields.io/badge/inference-100%25%20local-success)

---

## Demo

<!-- TODO: insert demo gif / screenshot -->

> _Screenshot / GIF coming. After launch, a "中" tray icon appears in the system tray; in Notepad, typing "今天天气真好。" auto-replaces with "The weather is really nice today."_

---

## What this is / what this isn't

**What it is**

- A translation **layer above** your IME — keep typing Chinese as usual; on a sentence-ending key (`。？！?!.`) ZhType auto-translates and replaces in place
- **100% local**: Ollama + qwen3:14b (default) running on your own GPU. Nothing leaves your machine
- **Personalized**: [`user_profile.md`](user_profile.example.md) injects who-you-are + style preferences + a proper-noun glossary into the SYSTEM prompt
- **Bilingual**: English or Quebec French; switch via the tray menu radio — takes effect on the next sentence
- **IME-like UX**: not a "select + hotkey" tool. The flow is invisible — type, see English appear

**What it isn't**

- Not an IME itself (doesn't replace Microsoft Pinyin / RIME — it works on top of them)
- Not a cloud service (no OpenAI / Claude API calls, no telemetry)
- Not a macOS / Linux tool (Windows-only for now; macOS path B in [PLAN.md](PLAN.md))
- Not production-grade (experimental prototype, used daily by the author; friendly forks / issues welcome)

---

## Requirements

| Item | Recommended | Minimum |
|------|------|------|
| OS | Windows 11 | Windows 10 |
| GPU | NVIDIA 24GB+ VRAM (for 14b) | NVIDIA 6GB+ VRAM (fallback to 7b) |
| Python | Anaconda 3.13+ | Python 3.10+ |
| Ollama | Latest | — |
| IME | Microsoft Pinyin / RIME / any common Chinese IME | — |

---

## 🚀 Quick start

### 1. Install Ollama and pull a model

Download [Ollama for Windows](https://ollama.com/download), install it, then:

```bash
ollama pull qwen3:14b
```

> If you have 6-8GB VRAM, use `qwen2.5:7b` instead (faster, slightly weaker FR glossary capacity), and update the `model` field in [config.toml](config.toml) accordingly.

Verify:

```bash
curl http://localhost:11434/api/generate -d "{\"model\":\"qwen3:14b\",\"prompt\":\"翻译为自然英文：今天天气真好。\",\"stream\":false}"
```

### 2. Install Python dependencies

The default `python` on Windows is the Microsoft Store stub (exits with code 49). Use Anaconda:

```bash
conda create -y -n zhtype python=3.13 pip
conda activate zhtype
pip install -e .
```

Or reuse the locked conda env:

```bash
conda env create -f environment.yml
conda activate zhtype
```

### 3. Configure your personal profile (strongly recommended)

```bash
cp user_profile.example.md user_profile.md
# edit user_profile.md: identity, translation preferences, proper-noun glossary
```

`user_profile.md` is gitignored — **it never enters git**. ZhType still runs without it (falls back to a generic prompt), but with it the translation quality jumps noticeably (proper nouns are correct, style matches your habits). **Restart the process to pick up edits** (loaded once at startup and cached).

### 4. Launch

**Daily use (silent tray)**: double-click `start_zhtype.bat`. A "中" icon appears in the system tray; right-click for ON/OFF, language switch, and Quit. No console window.

> If your `pythonw.exe` lives somewhere other than the default (`%USERPROFILE%\anaconda3\envs\zhtype\pythonw.exe`), edit the `ZHTYPE_PYTHONW` path in `start_zhtype.bat`.

**Auto-launch on boot**: `Win+R` → `shell:startup` → drop a shortcut to `start_zhtype.bat` into the folder.

**Debug / view logs**:

```bash
python -m zhtype.main             # with tray, logs to console
python -m zhtype.main --no-tray   # CLI only, no tray
```

Sample startup log:

```
ZhType running. Toggle: <ctrl>+<alt>+z. Quit: <ctrl>+<alt>+q. Mode: tray.
keepalive ping started (interval=2.0s)
system prompt for lang=en: base 1024 + profile 3800 chars
system prompt for lang=fr: base 1300 + profile 4400 chars
```

### 5. Try it

Open Notepad (or Notion / a Claude prompt), switch to your Chinese IME, type a sentence ending with `。`, and watch English replace it. For French, right-click the tray icon → choose `Français (Québec)`. **Quit with `Ctrl+Alt+Q`** (Ctrl+C is swallowed by the pynput hook).

---

## 🧠 Memory & personalization

`user_profile.md` is not a regular config file — it's ZhType's **long-term memory layer**. This is a core architectural choice, not an optional add-on.

### Why

A generic translation model doesn't know:
- Who you are, where you live, what you do → translations don't fit your real context
- The names and places you mention often → "蒙特利尔" comes out as "McGill"; "habit tracker" comes out as "habitant tracker"
- Your style preferences in English / French → output is textbook-direct, not your voice

### How it works

At startup ZhType parses `user_profile.md` by markdown section tags and builds two cached SYSTEM prompts (EN and FR):

```markdown
## Who I am                           ← shared, injected into both EN & FR
[who you are, what you do, places, names you reference]

## EN Translation preferences         ← EN-only
- Length: match input
- Spelling: American
- Mixed input: translate Chinese, keep English proper nouns as-is

## FR Translation preferences         ← FR-only
- Variant: français standard d'ici (Quebec)
- Register: neutral, formal-leaning
- Mixed input: Quebec-style anglicisms allowed

## EN Proper-noun glossary            ← EN glossary: Chinese / variants → canonical English
| Chinese / variant | English form |
|---|---|
| 蒙特利尔 | Montreal |

## FR Proper-noun glossary            ← FR glossary: Chinese / variants → canonical French
| Chinese / variant | French form |
|---|---|
| 加拿大国家银行, BNC | Banque Nationale du Canada |
```

### Critical design: the LLM never touches the prefix

The flow:

1. User types `今天的工作总结：完成了 onboarding 流程，明天继续。`
2. Code splits: `prefix="今天的工作总结："`, `segment="完成了 onboarding 流程，明天继续。"`, `suffix=""`
3. LLM receives: `SYSTEM prompt + Document context: <<<今天的工作总结：>>> + Translate this segment: 完成了 onboarding 流程，明天继续。`
4. LLM outputs: `Finished the onboarding flow, will continue tomorrow.`
5. **Code reassembles**: `final = prefix + LLM output + suffix`

The LLM only translates the segment. The prefix (which may already contain finalized English) is reattached by code, byte-for-byte. Even if personalization makes the LLM "understand" the surrounding style, **it structurally cannot rewrite already-written English** — it never has write access to the prefix.

See [user_profile.example.md](user_profile.example.md) for the full template.

---

## 🏗️ Architecture

```
[launch: pythonw -m zhtype.main, or double-click start_zhtype.bat]
        ↓
prompts.py parses user_profile.md by ## EN / ## FR tags at startup,
caches SYSTEM_PROMPTS["en"] and ["fr"]
        ↓
main thread = pystray icon.run()  (Windows GUI must run on main thread)
background threads: KeystrokeListener + GlobalHotKeys + Translator ping
        ↓
[runtime]
user types Chinese in any app (IME commits chars directly to the app)
        ↓
pynput.Listener on_press → detects sentence-ending key (。？！?!.)
        ↓ (trigger)
handle_trigger sets injecting=True, spawns worker thread
        ↓
worker: GetClipboardSequenceNumber snapshot
        ↓
Ctrl+A captures (Notion=block text / Notepad=full doc / textbox=all)
        ↓
Ctrl+C copies → compare sequence number (unchanged = empty selection, skip)
        ↓
read clipboard → _split_last_chinese_run(text) -> (prefix, segment, suffix)
        ↓
translator.translate(segment, prefix_context=prefix,
                     target_lang=state.target_lang)   ← tray radio sets this
        ↓
prompts.build_prompt assembles:
  SYSTEM_PROMPTS[target_lang] + Document context + Translate segment
        ↓
httpx → ollama localhost:11434 → qwen3:14b → English / French translation
        ↓
final = prefix + translation + suffix       ← LLM never sees prefix/suffix
        ↓
SetClipboardData(final) → Ctrl+V (reuses the original Ctrl+A selection)
        ↓
finally: set_injecting(False)
```

**Why these choices**

| Decision | Reason |
|------|------|
| **Clipboard capture** (not keyboard buffer) | Windows `WH_KEYBOARD_LL` doesn't see IME-composed Chinese chars; OS clipboard is the only reliable way to get the committed text |
| **Clipboard write + Ctrl+V** (not keyboard inject) | In Chinese-IME mode, `WM_CHAR` injection of Latin letters is reverse-parsed by the IME as pinyin ("The weather" → "T 和 weatheris 你 ce today") |
| **2s keepalive ping** for Ollama | Ollama's fast path is per HTTP connection; >3s idle drops to ~2s cold latency. Ping must share `httpx.Client(max_connections=1)` with translate calls |
| **Code-level prefix/suffix splice** | LLM only translates the active segment; structurally impossible for it to rewrite finalized English |
| **Tray on main thread** (pystray on Windows) | `pystray.Icon.run()` must own main; listener / hotkey / ping run in background |

Full technical decision history in [DEVLOG.md](DEVLOG.md).

### Model comparison

Measured latency (with 2s keepalive ping, see DEVLOG):

| Model | Quant | VRAM | Real latency | Notes |
|------|------|------|---------|------|
| **qwen3:14b** ✅ | Q4_K_M | ~9GB | ~425-700ms | **Current default**, sufficient FR glossary capacity |
| qwen2.5:7b | Q4_K_M | ~5GB | ~250-450ms | EN matches 14b; FR occasionally over-translates |
| qwen2.5:3b | Q4_K_M | ~3GB | ~150-300ms | Faster but chat quality drops |
| qwen3:1.7b | Q4_K_M | ~2GB | ~100-200ms | Not recommended (chat fails) |

---

## 📁 Module layout

| File | Role |
|------|------|
| [zhtype/main.py](zhtype/main.py) | Entry point + argparse(`--no-tray`) + Win32 ctypes + `_split_last_chinese_run(text) -> (prefix, segment, suffix)` + `handle_trigger` orchestration |
| [zhtype/listener.py](zhtype/listener.py) | pynput sentence-end key detection (does not buffer CJK; the IME hook can't see them anyway) |
| [zhtype/translator.py](zhtype/translator.py) | Ollama HTTP + 2s keepalive ping + `translate(*, prefix_context=, target_lang='en'\|'fr')` |
| [zhtype/state.py](zhtype/state.py) | Global `enabled` flag + `target_lang` (thread-safe) |
| [zhtype/prompts.py](zhtype/prompts.py) | Parses `user_profile.md` by `## EN ` / `## FR ` tags at startup; builds two SYSTEM prompts |
| [zhtype/tray.py](zhtype/tray.py) | pystray + PIL programmatic "中" icon |
| [start_zhtype.bat](start_zhtype.bat) | Double-click launcher (uses `pythonw.exe` for silent background) |
| [config.toml](config.toml) | Model, trigger punctuation, hotkeys |
| `user_profile.md` | **gitignored**: your personalization (loaded once at startup) |
| [user_profile.example.md](user_profile.example.md) | Anonymized template, in git for reference |
| [tests/test_translator.py](tests/test_translator.py) | Ollama smoke test |
| [tests/test_segment.py](tests/test_segment.py) | Segment-split algorithm: 11 unit cases |
| [tests/bench_models.py](tests/bench_models.py) | Model bench (5 candidates × 4 scenarios) |
| [tests/probe_latency.py](tests/probe_latency.py) | Ollama fast/slow-path latency probe |

---

## ✅ Verification

- [x] `ollama list` shows `qwen3:14b` or `qwen2.5:7b`
- [x] `pytest tests/` passes (requires Ollama running)
- [x] In Notepad, "今天天气真好。" → "The weather is really nice today." (or similar)
- [x] `Ctrl+Alt+Z` toggles ON/OFF
- [x] `Ctrl+Alt+Q` exits cleanly
- [x] End-to-end latency < 1s (measured 425-700ms / 14b, 250-450ms / 7b)
- [x] Double-clicking `start_zhtype.bat` launches silently with the "中" tray icon
- [x] Tray menu switching EN ↔ Français (Québec) takes effect on the next sentence

---

## ⚠️ Known limitations

- **Electron apps** (VS Code, Slack, Discord) — clipboard injection can be flaky → Phase 1/2
- **Cross-window buffer** is not partitioned → Phase 2
- **English `.?!` triggers** can fire on filenames / domains / version numbers (e.g. `main.py`, `1.0.5`) → planned fix (D4)
- **Notion multi-block edits**: Ctrl+A only grabs the current block; Chinese spanning multiple blocks must be triggered per block
- **macOS / Linux** unsupported: Windows-only for now; macOS path (MacBook → Tailscale → remote 4090 ollama) is in [PLAN.md](PLAN.md)

---

## 🗺️ Roadmap

Full plan in [PLAN.md](PLAN.md); progress log in [DEVLOG.md](DEVLOG.md).

- ✅ **Phase 0** Python MVP on Windows (clipboard architecture + Ollama keepalive ping)
- ✅ **C personalization** — paragraph capture + user_profile.md document context
- ✅ **L4 system tray** — pythonw + pystray silent background + auto-launch
- ✅ **M1 bilingual** — EN / Quebec FR runtime switching
- ⏳ **D4** — tighten triggers (eliminate filename / version-number false fires)
- ⏳ **Phase 1** — espanso cross-platform
- ⏳ **macOS Path B** — Tailscale forwarding to Windows ollama

---

## 🤝 Contributing

Experimental project; friendly forks welcome. When opening an issue, please include OS / GPU / IME / the specific scenario where it broke.

---

## Acknowledgments

- [Ollama](https://ollama.com/) — local LLM inference
- [Qwen](https://github.com/QwenLM) — Alibaba's open-source Chinese-strong LLM family
- [pynput](https://github.com/moses-palmer/pynput) / [pystray](https://github.com/moses-palmer/pystray) — Python desktop integration

---

## 📜 License

[Apache License 2.0](LICENSE) © 2026 BBBoy

Includes patent grant. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
