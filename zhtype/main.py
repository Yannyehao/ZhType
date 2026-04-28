from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import logging
import sys
import threading
import time
from pathlib import Path

# Win32 API signatures — required on 64-bit Python so HANDLE/pointer
# return values aren't truncated to 32-bit and sign-extended.
_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

_user32.OpenClipboard.argtypes = [wt.HWND]
_user32.OpenClipboard.restype = wt.BOOL
_user32.CloseClipboard.argtypes = []
_user32.CloseClipboard.restype = wt.BOOL
_user32.GetClipboardData.argtypes = [wt.UINT]
_user32.GetClipboardData.restype = wt.HANDLE
_user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
_user32.SetClipboardData.restype = wt.HANDLE
_user32.EmptyClipboard.argtypes = []
_user32.EmptyClipboard.restype = wt.BOOL
_user32.GetClipboardSequenceNumber.argtypes = []
_user32.GetClipboardSequenceNumber.restype = wt.DWORD
_user32.keybd_event.argtypes = [wt.BYTE, wt.BYTE, wt.DWORD, ctypes.c_void_p]
_user32.keybd_event.restype = None

_kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
_kernel32.GlobalAlloc.restype = wt.HANDLE
_kernel32.GlobalLock.argtypes = [wt.HANDLE]
_kernel32.GlobalLock.restype = ctypes.c_void_p
_kernel32.GlobalUnlock.argtypes = [wt.HANDLE]
_kernel32.GlobalUnlock.restype = wt.BOOL
_kernel32.GlobalSize.argtypes = [wt.HANDLE]
_kernel32.GlobalSize.restype = ctypes.c_size_t

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from pynput import keyboard

from zhtype.listener import KeystrokeListener
from zhtype.state import AppState
from zhtype.translator import Translator


CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.toml"

_CF_UNICODETEXT = 13


def _get_clipboard() -> str:
    """Read current clipboard text via ctypes."""
    if not _user32.OpenClipboard(None):
        return ""
    try:
        h = _user32.GetClipboardData(_CF_UNICODETEXT)
        if not h:
            return ""
        ptr = _kernel32.GlobalLock(h)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            _kernel32.GlobalUnlock(h)
    finally:
        _user32.CloseClipboard()


_GMEM_MOVEABLE = 0x0002


def _set_clipboard(text: str) -> bool:
    """Write text to clipboard. Used to bypass IME interception of typed chars."""
    data = (text + "\0").encode("utf-16-le")
    h = _kernel32.GlobalAlloc(_GMEM_MOVEABLE, len(data))
    if not h:
        return False
    ptr = _kernel32.GlobalLock(h)
    if not ptr:
        return False
    ctypes.memmove(ptr, data, len(data))
    _kernel32.GlobalUnlock(h)
    if not _user32.OpenClipboard(None):
        return False
    try:
        _user32.EmptyClipboard()
        if not _user32.SetClipboardData(_CF_UNICODETEXT, h):
            return False
        return True
    finally:
        _user32.CloseClipboard()


def _has_chinese(text: str) -> bool:
    return any(0x4E00 <= ord(c) <= 0x9FFF for c in text)


# Anything more than this many consecutive non-Chinese chars (including
# whitespace) inside the captured text is treated as a paragraph break.
# Tuned to keep embedded English proper nouns (e.g. "habit tracker",
# "Bell Centre", "Google Calendar") inside the Chinese segment while still
# splitting off a fully-English preceding paragraph.
_SEGMENT_GAP_THRESHOLD = 20

# Trailing punctuation right after the last Chinese char belongs IN the
# segment so the LLM can convert it (。 → ., ？ → ?, etc.) per prompt rule.
# Whitespace or alphanumeric stops the extension — those go into suffix
# (preserving any post-cursor English).
_TRAILING_PUNCT = set(".,;:?!。，；：？！\"'()（）[]{}「」")


def _split_last_chinese_run(text: str) -> tuple[str, str, str]:
    """Split captured text into (prefix, last_chinese_segment, suffix).

    `prefix`  — text before the last Chinese block. Fed to the LLM as
                 document context AND pasted back verbatim (caller never
                 lets the LLM rewrite it).
    `segment` — the last contiguous Chinese block (with embedded short
                 non-CN runs kept inside). What the LLM translates.
    `suffix`  — any non-Chinese trailing text after the last Chinese char
                 (e.g. the user is editing mid-block and there's text past
                 the cursor). Pasted back verbatim so we don't drop it.

    Walks backward from the end of `text` to find the boundary. Short
    embedded non-Chinese runs (< gap threshold) stay inside the segment;
    longer runs and any blank line (\\n\\n) are paragraph boundaries.
    """
    if not text:
        return "", "", ""

    def is_cn(c: str) -> bool:
        return 0x4E00 <= ord(c) <= 0x9FFF

    last_cn = -1
    for i in range(len(text) - 1, -1, -1):
        if is_cn(text[i]):
            last_cn = i
            break
    if last_cn < 0:
        return text, "", ""

    # Extend segment forward through trailing punctuation so the LLM gets
    # the sentence-ender and can convert 。→. / ？→? / etc. Whitespace and
    # post-cursor English stay in suffix.
    seg_end = last_cn + 1
    while seg_end < len(text) and text[seg_end] in _TRAILING_PUNCT:
        seg_end += 1
    suffix = text[seg_end:]

    boundary = last_cn  # leftmost position included in segment so far
    non_cn_count = 0
    newline_count = 0
    broke_on_gap = False
    for i in range(last_cn - 1, -1, -1):
        c = text[i]
        if is_cn(c):
            boundary = i
            non_cn_count = 0
            newline_count = 0
            continue
        non_cn_count += 1
        if c == "\n":
            newline_count += 1
            if newline_count >= 2:
                broke_on_gap = True
                break
        else:
            newline_count = 0
        if non_cn_count >= _SEGMENT_GAP_THRESHOLD:
            broke_on_gap = True
            break

    # If we walked the entire prefix without crossing a paragraph boundary,
    # the leading non-Chinese (e.g. "habit tracker" in "habit tracker也纳入...")
    # is part of the same sentence — pull it all into the segment so the LLM
    # gets it whole and the rejoined output doesn't lose the space/article
    # between English head and Chinese body.
    if not broke_on_gap:
        boundary = 0

    return text[:boundary], text[boundary:seg_end], suffix


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _load_config() -> dict:
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="zhtype", description="ZhType — type Chinese, get English/French.")
    p.add_argument(
        "--no-tray",
        action="store_true",
        help="Run without the system tray icon (debug / headless mode).",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    _setup_logging()
    log = logging.getLogger("zhtype")
    cfg = _load_config()

    translator = Translator(
        host=cfg["ollama"]["host"],
        model=cfg["ollama"]["model"],
        timeout_seconds=float(cfg["ollama"]["timeout_seconds"]),
    )
    state = AppState()
    ctrl = keyboard.Controller()

    # keybd_event for hotkeys (must use VK codes, not pynput's unicode path,
    # to avoid IME interception)
    _VK_SHIFT   = 0x10
    _VK_CTRL    = 0x11
    _VK_END     = 0x23
    _VK_HOME    = 0x24
    _VK_A       = 0x41
    _VK_C       = 0x43
    _VK_V       = 0x56
    _KUP        = 0x0002
    _KEXT       = 0x0001

    def _vk_down(vk: int, ext: bool = False) -> None:
        _user32.keybd_event(vk, 0, _KEXT if ext else 0, None)

    def _vk_up(vk: int, ext: bool = False) -> None:
        _user32.keybd_event(vk, 0, (_KEXT | _KUP) if ext else _KUP, None)

    def _select_all() -> None:
        # Ctrl+A: in Notion this selects only the current block's text on
        # the FIRST press (skipping page title + properties — which is
        # exactly what we want). In Notepad / Claude prompt textareas /
        # most web inputs it selects the full editable region. Replaces
        # Ctrl+Shift+Home, which in Notion grabbed the title and
        # database properties.
        _vk_down(_VK_CTRL)
        _vk_down(_VK_A)
        _vk_up(_VK_A)
        _vk_up(_VK_CTRL)

    def _copy() -> None:
        _vk_down(_VK_CTRL)
        _vk_down(_VK_C)
        _vk_up(_VK_C)
        _vk_up(_VK_CTRL)

    def _paste() -> None:
        _vk_down(_VK_CTRL)
        _vk_down(_VK_V)
        _vk_up(_VK_V)
        _vk_up(_VK_CTRL)

    def _deselect() -> None:
        _vk_down(_VK_END, ext=True)
        _vk_up(_VK_END, ext=True)

    def handle_trigger() -> None:
        # Set injecting=True synchronously so any keystroke arriving before
        # the worker thread starts is also ignored — closes the race where
        # a second sentence-ender during a slow translation would queue a
        # duplicate worker and grab the same clipboard twice.
        keystroke_listener.set_injecting(True)

        def worker() -> None:
            try:
                # Wait for IME to finish injecting the sentence-ending char
                time.sleep(0.15)

                # Snapshot clipboard sequence: Windows does NOT update the
                # clipboard when Ctrl+C runs on an empty selection. Without
                # this check, we'd read whatever the user copied earlier and
                # paste a hallucinated translation over their work.
                seq_before = _user32.GetClipboardSequenceNumber()
                _select_all()
                time.sleep(0.08)
                _copy()
                time.sleep(0.15)
                seq_after = _user32.GetClipboardSequenceNumber()
                if seq_after == seq_before:
                    log.info("clipboard not updated (empty selection?), skipping")
                    _deselect()
                    return

                grabbed = _get_clipboard()
                log.info("grabbed %d chars; tail=%r", len(grabbed), grabbed[-60:])
                if not _has_chinese(grabbed):
                    log.info("no Chinese in grabbed text, skipping")
                    _deselect()
                    return

                # Split: prefix and suffix are pasted back verbatim; segment
                # is what the LLM translates. Prefix also rides along as
                # document context so the LLM matches terminology / register
                # from earlier text. Suffix captures any post-cursor content
                # (user editing mid-block) so we don't drop it.
                prefix, segment, suffix = _split_last_chinese_run(grabbed)
                if not segment or not _has_chinese(segment):
                    log.info("split produced empty Chinese segment, skipping")
                    _deselect()
                    return

                log.info(
                    "split: prefix=%d, segment=%d, suffix=%d (seg head=%r)",
                    len(prefix), len(segment), len(suffix), segment[:40],
                )
                result = translator.translate(
                    segment,
                    prefix_context=prefix or None,
                    target_lang=state.target_lang,
                )
                if not result.ok:
                    log.warning("translation failed (%s) — leaving original", result.error)
                    _deselect()
                    return

                log.info("translation [%.0fms]: %r", result.latency_ms, result.text[:80])

                # We MUST paste, not type: ctrl.type() goes through WM_CHAR
                # which the Microsoft Pinyin IME intercepts in Chinese mode
                # and converts English letters back into pinyin candidates.
                final = prefix + result.text + suffix
                if not _set_clipboard(final):
                    log.warning("set_clipboard failed; aborting paste")
                    return

                # Do NOT re-select before paste. The selection from the first
                # Ctrl+A is preserved through Ctrl+C and the Win32 clipboard
                # write — Ctrl+V will replace it. A second Ctrl+A in Notion
                # escalates the selection to the full block boundary, which
                # Notion treats as "append a new block" instead of "replace
                # text", leaving the original Chinese in place and dropping
                # the translation below it (BBBoy reported 2026-04-28).
                time.sleep(0.05)
                _paste()
            finally:
                keystroke_listener.set_injecting(False)

        threading.Thread(target=worker, daemon=True).start()

    keystroke_listener = KeystrokeListener(
        state=state,
        sentence_endings=cfg["trigger"]["sentence_endings"],
        on_trigger=handle_trigger,
    )

    def on_toggle() -> None:
        enabled = state.toggle()
        log.info("toggled %s", "ON" if enabled else "OFF")

    stop_event = threading.Event()
    # Set lazily in tray mode so the quit hotkey can stop the icon loop.
    icon_holder: list = []

    def on_quit() -> None:
        log.info("quit hotkey pressed, shutting down")
        stop_event.set()
        if icon_holder:
            try:
                icon_holder[0].stop()
            except Exception as e:
                log.warning("icon.stop() raised: %s", e)

    hotkey_listener = keyboard.GlobalHotKeys({
        cfg["hotkey"]["toggle"]: on_toggle,
        cfg["hotkey"]["quit"]: on_quit,
    })
    hotkey_listener.start()

    keystroke_listener.start()
    log.info(
        "ZhType running. Toggle: %s. Quit: %s. Mode: %s.",
        cfg["hotkey"]["toggle"],
        cfg["hotkey"]["quit"],
        "no-tray" if args.no_tray else "tray",
    )

    try:
        if args.no_tray:
            stop_event.wait()
        else:
            # pystray on Windows must run on the main thread. The listener
            # threads + ping thread are already running in the background;
            # icon.run() blocks here until icon.stop() (from quit hotkey or
            # tray menu). Import lazily so --no-tray doesn't pay the import
            # cost when pystray/PIL aren't strictly needed.
            from zhtype.tray import build_tray
            icon = build_tray(state, on_toggle=on_toggle, on_quit=on_quit)
            icon_holder.append(icon)
            icon.run()
            stop_event.set()
    except KeyboardInterrupt:
        log.info("KeyboardInterrupt, shutting down")
    finally:
        keystroke_listener.stop()
        hotkey_listener.stop()
        translator.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
