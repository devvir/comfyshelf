"""What a language model has written so far, shown while it writes (prompt.progress: id, tokens, text), whoever runs it:
the engine, which sends its text as it goes (monitor.py), or a server (servers.py)."""
from __future__ import annotations

import logging
import threading
import time

from .. import events

EVERY_S = 0.7   # at most this often for a text
_now: dict[int, tuple[int, int, str]] = {}  # each being written, as far as it is: (its space, tokens, text). The newest 50
_last: dict[int, float] = {}                # when each was last told
_due: set[int] = set()                      # those whose newest words are told in a moment
_whose: dict[str, tuple[int, int] | None] = {}  # job -> the rewrite it writes and its space; None: it writes none
_stopped: set[int] = set()                  # those stopped because they only repeated themselves
_lock = threading.Lock()
REPEATS = "The language model was stopped because it repeated itself without end. Try again, or choose another language model."


def repeats(text: str) -> bool:
    """Whether a text ends in the same few characters over and over: a model that will not come out of it. A line of dashes
    in a script is shorter."""
    tail = text[-1200:]
    return any(len(tail) >= (n := max(240, p * 10)) and tail[-n:-p] == tail[-n + p:] for p in range(1, 121))


def stopped(rid: int) -> bool:
    return rid in _stopped


def tell(rid: int, space: int, text: str, tokens: int) -> None:
    """Its text so far: said now, or once EVERY_S has passed since it was last (the last words are always said, though no more
    come for a while)."""
    now = time.monotonic()
    with _lock:
        _now[rid] = (space, tokens, text)
        for k in list(_now)[:-50]:
            _now.pop(k)
            _last.pop(k, None)
        wait = EVERY_S - (now - _last.get(rid, -EVERY_S))
        if rid in _due:
            return
        if wait > 0:
            _due.add(rid)
            t = threading.Timer(wait, _say, (rid,))
            t.daemon = True
            t.start()
            return
    _say(rid)


def _say(rid: int) -> None:
    with _lock:
        _due.discard(rid)
        got = _now.get(rid)
        _last[rid] = time.monotonic()
    if got:
        events.emit("prompt.progress", got[0], id=rid, tokens=got[1], text=got[2])


def so_far(rid: int, space: int) -> dict:
    """What was written of one until now, for who begins to look."""
    with _lock:
        got = _now.get(rid)
    return {"tokens": got[1], "text": got[2]} if got and got[0] == space else {"tokens": 0, "text": ""}


def engine_wrote(job: str, text: str, tokens: int) -> None:
    """The monitor's: a job's text so far. Said when it is a rewrite's."""
    if job not in _whose:
        from .. import db
        r = db.connect().execute("SELECT id, profile FROM prompt_rewrites WHERE job = ?", (job,)).fetchone()
        _whose[job] = (r["id"], r["profile"]) if r else None
        for k in list(_whose)[:-50]:
            _whose.pop(k)
    whose = _whose[job]
    if whose is None or whose[0] in _stopped:
        return
    tell(*whose, text, tokens)
    if repeats(text):
        logging.getLogger("comfyshelf.writing").warning("a language model repeated itself and was stopped: ...%r", text[-20:])
        _stopped.add(whose[0])
        from .. import context, db, jobqueue
        jobqueue.tell(lambda: jobqueue.cancel(db.connect(), context.comfy_client, [job], wait=False))
