"""Sidebar filter values."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import db, facets, may
from ..query import ImageFilter, image_filter

from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/facets", response_model=S.Facets)
def sidebar(f: ImageFilter = Depends(image_filter)):
    """Per filter the most recent few values plus the selected ones (the same query as /api/images)."""
    return facets.sidebar(db.connect(), f)


@router.get("/api/facets/{key}", response_model=S.SearchFacet)
def search(key: str, q: str = "", unnamed: bool = False, limit: int = 500, starsby: str = ""):
    """The "show all" list of one filter, searched on the server, A-Z."""
    if key not in facets.keys():
        raise HTTPException(404)
    items = facets.alphabetical(facets.all_values(db.connect(), key, q, unnamed, starsby), key)
    return {"items": items[:limit], "total": len(items)}
