"""Installed: the models in the models folder, as the Explorer shows them. A file is known by its content (its
SHA-256): Civitai is asked which model that is, and whether a newer version exists. Asking is a job root starts
(identify): it reads every file once and sends each fingerprint to Civitai, nothing else.

A model the site knows opens like any other (it is Civitai's model); a file it does not know is listed by name."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
from dataclasses import asdict, dataclass

from .. import db, events, manager
from . import civitai
from ._base import Site

SUFFIXES = (".safetensors", ".sft", ".ckpt", ".pt", ".pth", ".gguf", ".onnx", ".bin")
AGAIN = 24 * 3600  # a known model is asked about again (a newer version?) after a day


def files() -> list[dict]:
    """Every model file in the models folder: {path, folder, name, size, mtime}, by path."""
    root, out = manager._models_root(), []
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix.lower() in SUFFIXES:
                st, rel = p.stat(), p.relative_to(root)
                out.append({"path": rel.as_posix(), "folder": rel.parent.as_posix(), "name": p.name, "size": st.st_size, "mtime": st.st_mtime})
    return out


def _known(c) -> dict[str, dict | None]:
    """path -> what the site said about the file there ({} when not asked yet, None when the site does not know it)."""
    rows = c.execute("SELECT f.path, f.size, f.mtime, i.info, i.sha256 AS asked FROM model_files f LEFT JOIN model_info i ON i.sha256 = f.sha256").fetchall()
    return {r["path"]: (r["size"], r["mtime"], ({} if r["asked"] is None else json.loads(r["info"]) if r["info"] else None)) for r in rows}


def _card(f: dict, info: dict | None, adult: bool) -> dict:
    if not info:  # not asked yet ({}), or not at the site (None)
        return {"source": "mine", "id": "", "name": f["name"], "type": KIND.get(f["folder"].split("/")[0], f["folder"]), "base": "", "creator": "", "downloads": 0, "likes": 0, "preview": None,
                "adult": False, "page": "", "version": None, "note": "Not at Civitai" if info is None else None, "file": f["path"]}
    pics = [p for p in info["pictures"] if adult or not p["adult"]]
    return {"source": "civitai", "id": info["model_id"], "name": info["name"], "type": info["type"], "base": info["base"], "creator": "", "version": info["version"], "downloads": 0, "likes": 0,
            "preview": pics[0]["thumb"] if pics else None, "adult": info["adult"], "page": f"https://{civitai.site(adult)}/models/{info['model_id']}",
            "note": "Update" if info.get("newest") and info["newest"] != info["version_id"] else None, "file": f["path"]}


def browse(q: str = "", type: str = "", base: str = "", sort: str = "", period: str = "", after: str = "", adult: bool = False) -> dict:
    known = _known(db.connect())
    cards = []
    for f in files():
        size, mtime, info = known.get(f["path"], (None, None, {}))
        card = _card(f, info if (size, mtime) == (f["size"], f["mtime"]) else {}, adult)  # a file replaced: not the one that was asked about
        if card["adult"] and not adult:
            card = {**card, "preview": None}
        if (not type or f["folder"].split("/")[0] == type) and q.strip().lower() in f"{card['name']} {f['name']}".lower():
            cards.append(card)
    if sort == "update":
        cards.sort(key=lambda x: x["note"] != "Update")
    return {"items": cards, "next": None}


def model(id: str, adult: bool = False) -> dict:
    return civitai.model(id, adult)


def words() -> dict[str, list[str]]:
    """File name (without its folder) -> the trigger words of the model it is, for the ones identified."""
    c = db.connect()
    rows = c.execute("SELECT f.path, i.info FROM model_files f JOIN model_info i ON i.sha256 = f.sha256 WHERE i.info IS NOT NULL").fetchall()
    return {r["path"].rsplit("/", 1)[-1]: json.loads(r["info"]).get("words") or [] for r in rows}


# ---------------------------------------------------------------- identifying (root starts it)
@dataclass
class Progress:
    running: bool = False
    done: int = 0
    total: int = 0
    current: str = ""
    error: str | None = None
    found: int = 0


state = Progress()
_lock = threading.Lock()
_changed = events.throttled("identify.changed")  # the page that shows it reads it again: twice a second at most


def _sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest()


def _ask(sha: str, newest: dict[str, str]) -> dict | None:
    """What Civitai says a file with this content is (None: it does not know it)."""
    try:
        v = civitai._get(f"https://civitai.com/api/v1/model-versions/by-hash/{sha.upper()}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    mid = str(v.get("modelId") or "")
    if not mid:
        return None
    if mid not in newest:  # the model's first version listed is its newest
        m = civitai._get(f"https://civitai.com/api/v1/models/{urllib.parse.quote(mid)}")
        newest[mid] = str(((m.get("modelVersions") or [{}])[0]).get("id") or "")
    m = v.get("model") or {}
    return {"model_id": mid, "version_id": str(v.get("id")), "name": m.get("name") or "", "type": m.get("type") or "", "adult": bool(m.get("nsfw")),
            "version": v.get("name") or "", "base": v.get("baseModel") or "", "words": [w for w in v.get("trainedWords") or [] if w],
            "pictures": [{"thumb": p["thumb"], "adult": p["adult"]} for p in civitai._pictures(v.get("images"), True)][:4], "newest": newest[mid]}


def _run() -> None:
    c, root, newest = db.connect(), manager._models_root(), {}
    try:
        todo = files()
        state.total = len(todo)
        have = {r["path"]: r for r in c.execute("SELECT * FROM model_files")}
        c.executemany("DELETE FROM model_files WHERE path = ?", [(p,) for p in set(have) - {f["path"] for f in todo}])
        for f in todo:
            state.current = f["name"]
            _changed()
            h = have.get(f["path"])
            sha = h["sha256"] if h and (h["size"], h["mtime"]) == (f["size"], f["mtime"]) else _sha256(root / f["path"])
            c.execute("INSERT OR REPLACE INTO model_files(path, size, mtime, sha256) VALUES (?,?,?,?)", (f["path"], f["size"], f["mtime"], sha))
            was = c.execute("SELECT info, checked FROM model_info WHERE sha256 = ?", (sha,)).fetchone()
            if not was or time.time() - was["checked"] > AGAIN:
                info = _ask(sha, newest)
                c.execute("INSERT OR REPLACE INTO model_info(sha256, info, checked) VALUES (?,?,?)", (sha, json.dumps(info) if info else None, time.time()))
                was = {"info": info}
            state.found += bool(was["info"])
            c.commit()
            state.done += 1
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        state.error = f"Civitai did not answer: {getattr(e, 'reason', e)}" if not isinstance(e, urllib.error.HTTPError) else f"Civitai answered {e.code}."
    finally:
        c.commit()
        state.running, state.current = False, ""
        _changed()


def identify() -> dict:
    """Start it (once at a time); what it is doing."""
    global state
    with _lock:
        if not state.running:
            state = Progress(running=True)
            threading.Thread(target=_run, daemon=True).start()
    return asdict(state)


# the kinds of model, as the other sites name them; each is a folder of the models folder
TYPES = [("", "Any kind"), ("checkpoints", "Checkpoint"), ("diffusion_models", "Diffusion model"), ("loras", "LoRA"), ("vae", "VAE"),
         ("text_encoders", "Text encoder"), ("controlnet", "ControlNet"), ("embeddings", "Embedding"), ("upscale_models", "Upscaler")]
KIND = dict(TYPES[1:])
SITE = Site("mine", "Installed", browse, model, None, TYPES, [("", "By kind"), ("update", "Updates first")], [], None, rank=90, identify=identify, progress=lambda: asdict(state))
