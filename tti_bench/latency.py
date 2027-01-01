"""Latency breakdown: where does the time go?

Per-call network phases (DNS, connect, TLS, time to first byte, total) are measured with curl -w, and the
lifecycle is split into API acknowledgement, create-to-ready, first command and delete. The credential is
passed to curl through its stdin config (curl -K -), so it never appears in the process list.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid

from .bench import Bench
from .config import Config, load_config
from .stats import compute_stats
from .target import dig

WRITE_OUT = "%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{http_code}"


def curl_once(cfg: Config, method: str, path: str, body: str | None = None) -> dict[str, float]:
    url = cfg.base_url + cfg.api_prefix + path
    lines = [f'url = "{url}"', f'request = "{method}"', f'header = "Authorization: Bearer {cfg.api_key}"', 'silent', 'output = "/dev/null"', f'write-out = "{WRITE_OUT}"']
    if cfg.region:
        lines.append(f'header = "{cfg.region_header}: {cfg.region}"')
    if body is not None:
        lines += ['header = "Content-Type: application/json"', "data = " + json.dumps(body)]
    out = subprocess.run(["curl", "-K", "-"], input="\n".join(lines), capture_output=True, text=True, timeout=120).stdout.split()
    dns, conn, tls, ttfb, total = (float(x) for x in out[:5])
    return {"dns_ms": dns * 1000, "connect_ms": (conn - dns) * 1000, "tls_ms": max(0.0, tls - conn) * 1000, "server_ms": (ttfb - max(tls, conn)) * 1000, "total_ms": total * 1000, "http": float(out[5])}


def keepalive_series(cfg: Config, n: int = 10) -> dict[str, dict]:
    rows = [curl_once(cfg, "GET", cfg.endpoints["sandboxes"] + "?limit=1") for _ in range(n)]
    return {k: compute_stats([r[k] for r in rows]) for k in ("dns_ms", "connect_ms", "tls_ms", "server_ms", "total_ms")}


def lifecycle(cfg: Config, bench: Bench, label: str) -> dict[str, float | None]:
    t = bench.t
    t0 = time.perf_counter()
    status, data = t.create(f"{cfg.name_prefix}-{bench.tag}-{label}-{uuid.uuid4().hex[:4]}")
    t_ack = time.perf_counter()
    rid = dig(data, cfg.id_path) if status < 400 else None
    bench.track(rid)
    if not rid:
        return {"api_ack_ms": round((t_ack - t0) * 1000, 1), "error": status}
    t.wait_ready(rid, time.time() + cfg.create_timeout_s, poll=0.1)
    t_ready = time.perf_counter()
    t.exec(rid, cfg.first_command)
    t_exec = time.perf_counter()
    t.delete(rid)
    t_del = time.perf_counter()
    return {"api_ack_ms": round((t_ack - t0) * 1000, 1), "ack_to_ready_ms": round((t_ready - t_ack) * 1000, 1), "first_command_ms": round((t_exec - t_ready) * 1000, 1), "delete_ms": round((t_del - t_exec) * 1000, 1)}


def main() -> int:
    cfg = load_config()
    bench = Bench(cfg)
    try:
        report = {"keepalive_get": keepalive_series(cfg), "lifecycle": [lifecycle(cfg, bench, f"l{i}") for i in range(3)]}
    finally:
        bench.cleanup()
    os.makedirs(cfg.results_dir, exist_ok=True)
    with open(os.path.join(cfg.results_dir, "latency.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report["lifecycle"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
