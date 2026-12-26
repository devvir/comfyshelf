"""What a language model has written so far, shown while it writes (prompt.progress: id, tokens, text), whoever runs it:
the engine, which sends its text as it goes (monitor.py), or a server (servers.py)."""
from __future__ import annotations

import threading
import time

from .. import events

EVERY_S = 0.7   # at most this often for a text
_last: dict[int, float] = {}
_whose: dict[str, tuple[int, int] | None] = {}  # job -> the rewrite it writes and its space; None: it writes none
_lock = threading.Lock()


def tell(rid: int, space: int, text: str, tokens: int) -> None:
    now = time.monotonic()
    with _lock:
        if now - _last.get(rid, 0) < EVERY_S:
            return
        _last[rid] = now
        for k in list(_last)[:-50]:
            _last.pop(k)
    events.emit("prompt.progress", space, id=rid, tokens=tokens, text=text)


def engine_wrote(job: str, text: str, tokens: int) -> None:
    """The monitor's: a job's text so far. Said when it is a rewrite's."""
    if job not in _whose:
        from .. import db
        r = db.connect().execute("SELECT id, profile FROM prompt_rewrites WHERE job = ?", (job,)).fetchone()
        _whose[job] = (r["id"], r["profile"]) if r else None
        for k in list(_whose)[:-50]:
            _whose.pop(k)
    if whose := _whose[job]:
        tell(*whose, text, tokens)
