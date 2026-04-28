"""Compare candidate translation models on latency + quality.

Run:  python -m tests.bench_models

Each model gets one warmup call (cold load into VRAM, not timed),
then 4 timed translations covering the 4 target scenarios.
Output: a table per model + side-by-side comparison at the end.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass

from zhtype.translator import Translator


MODELS = [
    "qwen3:14b",     # current baseline
    "qwen2.5:7b",    # no reasoning, mid-size
    "qwen3:4b",      # smaller Qwen3 (still has reasoning)
    "qwen2.5:3b",    # small, fast
    "qwen3:1.7b",    # tiny
]

SCENARIOS = [
    ("code",  "这个函数处理用户输入并返回过滤后的结果。"),
    ("email", "你好，关于昨天的会议我有几个问题想跟你确认一下。"),
    ("chat",  "今天太累了明天再说吧。"),
    ("doc",   "本系统采用本地大语言模型实现中英文互译，无需网络连接。"),
]

HOST = "http://localhost:11434"
TIMEOUT_S = 60.0  # generous — first cold load can be slow


@dataclass
class Run:
    scenario: str
    chinese: str
    english: str
    latency_ms: float
    ok: bool
    error: str = ""


def bench_model(model: str) -> list[Run]:
    print(f"\n=== {model} ===")
    t = Translator(host=HOST, model=model, timeout_seconds=TIMEOUT_S)
    try:
        # Warmup (untimed) — loads model into VRAM if not already
        print("  warmup...", end=" ", flush=True)
        warm_start = time.perf_counter()
        w = t.translate("你好。")
        warm_ms = (time.perf_counter() - warm_start) * 1000
        if not w.ok:
            print(f"FAILED: {w.error}")
            return [Run(s, c, "", 0, False, w.error) for s, c in SCENARIOS]
        print(f"{warm_ms:.0f}ms ({w.text!r})")

        runs: list[Run] = []
        for scenario, chinese in SCENARIOS:
            r = t.translate(chinese)
            print(f"  [{scenario:5s}] {r.latency_ms:6.0f}ms  {r.text!r}")
            runs.append(Run(scenario, chinese, r.text, r.latency_ms, r.ok, r.error or ""))
        return runs
    finally:
        t.close()


def main() -> int:
    all_results: dict[str, list[Run]] = {}
    for m in MODELS:
        try:
            all_results[m] = bench_model(m)
        except Exception as e:
            print(f"  EXCEPTION: {e}")
            all_results[m] = [Run(s, c, "", 0, False, str(e)) for s, c in SCENARIOS]

    # Summary
    print("\n\n========== SUMMARY (latency in ms, warm) ==========\n")
    header = f"{'model':16s} | " + " | ".join(f"{s:>7s}" for s, _ in SCENARIOS) + " | avg"
    print(header)
    print("-" * len(header))
    for m, runs in all_results.items():
        ok_runs = [r for r in runs if r.ok]
        if not ok_runs:
            row = f"{m:16s} | " + " | ".join(f"{'FAIL':>7s}" for _ in SCENARIOS) + " |  --"
        else:
            avg = sum(r.latency_ms for r in ok_runs) / len(ok_runs)
            row = f"{m:16s} | " + " | ".join(f"{r.latency_ms:>7.0f}" for r in runs) + f" | {avg:>4.0f}"
        print(row)

    print("\n========== TRANSLATIONS (compare quality) ==========\n")
    for scenario, chinese in SCENARIOS:
        print(f"\n[{scenario}] {chinese}")
        for m, runs in all_results.items():
            r = next((x for x in runs if x.scenario == scenario), None)
            if r and r.ok:
                print(f"  {m:16s} → {r.english}")
            else:
                err = r.error if r else "no run"
                print(f"  {m:16s} → ERROR: {err}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
