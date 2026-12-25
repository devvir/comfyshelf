"""Notifications on people's devices: a phone, a laptop, with ComfyShelf closed (Web Push).

A device that turns notifications on (Settings > App and notifications) gives the server an address at its browser's
push service (Google's for Chrome, Apple's for Safari, Mozilla's for Firefox). The server sends each notification
there, encrypted for that device alone, signed with this install's key (VAPID: generated once, kept in the data
folder); the push service delivers it. Root can turn push off for everyone (prefs: notify.push.on).

What sends one is an event (EVENTS); each user picks theirs. Who hears of a job is who is in its space: the owner of
a personal space, the users given a shared space and root. A download is told to whoever started it; the engine
stopping, to everyone who wants to know. Sending happens on a thread of its own: a slow push service never holds up
the queue."""
from __future__ import annotations

import base64
import json
import logging
import queue as _queue
import re
import sqlite3
import threading
import time
from urllib.parse import urlsplit
from dataclasses import dataclass
from pathlib import Path

from . import db
from .states import JOB
from .words import plural

log = logging.getLogger("comfyshelf.notify")

TABLE = """CREATE TABLE IF NOT EXISTS push_devices (   -- devices that turned notifications on (notify.py)
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  user     INTEGER NOT NULL,
  endpoint TEXT NOT NULL UNIQUE,   -- the device's address at its push service
  p256dh   TEXT NOT NULL,          -- its key: what is sent is encrypted for it
  auth     TEXT NOT NULL,
  name     TEXT,                   -- what the device said it is (browser, system)
  site     TEXT,                   -- the address it turned them on at: who sends, in the signature
  at       REAL,
  last_ok  REAL                    -- the last notification delivered
);
CREATE TABLE IF NOT EXISTS notify_events (   -- the events a user changed from their default (notify.py)
  user  INTEGER NOT NULL,
  event TEXT NOT NULL,
  on_   INTEGER NOT NULL,
  PRIMARY KEY (user, event)
);
"""
SITE = re.compile(r"^(localhost|[\w-]+(\.[\w-]+)+)$")  # a host name push services accept as the sender's address


@dataclass(frozen=True)
class Event:
    label: str
    default: bool


EVENTS = {
    "job_done": Event("Each job done", False),
    "queue_done": Event("The queue is done", True),
    "job_failed": Event("Job failed", True),
    "queue_held": Event("The queue stopped for lack of disk space", True),
    "download_done": Event("A download finished", True),
    "engine_stopped": Event("The engine stopped", True),
    "archive_problem": Event("A model folder cannot be reached or set", True),
    "output_problem": Event("The output folder cannot be reached or set", True),
}


# ---------------------------------------------------------------- the install's key
def _key_file() -> Path:
    from . import context
    return context.settings.data_dir / "push-key.pem"


_vapid = None
_vapid_lock = threading.Lock()


def _key():
    """This install's signing key, made the first time (only the data folder holds it)."""
    global _vapid
    with _vapid_lock:
        if _vapid is None:
            from py_vapid import Vapid02  # RFC 8292 (vapid t=..., k=...): what Apple requires, and the others take
            f = _key_file()
            if f.exists():
                _vapid = Vapid02.from_file(str(f))
            else:
                v = Vapid02()
                v.generate_keys()
                f.parent.mkdir(parents=True, exist_ok=True)
                v.save_key(str(f))
                f.chmod(0o600)
                _vapid = v
        return _vapid


def public_key() -> str:
    """The key a device's browser checks notifications against (base64url, as PushManager.subscribe takes it)."""
    from cryptography.hazmat.primitives import serialization
    raw = _key().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def allowed() -> bool:
    from . import prefs
    try:
        return bool(prefs.now().notify.push.on)
    except Exception:  # noqa: BLE001 - settings not loaded (tests before setup)
        return True


# ---------------------------------------------------------------- devices and choices
# the push services browsers use (Chrome and Android, Safari, Firefox, Edge): the server sends to no other address,
# so a device cannot be made up to have it call somewhere else
PUSH_HOSTS = re.compile(r"(^|\.)(googleapis\.com|push\.apple\.com|mozilla\.com|notify\.windows\.com)$", re.I)


def sender(site: str | None) -> str:
    """Who sends, as push services want it in the signature: the site's https address (Apple refuses made-up ones)."""
    host = (site or "").split(":")[0].lower()
    return f"https://{host}" if SITE.match(host) else "https://localhost"


def add_device(c: sqlite3.Connection, user: int, endpoint: str, p256dh: str, auth: str, name: str, site: str = "") -> int:
    """A device of this user's (the same address again: its keys and owner as now); site: the address it is on."""
    if not endpoint.startswith("https://"):
        raise ValueError("The push address must start with https://.")
    if not PUSH_HOSTS.search(urlsplit(endpoint).hostname or ""):
        raise ValueError("This push address is not one of a browser's push services.")
    c.execute("""INSERT INTO push_devices (user, endpoint, p256dh, auth, name, site, at) VALUES (?, ?, ?, ?, ?, ?, ?)
                 ON CONFLICT (endpoint) DO UPDATE SET user = excluded.user, p256dh = excluded.p256dh, auth = excluded.auth,
                 name = excluded.name, site = excluded.site""", (user, endpoint, p256dh, auth, name[:80], site[:200], time.time()))
    c.commit()
    return c.execute("SELECT id FROM push_devices WHERE endpoint = ?", (endpoint,)).fetchone()[0]


def devices(c: sqlite3.Connection, user: int) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT id, endpoint, name, at, last_ok FROM push_devices WHERE user = ? ORDER BY at", (user,))]


def remove_device(c: sqlite3.Connection, user: int, id: int) -> bool:
    n = c.execute("DELETE FROM push_devices WHERE user = ? AND id = ?", (user, id)).rowcount
    c.commit()
    return n > 0


def choices(c: sqlite3.Connection, user: int) -> dict[str, bool]:
    """Each event, on or off for this user (its default unless they changed it)."""
    mine = dict(c.execute("SELECT event, on_ FROM notify_events WHERE user = ?", (user,)).fetchall())
    return {k: bool(mine.get(k, e.default)) for k, e in EVENTS.items()}


def choose(c: sqlite3.Connection, user: int, event: str, on: bool) -> None:
    if event not in EVENTS:
        raise KeyError(event)
    c.execute("INSERT INTO notify_events (user, event, on_) VALUES (?, ?, ?) ON CONFLICT (user, event) DO UPDATE SET on_ = excluded.on_",
              (user, event, int(on)))
    c.commit()


def _wanting(c: sqlite3.Connection, users: list[int], event: str) -> list[int]:
    return [u for u in users if choices(c, u)[event]]


def in_space(c: sqlite3.Connection, profile: int | None) -> list[int]:
    """Who hears of a job in this space: the owner of a personal one; of a shared one, the users given it and root.
    Disabled users and the guest never."""
    from . import users as U
    p = c.execute("SELECT owner FROM profiles WHERE id = ?", (profile,)).fetchone() if profile is not None else None
    if p is None:
        ids = [U.root(c)["id"]]
    elif p["owner"] is not None:
        ids = [p["owner"]]
    else:
        ids = [U.root(c)["id"], *(r[0] for r in c.execute("SELECT user_id FROM user_profiles WHERE profile_id = ?", (profile,)))]
    ok = {r[0] for r in c.execute(f"SELECT id FROM users WHERE disabled = 0 AND role != ? AND id IN ({','.join('?' * len(ids))})", (U.GUEST, *ids))}
    return [u for u in dict.fromkeys(ids) if u in ok]


def everyone(c: sqlite3.Connection) -> list[int]:
    from . import users as U
    return [r[0] for r in c.execute("SELECT id FROM users WHERE disabled = 0 AND role != ?", (U.GUEST,))]


# ---------------------------------------------------------------- sending
_out: _queue.Queue = _queue.Queue(maxsize=1000)
_sender: threading.Thread | None = None
sent: list[dict] = []  # the last ones handed to a push service (tests read it)


def notify(c: sqlite3.Connection, users: list[int], event: str, title: str, body: str, url: str = "/", tag: str | None = None,
           many: str | None = None) -> int:
    """Tell these users (those who want this event) on each of their devices; returns how many devices. A
    notification replaces the one of the same tag still shown. With many (a title with {n}), it is added to it
    instead: one notification counts them, its latest lines listed (web/public/sw.js, and the page's toast)."""
    if not allowed() or not users:
        return 0
    targets = _wanting(c, users, event)
    if not targets:
        return 0
    rows = c.execute(f"SELECT id, endpoint, p256dh, auth, site FROM push_devices WHERE user IN ({','.join('?' * len(targets))})", targets).fetchall()
    msg = {"title": title, "body": body, "url": url, "tag": tag or event, "event": event, **({"many": many} if many else {})}
    for r in rows:
        try:
            _out.put_nowait((dict(r), msg))
        except _queue.Full:
            log.warning("notifications: too many waiting, one dropped")
    _start()
    return len(rows)


def _start() -> None:
    global _sender
    if _sender is None or not _sender.is_alive():
        _sender = threading.Thread(target=_send_all, name="notify", daemon=True)
        _sender.start()


def _send_all() -> None:
    while True:
        dev, msg = _out.get()
        try:
            _send(dev, msg)
        except Exception:  # noqa: BLE001 - one device's trouble is not the others'
            log.exception("notification not sent")


def _send(dev: dict, msg: dict) -> None:
    from pywebpush import WebPushException, webpush
    sent.append({"device": dev["id"], **msg})
    del sent[:-50]
    try:
        webpush({"endpoint": dev["endpoint"], "keys": {"p256dh": dev["p256dh"], "auth": dev["auth"]}}, json.dumps(msg),
                vapid_private_key=_key(), vapid_claims={"sub": sender(dev.get("site"))}, ttl=6 * 3600, timeout=15)
    except WebPushException as e:
        code = getattr(e.response, "status_code", None)
        if code in (404, 410):  # the device turned them off, or the browser forgot it: gone
            c = db.connect()
            c.execute("DELETE FROM push_devices WHERE id = ?", (dev["id"],))
            c.commit()
            return
        log.warning("notification refused by the push service (%s): %s", code, e)
        return
    c = db.connect()
    c.execute("UPDATE push_devices SET last_ok = ? WHERE id = ?", (time.time(), dev["id"]))
    c.commit()


def test(c: sqlite3.Connection, user: int) -> int:
    """A notification to each of this user's devices, whatever their choices."""
    if not allowed():
        return 0
    rows = c.execute("SELECT id, endpoint, p256dh, auth, site FROM push_devices WHERE user = ?", (user,)).fetchall()
    for r in rows:
        _out.put_nowait((dict(r), {"title": "ComfyShelf", "body": "Notifications work on this device.", "url": "/", "tag": "test", "event": "test"}))
    _start()
    return len(rows)


# ---------------------------------------------------------------- the events


def _what(row: dict) -> str:
    """A job in a few words: its prompt's name, else the start of its prompt."""
    try:
        from . import live
        s = live.parse(json.loads(row["graph"]))
    except Exception:  # noqa: BLE001 - not a workflow we understand
        return row.get("task") or "A job"
    from . import labels
    name = labels.prompt_collection(db.connect(), row.get("profile") or 0, s.get("prompt_hash"))
    text = name or (s.get("positive") or "").strip()
    return (text[:80] + "...") if len(text) > 80 else text or row.get("task") or "A job"  # (a job with no prompt: what it does, Inspect)


def job_ended(c: sqlite3.Connection, pid: str, state: str, error: str | None) -> None:
    """A job the engine finished (done or failed; one cancelled says nothing)."""
    try:
        row = c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone()
        if row is None or state not in (JOB.DONE, JOB.FAILED):
            return
        row = dict(row)
        who = in_space(c, row.get("profile"))
        if state == JOB.DONE:
            notify(c, who, "job_done", "Job done", _what(row), "/?tab=gallery", tag="jobs-done", many="{n} jobs done")
        else:
            first = (error or "The engine reported an error.").splitlines()[0][:160]
            notify(c, who, "job_failed", "Job failed", f"{_what(row)}: {first}", "/?tab=queue", tag="jobs-failed", many="{n} jobs failed")
    except Exception:  # noqa: BLE001 - telling people must never fail loudly
        log.exception("job notification")


def queue_done(c: sqlite3.Connection, profile: int | None, done: int, failed: int) -> None:
    """The queue ran empty: a space's run of jobs, said once (one job says so itself)."""
    if done + failed < 2:
        return
    body = f"{plural(done, 'job')} done" + (f", {failed} failed" if failed else "") + "."
    notify(c, in_space(c, profile), "queue_done", "The queue is done", body, "/?tab=gallery", tag="queue")


def download_ended(user: int | None, name: str, state: str, error: str | None) -> None:
    if state not in ("done", "failed") or user is None:
        return
    try:
        c = db.connect()
        if state == "done":
            notify(c, [user], "download_done", "Download finished", name, "/?tool=downloads", tag="downloads-done", many="{n} downloads finished")
        else:
            notify(c, [user], "download_done", "Download failed", f"{name}: {error or 'failed'}", "/?tool=downloads", tag="downloads-failed",
                   many="{n} downloads failed")
    except Exception:  # noqa: BLE001
        log.exception("download notification")


def engine_stopped() -> None:
    c = db.connect()
    notify(c, everyone(c), "engine_stopped", "The engine stopped", "The engine is not answering. Queued jobs wait until the engine runs again.", "/?tool=comfyui", tag="engine")


def queue_held(why: str) -> None:
    c = db.connect()
    notify(c, everyone(c), "queue_held", "The queue is waiting for disk space", why, "/?tab=queue", tag="room")


class EngineWatch:
    """The engine stopping: answered before, then not for three checks in a row (30 seconds), while nothing
    meant to stop it (the builder applying a change, a stop from the Manager)."""

    def __init__(self) -> None:
        self.up, self.misses, self.told = False, 0, False

    def check(self, answers: bool, planned: bool) -> bool:
        """True when it is time to tell."""
        if answers:
            self.up, self.misses, self.told = True, 0, False
            return False
        if planned:
            self.up, self.misses = False, 0
            return False
        self.misses += 1
        if self.up and self.misses >= 3 and not self.told:
            self.told = True
            return True
        return False


_watch = EngineWatch()


def _engine_round() -> None:
    from . import context, manager
    try:
        context.comfy_client.queue()
        answers = True
    except Exception:  # noqa: BLE001 - not answering, whatever the reason
        answers = False
    try:
        b = manager.build_status()
        planned = bool(b.get("running")) or b.get("task") == "engine"
    except Exception:  # noqa: BLE001 - no builder (development): nothing planned
        planned = False
    if _watch.check(answers, planned):
        from . import events
        events.emit("engine.stopped")


def worker():
    from . import workers
    return workers.Loop("notify", 10, _engine_round)
