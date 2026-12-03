"""Run scan / move one at a time in a background thread, with a log the web page can poll."""
from __future__ import annotations

import threading
import time
import traceback
from collections import deque

from . import mover, prefs, scanner
from .config import Settings

_lock = threading.Lock()
state = {"name": None, "auto": False, "running": False, "started": None, "finished": None, "done": 0, "total": 0, "result": None, "error": None}
log_lines: deque[str] = deque(maxlen=400)


def _log(msg: str) -> None:
    for line in str(msg).splitlines():
        log_lines.append(time.strftime("%H:%M:%S ") + line)


def _progress(done: int, total: int) -> None:
    state["done"], state["total"] = done, total


def start(name: str, settings: Settings, auto: bool = False, **kw) -> bool:
    """Start a job; False if one is already running. auto: started by the app itself (periodic, or after tasks)."""
    if not _lock.acquire(blocking=False):
        return False
    state.update(name=name, auto=auto, running=True, started=time.time(), finished=None, done=0, total=0, result=None, error=None)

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
    scan = lambda: scanner.scan(settings.scan_dirs, prefs.get("exclude_dirs"), log=_log, progress=_progress)
    move = lambda dry=False: mover.move(prefs.sorted_dir(settings), settings.scan_dirs, prefs.get("min_age_seconds"),
                                        dry_run=dry, log=_log, progress=_progress)
    if name == "scan":
        return scan()
    if name == "move":
        return move(kw.get("dry_run", False))
    if name == "scan+move":
        return {"scan": scan(), "move": move()}
    raise ValueError(name)


def after_scan() -> str:
    """The job to run when new images may be there: a scan, and a move when that's on."""
    return "scan+move" if prefs.get("auto_move") else "scan"


def auto_loop(settings: Settings) -> None:
    """Scan every N minutes (the setting, read as it goes) while the web server runs."""
    def loop():
        last = 0.0
        while True:
            every = prefs.get("auto_scan_minutes")
            if every > 0 and time.time() - last >= every * 60:
                last = time.time()
                start(after_scan(), settings, auto=True)
            time.sleep(5)

    threading.Thread(target=loop, daemon=True, name="auto-scan").start()
