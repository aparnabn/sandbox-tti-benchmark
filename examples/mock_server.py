"""A synthetic sandbox API (standard library only) for trying the benchmark locally.

  python examples/mock_server.py 8099      # then set TARGET_BASE_URL=http://127.0.0.1:8099 and any TARGET_API_KEY
Sandboxes become ACTIVE a fraction of a second after creation. Nothing real is simulated beyond timing.
"""
import json
import random
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE: dict[str, float] = {}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length) or b"{}") if length else {}

    def do_POST(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        if parts == ["sandboxes"]:
            rid = "mock-" + uuid.uuid4().hex[:8]
            with LOCK:
                STATE[rid] = time.time() + random.uniform(0.15, 0.45)
            return self._send(202, {"details": {"id": rid, "status": "PROVISIONING"}})
        if len(parts) == 3 and parts[2] == "exec" and parts[1] in STATE:
            return self._send(200, {"details": {"stdout": "v20.0.0\n", "exit_code": 0}})
        self._send(404, {"error": "not found"})

    def do_GET(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        if parts == ["sandboxes"]:
            return self._send(200, {"details": {"sandboxes": [], "total": 0}})
        if len(parts) == 2 and parts[1] in STATE:
            ready = time.time() >= STATE[parts[1]]
            return self._send(200, {"details": {"id": parts[1], "status": "ACTIVE" if ready else "PROVISIONING"}})
        self._send(404, {"error": "not found"})

    def do_DELETE(self):
        parts = self.path.strip("/").split("/")
        with LOCK:
            STATE.pop(parts[-1], None)
        self._send(202, {"details": {"deleted": True}})


def serve(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8099)
    print("mock sandbox API on 127.0.0.1; Ctrl-C to stop")
    while True:
        time.sleep(3600)
