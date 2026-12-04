"""The builder (see Dockerfile): POST /build rebuilds the engine's image from its config (DATA_DIR/engine:
comfyui.txt, packs.txt) and restarts it; GET /status says how that went, with the build's log. One build at a time.
What a successful build used is copied to DATA_DIR/engine/built/: what the engine runs now."""
import json
import os
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(os.environ.get("PORT", "8866"))
CONFIG = Path(os.environ["ENGINE_CONFIG"])
state = {"running": False, "ok": None, "started": None, "finished": None, "step": None}
log: list[str] = []
lock = threading.Lock()


def run(*cmd: str) -> bool:
    p = subprocess.Popen(["docker", "compose", *cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in p.stdout:
        with lock:
            log.append(line.rstrip("\n"))
            del log[:-2000]
    return p.wait() == 0


def build() -> None:
    try:
        state["step"] = "building"
        ok = run("--progress", "plain", "build", "engine")
        if ok:
            state["step"] = "restarting"
            ok = run("up", "-d", "--no-deps", "engine")
        if ok:
            built = CONFIG / "built"
            built.mkdir(exist_ok=True)
            for f in ("comfyui.txt", "packs.txt"):
                shutil.copyfile(CONFIG / f, built / f)
        state["ok"] = ok
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)
        (CONFIG / "build.log").write_text("\n".join(log) + "\n")


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split("?")[0] != "/status":
            return self._json(404, {"error": "not found"})
        with lock:
            return self._json(200, {**state, "log": log[-300:]})

    def do_POST(self):
        if self.path != "/build":
            return self._json(404, {"error": "not found"})
        with lock:
            if state["running"]:
                return self._json(409, {"error": "a build is running"})
            log.clear()
            state.update(running=True, ok=None, started=time.time(), finished=None, step="starting")
        threading.Thread(target=build, daemon=True).start()
        return self._json(202, {"started": True})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
