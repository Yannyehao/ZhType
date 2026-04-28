"""Probe: where does the 2.5s real-world latency come from?

Bench (continuous calls) shows qwen2.5:7b at ~230ms warm, but in real use
(20-30s between sentences) it's ~2.5s. Hypothesis: Ollama's prompt/prefix
KV cache gets evicted between calls, forcing a full prefill every time.

This script measures three conditions with the SAME prompt repeated, and
breaks down each call into:
  - prompt_eval_ms: time to (re)process the input tokens
  - eval_ms: time to generate output tokens
  - total_ms: wall clock for the HTTP request
  - tokens: prompt_n / output_n

If the KV cache hypothesis holds, condition A (continuous) should show
prompt_eval_ms collapsing to ~0 after call 1, while B/C should stay high
on every call.

Conditions:
  A: continuous /api/generate, no sleep        (warm-cache baseline)
  B: 30s sleep between /api/generate calls     (real-world generate)
  C: 30s sleep between /api/chat calls,
     messages history preserved on client side  (does chat endpoint help?)

Run:  C:\\Users\\yehao\\anaconda3\\python.exe -m tests.probe_latency
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field

import httpx

from zhtype.prompts import build_prompt


HOST = "http://localhost:11434"
MODEL = "qwen2.5:7b"
TIMEOUT_S = 60.0
N_CALLS = 5
INTERVAL_S = 30

# Same input every call, so the prompt prefix is identical and cache-eligible.
CHINESE = "你好，关于昨天的会议我有几个问题想跟你确认一下。"


@dataclass
class Sample:
    label: str
    call_idx: int
    total_ms: float           # wall-clock from httpx
    server_total_ms: float    # Ollama's total_duration
    load_ms: float            # Ollama's load_duration
    prompt_eval_ms: float
    eval_ms: float
    prompt_n: int
    eval_n: int
    text: str
    error: str = ""


def _ns_to_ms(ns: int | None) -> float:
    return (ns or 0) / 1_000_000.0


def call_generate(client: httpx.Client, prompt: str) -> Sample:
    body = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "keep_alive": "30m",  # ensure model stays loaded across the 30s gaps
        "options": {"temperature": 0.2, "num_predict": 256},
    }
    t0 = time.perf_counter()
    try:
        r = client.post(f"{HOST}/api/generate", json=body)
        r.raise_for_status()
        d = r.json()
        return Sample(
            label="",
            call_idx=0,
            total_ms=(time.perf_counter() - t0) * 1000,
            server_total_ms=_ns_to_ms(d.get("total_duration")),
            load_ms=_ns_to_ms(d.get("load_duration")),
            prompt_eval_ms=_ns_to_ms(d.get("prompt_eval_duration")),
            eval_ms=_ns_to_ms(d.get("eval_duration")),
            prompt_n=d.get("prompt_eval_count", 0),
            eval_n=d.get("eval_count", 0),
            text=(d.get("response") or "").strip(),
        )
    except Exception as e:
        return Sample("", 0, (time.perf_counter() - t0) * 1000, 0, 0, 0, 0, 0, 0, "", str(e))


def call_chat(client: httpx.Client, messages: list[dict]) -> Sample:
    body = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.2, "num_predict": 256},
    }
    t0 = time.perf_counter()
    try:
        r = client.post(f"{HOST}/api/chat", json=body)
        r.raise_for_status()
        d = r.json()
        msg = d.get("message") or {}
        return Sample(
            label="",
            call_idx=0,
            total_ms=(time.perf_counter() - t0) * 1000,
            server_total_ms=_ns_to_ms(d.get("total_duration")),
            load_ms=_ns_to_ms(d.get("load_duration")),
            prompt_eval_ms=_ns_to_ms(d.get("prompt_eval_duration")),
            eval_ms=_ns_to_ms(d.get("eval_duration")),
            prompt_n=d.get("prompt_eval_count", 0),
            eval_n=d.get("eval_count", 0),
            text=(msg.get("content") or "").strip(),
        )
    except Exception as e:
        return Sample("", 0, (time.perf_counter() - t0) * 1000, 0, 0, 0, 0, 0, 0, "", str(e))


def warmup(client: httpx.Client) -> None:
    print("warmup (loads model into VRAM, untimed)...", flush=True)
    s = call_generate(client, build_prompt("你好。"))
    if s.error:
        print(f"  warmup FAILED: {s.error}")
        sys.exit(1)
    print(f"  warmup ok ({s.total_ms:.0f}ms, {s.text!r})\n")


def run_continuous(client: httpx.Client) -> list[Sample]:
    print("=" * 70)
    print("A. continuous /api/generate (no sleep) — warm-cache baseline")
    print("=" * 70)
    samples: list[Sample] = []
    prompt = build_prompt(CHINESE)
    for i in range(1, N_CALLS + 1):
        s = call_generate(client, prompt)
        s.label, s.call_idx = "A", i
        samples.append(s)
        print(_fmt_row(s))
    return samples


def run_interval_generate(client: httpx.Client) -> list[Sample]:
    print()
    print("=" * 70)
    print(f"B. /api/generate with {INTERVAL_S}s sleep between calls")
    print("=" * 70)
    samples: list[Sample] = []
    prompt = build_prompt(CHINESE)
    for i in range(1, N_CALLS + 1):
        s = call_generate(client, prompt)
        s.label, s.call_idx = "B", i
        samples.append(s)
        print(_fmt_row(s))
        if i < N_CALLS:
            print(f"  ... sleep {INTERVAL_S}s ...")
            time.sleep(INTERVAL_S)
    return samples


def run_interval_chat(client: httpx.Client) -> list[Sample]:
    print()
    print("=" * 70)
    print(f"C. /api/chat with {INTERVAL_S}s sleep, messages history kept")
    print("=" * 70)
    samples: list[Sample] = []
    # Keep growing the messages list — this is what a chat session looks like.
    system = (
        "You are a translator. The user types Chinese; output natural English only. "
        "No quotes, no labels, no explanations."
    )
    messages: list[dict] = [{"role": "system", "content": system}]
    for i in range(1, N_CALLS + 1):
        messages.append({"role": "user", "content": CHINESE})
        s = call_chat(client, messages)
        s.label, s.call_idx = "C", i
        samples.append(s)
        print(_fmt_row(s))
        # Append assistant reply so next call sees history (mimics real session)
        messages.append({"role": "assistant", "content": s.text})
        if i < N_CALLS:
            print(f"  ... sleep {INTERVAL_S}s ...")
            time.sleep(INTERVAL_S)
    return samples


def _fmt_row(s: Sample) -> str:
    if s.error:
        return f"  [{s.label}{s.call_idx}] ERROR: {s.error}"
    return (
        f"  [{s.label}{s.call_idx}] total={s.total_ms:6.0f}ms  "
        f"load={s.load_ms:6.0f}ms  "
        f"prompt_eval={s.prompt_eval_ms:6.0f}ms ({s.prompt_n}t)  "
        f"gen={s.eval_ms:6.0f}ms ({s.eval_n}t)"
    )


def summary(all_samples: list[Sample]) -> None:
    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    by_label: dict[str, list[Sample]] = {}
    for s in all_samples:
        by_label.setdefault(s.label, []).append(s)
    print(f"{'cond':4s} | {'avg total':>10s} | {'avg load':>10s} | {'avg prompt_eval':>16s} | {'avg gen':>10s}")
    print("-" * 65)
    for label, ss in by_label.items():
        ok = [s for s in ss if not s.error]
        if not ok:
            print(f"{label:4s} | all failed")
            continue
        avg_total = sum(s.total_ms for s in ok) / len(ok)
        avg_load = sum(s.load_ms for s in ok) / len(ok)
        avg_pe = sum(s.prompt_eval_ms for s in ok) / len(ok)
        avg_gen = sum(s.eval_ms for s in ok) / len(ok)
        print(f"{label:4s} | {avg_total:>8.0f}ms | {avg_load:>8.0f}ms | {avg_pe:>14.0f}ms | {avg_gen:>8.0f}ms")
    print()
    print("Interpretation:")
    print("  - If A.prompt_eval drops sharply after call 1 but B/C stays high")
    print("    → prefix KV cache hit on continuous, evicted on 30s gap.")
    print("  - If A and B prompt_eval are similar → cache survives 30s gap;")
    print("    the bench/real-world gap is something else (network? client?).")
    print("  - If C.prompt_eval is low → /api/chat preserves session context,")
    print("    keep-alive ping not needed; just switch endpoints.")


def main() -> int:
    client = httpx.Client(timeout=TIMEOUT_S)
    try:
        warmup(client)
        a = run_continuous(client)
        b = run_interval_generate(client)
        c = run_interval_chat(client)
        summary(a + b + c)
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
