"""The texts ComfyShelf tells a model (app/texts), read and changed: Tools > Instructions, and wherever an extension shows its
own. A change is of the space it is made in."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import may, texts, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/texts", response_model=list[S.TextSet])
def read(of: str = ""):
    """Every set, or those of one part of the app ("movies")."""
    return texts.shown(users.profile_id(), of)


@router.post("/api/texts/{id}", response_model=S.TextAdded, dependencies=[may.adds])
def add(id: str, body: S.TextBody):
    """An entry of the user's own."""
    try:
        return {"id": texts.add(users.profile_id(), id, body.label or "", body.values, body.group or "")}
    except texts.Wrong as e:
        raise HTTPException(422, str(e)) from None


@router.put("/api/texts/{id}/{entry}", response_model=S.Ok, dependencies=[may.adds])
def change(id: str, entry: str, body: S.TextBody):
    try:
        texts.put(users.profile_id(), id, entry, body.values, body.label, body.group, body.off)
    except texts.Wrong as e:
        raise HTTPException(422, str(e)) from None
    return {"ok": True}


@router.delete("/api/texts/{id}/{entry}", response_model=S.Ok, dependencies=[may.adds])
def drop(id: str, entry: str):
    """An entry as ComfyShelf has it again; one of the user's own gone."""
    try:
        texts.drop(users.profile_id(), id, entry)
    except texts.Wrong as e:
        raise HTTPException(422, str(e)) from None
    return {"ok": True}
