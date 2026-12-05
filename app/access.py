"""Who may use the page: an optional password. Without one, anyone who can reach the page can use it (by default
only this machine can: see remote access). With one, every request but signing in needs the session cookie that
signing in gives.

Kept in DATA_DIR/access.json: the password's scrypt hash (never the password), the key that signs sessions (a new
one each time the password changes: everyone signed in is signed out), and whether the page asked on the first
visit (so it asks once). ./shelf password removes the password (forgotten): the page asks for a new one."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

COOKIE = "comfyshelf_session"
DAYS = 30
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


def protected() -> bool:
    return bool(_read().get("hash"))


def asked() -> bool:
    return bool(_read().get("asked"))


def _hash(pw: str, salt: bytes) -> str:
    return hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def check(pw: str) -> bool:
    h = _read().get("hash") or ""
    salt, _, want = h.partition("$")
    return bool(want) and hmac.compare_digest(_hash(pw, bytes.fromhex(salt)), want)


def set_password(pw: str | None) -> None:
    """A new password (None: none). Sessions signed before it end."""
    if pw is not None and len(pw) < 4:
        raise ValueError("at least 4 characters")
    with _lock:
        salt = secrets.token_bytes(16)
        _write({"hash": f"{salt.hex()}${_hash(pw, salt)}" if pw else None, "key": secrets.token_hex(32), "asked": True})


def leave_open() -> None:
    """Asked on the first visit, no password wanted."""
    with _lock:
        _write({**_read(), "asked": True})


def forget() -> None:
    """The password removed and the question asked again (./shelf password)."""
    with _lock:
        _write({"hash": None, "key": secrets.token_hex(32), "asked": False})


def _sign(msg: str) -> str:
    return hmac.new(bytes.fromhex(_read().get("key") or "00"), msg.encode(), hashlib.sha256).hexdigest()


def session() -> str:
    """A session token: when it ends, signed."""
    until = str(int(time.time()) + DAYS * 86400)
    return f"{until}.{_sign(until)}"


def valid(token: str | None) -> bool:
    until, _, sig = (token or "").partition(".")
    return until.isdigit() and int(until) > time.time() and bool(_read().get("key")) and hmac.compare_digest(_sign(until), sig)


def allowed(path: str, token: str | None) -> bool:
    """May this request go through? Signing in always; the rest with a session, when there is a password."""
    return path.startswith("/api/access") or not protected() or valid(token)
