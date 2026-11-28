"""The image list, one image's details, its files, deleting, and the prompt navigator."""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from PIL import Image
from pydantic import BaseModel

from .. import db, facets, naming
from ..context import rel, settings
from ..query import CARD_COLS, ORDER, ImageFilter, card, image_filter

router = APIRouter()


@router.get("/api/images")
def images(f: ImageFilter = Depends(image_filter), sort: str = "new", limit: int = 200, offset: int = 0):
    c = db.connect()
    w, a = f.where()
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    rows = c.execute(f"SELECT {CARD_COLS} FROM images WHERE {w} ORDER BY {ORDER.get(sort, ORDER['new'])} LIMIT ? OFFSET ?",
                     a + [min(limit, 1000), offset]).fetchall()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    return {"total": total, "items": [card(r, al, pal) for r in rows]}


@router.get("/api/prompt-nav")
def prompt_nav(f: ImageFilter = Depends(image_filter), axis: str = ""):
    """Exact prompts in the current filters (without focus), with how much each has to compare along an axis."""
    f.focus = ""
    return facets.prompt_nav(db.connect(), f, axis)


@router.get("/api/images/{iid}")
def image_detail(iid: int):
    c = db.connect()
    r = c.execute("SELECT * FROM images WHERE id=?", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    al, pal = db.aliases(c), db.prompt_aliases(c)
    d = card(r, al, pal)
    d.update(positive=r["positive"], positive_g=r["positive_g"], positive_l=r["positive_l"], negative=r["negative"],
             sha256=r["sha256"], size=r["size"], full_path=r["path"], denoise=r["denoise"], made_at=r["made_at"],
             graph_nodes=len(json.loads(r["graph_json"])) if r["graph_json"] else 0)
    if r["has_meta"]:
        d["target"] = rel(str(naming.target_dir(r, settings.sorted_dir, al, pal) / (naming.base_name(r) + "_NNNNN" + Path(r["path"]).suffix)))
    return d


@router.get("/api/images/{iid}/graph")
def image_graph(iid: int):
    r = db.connect().execute("SELECT graph_json FROM images WHERE id=?", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    return Response(r["graph_json"] or "null", media_type="application/json")


class IdsIn(BaseModel):
    ids: list[int]


@router.post("/api/images/delete")
def delete_images(body: IdsIn):
    """Move files to <first scan folder>/.trash/<time>/ (the scanner skips hidden folders) and forget them."""
    c = db.connect()
    trash = settings.scan_dirs[0] / ".trash" / time.strftime("%Y%m%d-%H%M%S")
    moved, gone = 0, 0
    for iid in body.ids:
        r = c.execute("SELECT path FROM images WHERE id=?", (iid,)).fetchone()
        if not r:
            continue
        src = Path(r["path"])
        if src.exists():
            trash.mkdir(parents=True, exist_ok=True)
            dst, n = trash / src.name, 1
            while dst.exists():
                dst, n = trash / f"{src.stem}~{n}{src.suffix}", n + 1
            try:
                os.rename(src, dst)
            except OSError:
                shutil.move(str(src), str(dst))
            moved += 1
        else:
            gone += 1
        c.execute("DELETE FROM images WHERE id=?", (iid,))
    c.commit()
    return {"trashed": moved, "already_gone": gone, "trash": rel(str(trash))}


def _file(iid: int) -> tuple[Path, str]:
    r = db.connect().execute("SELECT path, sha256 FROM images WHERE id=?", (iid,)).fetchone()
    if not r or not Path(r["path"]).exists():
        raise HTTPException(404, "file not found (moved outside the app? run a scan)")
    return Path(r["path"]), r["sha256"]


@router.get("/file/{iid}")
def file(iid: int):
    p, _ = _file(iid)
    return FileResponse(p, headers={"Cache-Control": "max-age=3600"})


@router.get("/thumb/{iid}")
def thumb(iid: int):
    p, sha = _file(iid)
    t = settings.thumb_dir / sha[:2] / f"{sha}.webp"
    if not t.exists():
        t.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(p) as im:
            im.thumbnail((448, 448))
            im.convert("RGB").save(t, "WEBP", quality=82)
    return FileResponse(t, media_type="image/webp", headers={"Cache-Control": "max-age=86400"})
