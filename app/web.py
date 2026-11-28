"""Web server: gallery API, thumbnails, aliases and the scan/move buttons."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from PIL import Image
from pydantic import BaseModel

from . import comfy, comfymeta, config, db, generate, jobs, naming, reindex

settings = config.load()
db.init(settings.db_path)
reindex.migrate()
comfy_client = comfy.Client(settings.comfy_url)


@asynccontextmanager
async def lifespan(_app):
    jobs.auto_loop(settings)
    yield


app = FastAPI(title="ComfyShelf", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"

FILTERS = {  # query param -> column (prompt is handled separately: hashes or "alias:<name>")
    "model": "model", "steps": "steps", "cfg": "cfg", "seed": "seed",
    "sampler": "sampler", "scheduler": "scheduler",
}


def _rel(p: str) -> str:
    for r in settings.scan_dirs:
        rs = str(r).rstrip("/") + "/"
        if p.startswith(rs):
            return p[len(rs):]
    return p


def _where(params: dict) -> tuple[str, list]:
    w, a = ["missing = ?"], [1 if params.get("missing") else 0]
    for key, col in FILTERS.items():
        vals = params.get(key) or []
        if vals:
            if col in ("steps", "seed"):
                vals = [int(v) for v in vals]
            elif col == "cfg":
                vals = [float(v) for v in vals]
            w.append(f"{col} IN ({','.join('?' * len(vals))})")
            a += vals
    pv = params.get("prompt") or []
    if pv:
        hashes = [v for v in pv if not v.startswith("alias:")]
        names = [v[6:] for v in pv if v.startswith("alias:")]
        parts = []
        if hashes:
            parts.append(f"prompt_hash IN ({','.join('?' * len(hashes))})")
            a += hashes
        if names:
            parts.append(f"prompt_hash IN (SELECT hash FROM prompts WHERE alias IN ({','.join('?' * len(names))}))")
            a += names
        w.append("(" + " OR ".join(parts) + ")")
    for l in params.get("lora") or []:
        if l == "(none)":
            w.append("(lora_names = '' OR lora_names IS NULL)")
        else:
            w.append("lora_names LIKE ?")
            a.append(f"%|{l}|%")
    if params.get("q"):
        w.append("(positive LIKE ? OR negative LIKE ? OR path LIKE ?)")
        a += [f"%{params['q']}%"] * 3
    if params.get("focus"):  # one exact prompt, for the comparison grid
        w.append("prompt_hash = ?")
        a.append(params["focus"])
    if params.get("meta") == "with":
        w.append("has_meta = 1")
    elif params.get("meta") == "without":
        w.append("has_meta = 0")
    return " AND ".join(w), a


# what a gallery card needs; the prompts, the graph and file details are fetched when an image is opened
CARD_COLS = "id, path, width, height, model, loras_json, seed, steps, cfg, sampler, scheduler, prompt_hash, has_meta, parse_error"


def _item(r, al, pal) -> dict:
    loras = json.loads(r["loras_json"] or "[]")
    return {
        "id": r["id"], "path": _rel(r["path"]), "width": r["width"], "height": r["height"],
        "model": r["model"], "model_alias": al.get(("model", r["model"])) if r["model"] else None,
        "loras": [{"name": l["short"], "alias": al.get(("lora", l["short"])), "strength": l.get("strength_model")} for l in loras],
        "seed": r["seed"], "steps": r["steps"], "cfg": r["cfg"], "sampler": r["sampler"], "scheduler": r["scheduler"],
        "prompt_hash": r["prompt_hash"], "prompt_alias": pal.get(r["prompt_hash"] or ""),
        "has_meta": r["has_meta"], "parse_error": r["parse_error"],
    }


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/images")
def images(model: list[str] = Query(None), lora: list[str] = Query(None), prompt: list[str] = Query(None),
           steps: list[str] = Query(None), cfg: list[str] = Query(None), seed: list[str] = Query(None),
           sampler: list[str] = Query(None), scheduler: list[str] = Query(None), q: str = "", meta: str = "",
           missing: bool = False, sort: str = "new", limit: int = 200, offset: int = 0, focus: str = ""):
    c = db.connect()
    w, a = _where(locals())
    order = {"new": "made_at DESC, id DESC", "old": "made_at ASC, id ASC", "seed": "seed, made_at",
             "cfg": "cfg, made_at", "steps": "steps, made_at"}.get(sort, "made_at DESC")
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    rows = c.execute(f"SELECT {CARD_COLS} FROM images WHERE {w} ORDER BY {order} LIMIT ? OFFSET ?", a + [min(limit, 1000), offset]).fetchall()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    return {"total": total, "items": [_item(r, al, pal) for r in rows]}


SHORT = {"prompt": 6, "model": 6, "lora": 6, "sampler": 6, "scheduler": 6, "seed": 8}  # steps and cfg: always all
TEXT_CUT, NEG_CUT = 160, 120


def facet_all(c, key: str, q: str = "", unnamed: bool = False) -> list[dict]:
    """Every value of one filter, most recently used first (steps and cfg in value order).
    q searches labels and values; for prompts also hash, alias, positive and negative of every member."""
    al = db.aliases(c)
    ql = q.strip().lower()
    if key == "prompt":
        w, a = "", []
        if ql:
            w = "AND (lower(p.hash) LIKE ? OR lower(coalesce(p.alias,'')) LIKE ? OR lower(coalesce(p.text,'')) LIKE ? OR lower(coalesce(p.negative,'')) LIKE ?)"
            a = [f"%{ql}%"] * 4
        if unnamed:
            w += " AND (p.alias IS NULL OR p.alias = '')"
        rows = c.execute(f"""SELECT p.hash, p.alias, p.text, p.negative, COUNT(i.id) n, MAX(i.made_at) last FROM prompts p
                             JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                             WHERE 1=1 {w} GROUP BY p.hash ORDER BY last DESC""", a).fetchall()
        groups: dict[str, dict] = {}
        out = []
        for r in rows:  # prompts sharing an alias are one entry
            if r["alias"]:
                g = groups.get(r["alias"])
                if g is None:
                    g = groups[r["alias"]] = {"value": "alias:" + r["alias"], "alias": r["alias"], "label": r["alias"], "count": 0, "members": 0,
                                              "hashes": [], "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]}
                    out.append(g)
                g["count"] += r["n"]
                g["members"] += 1
                g["hashes"].append(r["hash"])
            else:
                out.append({"value": r["hash"], "alias": None, "label": r["hash"][:8], "count": r["n"], "members": 1, "hashes": [r["hash"]],
                            "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]})
        if ql and not unnamed:  # a matching member makes its whole group show, with the group's full count
            out = [g if g["alias"] is None else _group(c, g["alias"]) for g in out]
        return out
    if key == "lora":
        lc: dict[str, list] = {}
        for r in c.execute("SELECT lora_names, MAX(made_at) last, COUNT(*) n FROM images WHERE missing=0 AND has_meta=1 GROUP BY lora_names"):
            names = [x for x in (r["lora_names"] or "").split("|") if x] or ["(none)"]
            for n in names:
                e = lc.setdefault(n, [0, 0])
                e[0] += r["n"]
                e[1] = max(e[1], r["last"] or 0)
        out = [{"value": k, "count": v[0], "last": v[1], "label": "no LoRA" if k == "(none)" else al.get(("lora", k))} for k, v in lc.items()]
        out.sort(key=lambda x: -(x["last"] or 0))
    else:
        col = FILTERS[key]
        order = col if key in ("steps", "cfg") else "last DESC"
        rows = c.execute(f"""SELECT {col} v, COUNT(*) n, MAX(made_at) last FROM images
                             WHERE missing=0 AND has_meta=1 AND {col} IS NOT NULL GROUP BY {col} ORDER BY {order}""").fetchall()
        out = [{"value": r["v"], "count": r["n"], "label": (al.get(("model", r["v"])) if key == "model" else None)} for r in rows]
    if ql:
        out = [o for o in out if ql in str(o["value"]).lower() or ql in str(o.get("label") or "").lower()]
    return out


def _group(c, alias: str) -> dict:
    rows = c.execute("""SELECT p.hash, p.text, p.negative, COUNT(i.id) n FROM prompts p
                        JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                        WHERE p.alias = ? GROUP BY p.hash ORDER BY MAX(i.made_at) DESC""", (alias,)).fetchall()
    return {"value": "alias:" + alias, "alias": alias, "label": alias, "count": sum(r["n"] for r in rows), "members": len(rows),
            "hashes": [r["hash"] for r in rows], "text": (rows[0]["text"] or "")[:TEXT_CUT] if rows else "",
            "negative": (rows[0]["negative"] or "")[:NEG_CUT] if rows else ""}


@app.get("/api/prompt-counts")
def prompt_counts(model: list[str] = Query(None), lora: list[str] = Query(None), prompt: list[str] = Query(None),
                  steps: list[str] = Query(None), cfg: list[str] = Query(None), seed: list[str] = Query(None),
                  sampler: list[str] = Query(None), scheduler: list[str] = Query(None), q: str = "", meta: str = "", missing: bool = False):
    """Images per exact prompt within the current filters, newest first (the comparison grid's prompt pills)."""
    c = db.connect()
    w, a = _where(locals())
    pal = db.prompt_aliases(c)
    rows = c.execute(f"""SELECT prompt_hash h, COUNT(*) n, MAX(made_at) last FROM images
                         WHERE {w} AND prompt_hash IS NOT NULL GROUP BY prompt_hash ORDER BY last DESC""", a).fetchall()
    texts = {}
    hs = [r["h"] for r in rows]
    for i in range(0, len(hs), 500):
        chunk = hs[i:i + 500]
        texts.update({t["hash"]: t["x"] for t in c.execute(f"SELECT hash, substr(text, 1, 160) x FROM prompts WHERE hash IN ({','.join('?' * len(chunk))})", chunk)})
    return [{"hash": r["h"], "count": r["n"], "alias": pal.get(r["h"]), "text": texts.get(r["h"])} for r in rows]


@app.get("/api/facets")
def facets(request: Request):
    """Sidebar data: per filter the most recent few values plus any currently selected ones, and totals."""
    c = db.connect()
    out = {}
    for key in ["prompt", *FILTERS, "lora"]:
        all_ = facet_all(c, key)
        lim = SHORT.get(key)
        if lim and len(all_) > lim:
            sel = set(request.query_params.getlist(key))
            items = all_[:lim] + [o for o in all_[lim:] if str(o["value"]) in sel]
        else:
            items = all_
        if key == "prompt":  # an exact prompt selected inside an alias group gets its own entry
            have = {str(o["value"]) for o in all_}
            items = list(items)
            for v in request.query_params.getlist("prompt"):
                if v in have or v.startswith("alias:"):
                    continue
                r = c.execute("""SELECT p.hash, p.alias, p.text, p.negative, COUNT(i.id) n FROM prompts p
                                 JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0 WHERE p.hash = ? GROUP BY p.hash""", (v,)).fetchone()
                if r:
                    items.append({"value": r["hash"], "alias": r["alias"], "label": r["hash"][:8], "count": r["n"], "members": 1,
                                  "hashes": [r["hash"]], "exact": True, "text": (r["text"] or "")[:TEXT_CUT], "negative": (r["negative"] or "")[:NEG_CUT]})
        out[key] = {"items": items, "total": len(all_)}
    out["unnamed"] = c.execute("""SELECT COUNT(DISTINCT p.hash) FROM prompts p JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                                  WHERE p.alias IS NULL OR p.alias = ''""").fetchone()[0]
    out["aliases"] = [r[0] for r in c.execute("SELECT DISTINCT alias FROM prompts WHERE alias IS NOT NULL AND alias != '' ORDER BY lower(alias)")]
    out["counts"] = dict(c.execute("SELECT COUNT(*) total, SUM(has_meta) with_meta, SUM(missing) missing FROM images").fetchone())
    return out


@app.get("/api/facets/{key}")
def facet_search(key: str, q: str = "", unnamed: bool = False, limit: int = 500):
    """The "show all" list of one filter, searched on the server."""
    if key not in ("prompt", "lora", *FILTERS):
        raise HTTPException(404)
    items = facet_all(db.connect(), key, q, unnamed)
    return {"items": items[:limit], "total": len(items)}


@app.get("/api/images/{iid}")
def image_detail(iid: int):
    c = db.connect()
    r = c.execute("SELECT * FROM images WHERE id=?", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    al, pal = db.aliases(c), db.prompt_aliases(c)
    d = _item(r, al, pal)
    d.update(positive=r["positive"], positive_g=r["positive_g"], positive_l=r["positive_l"], negative=r["negative"],
             sha256=r["sha256"], size=r["size"], full_path=r["path"], denoise=r["denoise"], made_at=r["made_at"],
             graph_nodes=len(json.loads(r["graph_json"])) if r["graph_json"] else 0)
    if r["has_meta"]:
        d["target"] = _rel(str(naming.target_dir(r, settings.sorted_dir, al, pal) / (naming.base_name(r) + "_NNNNN" + Path(r["path"]).suffix)))
    return d


@app.get("/api/images/{iid}/graph")
def image_graph(iid: int):
    r = db.connect().execute("SELECT graph_json FROM images WHERE id=?", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    return Response(r["graph_json"] or "null", media_type="application/json")


class IdsIn(BaseModel):
    ids: list[int]


@app.post("/api/images/delete")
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
            dst = trash / src.name
            n = 1
            while dst.exists():
                dst = trash / f"{src.stem}~{n}{src.suffix}"
                n += 1
            try:
                os.rename(src, dst)
            except OSError:
                shutil.move(str(src), str(dst))
            moved += 1
        else:
            gone += 1
        c.execute("DELETE FROM images WHERE id=?", (iid,))
    c.commit()
    return {"trashed": moved, "already_gone": gone, "trash": _rel(str(trash))}


def _file(iid: int) -> tuple[Path, str]:
    r = db.connect().execute("SELECT path, sha256 FROM images WHERE id=?", (iid,)).fetchone()
    if not r or not Path(r["path"]).exists():
        raise HTTPException(404, "file not found (moved outside the app? run a scan)")
    return Path(r["path"]), r["sha256"]


@app.get("/file/{iid}")
def file(iid: int):
    p, _ = _file(iid)
    return FileResponse(p, headers={"Cache-Control": "max-age=3600"})


@app.get("/thumb/{iid}")
def thumb(iid: int):
    p, sha = _file(iid)
    t = settings.thumb_dir / sha[:2] / f"{sha}.webp"
    if not t.exists():
        t.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(p) as im:
            im.thumbnail((448, 448))
            im.convert("RGB").save(t, "WEBP", quality=82)
    return FileResponse(t, media_type="image/webp", headers={"Cache-Control": "max-age=86400"})


class AliasIn(BaseModel):
    alias: str = ""


@app.get("/api/prompts")
def prompts():
    c = db.connect()
    rows = c.execute("""SELECT p.*, COUNT(i.id) n, MAX(i.made_at) last FROM prompts p
                        LEFT JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                        GROUP BY p.hash ORDER BY last DESC""").fetchall()
    return [{"hash": r["hash"], "short": r["hash"][:8], "alias": r["alias"], "text": r["text"], "negative": r["negative"], "count": r["n"]}
            for r in sorted(rows, key=lambda r: (bool(r["alias"]), (r["alias"] or "").lower(), -(r["last"] or 0)))]  # unnamed first


@app.put("/api/prompts/{h}")
def set_prompt_alias(h: str, body: AliasIn):
    c = db.connect()
    alias = naming.safe(body.alias) if body.alias.strip() else None
    if c.execute("UPDATE prompts SET alias=? WHERE hash=?", (alias, h)).rowcount == 0:
        raise HTTPException(404)
    c.commit()
    return {"hash": h, "alias": alias}


class BulkAliasIn(BaseModel):
    hashes: list[str]
    alias: str = ""


@app.put("/api/prompts")
def set_prompt_alias_bulk(body: BulkAliasIn):
    """Give several prompts one alias, so they share a folder (their file names keep their own hashes)."""
    c = db.connect()
    alias = naming.safe(body.alias) if body.alias.strip() else None
    n = 0
    for h in body.hashes:
        n += c.execute("UPDATE prompts SET alias=? WHERE hash=?", (alias, h)).rowcount
    c.commit()
    return {"updated": n, "alias": alias}


class ModelAliasIn(BaseModel):
    kind: str
    name: str
    alias: str = ""


@app.get("/api/aliases")
def get_aliases():
    c = db.connect()
    al = db.aliases(c)
    models = [r["model"] for r in c.execute("SELECT DISTINCT model FROM images WHERE model IS NOT NULL ORDER BY model")]
    loras = sorted({x for r in c.execute("SELECT DISTINCT lora_names FROM images") for x in (r["lora_names"] or "").split("|") if x})
    names = {("model", m) for m in models} | {("lora", l) for l in loras} | set(al)
    return [{"kind": k, "name": n, "alias": al.get((k, n), "")} for k, n in sorted(names)]


@app.put("/api/aliases")
def set_alias(body: ModelAliasIn):
    if body.kind not in ("model", "lora"):
        raise HTTPException(400, "kind must be model or lora")
    c = db.connect()
    if body.alias.strip():
        c.execute("INSERT INTO aliases(kind,name,alias) VALUES (?,?,?) ON CONFLICT(kind,name) DO UPDATE SET alias=excluded.alias",
                  (body.kind, body.name, naming.safe(body.alias)))
    else:
        c.execute("DELETE FROM aliases WHERE kind=? AND name=?", (body.kind, body.name))
    c.commit()
    return {"ok": True}


@app.post("/api/jobs/{name}")
def run_job(name: str, dry_run: bool = False):
    if name not in ("scan", "move", "scan+move"):
        raise HTTPException(404)
    if not jobs.start(name, settings, dry_run=dry_run):
        raise HTTPException(409, "another job is running")
    return {"started": name, "dry_run": dry_run}


@app.get("/api/jobs")
def job_state():
    s = dict(jobs.state)
    if isinstance(s.get("result"), dict) and "plan" in s["result"]:
        s["result"] = {k: v for k, v in s["result"].items() if k != "plan"} | {"plan_preview": [
            {"src": _rel(m["src"]), "dst": _rel(m["dst"])} for m in s["result"]["plan"][:300]]}
    return s | {"log": list(jobs.log_lines)[-120:], "settings": {
        "scan_dirs": [str(p) for p in settings.scan_dirs], "sorted_dir": str(settings.sorted_dir),
        "auto_scan_minutes": settings.auto_scan_minutes, "auto_move": settings.auto_move, "min_age_seconds": settings.min_age_seconds}}


# ---------------------------------------------------------------- new jobs in ComfyUI
class GenIn(BaseModel):
    image_id: int | None = None
    task_id: str | None = None  # a ComfyUI task (e.g. the running one) instead of an image
    model: str | None = None
    cfg: float | None = None
    steps: int | None = None
    sampler: str | None = None
    scheduler: str | None = None
    dmd2: bool | None = None
    seed_mode: str = "list"
    seed_spec: str = ""
    count: int = 10
    front: bool = False


def _template(c, image=None, prompt=None, task=None):
    if task:
        return generate.task_row(comfy_client, task)
    return generate.template_row(c, image, prompt)


@app.get("/api/gen/template")
def gen_template(image: int | None = None, prompt: str | None = None, task: str | None = None):
    """Settings a new batch starts from: an image, the newest image of a prompt / alias group, or a ComfyUI task."""
    c = db.connect()
    try:
        info = generate.template_info(_template(c, image, prompt, task), comfy_client)
        info["prompt_alias"] = db.prompt_aliases(c).get(info["prompt_hash"])
        return info
    except (generate.GenError, comfymeta.ParseError, ValueError) as e:
        raise HTTPException(400, str(e))
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))


def _gen(body: GenIn, send: bool):
    c = db.connect()
    try:
        row = _template(c, image=body.image_id, task=body.task_id)
        req = body.model_dump()
        if send:
            return generate.submit(c, row, req, comfy_client)
        p = generate.plan(c, row, req, comfy_client)
        return {"send": len(p["send"]), "seeds": [j["seed"] for j in p["send"][:30]], "exist": len(p["exist"]),
                "exist_seeds": p["exist"][:30], "queued": len(p["queued"]), "edits": p["edits"]}
    except (generate.GenError, ValueError) as e:
        raise HTTPException(400, str(e))
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))


@app.post("/api/gen/plan")
def gen_plan(body: GenIn):
    return _gen(body, False)


@app.post("/api/gen/submit")
def gen_submit(body: GenIn):
    return _gen(body, True)


@app.get("/api/comfy/status")
def comfy_status():
    """ComfyUI's queue, and our jobs in it. When some of ours finish, their images get scanned."""
    try:
        r = generate.refresh(db.connect(), comfy_client)
    except comfy.ComfyError as e:
        return {"ok": False, "error": str(e), "url": comfy_client.url}
    if r["finished_now"] and not jobs.state["running"]:
        jobs.start("scan+move" if settings.auto_move else "scan", settings)
    return {"ok": True, "url": comfy_client.url, **r}


class TaskIn(BaseModel):
    prompt_id: str


@app.post("/api/comfy/interrupt")
def comfy_interrupt(body: TaskIn):
    try:
        comfy_client.interrupt(body.prompt_id)
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))
    return {"ok": True}


@app.get("/api/comfy/preview")
def comfy_preview(request: Request):
    """The latest sampler preview, from ComfyUI-bleh's /bleh/last_preview (publish_last_preview must be on)."""
    try:
        code, body, headers = comfy_client.get_raw("/bleh/last_preview")
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))
    if code == 404:
        page, _, _ = comfy_client.get_raw("/bleh/last_preview.html")
        if page == 404:
            raise HTTPException(404, "ComfyUI-bleh isn't publishing previews: set publish_last_preview: true "
                                     "in its blehconfig.yaml (in custom_nodes/ComfyUI-bleh) and restart ComfyUI")
        return Response(status_code=204)  # enabled, nothing generated yet
    if code != 200:
        raise HTTPException(502, f"ComfyUI answered {code}")
    etag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
    refresh = headers.get("x-bleh-animation-duration") or headers.get("X-Bleh-Animation-Duration") or "5000"
    h = {"ETag": etag, "x-refresh-ms": refresh, "Cache-Control": "no-store"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=h)
    return Response(body, media_type=headers.get("Content-Type") or headers.get("content-type") or "image/webp", headers=h)


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)
