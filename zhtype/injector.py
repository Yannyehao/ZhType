from __future__ import annotations

import time

from pynput.keyboard import Controller, Key


class Injector:
    def __init__(self, backspace_delay_ms: int = 2, type_delay_ms: int = 5):
        self._kb = Controller()
        self._backspace_delay = backspace_delay_ms / 1000.0
        self._type_delay = type_delay_ms / 1000.0

    def replace(self, original_len: int, replacement: str) -> None:
        for _ in range(original_len):
            self._kb.press(Key.backspace)
            self._kb.release(Key.backspace)
            if self._backspace_delay:
                time.sleep(self._backspace_delay)

        for ch in replacement:
            self._kb.type(ch)
            if self._type_delay:
                time.sleep(self._type_delay)
