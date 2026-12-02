"""Sidebar filter values."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .. import db, facets

router = APIRouter()


@router.get("/api/facets")
def sidebar(request: Request, starsby: str = ""):
    """Per filter the most recent few values plus the selected ones (passed as the same query params as /api/images)."""
    selected = {k: request.query_params.getlist(k) for k in facets.KEYS}
    return facets.sidebar(db.connect(), selected, starsby)


@router.get("/api/facets/{key}")
def search(key: str, q: str = "", unnamed: bool = False, limit: int = 500, starsby: str = ""):
    """The "show all" list of one filter, searched on the server, A-Z."""
    if key not in facets.KEYS:
        raise HTTPException(404)
    items = facets.alphabetical(facets.all_values(db.connect(), key, q, unnamed, starsby), key)
    return {"items": items[:limit], "total": len(items)}
