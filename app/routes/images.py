"""The image list, one image's details, its files, deleting, and the prompt navigator."""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .. import attributes, auto, comfymeta, context, db, events, facets, labels, may, naming, prefs, thumbs, users
from .. import making as making_mod
from ..attributes import storage
from ..scanner import sha256_file
from ..context import rel, settings
from ..query import MINE, SCORE, ImageFilter, auto_sql, card, card_cols, image_filter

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
def images(f: ImageFilter = Depends(image_filter), sort: str = "made", desc: bool | None = None, limit: int = 200, offset: int = 0, making: str = "",
           rows: str = "", page: int = 0, min_rows: int = 10, min_images: int = 200):
    """A page of the gallery, sorted by an attribute (sort: its key; desc: falling, the default). making: the job
    whose image is being made: listed too, where it will be once it arrives (app/making.py), marked with the job's id.
    rows: the fields of the gallery's rows (a group, the Matrix's rows), comma-separated. With them a page is whole
    rows in the gallery's order (app/attributes/rows.py), page its number; limit and offset are not used."""
    if rows:
        return _in_rows(f, sort, desc, [k for k in rows.split(",") if k][:3], max(0, page), max(1, min_rows), max(1, min_images), making)
    return _in_images(f, sort, desc, limit, offset, making)


def _in_rows(f, sort: str, desc: bool | None, fields: list[str], page: int, min_rows: int, min_images: int, making: str) -> dict:
    from ..attributes import rows as rows_mod
    if desc is None:
        desc = sort != "old"
    c = db.connect()
    w, a = f.where()
    row = rows_mod.row_sql(fields)
    if row is None:
        raise HTTPException(400, "The gallery cannot be arranged in rows by those fields.")
    ranked = rows_mod.ranked(c, f, w, a, fields, sort, desc)
    if making:
        # the image being made is listed as if it were there; by when generated it is the newest of all, so its
        # row is first (last, ascending). The database is held only while this page is read.
        with making_mod.as_if_made(making, users.profile_id()) as (h, fake):
            if fake is not None:
                ranked = _with_making(h, fake, ranked, f, w, a, row, fields, sort, desc)
            return _rows_page(h, fake, making, ranked, f, w, a, row, sort, desc, page, min_rows, min_images)
    return _rows_page(c, None, "", ranked, f, w, a, row, sort, desc, page, min_rows, min_images)


def _with_making(h, fake: int, ranked: list, f, w: str, a: list, row: str, fields: list[str], sort: str, desc: bool) -> list:
    from ..attributes import rows as rows_mod
    got = h.execute(f"SELECT {row} FROM images WHERE ({w}) AND id = ?", [*a, fake]).fetchone()
    if got is None:  # not among the images the filters show
        return ranked
    key, had = got[0], dict(ranked)
    rest = [(k, n) for k, n in ranked if k != key]
    if sort in ("new", "old", "", "made"):
        at = 0 if desc else len(rest)
    elif key in had:
        at = [k for k, _ in ranked].index(key)
    else:  # a row of its own, placed by its value: the rows worked out again with it (this once, not kept)
        order = [k for k, _ in rows_mod.ranked(h, f, w, a, fields, sort, desc)]
        at = sum(1 for k in order[:order.index(key)] if k in had) if key in order else len(rest)
    return rest[:at] + [(key, had.get(key, 0) + 1)] + rest[at:]


def _rows_page(c, fake: int | None, making: str, ranked: list, f, w: str, a: list, row: str, sort: str, desc: bool,
               page: int, min_rows: int, min_images: int) -> dict:
    from ..attributes import rows as rows_mod
    cuts = rows_mod.pages(ranked, min_rows, min_images)
    page = min(page, len(cuts) - 1)
    keys = [k for k, _ in ranked[cuts[page][0]:cuts[page][1]]]
    total = sum(n for _, n in ranked)
    if not keys:
        return {"total": total, "items": [], "pages": len(cuts), "page": page}
    at = {k: i for i, k in enumerate(keys)}
    al, pal = db.aliases(c), db.prompt_aliases(c)
    out = []
    for i in range(0, len(keys), 500):  # SQLite's limit on parameters
        part = keys[i:i + 500]
        q = f"SELECT {card_cols()}, {row} AS rk_ FROM images WHERE {w} AND {row} IN ({','.join('?' * len(part))}) ORDER BY {f.order(sort, desc)}"
        out += [(at[r["rk_"]], card(r, al, pal) | {"row": at[r["rk_"]]} | ({"making": making} if fake is not None and r["id"] == fake else {}))
                for r in c.execute(q, a + part).fetchall()]
    out.sort(key=lambda x: x[0])  # by row; within one, as the query gave them (the gallery's order)
    return {"total": total, "items": [x[1] for x in out], "pages": len(cuts), "page": page}


def _in_images(f, sort: str, desc: bool | None, limit: int, offset: int, making: str) -> dict:
    """A page of images, the next limit after offset."""
    c, limit = db.connect(), min(limit, 1000)
    w, a = f.where()
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    # the page's ids first (from the indexes), then the cards: their looked-up columns only for the page's rows
    rows = c.execute(f"""SELECT {card_cols()} FROM images WHERE id IN (SELECT id FROM images WHERE {w} ORDER BY {f.order(sort, desc)} LIMIT ? OFFSET ?)
                         ORDER BY {f.order(sort, desc)}""", a + [limit, offset]).fetchall()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    items = [card(r, al, pal) for r in rows]
    if making:
        # the image being made, put among this page's rows only: the database is held for three small lookups,
        # not for the page's own queries
        with making_mod.as_if_made(making, users.profile_id()) as (h, fake):
            if fake is not None and h.execute(f"SELECT 1 FROM images WHERE ({w}) AND id = ?", [*a, fake]).fetchone():
                ids = [r["id"] for r in rows]
                among = [r[0] for r in h.execute(f"SELECT id FROM images WHERE id IN ({','.join('?' * (len(ids) + 1))}) ORDER BY {f.order(sort, desc)}", [*ids, fake])]
                at = among.index(fake)
                total += 1
                if (at > 0 or offset == 0) and (at < len(ids) or len(ids) < limit):  # not an earlier page's, nor a later one's
                    row = h.execute(f"SELECT {card_cols()} FROM images WHERE id = ?", (fake,)).fetchone()
                    items.insert(at, card(row, db.aliases(h), db.prompt_aliases(h)) | {"making": making})
                    del items[limit:]
    return {"total": total, "items": items}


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
    al, pal = db.aliases(c), db.prompt_aliases(c)
    items = [card(r, al, pal) for r in rows]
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
                      (SELECT state FROM auto WHERE image_id=images.id) AS auto_state, (SELECT reason FROM auto WHERE image_id=images.id) AS auto_reason,
                      {labels.EFF_COLL} AS collection, {labels.EFF_TAGS} AS tags,
                      ({labels.OWN_COLL} IS NOT NULL) AS own_collection, {labels.OWN_TAGS} AS own_tags{storage.card_columns([a for a in attributes.all() if a.hooks.stored])}
                      FROM images WHERE id=? AND {in_space()}""", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    al, pal = db.aliases(c), db.prompt_aliases(c)
    d = card(r, al, pal)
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
    d["target"] = rel(str(naming.place(prefs.sorted_dir(settings), Path(r["path"]), r["collection"]) / naming.file_name(r["sha256"], Path(r["path"]).suffix)))
    return d


@router.get("/api/images/{iid}/graph", response_model=S.Json | None)
def image_graph(iid: int):
    r = db.connect().execute(f"SELECT graph_json FROM images WHERE id=? AND {in_space()}", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    return Response(r["graph_json"] or "null", media_type="application/json")


class Shown(BaseModel):
    id: int
    v: str  # the content version the page showed (card "v")


class DeleteIn(BaseModel):
    items: list[Shown]


class RateIn(BaseModel):
    ids: list[int]
    stars: int = Field(ge=0, le=5)  # 0: no rating


@router.post("/api/images/rate", response_model=S.Rated, dependencies=[may.adds])
def rate_images(body: RateIn):
    c = db.connect()
    ids = own_ids(c, body.ids)
    shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE id IN ({','.join('?' * len(ids))})", ids)] if ids else []
    if body.stars:  # yours, in this space
        storage.put(c, "stars", users.profile_id(), "image", shas, [body.stars])
    else:
        storage.drop_own(c, "stars", users.profile_id(), shas)
    c.commit()
    events.emit("image.changed", users.profile_id(), ids=ids, what="stars")
    auto.rated(c, ids, body.stars, context.comfy_client)  # this space's images only
    return {"rated": len(shas), "stars": body.stars}


@router.post("/api/images/delete", response_model=S.Deleted)
def delete_images(body: DeleteIn):
    """Move files to <first scan folder>/.trash/<time>/ (the scanner skips hidden folders); the images stay in
    the database, in the trash (missing = 2: the gallery's Trash view, where they are restored or deleted for
    good). Only what the page showed: a file whose content isn't the version on screen is left alone."""
    c = db.connect()
    trash = settings.scan_dirs[0] / ".trash" / time.strftime("%Y%m%d-%H%M%S")
    moved, gone, changed, kept = 0, 0, 0, 0
    now, trashed, deleted = time.time(), [], []
    for it in body.items:
        r = c.execute(f"SELECT path, sha256 FROM images WHERE id=? AND {in_space()}", (it.id,)).fetchone()
        if not r or not it.v or not r["sha256"].startswith(it.v):
            changed += 1
            continue
        src = Path(r["path"])
        if any(src.is_relative_to(d) for d in settings.read_only):  # images from before: never changed here
            kept += 1
            continue
        if src.exists():
            if not sha256_file(src).startswith(it.v):  # overwritten since the last scan
                changed += 1
                continue
            trash.mkdir(parents=True, exist_ok=True)
            dst, n = trash / src.name, 1
            while dst.exists():
                dst, n = trash / f"{src.stem}~{n}{src.suffix}", n + 1
            try:
                os.rename(src, dst)
            except OSError:
                shutil.move(str(src), str(dst))
            c.execute("UPDATE images SET path=?, origin=?, missing=2, trashed=? WHERE id=?", (str(dst), str(src), now, it.id))
            c.commit()  # file by file: where each file is, is always what the database says
            trashed.append(it.id)
            moved += 1
        else:
            gone += 1
            deleted.append(it.id)
            c.execute("DELETE FROM images WHERE id=?", (it.id,))
    c.commit()
    for ids, how in ((trashed, "trashed"), (deleted, "deleted")):
        if ids:
            events.emit("image.gone", users.profile_id(), ids=ids, how=how)
    return {"trashed": moved, "already_gone": gone, "changed": changed, "read_only": kept, "trash": rel(str(trash))}


class TrashIn(BaseModel):
    ids: list[int] = []
    all: bool = False  # everything in the trash


def _trashed(c, body: TrashIn):
    if body.all:
        return c.execute(f"SELECT id, path, origin, sha256 FROM images WHERE missing=2 AND {in_space()}").fetchall()
    q = ",".join("?" * len(body.ids))
    return c.execute(f"SELECT id, path, origin, sha256 FROM images WHERE missing=2 AND {in_space()} AND id IN ({q})", body.ids).fetchall() if body.ids else []


@router.post("/api/images/restore", response_model=S.Restored)
def restore_images(body: TrashIn):
    """Trashed images back: each file to where it was (or to the staging folder, to be filed again, when that
    place is taken), and the image back in the gallery."""
    c = db.connect()
    restored, gone, back, lost = 0, 0, [], []
    for r in _trashed(c, body):
        src = Path(r["path"])
        if not src.exists():
            gone += 1
            lost.append(r["id"])
            c.execute("DELETE FROM images WHERE id=?", (r["id"],))
            continue
        dst = Path(r["origin"]) if r["origin"] and not Path(r["origin"]).exists() else settings.staging_dir / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        while dst.exists():
            dst = dst.with_name(f"{dst.stem}~{dst.suffix}")
        try:
            os.rename(src, dst)
        except OSError:
            shutil.move(str(src), str(dst))
        c.execute("UPDATE images SET path=?, origin=NULL, missing=0, trashed=NULL WHERE id=?", (str(dst), r["id"]))
        c.commit()
        back.append(r["id"])
        restored += 1
    c.commit()
    if back:
        events.emit("image.restored", users.profile_id(), ids=back)
    if lost:
        events.emit("image.gone", users.profile_id(), ids=lost, how="deleted")
    _tidy(settings.scan_dirs[0] / ".trash")
    return {"restored": restored, "gone": gone}


@router.post("/api/images/destroy", response_model=S.Destroyed)
def destroy_images(body: TrashIn):
    """Trashed images deleted for good: the files removed, the images forgotten."""
    c = db.connect()
    n, ids, shas = 0, [], []
    for r in _trashed(c, body):
        Path(r["path"]).unlink(missing_ok=True)
        c.execute("DELETE FROM images WHERE id=?", (r["id"],))
        c.commit()  # file by file: a failure halfway leaves no file gone with its image still listed
        ids.append(r["id"])
        shas.append(r["sha256"])
        n += 1
    if ids:
        events.emit("image.gone", users.profile_id(), ids=ids, shas=shas, how="deleted")  # what was kept about them goes too (listeners/purge.py)
    _tidy(settings.scan_dirs[0] / ".trash")
    return {"destroyed": n}


def _tidy(trash: Path) -> None:
    """The trash's empty batch folders removed."""
    if not trash.is_dir():
        return
    for d in sorted(trash.iterdir(), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()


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
