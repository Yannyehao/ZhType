"""Smoke test that hits a live ollama. Skip if not reachable."""
from __future__ import annotations

import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zhtype.translator import Translator


OLLAMA_HOST = "http://localhost:11434"
MODEL = "qwen3:14b"


def _ollama_up() -> bool:
    try:
        httpx.get(f"{OLLAMA_HOST}/api/tags", timeout=1.0).raise_for_status()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _ollama_up(), reason="ollama not running on localhost:11434")
def test_translate_simple_sentence():
    t = Translator(host=OLLAMA_HOST, model=MODEL, timeout_seconds=15.0)
    try:
        r = t.translate("你好，世界。")
        assert r.ok, r.error
        assert r.text
        assert "hello" in r.text.lower() or "world" in r.text.lower()
        print(f"\n[{r.latency_ms:.0f}ms] {r.text}")
    finally:
        t.close()


@pytest.mark.skipif(not _ollama_up(), reason="ollama not running on localhost:11434")
def test_translate_real_world_phrases():
    t = Translator(host=OLLAMA_HOST, model=MODEL, timeout_seconds=15.0)
    try:
        cases = [
            "今天天气真好。",
            "这段代码的逻辑是检查用户是否登录。",
            "我等下给你发邮件。",
            "周三下午有空一起吃饭吗？",
        ]
        for cn in cases:
            r = t.translate(cn)
            assert r.ok, f"{cn} -> {r.error}"
            print(f"\n  {cn}\n  → [{r.latency_ms:.0f}ms] {r.text}")
    finally:
        t.close()
