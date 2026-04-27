from __future__ import annotations

import logging
import threading
from typing import Callable

from pynput import keyboard

from zhtype.state import AppState

log = logging.getLogger("zhtype.listener")


def _is_chinese_char(ch: str) -> bool:
    if not ch or len(ch) != 1:
        return False
    code = ord(ch)
    if 0x4E00 <= code <= 0x9FFF:
        return True
    if 0x3400 <= code <= 0x4DBF:
        return True
    if 0x3000 <= code <= 0x303F:
        return True
    if ch in "，。？！；：、""''（）《》":
        return True
    return False


class KeystrokeListener:
    def __init__(
        self,
        state: AppState,
        sentence_endings: list[str],
        also_trigger_on_comma: bool,
        max_buffer_chars: int,
        min_buffer_chars: int,
        on_trigger: Callable[[str], None],
    ):
        self._state = state
        self._endings = set(sentence_endings)
        if also_trigger_on_comma:
            self._endings |= {"，", ","}
        self._max = max_buffer_chars
        self._min = min_buffer_chars
        self._on_trigger = on_trigger
        self._injecting = threading.Event()
        self._listener: keyboard.Listener | None = None

    def set_injecting(self, value: bool) -> None:
        if value:
            self._injecting.set()
        else:
            self._injecting.clear()

    def _on_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if self._injecting.is_set():
            return
        if not self._state.enabled:
            return

        ch: str | None = getattr(key, "char", None)

        if key == keyboard.Key.enter:
            self._handle_trigger("\n")
            return

        if key in (keyboard.Key.esc, keyboard.Key.tab):
            self._state.clear()
            return

        if ch is None:
            return

        if ch in self._endings:
            self._handle_trigger(ch)
            return

        if _is_chinese_char(ch):
            self._state.append(ch)
            if self._state.buffer_len() > self._max:
                log.info("buffer overflow, clearing")
                self._state.clear()

    def _handle_trigger(self, ending: str) -> None:
        text = self._state.buffer_text()
        if len(text) < self._min:
            self._state.clear()
            return
        full = text + ending
        self._state.clear()
        self._on_trigger(full)

    def start(self) -> None:
        self._listener = keyboard.Listener(on_press=self._on_press)
        self._listener.start()
        log.info("keystroke listener started")

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None
