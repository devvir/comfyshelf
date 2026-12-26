"""Everything that runs in the background while the server does, started, stopped and reported one way.

- Loop: a function called every few seconds on its own thread (the periodic scan, automatic enhancement).
- Process: a Python module run as its own process, so heavy work (models: torch) never loads in the web
  server and can't slow it; started again if it dies, and only while its setting is on.
- anything else with start(), stop() and status() (the ComfyUI monitor).

Each is a file in app/background/, found by name. The server starts them all with it and stops them all when it
ends; /api/workers says how each is doing."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Protocol

log = logging.getLogger("comfyshelf.workers")
ROOT = Path(__file__).resolve().parent.parent


class Worker(Protocol):
    name: str

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def status(self) -> dict: ...


class Loop:
    """fn() every `every` seconds (read each round: a setting may change it), until stopped. An error is
    logged and kept for status(); the loop goes on."""

    def __init__(self, name: str, every: float | Callable[[], float], fn: Callable[[], None]):
        self.name, self._every, self._fn = name, every, fn
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self.rounds, self.last, self.error = 0, None, None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=self.name, daemon=True)
        self._thread.start()

    def wake(self) -> None:
        """The next round now, not when its time comes (there is work: a job was queued). Returns at once."""
        self._wake.set()

    def _run(self) -> None:
        while True:
            self._wake.wait(self._every() if callable(self._every) else self._every)
            self._wake.clear()
            if self._stop.is_set():
                break
            try:
                from . import db
                db.owned(self._fn)()  # a failed round leaves nothing half-written or locked
                self.error = None
            except Exception as e:
                log.exception(self.name)
                self.error = f"{type(e).__name__}: {e}"
            self.rounds, self.last = self.rounds + 1, time.time()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(10)

    def status(self) -> dict:
        return {"name": self.name, "kind": "loop", "alive": bool(self._thread and self._thread.is_alive()),
                "rounds": self.rounds, "last": self.last, "error": self.error}


class Process:
    """`python -m module *args()` while enabled(); started again (after a growing pause) if it ends on its
    own. The child should end when its parent does (see scores.work)."""

    def __init__(self, name: str, module: str, args: Callable[[], list[str]], enabled: Callable[[], bool] = lambda: True, pause: float = 5):
        self.name, self._module, self._args, self._enabled, self._pause = name, module, args, enabled, pause
        self._proc: subprocess.Popen | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._watch: threading.Thread | None = None
        self.restarts, self.error = 0, None

    def start(self) -> None:
        self._stop.clear()
        self._watch = threading.Thread(target=self._run, name=self.name, daemon=True)
        self._watch.start()

    def _run(self) -> None:
        pause = self._pause
        while not self._stop.is_set():
            if not self._enabled():
                self._stop.wait(5)
                continue
            with self._lock:
                if self._stop.is_set():
                    return
                self._proc = subprocess.Popen([sys.executable, "-m", self._module, *self._args()], cwd=ROOT, env=os.environ.copy())
            started = time.time()
            code = self._proc.wait()
            if self._stop.is_set():
                return
            self.error = f"ended with code {code}"
            if code:
                log.warning("%s %s", self.name, self.error)
            self.restarts += 1
            if time.time() - started > 600:
                pause = self._pause
            self._stop.wait(pause)
            pause = min(pause * 2, 300)  # crashing at once: slower and slower

    def stop(self) -> None:
        with self._lock:
            self._stop.set()
            p = self._proc
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
        if self._watch and self._watch is not threading.current_thread():
            self._watch.join(10)

    def restart(self) -> None:
        """Again with the settings of now (its arguments, or whether it runs at all)."""
        self.stop()
        self.start()

    def status(self) -> dict:
        p = self._proc
        return {"name": self.name, "kind": "process", "alive": bool(p and p.poll() is None), "pid": p.pid if p else None,
                "enabled": self._enabled(), "restarts": self.restarts, "error": self.error}


_all: dict[str, Worker] = {}


def register(*ws: Worker) -> None:
    for w in ws:
        _all[w.name] = w


_theirs: dict[str, Worker] = {}  # those extensions run
_started = False


def of_extensions(ws: list[Worker]) -> None:
    """What the extensions run behind, now: those gone are stopped, those new started (when the server's are)."""
    now = {w.name: w for w in ws if w.name not in _all or w.name in _theirs}
    gone = [w for n, w in _theirs.items() if now.get(n) is not w]
    new = [w for n, w in now.items() if _theirs.get(n) is not w]
    for w in gone:
        _all.pop(w.name, None)
        if _started:
            _stop(w)
    _theirs.clear()
    _theirs.update(now)
    for w in new:
        _all[w.name] = w
        if _started:
            w.start()


def get(name: str) -> Worker:
    return _all[name]


def start_all() -> None:
    global _started
    _started = True
    for w in list(_all.values()):
        w.start()


def _stop(w: Worker) -> None:
    try:
        w.stop()
    except Exception:
        log.exception("stopping %s", w.name)


def stop_all() -> None:
    global _started
    _started = False
    for w in reversed(list(_all.values())):
        _stop(w)


def status() -> list[dict]:
    return [w.status() for w in _all.values()]
