from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

import httpx

from zhtype.prompts import build_prompt

log = logging.getLogger("zhtype.translator")


@dataclass
class TranslateResult:
    text: str
    latency_ms: float
    ok: bool
    error: str | None = None


# Why a keep-alive ping: on this Windows + RTX 4090 + Ollama stack, any
# request after >~3s idle hits ~2s of overhead outside Ollama's own
# total_duration (likely GPU P-state / CUDA driver). Pinging every 2s
# keeps every real translation in the 200-500ms range.
# See tests/probe_latency.py and DEVLOG entry 2026-04-27.
_KEEPALIVE_INTERVAL_S = 2.0


class Translator:
    def __init__(self, host: str, model: str, timeout_seconds: float):
        self._host = host.rstrip("/")
        self._model = model
        # One shared client + max_connections=1: Ollama's "fast path" is per
        # HTTP connection. Separate clients (or pool-spawned extra conns)
        # warm their own connection while leaving the translate connection
        # cold, back at ~2.5s. Probe confirmed 2026-04-27 — see DEVLOG.
        self._client = httpx.Client(
            timeout=timeout_seconds,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
        )
        self._stop = threading.Event()
        self._ping_thread = threading.Thread(
            target=self._ping_loop, name="ollama-keepalive", daemon=True
        )
        self._ping_thread.start()

    def translate(
        self,
        chinese: str,
        *,
        prefix_context: str | None = None,
        target_lang: str = "en",
    ) -> TranslateResult:
        prompt = build_prompt(
            chinese,
            prefix_context=prefix_context,
            target_lang=target_lang,
        )
        # num_predict scales with input length so long paragraphs aren't cut off.
        # Roughly: English needs ~1 token per Chinese char + slack.
        num_predict = max(256, len(chinese) * 2 + 64)
        body = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.2, "num_predict": num_predict},
        }
        t0 = time.perf_counter()
        try:
            r = self._client.post(f"{self._host}/api/generate", json=body)
            r.raise_for_status()
            data = r.json()
            text = (data.get("response") or "").strip()
            latency_ms = (time.perf_counter() - t0) * 1000
            if not text:
                return TranslateResult(chinese, latency_ms, False, "empty response")
            return TranslateResult(text, latency_ms, True)
        except Exception as e:
            latency_ms = (time.perf_counter() - t0) * 1000
            log.warning("translate failed: %s", e)
            return TranslateResult(chinese, latency_ms, False, str(e))

    def _ping_loop(self) -> None:
        body = {
            "model": self._model,
            "prompt": " ",
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"num_predict": 1, "temperature": 0},
        }
        first = True
        while not self._stop.wait(_KEEPALIVE_INTERVAL_S if not first else 0):
            try:
                r = self._client.post(f"{self._host}/api/generate", json=body)
                r.raise_for_status()
                if first:
                    log.info("keepalive ping started (interval=%.1fs)", _KEEPALIVE_INTERVAL_S)
                    first = False
            except Exception as e:
                log.debug("keepalive ping failed: %s", e)

    def close(self) -> None:
        self._stop.set()
        self._ping_thread.join(timeout=3.0)
        self._client.close()
