"""Web server: gallery API, thumbnails, aliases and the scan/move buttons."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from PIL import Image
from pydantic import BaseModel

from . import config, db, jobs, naming, reindex

settings = config.load()
db.init(settings.db_path)
reindex.migrate()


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
    if params.get("meta") == "with":
        w.append("has_meta = 1")
    elif params.get("meta") == "without":
        w.append("has_meta = 0")
    return " AND ".join(w), a


def _item(r, al, pal) -> dict:
    loras = json.loads(r["loras_json"] or "[]")
    return {
        "id": r["id"], "path": _rel(r["path"]), "width": r["width"], "height": r["height"],
        "model": r["model"], "model_alias": al.get(("model", r["model"])) if r["model"] else None,
        "loras": [{"name": l["short"], "alias": al.get(("lora", l["short"])), "strength": l.get("strength_model")} for l in loras],
        "seed": r["seed"], "steps": r["steps"], "cfg": r["cfg"], "sampler": r["sampler"], "scheduler": r["scheduler"],
        "denoise": r["denoise"], "prompt_hash": r["prompt_hash"], "prompt_alias": pal.get(r["prompt_hash"] or ""),
        "has_meta": r["has_meta"], "parse_error": r["parse_error"], "made_at": r["made_at"], "missing": r["missing"],
    }


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/images")
def images(model: list[str] = Query(None), lora: list[str] = Query(None), prompt: list[str] = Query(None),
           steps: list[str] = Query(None), cfg: list[str] = Query(None), seed: list[str] = Query(None),
           sampler: list[str] = Query(None), scheduler: list[str] = Query(None), q: str = "", meta: str = "",
           missing: bool = False, sort: str = "new", limit: int = 300, offset: int = 0):
    c = db.connect()
    w, a = _where(locals())
    order = {"new": "made_at DESC, id DESC", "old": "made_at ASC, id ASC", "seed": "seed, made_at",
             "cfg": "cfg, made_at", "steps": "steps, made_at"}.get(sort, "made_at DESC")
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE {w}", a).fetchone()[0]
    rows = c.execute(f"SELECT * FROM images WHERE {w} ORDER BY {order} LIMIT ? OFFSET ?", a + [min(limit, 2000), offset]).fetchall()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    return {"total": total, "items": [_item(r, al, pal) for r in rows]}


@app.get("/api/facets")
def facets():
    c = db.connect()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    out = {}
    # steps and cfg: small sets, in value order; the rest most recently used first
    for key, col in FILTERS.items():
        order = col if key in ("steps", "cfg") else "last DESC"
        rows = c.execute(f"""SELECT {col} v, COUNT(*) n, MAX(made_at) last FROM images
                             WHERE missing=0 AND has_meta=1 AND {col} IS NOT NULL GROUP BY {col} ORDER BY {order}""").fetchall()
        out[key] = [{"value": r["v"], "count": r["n"], "last": r["last"], "label": (al.get(("model", r["v"])) if key == "model" else None)} for r in rows]
    lc: dict[str, list] = {}
    none = [0, 0]
    for r in c.execute("SELECT lora_names, made_at FROM images WHERE missing=0 AND has_meta=1"):
        names = [x for x in (r["lora_names"] or "").split("|") if x]
        if not names:
            none[0] += 1
            none[1] = max(none[1], r["made_at"] or 0)
        for n in set(names):
            e = lc.setdefault(n, [0, 0])
            e[0] += 1
            e[1] = max(e[1], r["made_at"] or 0)
    out["lora"] = [{"value": k, "count": v[0], "last": v[1], "label": al.get(("lora", k))} for k, v in lc.items()]
    if none[0]:
        out["lora"].append({"value": "(none)", "count": none[0], "last": none[1], "label": "no LoRA"})
    out["lora"].sort(key=lambda x: -(x["last"] or 0))
    prows = c.execute("""SELECT p.hash, p.alias, p.text, p.negative, COUNT(i.id) n, MAX(i.made_at) last FROM prompts p
                         JOIN images i ON i.prompt_hash = p.hash AND i.missing = 0
                         GROUP BY p.hash ORDER BY last DESC""").fetchall()
    groups: dict[str, dict] = {}
    out["prompt"] = []
    for r in prows:  # prompts sharing an alias are one entry
        if r["alias"]:
            g = groups.get(r["alias"])
            if g is None:
                g = groups[r["alias"]] = {"value": "alias:" + r["alias"], "alias": r["alias"], "count": 0, "label": r["alias"],
                                          "text": (r["text"] or "")[:300], "negative": (r["negative"] or "")[:200], "members": 0, "hashes": [], "texts": [], "last": r["last"]}
                out["prompt"].append(g)
            g["count"] += r["n"]
            g["members"] += 1
            g["hashes"].append(r["hash"])
            g["texts"].append(f'{r["text"] or ""}\n{r["negative"] or ""}')  # for searching every member
        else:
            out["prompt"].append({"value": r["hash"], "alias": None, "count": r["n"], "label": r["hash"][:8], "text": (r["text"] or "")[:300],
                                  "negative": (r["negative"] or "")[:200],
                                  "members": 1, "hashes": [r["hash"]], "last": r["last"]})
    out["counts"] = dict(c.execute("""SELECT COUNT(*) total, SUM(has_meta) with_meta, SUM(missing) missing FROM images""").fetchone())
    return out


@app.get("/api/images/{iid}")
def image_detail(iid: int):
    c = db.connect()
    r = c.execute("SELECT * FROM images WHERE id=?", (iid,)).fetchone()
    if not r:
        raise HTTPException(404)
    al, pal = db.aliases(c), db.prompt_aliases(c)
    d = _item(r, al, pal)
    d.update(positive=r["positive"], positive_g=r["positive_g"], positive_l=r["positive_l"], negative=r["negative"],
             sha256=r["sha256"], size=r["size"], full_path=r["path"],
             graph=json.loads(r["graph_json"]) if r["graph_json"] else None)
    if r["has_meta"]:
        d["target"] = _rel(str(naming.target_dir(r, settings.sorted_dir, al, pal) / (naming.base_name(r) + "_NNNNN" + Path(r["path"]).suffix)))
    return d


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
            for r in sorted(rows, key=lambda r: (r["alias"] is None, (r["alias"] or "").lower(), -(r["last"] or 0)))]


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


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)
