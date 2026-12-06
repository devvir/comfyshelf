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
    """The address a request came from. Through a tunnel on this machine (ngrok) nginx sees this machine itself;
    the tunnel names the real visitor in X-Forwarded-For, the last entry being the one it added (earlier ones
    are the visitor's own claim). Otherwise what nginx saw (X-Real-IP), else the peer's."""
    forwarded = [a.strip() for a in (headers.get("x-forwarded-for") or "").split(",") if a.strip()]
    return forwarded[-1] if forwarded else headers.get("x-real-ip") or peer or "127.0.0.1"


def from_here(ip: str) -> bool:
    """A local-network or loopback address."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    return a.is_private or a.is_loopback or a.is_link_local


def reachable(ip: str) -> bool:
    """May a request from this address go on, at the access level set? everywhere: all. lan: the local network.
    local: this machine, which is all that arrives on 127.0.0.1, except through a tunnel: a visitor it brings
    from a public address is refused like on lan (a name that is no address is a local peer: a socket, a test)."""
    if level() == "everywhere":
        return True
    try:
        ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return level() == "local"
    return from_here(ip)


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


UNSAFE = ("POST", "PUT", "PATCH", "DELETE")


def from_elsewhere(method: str, headers) -> bool:
    """A request that changes something, sent by a page of another site (or another port of this one): refused,
    so a page visited in the same browser cannot act here (while root has no password, it would act as root).
    The browser says where a request comes from (Sec-Fetch-Site); without that, its Origin against the address."""
    if method not in UNSAFE:
        return False
    site = headers.get("sec-fetch-site")
    if site:
        return site not in ("same-origin", "none")
    origin = headers.get("origin")
    if not origin or origin == "null":
        return bool(origin)
    from urllib.parse import urlparse
    here = headers.get("x-forwarded-host") or headers.get("host") or ""
    return urlparse(origin).netloc.lower() != here.lower()
