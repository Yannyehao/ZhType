from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from pynput import keyboard

from zhtype.injector import Injector
from zhtype.listener import KeystrokeListener
from zhtype.state import AppState
from zhtype.translator import Translator


CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.toml"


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
    injector = Injector(
        backspace_delay_ms=int(cfg["injection"]["backspace_delay_ms"]),
        type_delay_ms=int(cfg["injection"]["type_delay_ms"]),
    )
    state = AppState()

    def handle_trigger(chinese: str) -> None:
        def worker() -> None:
            log.info("translating %d chars: %r", len(chinese), chinese[:40])
            result = translator.translate(chinese)
            if not result.ok:
                log.warning("translation failed (%s) — leaving original", result.error)
                return
            log.info("translation [%.0fms]: %r", result.latency_ms, result.text[:80])
            keystroke_listener.set_injecting(True)
            try:
                injector.replace(len(chinese), result.text)
            finally:
                keystroke_listener.set_injecting(False)

        threading.Thread(target=worker, daemon=True).start()

    keystroke_listener = KeystrokeListener(
        state=state,
        sentence_endings=cfg["trigger"]["sentence_endings"],
        also_trigger_on_comma=bool(cfg["trigger"]["also_trigger_on_comma"]),
        max_buffer_chars=int(cfg["trigger"]["max_buffer_chars"]),
        min_buffer_chars=int(cfg["trigger"]["min_buffer_chars"]),
        on_trigger=handle_trigger,
    )

    def on_toggle() -> None:
        enabled = state.toggle()
        log.info("toggled %s", "ON" if enabled else "OFF")

    hotkey_listener = keyboard.GlobalHotKeys({cfg["hotkey"]["toggle"]: on_toggle})
    hotkey_listener.start()

    keystroke_listener.start()
    log.info("ZhType running. Toggle with %s. Ctrl+C to quit.", cfg["hotkey"]["toggle"])

    stop_event = threading.Event()
    try:
        stop_event.wait()
    except KeyboardInterrupt:
        log.info("shutting down")
    finally:
        keystroke_listener.stop()
        hotkey_listener.stop()
        translator.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
