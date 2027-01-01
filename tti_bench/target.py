"""Thin HTTP layer for the benchmark (standard library only)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from .config import Config


def dig(obj: Any, path: str) -> Any:
    for part in path.split("."):
        obj = obj.get(part) if isinstance(obj, dict) else None
    return obj


class Target:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def call(self, method: str, path: str, body: Any = None, timeout: float = 60) -> tuple[int, Any]:
        cfg = self.cfg
        headers = {"Authorization": "Bearer " + cfg.api_key, "Accept": "application/json"}
        if cfg.region:
            headers[cfg.region_header] = cfg.region
        data = json.dumps(body).encode() if body is not None else None
        if data:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(cfg.base_url + cfg.api_prefix + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode(errors="replace")
                return resp.status, json.loads(text) if text else {}
        except urllib.error.HTTPError as exc:
            text = exc.read().decode(errors="replace")
            try:
                return exc.code, json.loads(text)
            except ValueError:
                return exc.code, {"raw": text[:200]}
        except Exception as exc:
            return -1, {"error": type(exc).__name__}

    def create(self, name: str) -> tuple[int, Any]:
        body: dict[str, Any] = {"name": name, "ttl_seconds": self.cfg.ttl_seconds}
        if self.cfg.flavor:
            body["flavor"] = self.cfg.flavor
        if self.cfg.template:
            body["template"] = self.cfg.template
        return self.call("POST", self.cfg.endpoints["sandboxes"], body, timeout=self.cfg.create_timeout_s)

    def state(self, rid: str) -> str:
        _s, data = self.call("GET", self.cfg.endpoints["sandbox"].format(id=rid))
        return str(dig(data, self.cfg.state_path) or "")

    def wait_ready(self, rid: str, deadline: float, poll: float = 0.25) -> str:
        state = ""
        while time.time() < deadline:
            state = self.state(rid)
            if state.upper() in self.cfg.ready_states:
                return state
            time.sleep(poll)
        return state or "TIMEOUT"

    def exec(self, rid: str, cmd: str) -> tuple[int, Any]:
        return self.call("POST", self.cfg.endpoints["exec"].format(id=rid), {"cmd": cmd, "timeout_seconds": int(self.cfg.command_timeout_s)}, timeout=self.cfg.command_timeout_s + 10)

    def delete(self, rid: str) -> int:
        return self.call("DELETE", self.cfg.endpoints["sandbox"].format(id=rid), timeout=self.cfg.cleanup_timeout_s)[0]
