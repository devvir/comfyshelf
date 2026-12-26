"""Run scan / move one at a time in a background thread, with a log the web page reads when told (scan.changed)."""
from __future__ import annotations

import threading
import time
import traceback
from collections import deque

from pathlib import Path

from . import artifacts, db, events, mover, prefs, scanner
from .config import Settings
from .states import IMG

_lock = threading.Lock()
state = {"name": None, "auto": False, "running": False, "started": None, "finished": None, "done": 0, "total": 0, "result": None, "error": None}
log_lines: deque[str] = deque(maxlen=400)
_changed = events.throttled("scan.changed")  # the pages that show the scan read it again: twice a second at most


def _log(msg: str) -> None:
    for line in str(msg).splitlines():
        log_lines.append(time.strftime("%H:%M:%S ") + line)
    _changed()


def _progress(done: int, total: int) -> None:
    state["done"], state["total"] = done, total
    _changed()


def start(name: str, settings: Settings, auto: bool = False, **kw) -> bool:
    """Start a job; False if one is already running (one you start waits a moment for the app's own quick ones).
    auto: started by the app itself (periodic, or after tasks)."""
    if not _lock.acquire(blocking=not auto, timeout=3 if not auto else -1):
        return False
    # the watch (every second, nearly always finding nothing) says so only when something arrived: the state is
    # what the page reads of the last job, and a job you started must not lose its result to an idle look
    silent = auto and name == "watch"
    began = time.time()
    if not silent:
        state.update(name=name, auto=auto, running=True, started=began, finished=None, done=0, total=0, result=None, error=None)
        _changed()

    def run():
        try:
            result = run_now(name, settings, **kw)
            if not silent:
                state["result"] = result
            elif result["scan"]["new"] or result["scan"]["moved"] or result["move"]:
                state.update(name=name, auto=auto, started=began, done=0, total=0, result=result, error=None)
        except Exception as e:
            state.update(name=name, auto=auto, started=began, result=None, error=repr(e))
            _log(traceback.format_exc())
        finally:
            if not silent or state["started"] == began:
                state.update(running=False, finished=time.time())
                _changed()
            _lock.release()

    threading.Thread(target=run, daemon=True, name=f"job-{name}").start()
    return True


_work = threading.Lock()  # one job at a time, however it was started: two scans at once would index a file twice


def run_now(name: str, settings: Settings, **kw):
    with _work:
        return _run(name, settings, **kw)


def _run(name: str, settings: Settings, **kw):
    quiet = lambda *_: None
    scan = lambda: scanner.scan(scan_roots(settings), prefs.now().library.scan.skip, log=_log, progress=_progress,
                                staging_root=settings.staging_root)
    move = lambda dry=False: mover.move(prefs.sorted_dir(settings), move_roots(settings), prefs.now().library.scan.min_age,
                                        dry_run=dry, log=_log, progress=_progress) if settings.output_ready() else _waiting()
    if name == "scan":
        return scan()
    if name == "move":
        return move(kw.get("dry_run", False))
    if name == "scan+move":
        return {"scan": scan(), "move": move()}
    if name == "watch":  # the staging folder, every second, saying nothing: what arrived is indexed and filed
        s = scanner.scan([settings.staging_dir], [], log=quiet, quick=True, staging_root=settings.staging_root)
        _output_state(settings)
        if not settings.output_ready():  # the output folder's drive is away: new files wait in the staging folder
            if s.get("new"):
                events.emit("output.changed", None)
            return {"scan": s, "move": None}
        # filed: what waits in the staging folder, found by its place (never by going through the library)
        at = str(settings.staging_dir).rstrip("/") + "/"
        staged = [r[0] for r in db.connect().execute(f"SELECT id FROM images WHERE path >= ? AND path < ? AND missing = {IMG.PRESENT}", (at, at + "\uffff"))]  # a picture added by hand too: it has no workflow
        m = mover.move(prefs.sorted_dir(settings), move_roots(settings), prefs.now().library.scan.min_age, log=quiet, ids=staged) if staged else None
        kept = artifacts.file_staged(db.connect(), settings)  # pictures jobs kept along the way: beside their image, not in the gallery
        if kept:
            events.emit("artifact.kept", None, jobs=kept)
        return {"scan": s, "move": m}
    raise ValueError(name)


def scan_roots(settings: Settings) -> list[Path]:
    """What a full scan walks: the scanned folders, and the staging folder where it is not in the output folder.
    The output folder is left out while its drive is away, so its files are not taken for deleted."""
    roots = list(settings.scan_dirs) if settings.output_ready() else list(settings.scan_dirs[1:])
    if not any(settings.staging_dir.is_relative_to(r) for r in roots):
        roots.append(settings.staging_dir)
    return roots


def move_roots(settings: Settings) -> list[Path]:
    """What the mover sorts: the folders it may change, and the staging folder where it is not among them."""
    roots = list(settings.move_dirs)
    if not any(settings.staging_dir.is_relative_to(r) for r in roots):
        roots.append(settings.staging_dir)
    return roots


def _waiting() -> dict:
    _log("move: the output folder cannot be reached, so new files wait in the staging folder")
    return {"moved": 0, "planned": 0, "failed": 0, "waiting": True}


_output_was: list[bool | None] = [None]


def _output_state(settings: Settings) -> None:
    """Says when the output folder's drive comes or goes (the status bar shows it)."""
    now = settings.output_ready()
    if _output_was[0] is not None and now != _output_was[0]:
        events.emit("output.changed", None, reachable=now)
    _output_was[0] = now


def after_scan() -> str:
    """The job to run when new images may be there: they are indexed and filed."""
    return "watch"


WATCH_S = 1  # how often the staging folder is looked at (one small folder: cheap)


def periodic(settings: Settings):
    """The staging folder watched every second; the whole library rescanned every N minutes (the setting,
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
