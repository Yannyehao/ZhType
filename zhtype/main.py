from __future__ import annotations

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


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _load_config() -> dict:
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)


def main() -> int:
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
    _VK_C       = 0x43
    _VK_V       = 0x56
    _KUP        = 0x0002
    _KEXT       = 0x0001

    def _vk_down(vk: int, ext: bool = False) -> None:
        _user32.keybd_event(vk, 0, _KEXT if ext else 0, None)

    def _vk_up(vk: int, ext: bool = False) -> None:
        _user32.keybd_event(vk, 0, (_KEXT | _KUP) if ext else _KUP, None)

    def _select_line() -> None:
        _vk_down(_VK_SHIFT)
        _vk_down(_VK_HOME, ext=True)
        _vk_up(_VK_HOME, ext=True)
        _vk_up(_VK_SHIFT)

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
                _select_line()
                time.sleep(0.08)
                _copy()
                time.sleep(0.15)
                seq_after = _user32.GetClipboardSequenceNumber()
                if seq_after == seq_before:
                    log.info("clipboard not updated (empty selection?), skipping")
                    _deselect()
                    return

                chinese = _get_clipboard().strip()
                log.info("grabbed: %r", chinese[:60])
                if not chinese or not _has_chinese(chinese):
                    log.info("no Chinese in clipboard, skipping")
                    _deselect()
                    return

                log.info("translating %d chars: %r", len(chinese), chinese[:40])
                result = translator.translate(chinese)
                if not result.ok:
                    log.warning("translation failed (%s) — leaving original", result.error)
                    _deselect()
                    return

                log.info("translation [%.0fms]: %r", result.latency_ms, result.text[:80])

                # We MUST paste, not type: ctrl.type() goes through WM_CHAR
                # which the Microsoft Pinyin IME intercepts in Chinese mode
                # and converts English letters back into pinyin candidates.
                if not _set_clipboard(result.text):
                    log.warning("set_clipboard failed; aborting paste")
                    return

                _select_line()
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

    def on_quit() -> None:
        log.info("quit hotkey pressed, shutting down")
        stop_event.set()

    hotkey_listener = keyboard.GlobalHotKeys({
        cfg["hotkey"]["toggle"]: on_toggle,
        cfg["hotkey"]["quit"]: on_quit,
    })
    hotkey_listener.start()

    keystroke_listener.start()
    log.info(
        "ZhType running. Toggle: %s. Quit: %s.",
        cfg["hotkey"]["toggle"],
        cfg["hotkey"]["quit"],
    )

    try:
        stop_event.wait()
    except KeyboardInterrupt:
        log.info("KeyboardInterrupt, shutting down")
    finally:
        keystroke_listener.stop()
        hotkey_listener.stop()
        translator.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
