"""Run scan / move one at a time in a background thread, with a log the web page can poll."""
from __future__ import annotations

import threading
import time
import traceback
from collections import deque

from . import mover, scanner
from .config import Settings

_lock = threading.Lock()
state = {"name": None, "running": False, "started": None, "finished": None, "done": 0, "total": 0, "result": None, "error": None}
log_lines: deque[str] = deque(maxlen=400)


def _log(msg: str) -> None:
    for line in str(msg).splitlines():
        log_lines.append(time.strftime("%H:%M:%S ") + line)


def _progress(done: int, total: int) -> None:
    state["done"], state["total"] = done, total


def start(name: str, settings: Settings, **kw) -> bool:
    """Start a job; False if one is already running."""
    if not _lock.acquire(blocking=False):
        return False
    state.update(name=name, running=True, started=time.time(), finished=None, done=0, total=0, result=None, error=None)

    def run():
        try:
            state["result"] = run_now(name, settings, **kw)
        except Exception as e:
            state["error"] = repr(e)
            _log(traceback.format_exc())
        finally:
            state.update(running=False, finished=time.time())
            _lock.release()

    threading.Thread(target=run, daemon=True, name=f"job-{name}").start()
    return True


def run_now(name: str, settings: Settings, **kw):
    if name == "scan":
        return scanner.scan(settings.scan_dirs, settings.exclude_names, log=_log, progress=_progress)
    if name == "move":
        res = mover.move(settings.sorted_dir, settings.scan_dirs, settings.min_age_seconds,
                         dry_run=kw.get("dry_run", False), log=_log, progress=_progress)
        return res
    if name == "scan+move":
        a = scanner.scan(settings.scan_dirs, settings.exclude_names, log=_log, progress=_progress)
        b = mover.move(settings.sorted_dir, settings.scan_dirs, settings.min_age_seconds, log=_log, progress=_progress)
        return {"scan": a, "move": b}
    raise ValueError(name)


def auto_loop(settings: Settings) -> None:
    """Periodic scan (and move, if AUTO_MOVE) while the web server runs."""
    if settings.auto_scan_minutes <= 0:
        return

    def loop():
        while True:
            start("scan+move" if settings.auto_move else "scan", settings)
            time.sleep(settings.auto_scan_minutes * 60)

    threading.Thread(target=loop, daemon=True, name="auto-scan").start()
