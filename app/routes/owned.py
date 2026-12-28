"""Pictures that are an extension's own (app/owned.py), for the window that chooses pictures: listed, taken from the
device, taken from the gallery. Each is answered as a card, so what takes a card of the gallery takes one of these."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .. import context, db, extensions, may, owned, users
from .. import schemas as S
from ..query import card_cols, cards
from ..states import IMG

router = APIRouter(dependencies=[may.member])


def _owner(owner: str) -> str:
    if owner not in owned.CORE and owner not in {x.id for x in extensions.known()}:
        raise HTTPException(404, "There is no such extension.")
    return owner


def _cards(c, where: str, args: tuple) -> list[dict]:
    card = cards(c)
    return [card(r) for r in c.execute(f"SELECT {card_cols()} FROM images WHERE profile = ? AND missing = {IMG.OWNED} AND {where}", (users.profile_id(), *args))]


def _one(c, iid: int) -> dict:
    return _cards(c, "id = ?", (iid,))[0]


@router.get("/api/owned/{owner}", response_model=list[S.Card])
def of(owner: str, limit: int = 200):
    """The extension's pictures in the space the user is in, the newest first."""
    return _cards(db.connect(), "owner = ? ORDER BY id DESC LIMIT ?", (_owner(owner), max(1, min(limit, 500))))


@router.post("/api/owned/{owner}", response_model=S.Card, dependencies=[may.adds])
async def keep(request: Request, owner: str, name: str):
    """A picture from the device (the request's body), kept as the extension's. It does not go to the gallery."""
    c = db.connect()
    try:
        return _one(c, owned.keep(c, context.settings, users.profile_id(), _owner(owner), name.replace("\\", "/").split("/")[-1], await request.body()))
    except owned.NotKept as e:
        raise HTTPException(400, str(e)) from None


@router.post("/api/owned/{owner}/of/{iid}", response_model=S.Card, dependencies=[may.adds])
def copy(owner: str, iid: int):
    """A picture of the gallery made the extension's own too. The gallery's stays, and the two are apart from then on."""
    c = db.connect()
    new = owned.copy(c, context.settings, users.profile_id(), _owner(owner), iid)
    if new is None:
        raise HTTPException(404, "That picture is no longer in the gallery.")
    return _one(c, new)


@router.delete("/api/owned/{owner}/{iid}", response_model=S.Ok, dependencies=[may.adds])
def drop(owner: str, iid: int):
    if not owned.drop(db.connect(), users.profile_id(), _owner(owner), iid):
        raise HTTPException(404, "That picture is no longer there.")
    return {"ok": True}
