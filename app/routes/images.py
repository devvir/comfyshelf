"""The image list, one image's details, its files, deleting, and the prompt navigator."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .. import comfymeta, db, facets, may, naming, prefs, rating, thumbs, trash, users, waiting
from ..context import rel, settings
from ..query import MINE, SCORE, ImageFilter, attribute_cols, auto_sql, card_cols, cards, image_filter

from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])

# every read of an image by id stays within the request's space (users.py): another space's id is "not found"
IN_SPACE = "profile = {p}"


def in_space() -> str:
    return IN_SPACE.format(p=users.profile_id())


def own_ids(c, ids: list[int]) -> list[int]:
    """Of these ids, those in the request's space."""
    return [r[0] for r in c.execute(f"SELECT id FROM images WHERE {in_space()} AND id IN ({','.join('?' * len(ids))})", ids)] if ids else []


@router.get("/api/images", response_model=S.ImagesPage)
def images(f: ImageFilter = Depends(image_filter), sort: str = "made", desc: bool | None = None, limit: int = 200, offset: int = 0,
           rows: str = "", page: int = 0, min_rows: int = 10, min_images: int = 200):
    """A page of the gallery, sorted by an attribute (sort: its key; desc: falling, the default). A job that is running is
    among them, as the image it is making (app/placeholders.py). The jobs that wait are read and placed among the
    page's images only when the filter asks for them (queued: app/waiting.py); they are no part of what makes a page.
    rows: the fields of the gallery's rows (a group, the Matrix's rows), comma-separated. With them a page is whole
    rows in the gallery's order (app/attributes/rows.py), page its number; limit and offset are not used."""
    if rows:
        return _in_rows(f, sort, desc, [k for k in rows.split(",") if k][:3], max(0, page), max(1, min_rows), max(1, min_images))
    return _in_images(f, sort, desc, limit, offset)


def _in_rows(f, sort: str, desc: bool | None, fields: list[str], page: int, min_rows: int, min_images: int) -> dict:
    from ..attributes import rows as rows_mod
    if desc is None:
        desc = sort != "old"
    c = db.connect()
    w, a = f.where()
    row = rows_mod.row_sql(fields)
    if row is None:
        raise HTTPException(400, "The gallery cannot be arranged in rows by those fields.")
    ranked = rows_mod.ranked(c, f, w, a, fields, sort, desc)
    cuts = rows_mod.pages(ranked, min_rows, min_images)
    page = min(page, len(cuts) - 1)
    keys = [k for k, _ in ranked[cuts[page][0]:cuts[page][1]]]
    total = sum(n for _, n in ranked)
    if not keys and not waiting.shown(f):
        return {"total": total, "items": [], "pages": len(cuts), "page": page}
    at = {k: i for i, k in enumerate(keys)}
    card = cards(c)
    order = f.keys(sort, desc)
    found: list = []
    for i in range(0, len(keys), 500):  # SQLite's limit on parameters
        part = keys[i:i + 500]
        q = f"SELECT {card_cols()}, {row} AS rk_{waiting.key_cols(order)} FROM images WHERE {w} AND {row} IN ({','.join('?' * len(part))}) ORDER BY {f.order(sort, desc)}"
        found += c.execute(q, a + part).fetchall()
    fresh: list = []  # rows only waiting jobs have
    if waiting.shown(f):
        wj, aj = waiting.where(f)
        jobs = c.execute(f"SELECT {card_cols()}, {row} AS rk_{waiting.key_cols(order)} FROM {waiting.source(c)} WHERE {wj} ORDER BY {f.order(sort, desc)}", aj).fetchall()
        found = waiting.among(found, [j for j in jobs if j["rk_"] in at], order)
        known = {k for k, _ in ranked}
        # a row no image is in yet has no place among the pages: with the newest first it is the newest (the first
        # page, at the top); in any other order it is at the end of the last page
        top = order[0][0] == "made_at" and order[0][1]
        if page == (0 if top else len(cuts) - 1):
            new = list(dict.fromkeys(j["rk_"] for j in jobs if j["rk_"] not in known))
            shift = len(new) if top else 0
            at = {k: i + shift for k, i in at.items()} | {k: (i if top else len(at) + i) for i, k in enumerate(new)}
            fresh = [j for j in jobs if j["rk_"] not in known]
    out = [(at[r["rk_"]], card(r) | {"row": at[r["rk_"]]}) for r in [*found, *fresh]]
    out.sort(key=lambda x: x[0])  # by row; within one, as the query gave them (the gallery's order)
    return {"total": total, "items": [x[1] for x in out], "pages": len(cuts), "page": page}


def _in_images(f, sort: str, desc: bool | None, limit: int, offset: int) -> dict:
    """A page of images, the next limit after offset. With the waiting jobs asked for, each is placed among the
    page's images by the gallery's order: the jobs are no part of what makes a page."""
    c, limit = db.connect(), min(limit, 1000)
    w, a = f.where()
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    order, jobs = f.keys(sort, desc), waiting.shown(f)
    # the page's ids first (from the indexes), then the cards: their looked-up columns only for the page's rows
    # (with jobs to place, one image more: the next page's first, which says where this page's jobs end)
    rows = c.execute(f"""SELECT {card_cols()}{waiting.key_cols(order)} FROM images WHERE id IN (SELECT id FROM images WHERE {w} ORDER BY {f.order(sort, desc)} LIMIT ? OFFSET ?)
                         ORDER BY {f.order(sort, desc)}""", a + [limit + (1 if jobs else 0), offset]).fetchall()
    if jobs:
        nxt, rows = rows[limit:], rows[:limit]
        wj, aj = waiting.where(f)
        queued = c.execute(f"SELECT {card_cols()}{waiting.key_cols(order)} FROM {waiting.source(c)} WHERE {wj} ORDER BY {f.order(sort, desc)}", aj).fetchall()
        rows = waiting.among(rows + nxt, queued, order)
        if nxt:  # what comes after the next page's first image is a later page's
            rows = rows[:next(i for i, r in enumerate(rows) if r["id"] == nxt[0]["id"])]
        if offset:  # what comes before this page's first image was the page before's
            rows = rows[next((i for i, r in enumerate(rows) if not waiting.is_job(r)), len(rows)):]
    card = cards(c)
    return {"total": total, "items": [card(r) for r in rows]}


class StillIn(BaseModel):
    ids: list[int] = []  # the cards shown that changed


@router.post("/api/images/still", response_model=S.ImagesStill)
def images_still(body: StillIn, f: ImageFilter = Depends(image_filter)):
    """Cards just changed (stars, a collection, any attribute), as they are now, and which of them no longer match
    the filters: the gallery keeps those in place, dimmed, until it is next refreshed."""
    c = db.connect()
    ids = body.ids[:1000]  # the gallery's pages shown
    if not ids:
        return {"items": [], "out": []}
    marks = ",".join("?" * len(ids))
    w, a = f.where()
    inside = {r[0] for r in c.execute(f"SELECT id FROM images WHERE id IN ({marks}) AND {w}", ids + a)}
    rows = c.execute(f"SELECT {card_cols()} FROM images WHERE id IN ({marks}) AND {in_space()}", ids).fetchall()
    if any(i < 0 for i in ids):  # waiting jobs' cards (waiting.py)
        if waiting.shown(f):
            wj, aj = waiting.where(f)
            inside |= {r[0] for r in c.execute(f"SELECT id FROM {waiting.source(c)} WHERE id IN ({marks}) AND {wj}", ids + aj)}
        rows += c.execute(f"SELECT {card_cols()} FROM {waiting.source(c)} WHERE id IN ({marks}) AND {in_space()}", ids).fetchall()
    card = cards(c)
    items = [card(r) for r in rows]
    return {"items": items, "out": [x["id"] for x in items if x["id"] not in inside]}


@router.get("/api/images/ids", response_model=S.ImageIds)
def image_ids(f: ImageFilter = Depends(image_filter), sort: str = "made", desc: bool | None = None, limit: int = 1000):
    """Every image shown (not just a page) that has a ComfyUI workflow, for a batch: {ids (the first limit), usable}."""
    c = db.connect()
    w, a = f.where()
    usable = c.execute(f"SELECT COUNT(*) FROM images WHERE {w} AND graph_json IS NOT NULL", a).fetchone()[0]
    ids = [r[0] for r in c.execute(f"SELECT id FROM images WHERE {w} AND graph_json IS NOT NULL ORDER BY {f.order(sort, desc)} LIMIT ?",
                                   a + [min(limit, 1000)])]
    return {"ids": ids, "usable": usable}


@router.get("/api/prompt-nav", response_model=list[S.NavPrompt])
def prompt_nav(f: ImageFilter = Depends(image_filter), axis: str = ""):
    """Exact prompts in the current filters (without focus), with how much each has to compare along an axis."""
    f.focus = ""
    return facets.prompt_nav(db.connect(), f, axis)


@router.get("/api/images/{iid}", response_model=S.ImageDetail)
def image_detail(iid: int):
    c = db.connect()
    r = c.execute(f"""SELECT *, coalesce({MINE}, 0) AS stars, {auto_sql()} AS auto, {SCORE('aesthetic')} AS aesthetic, {SCORE('match')} AS match,
                      (SELECT state FROM auto WHERE image_id=images.id) AS auto_state, (SELECT reason FROM auto WHERE image_id=images.id) AS auto_reason{attribute_cols()}
                      FROM {waiting.source(c) if iid < 0 else "images"} WHERE id=? AND {in_space()}""", (iid,)).fetchone()  # (a negative id: a waiting job's card)
    if not r:
        raise HTTPException(404)
    card = cards(c)
    d = card(r)
    d.update(positive=r["positive"], positive_g=r["positive_g"], positive_l=r["positive_l"], negative=r["negative"],
             sha256=r["sha256"], size=r["size"], full_path=r["path"], denoise=r["denoise"], made_at=r["made_at"],
             aesthetic=r["aesthetic"], match=r["match"], auto_reason=r["auto_reason"],
             graph_nodes=len(json.loads(r["graph_json"])) if r["graph_json"] else 0)
    if r["has_meta"]:  # settings some families have and the index doesn't keep
        try:
            m = comfymeta.parse_graph(json.loads(r["graph_json"]))
            d.update(guidance=m["guidance"], shift=m["shift"])
        except Exception:
            pass
    from ..inspection import store as inspections
    d["inspections"] = inspections.of(c, r["sha256"], r["profile"])
    if not d.get("making"):  # a job's image, not generated yet, has no file to place
        d["target"] = rel(str(naming.place(prefs.sorted_dir(settings), Path(r["path"]), r["collection"]) / naming.file_name(r["sha256"], Path(r["path"]).suffix)))
    return d


@router.get("/api/images/{iid}/graph", response_model=S.Json | None)
def image_graph(iid: int):
    c = db.connect()
    r = c.execute(f"SELECT graph_json FROM {waiting.source(c) if iid < 0 else 'images'} WHERE id=? AND {in_space()}", (iid,)).fetchone()  # (a negative id: a waiting job's card)
    if not r:
        raise HTTPException(404)
    return Response(r["graph_json"] or "null", media_type="application/json")


class Shown(BaseModel):
    id: int
    v: str  # the content version the page showed (card "v")


class DeleteIn(BaseModel):
    items: list[Shown]
    for_good: bool = False  # deleted at once, not kept in the trash


class RateIn(BaseModel):
    ids: list[int]
    stars: int = Field(ge=0, le=5)  # 0: no rating


@router.post("/api/images/rate", response_model=S.Rated, dependencies=[may.adds])
def rate_images(body: RateIn):
    """Your stars for these images of your space (rating.py)."""
    c = db.connect()
    P = users.profile_id()
    return {"rated": rating.rate(c, P, own_ids(c, body.ids), body.stars, jobs=waiting.jobs_of(c, body.ids, P)), "stars": body.stars}


@router.post("/api/images/delete", response_model=S.Deleted)
def delete_images(body: DeleteIn):
    """Images to the trash (trash.py), or deleted for good at once (for_good). Only what the page showed: for good
    too, as the same checks are made first (the file is the one shown, and not in a read-only folder)."""
    c, profile = db.connect(), users.profile_id()
    r = trash.delete(c, settings, profile, [(it.id, it.v) for it in body.items])
    gone = trash.destroy(c, settings, profile, [it.id for it in body.items]) if body.for_good else {}
    return {**r, **gone, "trash": rel(str(r["trash"]))}


class TrashIn(BaseModel):
    ids: list[int] = []
    all: bool = False  # everything in the trash


@router.post("/api/images/restore", response_model=S.Restored)
def restore_images(body: TrashIn):
    """Trashed images back in the gallery, each file to where it was."""
    return trash.restore(db.connect(), settings, users.profile_id(), None if body.all else body.ids)


@router.post("/api/images/destroy", response_model=S.Destroyed)
def destroy_images(body: TrashIn):
    """Trashed images deleted for good. The collections nothing uses any more are offered for deleting (the page)."""
    return trash.destroy(db.connect(), settings, users.profile_id(), None if body.all else body.ids)


def _file(iid: int, v: str = "") -> tuple[Path, str]:
    r = db.connect().execute(f"SELECT path, sha256 FROM images WHERE id=? AND {in_space()}", (iid,)).fetchone()
    if r and v and not r["sha256"].startswith(v):
        raise HTTPException(404, "The image file has changed. Reload the page.")
    if not r or not Path(r["path"]).exists():
        raise HTTPException(404, "The image file was not found. Rescan the library.")
    return Path(r["path"]), r["sha256"]


@router.get("/preview/{iid}")
def preview(iid: int, v: str = ""):
    """The image at a small screen's size (thumbs.PREVIEW), for a phone: a fraction of the file. The file itself: /file."""
    p, sha = _file(iid, v)
    try:
        return FileResponse(thumbs.make(settings.thumb_dir, p, sha, thumbs.PREVIEW), media_type="image/webp", headers=_cache(v))
    except Exception:  # noqa: BLE001 - no smaller picture can be made of it: the file itself
        return FileResponse(p, headers={"Cache-Control": "no-store"})


def _cache(v: str) -> dict:
    # a URL with the version names one content forever; without it, the browser must ask again
    return {"Cache-Control": "max-age=31536000, immutable" if v else "no-cache"}


@router.get("/file/{iid}")
@router.get("/file/{iid}/{name}")  # the same, named: ComfyUI calls a dropped image by its URL's file name
def file(iid: int, v: str = "", name: str = ""):
    p, _ = _file(iid, v)
    return FileResponse(p, headers=_cache(v))


@router.get("/thumb/{iid}")
def thumb(iid: int, v: str = ""):
    p, sha = _file(iid, v)
    try:
        small = thumbs.make(settings.thumb_dir, p, sha)
    except Exception:  # noqa: BLE001 - a file no thumbnail can be made of: the file itself, not kept by the browser
        return FileResponse(p, headers={"Cache-Control": "no-store"})
    return FileResponse(small, media_type="image/webp", headers=_cache(v))
