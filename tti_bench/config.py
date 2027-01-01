from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .redact import REDACT

def load_dotenv(path: str = ".env") -> None:
    """Tiny .env loader (no third-party dependency). Existing environment variables win."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


DEFAULT_ENDPOINTS = {"sandboxes": "/sandboxes", "sandbox": "/sandboxes/{id}", "exec": "/sandboxes/{id}/exec"}


@dataclass
class Config:
    base_url: str
    api_key: str
    api_prefix: str = ""
    region: str = ""
    region_header: str = "x-region"
    flavor: str = ""
    template: str = ""
    first_command: str = "node -v"
    name_prefix: str = "qa-bench"
    ttl_seconds: int = 600
    create_timeout_s: float = 120.0
    command_timeout_s: float = 30.0
    cleanup_timeout_s: float = 15.0
    trim_percent: float = 0.0
    id_path: str = "details.id"
    state_path: str = "details.status"
    ready_states: tuple[str, ...] = ("ACTIVE", "RUNNING", "READY")
    endpoints: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_ENDPOINTS))
    results_dir: str = "results"


def load_config() -> Config:
    load_dotenv()
    base = os.environ.get("TARGET_BASE_URL", "").strip()
    key = os.environ.get("TARGET_API_KEY", "").strip()
    if not base or not key:
        raise SystemExit("TARGET_BASE_URL and TARGET_API_KEY are required (see .env.example)")
    REDACT.add_secret(key)
    REDACT.add_url(base)
    eps = dict(DEFAULT_ENDPOINTS)
    eps.update(json.loads(os.environ.get("TARGET_ENDPOINTS_JSON", "{}")))
    return Config(
        base_url=base.rstrip("/"),
        api_key=key,
        api_prefix=os.environ.get("TARGET_API_PREFIX", ""),
        region=os.environ.get("TARGET_REGION", ""),
        region_header=os.environ.get("TARGET_REGION_HEADER", "x-region"),
        flavor=os.environ.get("BENCH_FLAVOR", ""),
        template=os.environ.get("BENCH_TEMPLATE", ""),
        first_command=os.environ.get("BENCH_FIRST_COMMAND", "node -v"),
        name_prefix=os.environ.get("BENCH_NAME_PREFIX", "qa-bench"),
        ttl_seconds=int(os.environ.get("BENCH_TTL_SECONDS", "600")),
        trim_percent=float(os.environ.get("BENCH_TRIM_PERCENT", "0")),
        id_path=os.environ.get("TARGET_ID_PATH", "details.id"),
        state_path=os.environ.get("TARGET_STATE_PATH", "details.status"),
        endpoints=eps,
    )
