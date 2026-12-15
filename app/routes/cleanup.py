"""Clean up: what nothing in the space uses any more, listed and deleted on demand (app/cleanup.py)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import cleanup, db, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone, may.adds])


@router.get("/api/cleanup", response_model=S.CleanupFound)
def unused():
    return cleanup.found(db.connect(), users.profile_id())


@router.post("/api/cleanup", response_model=S.CleanupGone)
def clean(body: S.CleanupBody):
    bad = set(body.kinds) - set(cleanup.KINDS)
    if bad or not body.kinds:
        raise HTTPException(422, f"Nothing to clean up by that name: {', '.join(sorted(bad)) or 'none given'}.")
    return cleanup.clean(db.connect(), users.profile_id(), body.kinds)
