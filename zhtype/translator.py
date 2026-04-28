from __future__ import annotations

import logging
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


class Translator:
    def __init__(self, host: str, model: str, timeout_seconds: float):
        self._host = host.rstrip("/")
        self._model = model
        self._client = httpx.Client(timeout=timeout_seconds)

    def translate(self, chinese: str) -> TranslateResult:
        prompt = build_prompt(chinese)
        body = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.2, "num_predict": 256},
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

    def close(self) -> None:
        self._client.close()
