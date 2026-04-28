from __future__ import annotations

import threading
from typing import Literal

TargetLang = Literal["en", "fr"]
_VALID_LANGS: tuple[TargetLang, ...] = ("en", "fr")


class AppState:
    def __init__(self, *, target_lang: TargetLang = "en") -> None:
        self._lock = threading.Lock()
        self._enabled = True
        self._buffer: list[str] = []
        self._target_lang: TargetLang = target_lang

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def target_lang(self) -> TargetLang:
        return self._target_lang

    def set_target_lang(self, lang: TargetLang) -> None:
        if lang not in _VALID_LANGS:
            raise ValueError(f"unsupported target_lang: {lang!r}")
        with self._lock:
            self._target_lang = lang

    def toggle(self) -> bool:
        with self._lock:
            self._enabled = not self._enabled
            self._buffer.clear()
            return self._enabled

    def append(self, ch: str) -> None:
        with self._lock:
            self._buffer.append(ch)

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()

    def snapshot_and_clear(self) -> str:
        with self._lock:
            text = "".join(self._buffer)
            self._buffer.clear()
            return text

    def buffer_len(self) -> int:
        with self._lock:
            return len(self._buffer)

    def buffer_text(self) -> str:
        with self._lock:
            return "".join(self._buffer)
