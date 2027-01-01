"""Burst and sequential time-to-interactive (TTI) benchmark.

TTI = start timer -> create the sandbox and wait until ready -> run the first command -> stop timer.
Cleanup is outside the timed region. Burst runs launch N creations concurrently with no stagger.
Burst sizes escalate (10, 25, 100) and only continue while the previous burst had 100% success.
"""
from __future__ import annotations

import atexit
import json
import os
import signal
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from .config import Config
from .redact import redact
from .stats import composite_score, compute_stats
from .target import Target, dig


class Bench:
    def __init__(self, cfg: Config) -> None:
        self.cfg, self.t = cfg, Target(cfg)
        self.tag = uuid.uuid4().hex[:6]
        self.owned: set[str] = set()  # ids created by this run: the only things cleanup may delete
        self._lock = threading.Lock()
        self._cleaned = False
        atexit.register(self.cleanup)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: (self.cleanup(), sys.exit(130)))

    def track(self, rid: str | None) -> None:
        if rid:
            with self._lock:
                self.owned.add(rid)

    def one(self, idx: int) -> dict[str, Any]:
        cfg, t = self.cfg, self.t
        rec: dict[str, Any] = {"i": idx, "tti_ms": None, "create_ready_ms": None, "exec_ms": None, "error": None}
        name = f"{cfg.name_prefix}-{self.tag}-{idx}"
        t0 = time.perf_counter()
        status, data = t.create(name)
        rid = dig(data, cfg.id_path) if status < 400 else None
        self.track(rid)
        if not rid:
            rec["error"] = f"create_http_{status}"
            return rec
        state = t.wait_ready(rid, time.time() + cfg.create_timeout_s)
        t1 = time.perf_counter()
        rec["create_ready_ms"] = round((t1 - t0) * 1000, 1)
        if state.upper() not in cfg.ready_states:
            rec["error"] = f"not_ready_{state[:20]}"
            return rec
        code, out = t.exec(rid, cfg.first_command)
        t2 = time.perf_counter()
        rec["exec_ms"] = round((t2 - t1) * 1000, 1)
        if code >= 400 or code < 0:
            rec["error"] = f"exec_http_{code}"
            return rec
        rec["tti_ms"] = round((t2 - t0) * 1000, 1)
        return rec

    def summarize(self, label: str, mode: str, n: int, recs: list[dict[str, Any]], wall_ms: float) -> dict[str, Any]:
        ok = [r["tti_ms"] for r in recs if r["tti_ms"] is not None]
        stats = compute_stats(ok, self.cfg.trim_percent)
        rate = len(ok) / len(recs) if recs else 0.0
        errors: dict[str, int] = {}
        for r in recs:
            if r["error"]:
                errors[r["error"]] = errors.get(r["error"], 0) + 1
        return {"label": label, "mode": mode, "concurrency": n, "success_rate": round(rate, 3), "stats_ms": stats, "wall_ms": round(wall_ms, 1), "errors": errors, "composite": composite_score(stats, rate), "iterations": recs}

    def sequential(self, n: int, label: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        recs = []
        for i in range(n):
            recs.append(self.one(i))
            print(f"  {label} i={i} tti_ms={recs[-1]['tti_ms']} err={recs[-1]['error']}", flush=True)
        return self.summarize(label, "sequential", 1, recs, (time.perf_counter() - t0) * 1000)

    def burst(self, n: int, label: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        recs: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=n) as pool:
            for fut in as_completed([pool.submit(self.one, i) for i in range(n)]):
                rec = fut.result()
                recs.append(rec)
                print(f"  {label} i={rec['i']} tti_ms={rec['tti_ms']} err={rec['error']}", flush=True)
        recs.sort(key=lambda r: r["i"])
        return self.summarize(label, "concurrent", n, recs, (time.perf_counter() - t0) * 1000)

    def cleanup(self) -> dict[str, int]:
        if self._cleaned:
            return {}
        self._cleaned = True
        removed = sum(1 for rid in list(self.owned) if self.t.delete(rid) in (200, 202, 204, 404))
        print(f"cleanup: {removed}/{len(self.owned)} own sandboxes removed", flush=True)
        return {"owned": len(self.owned), "removed": removed}


def run(cfg: Config, sequential: int, bursts: list[int]) -> dict[str, Any]:
    bench = Bench(cfg)
    runs: list[dict[str, Any]] = []
    try:
        if sequential:
            runs.append(bench.sequential(sequential, "sequential"))
        for n in bursts:
            result = bench.burst(n, f"burst-{n}")
            runs.append(result)
            if result["success_rate"] < 1.0:
                print(f"burst-{n} below 100% success: not escalating further", flush=True)
                break
    finally:
        cleanup = bench.cleanup()
    report = {"note": "latencies in milliseconds; each run states its own concurrency", "runs": [{k: v for k, v in r.items() if k != "iterations"} for r in runs], "cleanup": cleanup}
    os.makedirs(cfg.results_dir, exist_ok=True)
    with open(os.path.join(cfg.results_dir, "tti.json"), "w", encoding="utf-8") as handle:
        json.dump({**report, "raw": runs}, handle, indent=2)
    return report


def main() -> int:
    import argparse

    from .config import load_config

    parser = argparse.ArgumentParser()
    parser.add_argument("--sequential", type=int, default=5)
    parser.add_argument("--bursts", type=int, nargs="*", default=[10, 25, 100])
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if args.plan:
        print(f"sequential x{args.sequential}, then bursts {args.bursts} (each only if the previous burst had 100% success)")
        print("timed region: create + wait ready + first command. Cleanup is untimed and deletes only ids created by this run.")
        return 0
    report = run(load_config(), args.sequential, args.bursts)
    for r in report["runs"]:
        print(redact(f"{r['label']}: success={r['success_rate']} median={r['stats_ms'].get('median')}ms p95={r['stats_ms'].get('p95')}ms composite={r['composite']}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
