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
    quiet = lambda *_: None
    scan = lambda: scanner.scan(settings.scan_dirs, prefs.now().library.scan.skip, log=_log, progress=_progress)
    move = lambda dry=False: mover.move(prefs.sorted_dir(settings), settings.move_dirs, prefs.now().library.scan.min_age,
                                        dry_run=dry, log=_log, progress=_progress)
    if name == "scan":
        return scan()
    if name == "move":
        return move(kw.get("dry_run", False))
    if name == "scan+move":
        return {"scan": scan(), "move": move()}
    if name == "watch":  # new arrivals, filed: every few seconds, saying nothing
        s = scanner.scan(settings.scan_dirs, prefs.now().library.scan.skip, log=quiet, quick=True)
        m = mover.move(prefs.sorted_dir(settings), settings.move_dirs, prefs.now().library.scan.min_age, log=quiet) if s["new"] or s["moved"] else None
        return {"scan": s, "move": m}
    raise ValueError(name)


def after_scan() -> str:
    """The job to run when new images may be there: they are indexed and filed."""
    return "watch"


WATCH_S = 5  # how often new arrivals are looked for


def periodic(settings: Settings):
    """New arrivals indexed and filed every few seconds; the whole library rescanned every N minutes (the setting,
    read as it goes), for what changed outside the app."""
    from .workers import Loop
    last = [0.0]

    def tick():
        every = prefs.now().library.scan.every_minutes
        if every > 0 and time.time() - last[0] >= every * 60:
            last[0] = time.time()
            start("scan+move", settings, auto=True)
        else:
            start("watch", settings, auto=True)

    return Loop("auto-scan", WATCH_S, tick)
