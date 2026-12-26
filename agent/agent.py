"""ComfyShelf's helper on the computer itself, for Docker Desktop (macOS, Windows), where the builder's container
cannot reach the computer: it runs ./shelf here for the builder (remote access, Tailscale, the cards, HADM, the
importer), as the builder does on Linux by stepping out of its container (builder/builder.py, on_host).

./shelf starts it on Docker Desktop and stops it with ComfyShelf. It answers on this computer only (127.0.0.1;
Docker Desktop's containers reach it as host.docker.internal), only the builder (ComfyShelf's key, SHELF_TOKEN in
.env), and runs only the commands of ./shelf the builder runs. Python's standard library only (macOS's own Python
3.9 and later)."""
from __future__ import annotations

import hmac
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the ComfyShelf folder
ALLOWED = {"remote", "tailscale", "cards", "hadm", "import", "engine", "folder", "output", "update", "extensions"}  # what the builder asks of ./shelf (builder.py); engine: on a Mac, where it is a program
EXIT = "\x00exit "  # the last line of an answer: how ./shelf ended
_running = [0]  # commands running now
_lock = threading.Lock()


def env_value(key: str) -> str:
    try:
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


PORT = int(os.environ.get("AGENT_PORT") or env_value("AGENT_PORT") or 8867)
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", f"host.docker.internal:{PORT}"}


class Handler(BaseHTTPRequestHandler):
    def _refused(self) -> str | None:
        """Why the request is not the builder's, or None: from a web page, to another name, or without the key."""
        site = self.headers.get("sec-fetch-site")
        if self.headers.get("origin") or (site is not None and site != "none") or (self.headers.get("host") or "") not in HOSTS:
            return "Only ComfyShelf's builder talks to this helper."
        token = env_value("SHELF_TOKEN")
        if not token or not hmac.compare_digest(self.headers.get("x-shelf-token") or "", token):
            return "Only ComfyShelf's builder talks to this helper."
        return None

    def do_GET(self):
        if self._refused():
            return self._answer(403, b"refused\n")
        self._answer(200, b"ok\n")

    def do_POST(self):
        why = self._refused()
        if why:
            return self._answer(403, why.encode() + b"\n")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
            args = [str(a) for a in body.get("args") or []]
            extra = {str(k): str(v) for k, v in (body.get("env") or {}).items() if str(k).isupper()}
        except (ValueError, AttributeError):
            return self._answer(400, b"A list of arguments for ./shelf, as JSON.\n")
        if not args or args[0] not in ALLOWED:
            return self._answer(400, f"Only these are run here: ./shelf {', '.join(sorted(ALLOWED))}.\n".encode())
        self.send_response(200)
        self.send_header("content-type", "text/plain; charset=utf-8")
        self.end_headers()
        p = subprocess.Popen(["sh", "./shelf", *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={**os.environ, **extra}, bufsize=0)
        assert p.stdout
        there = True
        with _lock:
            _running[0] += 1
        try:
            for chunk in iter(lambda: p.stdout.read(4096), b""):
                try:
                    if there:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except OSError:  # the builder went away (an update replaced it): ./shelf finishes anyway, so its words are still read
                    there = False
            code = p.wait()
        finally:
            with _lock:
                _running[0] -= 1
        try:
            if there:
                self.wfile.write(f"\n{EXIT}{code}\n".encode())
        except OSError:
            pass

    def _answer(self, code: int, text: bytes) -> None:
        self.send_response(code)
        self.send_header("content-type", "text/plain; charset=utf-8")
        self.send_header("content-length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def log_message(self, *a):
        pass


def outdated(was: float) -> bool:
    """Whether this file changed since the helper started (an update), with no command running that it would cut off."""
    try:
        return Path(__file__).stat().st_mtime != was and _running[0] == 0
    except OSError:
        return False


def renew() -> None:
    """The helper started again from its new version after an update, as the same process (its pid is ./shelf's)."""
    was = Path(__file__).stat().st_mtime
    while True:
        time.sleep(5)
        if outdated(was):
            os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]])


def main() -> None:
    threading.Thread(target=renew, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
