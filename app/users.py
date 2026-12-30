"""Who uses ComfyShelf, and in which space.

Users sign in with a name and a password. root is the owner: the only one who makes users and profiles, and
who may look into every space. A user root adds gets a random password and sets their own the first time
they sign in. guest is a user with no password, for whoever reaches the page, only when the page is open to
everywhere (access.py), and with limits of its own.

A profile is a space: a folder under output/ with its own images (images.profile), filters and queue. Every
user has their own, output/:name:/ (root's is output/:root:/, the guest's output/:guest:/), which only they
and root see (root may look, not add to it). root can make shared profiles, output/<name>/, and give them to
any users. A folder in output/ is a profile; the colons tell a user's own from a shared one, so no shared
profile may be named like one.

A session is a cookie: the user, the profile they are in, when it ends, signed with the user's key; a new
password gives a new key, so every session of that user ends. The request's user and profile are in `who`
(a context variable the middleware sets): queries read it to stay within the space."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from . import db

COOKIE = "comfyshelf_session"
DAYS = 30
ROOT, GUEST = "root", "guest"
MIN_PASSWORD = 8
ROOT_PROFILE = 0  # root's own space (output/:root:/)
PERSONAL = re.compile(r"^:.+:$")  # a user's own space's folder
_lock = threading.Lock()


@dataclass(frozen=True)
class Who:
    user: dict      # a users row
    profile: dict   # a profiles row

    @property
    def root(self) -> bool:
        return self.user["role"] == ROOT

    @property
    def guest(self) -> bool:
        return self.user["role"] == GUEST

    @property
    def can_add(self) -> bool:
        """May this user put images in this space? Not root in another user's own space: root looks, only."""
        return may_add(self.user, self.profile)


who: ContextVar[Who | None] = ContextVar("who", default=None)


def current() -> Who | None:
    return who.get()


def profile_id() -> int:
    """The space the request is in (root's own outside a request: jobs, the command line)."""
    w = who.get()
    return w.profile["id"] if w else ROOT_PROFILE


def me() -> int:
    """The request's user (0: none, as for jobs and the command line): whose names, notes and choices of what to show."""
    w = who.get()
    return w.user["id"] if w else 0


def is_root() -> bool:
    """root, or no request at all (jobs, the command line)."""
    w = who.get()
    return w is None or w.root


def may_download() -> bool:
    """Models are the machine's, and its disk: root always may, the guest never, a user when root said so."""
    from . import limits
    return limits.allows("download")


def sees_job(c: sqlite3.Connection, prompt_id: str | None) -> bool:
    """May the request know about this job (its preview, its prompt, its progress)? root: any job. Others: a job
    of the space they are in. A job that is not ComfyShelf's (queued on the engine by something else): root only."""
    if is_root():
        return True
    if not prompt_id:
        return False
    r = c.execute("SELECT profile FROM queue WHERE id = ?", (prompt_id,)).fetchone()
    return bool(r) and r["profile"] == profile_id()


@contextmanager
def being(c: sqlite3.Connection, user: int | None, profile: int):
    """Work a request left for later (app/orders): inside, the user and the space are the request's own."""
    if user is None:  # asked with nobody signed in (the command line)
        yield
        return
    u, p = c.execute("SELECT * FROM users WHERE id = ?", (user,)).fetchone(), c.execute("SELECT * FROM profiles WHERE id = ?", (profile,)).fetchone()
    if u is None or p is None:
        raise PermissionError("The user or the space no longer exists.")
    token = who.set(Who(dict(u), dict(p)))
    try:
        yield
    finally:
        who.reset(token)


@contextmanager
def acting(c: sqlite3.Connection, profile: int):
    """Work done for a space with no request behind it (the automatic enhancement of its new images): inside, the
    space is this one and the user is its owner (root for a shared space), so what is queued lands where its images are."""
    p = c.execute("SELECT * FROM profiles WHERE id = ?", (profile,)).fetchone()
    if p is None:
        raise ValueError(f"There is no space {profile}.")
    u = c.execute("SELECT * FROM users WHERE id = ?", (p["owner"],)).fetchone() if p["owner"] is not None else None
    token = who.set(Who(dict(u) if u else root(c), dict(p)))
    try:
        yield
    finally:
        who.reset(token)


def own_jobs(c: sqlite3.Connection, ids: list[str], change: bool = False) -> list[str]:
    """These job ids, as far as the request may touch them: root every one, others the jobs of the space they are in.
    change: to give them something (stars, a name, an attribute). Root gives nothing to a job of another user's own
    space: there root looks and cancels, as with images."""
    w = who.get()
    if not w or not ids or (w.root and not change):
        return list(ids)
    mine = "q.profile = ?" if not w.root else "(p.owner IS NULL OR p.owner = ?)"
    out: list[str] = []
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        have = {r[0] for r in c.execute(f"SELECT q.id FROM queue q JOIN profiles p ON p.id = q.profile WHERE {mine} AND q.id IN ({','.join('?' * len(chunk))})",
                                        [w.user["id"] if w.root else w.profile["id"], *chunk])}
        out += [x for x in chunk if x in have]
    return out


# ---------------------------------------------------------------- passwords and sessions
def _hash(pw: str, salt: bytes) -> str:
    return hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def make_hash(pw: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_hash(pw, salt)}"


def check_hash(h: str | None, pw: str) -> bool:
    salt, _, want = (h or "").partition("$")
    return bool(want) and hmac.compare_digest(_hash(pw, bytes.fromhex(salt)), want)


def _sign(key: str, msg: str) -> str:
    return hmac.new(bytes.fromhex(key), msg.encode(), hashlib.sha256).hexdigest()


def session(user: dict, profile: dict) -> str:
    until = str(int(time.time()) + DAYS * 86400)
    msg = f"{user['id']}.{profile['id']}.{until}"
    return f"{msg}.{_sign(user['key'], msg)}"


def end_session(c: sqlite3.Connection, token: str | None) -> None:
    """Signing out ends this session for good: a copy of its cookie opens nothing."""
    try:
        _uid, _pid, until, sig = (token or "").split(".")
        c.execute("DELETE FROM signed_out WHERE until < ?", (int(time.time()),))
        c.execute("INSERT OR IGNORE INTO signed_out (sig, until) VALUES (?, ?)", (sig, int(until)))
        c.commit()
    except ValueError:
        pass


class Attempts:
    """Wrong passwords, counted per name and per device: after a few in a row, sign-in waits, longer each time."""
    FREE, WINDOW, LONGEST = 5, 900, 3600

    def __init__(self, free: int | None = None) -> None:
        if free is not None:
            self.FREE = free
        self._failed: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def wait(self, *keys: str) -> int:
        """Seconds until one of these may try again (0: now)."""
        now, longest = time.time(), 0.0
        with self._lock:
            for k in keys:
                times = [t for t in self._failed.get(k, []) if now - t < self.LONGEST]
                over = len(times) - self.FREE
                if over >= 0:
                    longest = max(longest, times[-1] + min(self.LONGEST, 30 * 2 ** over) - now)
        return max(0, int(longest + 0.999))

    def failed(self, *keys: str) -> None:
        now = time.time()
        with self._lock:
            for k in keys:
                self._failed[k] = [t for t in self._failed.get(k, []) if now - t < self.LONGEST][-20:] + [now]
            if len(self._failed) > 5000:  # a flood of made-up names: the oldest go
                for k in sorted(self._failed, key=lambda k: self._failed[k][-1])[:1000]:
                    del self._failed[k]

    def ok(self, *keys: str) -> None:
        with self._lock:
            for k in keys:
                self._failed.pop(k, None)


attempts = Attempts()
# a name tried from many devices: bounded too, but far above what one stranger needs to keep its owner out
attempts_by_name = Attempts(free=100)


def resolve(token: str | None) -> Who | None:
    """The user and profile a session cookie stands for, if it is good and they may still be there."""
    try:
        uid, pid, until, sig = (token or "").split(".")
        if not until.isdigit() or int(until) < time.time():
            return None
        c = db.connect()
        user = c.execute("SELECT * FROM users WHERE id = ? AND disabled = 0", (int(uid),)).fetchone()
        if not user or not hmac.compare_digest(_sign(user["key"], f"{uid}.{pid}.{until}"), sig):
            return None
        if user["role"] == GUEST and not guest_enabled():
            return None
        if c.execute("SELECT 1 FROM signed_out WHERE sig = ?", (sig,)).fetchone():
            return None
        profile = c.execute("SELECT * FROM profiles WHERE id = ?", (int(pid),)).fetchone()
        if not profile or not may_use(c, user, profile):
            return None
        return Who(dict(user), dict(profile))
    except (ValueError, sqlite3.Error):
        return None


# ---------------------------------------------------------------- the tables
def ensure(c: sqlite3.Connection, legacy_hash: str | None = None) -> None:
    """root, root's own space and guest exist. legacy_hash: the page's single password of earlier versions,
    which becomes root's."""
    now = time.time()
    if not c.execute("SELECT 1 FROM users WHERE role = ?", (ROOT,)).fetchone():
        c.execute("INSERT INTO users (name, role, pw_hash, key, created_at) VALUES (?, ?, ?, ?, ?)",
                  (ROOT, ROOT, legacy_hash, secrets.token_hex(32), now))
    root = c.execute("SELECT id FROM users WHERE role = ?", (ROOT,)).fetchone()["id"]
    if not c.execute("SELECT 1 FROM profiles WHERE id = ?", (ROOT_PROFILE,)).fetchone():
        c.execute("INSERT INTO profiles (id, slug, name, owner, created_at) VALUES (?, ?, ?, ?, ?)", (ROOT_PROFILE, own_slug(ROOT), ROOT, root, now))
    if not c.execute("SELECT 1 FROM users WHERE role = ?", (GUEST,)).fetchone():
        c.execute("INSERT INTO users (name, role, pw_hash, key, created_at) VALUES (?, ?, NULL, ?, ?)", (GUEST, GUEST, secrets.token_hex(32), now))
        guest = c.execute("SELECT id FROM users WHERE role = ?", (GUEST,)).fetchone()["id"]
        c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (?, ?, ?, ?)", (own_slug(GUEST), GUEST, guest, now))
    c.commit()


def slug_of(name: str) -> str:
    """A shared space's folder name from its name: letters, digits, - and _ (the rest becomes -)."""
    if PERSONAL.match(name.strip()):
        raise ValueError("A shared space cannot have a name between colons.")
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-").lower()
    if not s:
        raise ValueError("A name needs a letter or a digit.")
    return s[:40]


def own_slug(name: str) -> str:
    """A user's own space's folder name: their name between colons (:root:, :alice:)."""
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-").lower()
    if not s:
        raise ValueError("A name needs a letter or a digit.")
    return f":{s[:40]}:"


def user_by_name(c: sqlite3.Connection, name: str) -> dict | None:
    r = c.execute("SELECT * FROM users WHERE lower(name) = lower(?)", (name.strip(),)).fetchone()
    return dict(r) if r else None


def root(c: sqlite3.Connection) -> dict:
    return dict(c.execute("SELECT * FROM users WHERE role = ?", (ROOT,)).fetchone())


def guest(c: sqlite3.Connection) -> dict:
    return dict(c.execute("SELECT * FROM users WHERE role = ?", (GUEST,)).fetchone())


def own_profile(c: sqlite3.Connection, user: dict) -> dict:
    return dict(c.execute("SELECT * FROM profiles WHERE owner = ?", (user["id"],)).fetchone())


def may_use(c: sqlite3.Connection, user: dict, profile: dict) -> bool:
    """root: every space. Others: their own, and the shared ones given to them."""
    if user["role"] == ROOT:
        return True
    if profile["owner"] == user["id"]:
        return True
    return profile["owner"] is None and bool(c.execute("SELECT 1 FROM user_profiles WHERE user_id = ? AND profile_id = ?", (user["id"], profile["id"])).fetchone())


def may_add(user: dict, profile: dict) -> bool:
    """May this user put things in this space? Their own, and the shared ones: not another user's own."""
    return profile["owner"] is None or profile["owner"] == user["id"]


def profiles_of(c: sqlite3.Connection, user: dict) -> list[dict]:
    """The spaces a user may be in: their own first, then the shared ones (root: every space, the others'
    own included)."""
    if user["role"] == ROOT:
        rows = c.execute("SELECT * FROM profiles ORDER BY (owner = ?) DESC, (owner IS NULL) DESC, lower(name)", (user["id"],)).fetchall()
    else:
        rows = c.execute("""SELECT * FROM profiles WHERE owner = ? OR (owner IS NULL AND id IN (SELECT profile_id FROM user_profiles WHERE user_id = ?))
                            ORDER BY (owner = ?) DESC, lower(name)""", (user["id"], user["id"], user["id"])).fetchall()
    return [dict(r) for r in rows]


def new_password() -> str:
    return "-".join(secrets.token_hex(2) for _ in range(3))


def create_user(c: sqlite3.Connection, name: str) -> tuple[dict, str]:
    """A user with their own space, and the password root gives them (to be replaced on their first sign-in)."""
    name = name.strip()
    if not name or len(name) > 40:
        raise ValueError("A name has 1 to 40 characters.")
    if name.lower() in (ROOT, GUEST) or user_by_name(c, name) or PERSONAL.match(name):
        raise ValueError("That name is already in use.")
    slug = own_slug(name)
    if c.execute("SELECT 1 FROM profiles WHERE slug = ?", (slug,)).fetchone():
        raise ValueError(f"A folder named {slug} already exists in output.")
    pw = new_password()
    now = time.time()
    with _lock:
        try:
            c.execute("INSERT INTO users (name, role, pw_hash, key, must_set, created_at) VALUES (?, 'user', ?, ?, 1, ?)", (name, make_hash(pw), secrets.token_hex(32), now))
            uid = c.execute("SELECT id FROM users WHERE name = ?", (name,)).fetchone()["id"]
            c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (?, ?, ?, ?)", (slug, name, uid, now))
            c.commit()
        except sqlite3.IntegrityError:
            c.rollback()
            raise ValueError("That name is already in use.") from None
    return user_by_name(c, name), pw


def set_password(c: sqlite3.Connection, user: dict, pw: str | None, must_set: bool = False) -> None:
    """A new password (None: none, root only), and a new key: every session of this user ends."""
    if pw is not None and len(pw) < MIN_PASSWORD:
        raise ValueError(f"A password needs at least {MIN_PASSWORD} characters.")
    if pw is None and user["role"] != ROOT:
        raise ValueError("Enter a password.")
    with _lock:
        c.execute("UPDATE users SET pw_hash = ?, key = ?, must_set = ? WHERE id = ?", (make_hash(pw) if pw else None, secrets.token_hex(32), int(must_set), user["id"]))
        c.commit()


def reset_password(c: sqlite3.Connection, user: dict) -> str:
    """A new random password for a user who forgot theirs; they set their own next."""
    pw = new_password()
    set_password(c, user, pw, must_set=True)
    return pw


def create_profile(c: sqlite3.Connection, name: str) -> dict:
    """A shared space: a folder of its own; root gives it to users (link)."""
    name = name.strip()
    if not name or len(name) > 40:
        raise ValueError("A name has 1 to 40 characters.")
    slug = slug_of(name)
    if c.execute("SELECT 1 FROM profiles WHERE slug = ? OR lower(name) = lower(?)", (slug, name)).fetchone():
        raise ValueError("That name is already in use.")
    try:
        c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (?, ?, NULL, ?)", (slug, name, time.time()))
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback()
        raise ValueError("That name is already in use.") from None
    return dict(c.execute("SELECT * FROM profiles WHERE slug = ?", (slug,)).fetchone())


def link(c: sqlite3.Connection, profile: dict, user: dict, on: bool) -> None:
    if profile["owner"] is not None:
        raise ValueError("A user's own space cannot be shared.")
    if user["role"] in (ROOT, GUEST):
        raise ValueError(f"{user['name']} cannot use shared spaces.")
    if on:
        c.execute("INSERT OR IGNORE INTO user_profiles (user_id, profile_id) VALUES (?, ?)", (user["id"], profile["id"]))
    else:
        c.execute("DELETE FROM user_profiles WHERE user_id = ? AND profile_id = ?", (user["id"], profile["id"]))
    c.commit()


def set_disabled(c: sqlite3.Connection, user: dict, disabled: bool) -> None:
    if user["role"] == ROOT:
        raise ValueError("Root cannot be disabled.")
    c.execute("UPDATE users SET disabled = ? WHERE id = ?", (int(disabled), user["id"]))
    c.commit()


# ---------------------------------------------------------------- spaces and folders
def folder(root: Path, profile: dict) -> Path:
    """Where a space's images live: output/<slug>/ (output/:root:/ for root's own)."""
    return root / profile["slug"]


def slug_map(c: sqlite3.Connection) -> dict[str, int]:
    return {r["slug"]: r["id"] for r in c.execute("SELECT slug, id FROM profiles")}


def profile_of_path(path: Path, root: Path | list[Path], slugs: dict[str, int], staging: str) -> int:
    """The space a file is in, from its place under output/: output/<slug>/..., or the engine's
    .staging/<slug>/... before it is filed; anything else (an older library at output/images/, say) is
    root's own, and the mover files it under output/:root:/. root: several, for a staging folder that is not
    under the output folder (an output folder elsewhere): the first that holds the file."""
    for r in root if isinstance(root, list) else [root]:
        try:
            parts = path.resolve().relative_to(r.resolve()).parts
            break
        except ValueError:
            continue
    else:
        return ROOT_PROFILE
    if parts and parts[0] == staging:
        parts = parts[1:]
    return slugs.get(parts[0], ROOT_PROFILE) if parts else ROOT_PROFILE


# ---------------------------------------------------------------- the guest
def guest_enabled() -> bool:
    """Only when root turned the guest on, and the page is open to everywhere (access.py)."""
    from . import access, prefs
    try:
        return bool(prefs.now().access.guest.on) and access.level() == "everywhere"
    except Exception:  # noqa: BLE001 - settings not loaded yet
        return False
