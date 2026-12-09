"""Who may call a route. Every route says so: its router names the least anyone needs (usually `may.anyone`), and
a route that asks for more adds it:

    router = APIRouter(dependencies=[may.anyone])
    @router.put("/api/aliases", dependencies=[may.member])
    @router.post("/api/manager/apply", dependencies=[may.root])

anyone: whoever is signed in, the guest too (signing in itself is the middleware's, app/web.py).
member: a user with a name: not the guest.
root:   the owner: what is the machine's, or everyone's.

tests/test_web.py walks every route and fails on one that says nothing. What a user may see inside a route
(their space's images and jobs) is the route's own to check (users.py: sees_job, profile_id, can_add)."""
from __future__ import annotations

from fastapi import Depends, HTTPException

from . import users


async def _anyone() -> None:
    return None


async def _member() -> None:
    w = users.current()
    if w and w.guest:
        raise HTTPException(403, "The guest cannot do this.")


async def _root() -> None:
    w = users.current()
    if w and not w.root:
        raise HTTPException(403, "Only root can do this.")


anyone, member, root = Depends(_anyone), Depends(_member), Depends(_root)
LEVELS = {_anyone: "anyone", _member: "member", _root: "root"}
ORDER = ["anyone", "member", "root"]


def of(route) -> str | None:
    """The most a route asks for (its own and its router's), or None when it says nothing."""
    said = [LEVELS[d.dependency] for d in getattr(route, "dependencies", []) if d.dependency in LEVELS]
    return max(said, key=ORDER.index) if said else None
