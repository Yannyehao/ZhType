from __future__ import annotations

import logging
import threading
from typing import Callable

from pynput import keyboard

from zhtype.state import AppState

log = logging.getLogger("zhtype.listener")


class KeystrokeListener:
    """Detects sentence-ending key presses and fires on_trigger.

    Character buffering was removed: IME-committed characters (CJK) are not
    visible to pynput's WH_KEYBOARD_LL hook. Text is grabbed via clipboard
    in the trigger handler instead.
    """

    def __init__(
        self,
        state: AppState,
        sentence_endings: list[str],
        on_trigger: Callable[[], None],
    ):
        self._state = state
        # pynput only sees raw keystrokes; keep only ASCII trigger chars + enter
        self._endings = set(sentence_endings) & set("。？！?!.\n,，")
        self._trigger_on_enter = "\n" in self._endings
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

        if key == keyboard.Key.enter:
            if self._trigger_on_enter:
                self._on_trigger()
            return

        ch: str | None = getattr(key, "char", None)
        if ch is not None and ch in self._endings:
            self._on_trigger()

    def start(self) -> None:
        self._listener = keyboard.Listener(on_press=self._on_press)
        self._listener.start()
        log.info("keystroke listener started")

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None
