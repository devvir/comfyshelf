"""Who may reach the page, from where.

Access level (a setting, root's): local (this machine only), lan (devices on the local network), everywhere
(any address: a password for root is required, and the guest may be let in). The page's address (WEB_HOST,
set by the builder) follows it: 127.0.0.1 for local, 0.0.0.0 otherwise; for lan, requests from public
addresses are refused here too.

Sign-in is users.py's: a name and a password. root with no password (a machine of one's own, local access) is
signed in without asking, as the page always was. Older versions kept one password in DATA_DIR/access.json:
on the first start it becomes root's, and whether the first visit asked is kept there too."""
from __future__ import annotations

import ipaddress
import json
import os
import threading
from pathlib import Path

from . import db, users

COOKIE = users.COOKIE
DAYS = users.DAYS
LEVELS = ("local", "lan", "everywhere")
OPEN_PATHS = ("/api/access", "/api/health")
_lock = threading.Lock()


def _file() -> Path:
    from . import context
    return context.settings.data_dir / "access.json"


def _read() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def _write(d: dict) -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    os.chmod(tmp, 0o600)
    tmp.replace(f)


def setup() -> None:
    """At start: root, guest and root's space exist; an older version's single password becomes root's."""
    d = _read()
    users.ensure(db.connect(), legacy_hash=d.pop("hash", None))
    if "key" in d:
        d.pop("key")
        _write(d)


def protected() -> bool:
    """root has a password: the page asks who you are."""
    return bool(users.root(db.connect())["pw_hash"])


def asked() -> bool:
    return bool(_read().get("asked"))


def leave_open() -> None:
    """Asked on the first visit, no password wanted."""
    with _lock:
        _write({**_read(), "asked": True})


def mark_asked() -> None:
    with _lock:
        _write({**_read(), "asked": True})


def forget() -> None:
    """root's password removed and the question asked again (./shelf password)."""
    c = db.connect()
    users.set_password(c, users.root(c), None)
    with _lock:
        _write({**_read(), "asked": False})


def level() -> str:
    from . import prefs
    try:
        return prefs.now().access.where.level
    except Exception:  # noqa: BLE001 - settings not loaded (tests before setup)
        return "local"


def client_ip(headers, peer: str | None) -> str:
    """The address a request came from: what nginx saw (X-Real-IP), else the peer's."""
    return headers.get("x-real-ip") or peer or "127.0.0.1"


def from_here(ip: str) -> bool:
    """A local-network or loopback address."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    return a.is_private or a.is_loopback or a.is_link_local


def reachable(ip: str) -> bool:
    """May a request from this address go on, at the access level set? Only lan looks at the address: local
    answers on 127.0.0.1 alone (nothing else arrives), everywhere takes all."""
    return level() != "lan" or from_here(ip)


def resolve(token: str | None) -> users.Who | None:
    """Who a request is from: its session, or root signed in by default when root has no password."""
    w = users.resolve(token)
    if w:
        return w
    c = db.connect()
    root = users.root(c)
    if not root["pw_hash"]:
        return users.Who(root, users.own_profile(c, root))
    return None


def open_path(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in OPEN_PATHS)
