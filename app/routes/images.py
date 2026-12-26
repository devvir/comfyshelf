"""The image list, one image's details, its files, deleting, and the prompt navigator."""
from __future__ import annotations

import hashlib
import itertools

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .. import artifacts, comfymeta, db, facets, may, media, naming, prefs, rating, thumbs, trash, users, waiting
from ..context import rel, settings
from ..query import APPLIED_FROM, APPLIED_WITH, EXTENDED_FROM, FILM, MINE, SCORE, ImageFilter, attribute_cols, auto_sql, card_cols, cards, image_filter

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
           rows: str = "", page: int = 0, min_rows: int = 10, min_images: int = 200, custom: str = ""):
    """A page of the gallery, sorted by an attribute (sort: its key; desc: falling, the default). A job that is running is
    among them, as the image it is making (app/placeholders.py). The jobs that wait are read only when the filter asks
    for them (queued: app/waiting.py); they then count in pages as images do, but not in total (the images).
    rows: the fields of the gallery's rows (a group, the Matrix's rows), comma-separated. With them a page is whole
    rows in the gallery's order (app/attributes/rows.py), page its number; limit and offset are not used.
    sort "custom": the rows in the order the user dragged them to (custom: their row_id, comma-separated, as the cards
    give them), then every other row, the newest first. Within a row, and without rows, the newest first."""
    order = [x for x in custom.split(",") if x] if sort == "custom" else None
    if sort == "custom":
        sort, desc = "made", True
    if rows:
        return _in_rows(f, sort, desc, [k for k in rows.split(",") if k][:3], max(0, page), max(1, min_rows), max(1, min_images), order)
    return _in_images(f, sort, desc, limit, offset)


def row_id(key) -> str:
    """A row's short name, for the page to keep a custom order of rows by (a row's key can be long)."""
    return hashlib.sha1(str(key).encode()).hexdigest()[:8]


def _in_rows(f, sort: str, desc: bool | None, fields: list[str], page: int, min_rows: int, min_images: int,
             custom: list[str] | None = None) -> dict:
    from ..attributes import rows as rows_mod
    if desc is None:
        desc = sort != "old"
    c = db.connect()
    w, a = f.where()
    row = rows_mod.row_sql(fields)
    if row is None:
        raise HTTPException(400, "The gallery cannot be arranged in rows by those fields.")
    ranked = rows_mod.ranked(c, f, w, a, fields, sort, desc)
    total = sum(n for _, n in ranked)  # the images: the jobs are not counted as images, though they count in pages
    order = f.keys(sort, desc)
    jobs_in: dict = {}  # the waiting jobs shown: how many in each row
    if waiting.shown(f):
        # a waiting job counts in its row, as an image does; a row only jobs have is placed as the newest (first) with
        # the newest first, and after the rest in any other order. Then pages are cut over both, so no page holds
        # more than its rows
        wj, aj = waiting.where(f)
        for (k,) in c.execute(f"SELECT {row} FROM {waiting.source(c)} WHERE {wj} ORDER BY {f.order(sort, desc)}", aj):
            jobs_in[k] = jobs_in.get(k, 0) + 1
        known = {k for k, _ in ranked}
        fresh = [(k, 0) for k in jobs_in if k not in known]
        top = order[0][0] == "made_at" and order[0][1]
        ranked = [(k, n + jobs_in.get(k, 0)) for k, n in ((fresh + ranked) if top else (ranked + fresh))]
    if custom is not None:  # the rows the user placed, in their order; the rest after them, as ranked
        at_ = {r: i for i, r in enumerate(custom)}
        placed = sorted((x for x in ranked if row_id(x[0]) in at_), key=lambda x: at_[row_id(x[0])])
        ranked = placed + [x for x in ranked if row_id(x[0]) not in at_]
    cuts = rows_mod.pages(ranked, min_rows, min_images)
    page = min(page, len(cuts) - 1)
    before = [0, *itertools.accumulate(n for _, n in ranked)]
    where_ = {"starts": [before[a] for a, _ in cuts], "offset": before[cuts[page][0]], "jobs": sum(jobs_in.values())}
    keys = [k for k, _ in ranked[cuts[page][0]:cuts[page][1]]]
    if not keys:
        return {"total": total, "items": [], "pages": len(cuts), "page": page, **where_}
    at = {k: i for i, k in enumerate(keys)}
    card = cards(c)
    found: list = []
    for i in range(0, len(keys), 500):  # SQLite's limit on parameters
        part = keys[i:i + 500]
        q = f"SELECT {card_cols()}, {row} AS rk_{waiting.key_cols(order)} FROM images WHERE {w} AND {row} IN ({','.join('?' * len(part))}) ORDER BY {f.order(sort, desc)}"
        found += c.execute(q, a + part).fetchall()
    with_jobs = [k for k in keys if k in jobs_in]
    if with_jobs:
        wj, aj = waiting.where(f)
        jobs: list = []
        for i in range(0, len(with_jobs), 500):
            part = with_jobs[i:i + 500]
            jobs += c.execute(f"""SELECT {card_cols()}, {row} AS rk_{waiting.key_cols(order)} FROM {waiting.source(c)}
                                  WHERE {wj} AND {row} IN ({','.join('?' * len(part))}) ORDER BY {f.order(sort, desc)}""", aj + part).fetchall()
        by_row: dict = {}
        for r in found:
            by_row.setdefault(r["rk_"], ([], []))[0].append(r)
        for r in jobs:
            by_row.setdefault(r["rk_"], ([], []))[1].append(r)
        found = [r for k in keys if k in by_row for r in waiting.among(*by_row[k], order)]  # within a row, the gallery's order
    out = [(at[r["rk_"]], card(r) | {"row": at[r["rk_"]], "row_id": row_id(r["rk_"])}) for r in found]
    out.sort(key=lambda x: x[0])  # by row; within one, as the query gave them (the gallery's order)
    return {"total": total, "items": [x[1] for x in out], "pages": len(cuts), "page": page, **where_}


def _in_images(f, sort: str, desc: bool | None, limit: int, offset: int) -> dict:
    """A page of the gallery: the next limit after offset. With the waiting jobs asked for, images and jobs are one
    list in the gallery's order, and pages are cut over both: a page never holds more than limit cards, however many
    jobs wait."""
    c, limit = db.connect(), max(1, min(limit, 1000))
    w, a = f.where()
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    order, osql = f.keys(sort, desc), f.order(sort, desc)
    kcols = waiting.key_cols(order)
    card = cards(c)
    if not waiting.shown(f):
        # the page's ids first (from the indexes), then the cards: their looked-up columns only for the page's rows
        rows = c.execute(f"""SELECT {card_cols()} FROM images WHERE id IN (SELECT id FROM images WHERE {w} ORDER BY {osql} LIMIT ? OFFSET ?)
                             ORDER BY {osql}""", a + [limit, offset]).fetchall()
        return {"total": total, "items": [card(r) for r in rows], "pages": max(1, -(-total // limit)), "offset": offset}
    # the jobs' order values only (a few columns each), then where this page starts in each list: jo jobs and
    # offset - jo images come before it (the merge's own rule: an image first, unless a job comes strictly before it)
    wj, aj = waiting.where(f)
    jk = c.execute(f"SELECT id{kcols} FROM {waiting.source(c)} WHERE {wj} ORDER BY {osql}", aj).fetchall()
    n_j = len(jk)
    lo, hi = max(0, offset - total), min(offset, n_j)
    # the images that may be the last one before the page (offset - hi - 1 to offset - lo - 1), their order values only
    base = max(0, offset - hi - 1)
    ik = c.execute(f"SELECT id{kcols} FROM images WHERE {w} ORDER BY {osql} LIMIT ? OFFSET ?", a + [offset - lo - base, base]).fetchall() if hi > lo else []
    while lo < hi:  # the smallest jo whose next job does not come before the image just taken
        jo = (lo + hi) // 2
        io = offset - jo
        prev = ik[io - 1 - base] if io > 0 and 0 <= io - 1 - base < len(ik) else None
        if prev is not None and jo < n_j and waiting._before(jk[jo], prev, order):
            lo = jo + 1  # that job comes before an image already taken: more jobs are before the page
        else:
            hi = jo
    jo, io = lo, offset - lo
    ims = c.execute(f"""SELECT {card_cols()}{kcols} FROM images WHERE id IN (SELECT id FROM images WHERE {w} ORDER BY {osql} LIMIT ? OFFSET ?)
                        ORDER BY {osql}""", a + [limit, io]).fetchall()
    ids = [r["id"] for r in jk[jo:jo + limit]]
    jobs = c.execute(f"SELECT {card_cols()}{kcols} FROM {waiting.TABLE} AS images WHERE id IN ({','.join('?' * len(ids))}) ORDER BY {osql}", ids).fetchall() if ids else []
    rows = waiting.among(ims, jobs, order)[:limit]
    return {"total": total, "items": [card(r) for r in rows], "pages": max(1, -(-(total + n_j) // limit)), "offset": offset, "jobs": n_j}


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
                      (SELECT state FROM auto WHERE image_id=images.id) AS auto_state, (SELECT reason FROM auto WHERE image_id=images.id) AS auto_reason, {EXTENDED_FROM} AS extended_from, {APPLIED_FROM} AS applied_from, {APPLIED_WITH} AS applied_with, {FILM} AS film{attribute_cols()}
                      FROM {waiting.source(c) if iid < 0 else "images"} WHERE id=? AND {in_space()}""", (iid,)).fetchone()  # (a negative id: a waiting job's card)
    if not r:
        raise HTTPException(404)
    if iid < 0:
        r = {**dict(r), "graph_json": waiting.graph(c, iid)}  # the table does not keep a job's workflow
    card = cards(c)
    d = card(r)
    d.update(positive=r["positive"], positive_g=r["positive_g"], positive_l=r["positive_l"], negative=r["negative"],
             sha256=r["sha256"], size=r["size"], full_path=r["path"], denoise=r["denoise"], made_at=r["made_at"],
             aesthetic=r["aesthetic"], match=r["match"], auto_reason=r["auto_reason"],
             graph_nodes=len(json.loads(r["graph_json"])) if r["graph_json"] else 0)
    if r["has_meta"]:  # settings some families have and the index doesn't keep
        try:
            m = comfymeta.parse_graph(json.loads(r["graph_json"]))
            d.update(guidance=m["guidance"], shift=m["shift"], passes=[p | {"model": comfymeta.strip_ext(p["model"]) if p["model"] else None} for p in m["passes"]],
                     prompts=m["prompts"])
        except Exception:
            pass
    d["facts"] = _facts(c, r, d.get("making"))
    if media.is_video(r["path"]) and not d.get("making"):  # its frames, side by side in the side panel
        d["frames"] = [db.media_url("thumb", r["id"], r["sha256"]).replace(f"/thumb/{r['id']}", f"/frame/{r['id']}/{i}") for i in range(thumbs.FRAMES)]
        d["fps"], d["frame_count"] = media.timing(r["path"])  # its frames, one by one (Trim, the , and . keys)
    from ..inspection import store as inspections
    d["inspections"] = inspections.of(c, r["sha256"], r["profile"])
    job = r["job"] if "job" in r.keys() else None  # (a waiting job's card has none)
    if d.get("making"):  # not made yet: what it will be made from
        d["artifacts"] = len(artifacts.ahead(c, d["making"]))
    else:
        d["artifacts"] = c.execute("SELECT COUNT(*) FROM artifacts WHERE job = ?", (job,)).fetchone()[0] if job else 0
    if not d.get("making"):  # a job's image, not generated yet, has no file to place
        d["target"] = rel(str(naming.place(prefs.sorted_dir(settings), Path(r["path"]), r["collection"]) / naming.file_name(r["sha256"], Path(r["path"]).suffix)))
    return d


def _facts(c, r, making: str | None) -> list[dict]:
    """What else was chosen for the file (facts.py). One described as its source (a template with no prompt of its own:
    Slower, Upscale) also has what was done to it, from its own job."""
    from .. import facts, jobqueue
    from ..attributes import creation
    if not r["graph_json"]:
        return []
    out = facts.of(json.loads(r["graph_json"]))
    own = jobqueue.graph_of(c, making or r["job"]) if making or ("job" in r.keys() and r["job"]) else None
    if own is None and r["applied_with"]:  # its job is no longer in the queue's history: the file keeps it
        try:
            own = comfymeta.read_png(r["path"])[0]
        except (OSError, comfymeta.ParseError):
            pass
    if own and not creation.has_prompt(own):
        out += facts.applied(own)
    return out


@router.get("/api/images/{iid}/graph", response_model=S.Json | None)
def image_graph(iid: int):
    c = db.connect()
    r = c.execute(f"SELECT graph_json FROM {waiting.source(c) if iid < 0 else 'images'} WHERE id=? AND {in_space()}", (iid,)).fetchone()  # (a negative id: a waiting job's card)
    if r is not None and iid < 0:
        r = {"graph_json": waiting.graph(c, iid)}  # the table does not keep a job's workflow: the queue has it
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
    if r and v and not r["sha256"].startswith(v.split("-")[0]):  # (after the content: how a thumbnail is made)
        raise HTTPException(404, "The file has changed. Reload the page.")
    if not r or not Path(r["path"]).exists():
        raise HTTPException(404, "The file was not found. Rescan the library.")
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


@router.get("/frame/{iid}/{i}")
def frame(iid: int, i: int, v: str = ""):
    """One of a video's frames, evenly spaced (thumbs.FRAMES): the side panel shows them side by side."""
    p, sha = _file(iid, v)
    if not 0 <= i < thumbs.FRAMES or not media.is_video(p):
        raise HTTPException(404, "There is no such frame.")
    try:
        return FileResponse(thumbs.frame(settings.thumb_dir, p, sha, i), media_type="image/webp", headers=_cache(v))
    except Exception:  # noqa: BLE001 - a video no frame can be read from
        raise HTTPException(404, "This frame could not be read from the video.") from None


@router.get("/thumb/{iid}")
def thumb(iid: int, v: str = ""):
    p, sha = _file(iid, v)
    try:
        small = thumbs.make(settings.thumb_dir, p, sha)
    except Exception:  # noqa: BLE001 - a file no thumbnail can be made of: the file itself, not kept by the browser
        return FileResponse(p, headers={"Cache-Control": "no-store"})
    return FileResponse(small, media_type="image/webp", headers=_cache(v))
