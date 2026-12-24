"""Who may call a route. Every route says so: its router names the least anyone needs (usually `may.anyone`), and
a route that asks for more adds it:

    router = APIRouter(dependencies=[may.anyone])
    @router.put("/api/aliases", dependencies=[may.member])
    @router.post("/api/manager/apply", dependencies=[may.root])

anyone: whoever is signed in, the guest too (signing in itself is the middleware's, app/web.py).
member: a user with a name: not the guest.
root:   the owner: what is the machine's, or everyone's.
adds:   beside one of those, on a route that changes what a space holds (stars, labels, names, new jobs, uploads).
        In another user's own space root looks and deletes (the machine and what is on it are root's to answer
        for), and changes nothing else.

tests/test_web.py walks every route and fails on one that says nothing. What a user may see inside a route
(their space's images and jobs) is the route's own to check (users.py: sees_job, profile_id, can_add)."""
from __future__ import annotations

from fastapi import Depends, HTTPException

from . import users


async def _anyone() -> None:
    return None


def _someone():
    """Who the request is from. A guard on a route that may be reached without signing in (access's own) refuses
    nobody signed in, rather than letting the route decide."""
    w = users.current()
    if w is None:
        raise HTTPException(401, "Sign in to continue.")
    return w


async def _member() -> None:
    w = _someone()
    if w.guest:
        raise HTTPException(403, "The guest cannot do this.")


async def _root() -> None:
    w = _someone()
    if not w.root:
        raise HTTPException(403, "Only root can do this.")


async def _adds() -> None:
    w = _someone()
    if not w.can_add:
        raise HTTPException(403, f"This space belongs to {w.profile['name']}. Root can look at its images and videos and delete them, and change nothing else in it.")


anyone, member, root = Depends(_anyone), Depends(_member), Depends(_root)
adds = Depends(_adds)  # beside one of the three: the route changes what is in the space (not root in another user's own)
LEVELS = {_anyone: "anyone", _member: "member", _root: "root"}
ORDER = ["anyone", "member", "root"]


def of(route) -> str | None:
    """The most a route asks for (its own and its router's), or None when it says nothing."""
    said = [LEVELS[d.dependency] for d in getattr(route, "dependencies", []) if d.dependency in LEVELS]
    return max(said, key=ORDER.index) if said else None
