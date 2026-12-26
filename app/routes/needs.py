"""What an extension, or what is open in one, needs to work: what of it is missing, for the page to offer (app/needs)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .. import comfy, manager, may, needs
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


class NeedsIn(BaseModel):
    of: list[str | dict[str, Any]] = Field(max_length=50)  # each a need, or the name of an extension's: movies:writing


@router.post("/api/needs", response_model=S.Needs)
def missing(body: NeedsIn):
    """What of these is not here."""
    try:
        return {"missing": needs.together([needs.named(n) if isinstance(n, str) else n for n in body.of])}
    except needs.Wrong as e:
        raise HTTPException(422, str(e)) from None
    except comfy.ComfyError:
        return {"missing": [], "unknown": "The engine is not answering."}
    except HTTPException as e:
        if e.status_code == 503:
            return {"missing": [], "unknown": str(e.detail)}
        raise


@router.get("/api/needs/sizes", response_model=S.Json)
def sizes(url: list[str] = Query(max_length=50)):
    """How large the files at these addresses are, for those whose site says."""
    with ThreadPoolExecutor(8) as pool:
        return {u: n for u, n in zip(url, pool.map(manager.size_at, url)) if n}
