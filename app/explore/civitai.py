"""Civitai in the Explorer. civitai.com is the clean site; with adult content allowed (a setting, root's) its twin
civitai.red is asked instead: the same API and models, the adult ones too."""
from __future__ import annotations

import json
import re
import time
import urllib.parse

from ..sources._base import get_json, guess_folder, token
from ..sources.civitai import KINDS
from ._base import Site, mark

TYPES = [("", "Any kind"), ("Checkpoint", "Checkpoint"), ("LORA", "LoRA"), ("LoCon", "LyCORIS"), ("DoRA", "DoRA"), ("TextualInversion", "Embedding"),
         ("Controlnet", "ControlNet"), ("Upscaler", "Upscaler"), ("VAE", "VAE"), ("MotionModule", "Motion"), ("Workflows", "Workflow")]
SORTS = [("Most Downloaded", "Most downloaded"), ("Highest Rated", "Highest rated"), ("Newest", "Newest")]
PERIODS = [("AllTime", "All time"), ("Year", "This year"), ("Month", "This month"), ("Week", "This week"), ("Day", "Today")]
FALLBACK_BASES = ["SDXL 1.0", "Illustrious", "Pony", "Flux.1 D", "Flux.1 S", "SD 1.5", "SD 3.5", "Qwen", "ZImageTurbo", "Wan Video 2.2 T2V-A14B", "Hunyuan Video"]
PAGE = 24


def site(adult: bool) -> str:
    return "civitai.red" if adult else "civitai.com"


def _get(url: str) -> dict:
    key = token("civitai")
    data = get_json(url, {"Authorization": f"Bearer {key}"} if key else None)
    return data if isinstance(data, dict) else {}


def _small(url: str | None, width: int = 450) -> str | None:
    """A picture's address at a card's size (the site resizes by a part of the path)."""
    if not url:
        return None
    return re.sub(r"/(width=\d+|original=true)[^/]*/", f"/width={width}/", url)


SAFE = (None, 0, 1, 2, "None", "Soft")  # the levels the site shows to everyone (PG, PG-13)


def _still(url: str, width: int = 450) -> str:
    """A video's first frame as a picture (the site makes one when asked)."""
    head, _, name = url.rpartition("/")
    head = re.sub(r"/(width=\d+|original=true|transcode=true|anim=)[^/]*$", "", head)
    return f"{head}/anim=false,transcode=true,width={width}/{re.sub(r'[.][^.]+$', '.jpeg', name)}"


def _pictures(images: list | None, adult: bool) -> list[dict]:
    out = []
    for i in images or []:
        kind = i.get("type") or "image"
        if kind not in ("image", "video") or not i.get("url"):
            continue
        level = i.get("nsfwLevel")
        grown = (level not in SAFE) if level is not None else bool(i.get("nsfw")) and i.get("nsfw") not in SAFE
        if grown and not adult:
            continue
        if kind == "video":
            out.append({"url": _still(i["url"], 1200), "thumb": _still(i["url"]), "width": i.get("width"), "height": i.get("height"), "adult": grown, "meta": None})
            continue
        m = i.get("meta") or {}
        out.append({"url": i["url"], "thumb": _small(i["url"]), "width": i.get("width"), "height": i.get("height"), "adult": grown,
                    "meta": {"prompt": m.get("prompt"), "negative": m.get("negativePrompt"), "sampler": m.get("sampler"), "steps": m.get("steps"),
                             "cfg": m.get("cfgScale"), "seed": m.get("seed"), "size": m.get("Size"), "model": m.get("Model"),
                             "workflow": _comfy(m.get("comfy"))} if m.get("prompt") or m.get("comfy") else None})
    return out


def _comfy(raw) -> dict | None:
    """The ComfyUI workflow a picture was made with, as the site keeps it (its canvas, else its job)."""
    try:
        c = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return None
    if not isinstance(c, dict):
        return None
    wf = c.get("workflow")
    if isinstance(wf, dict) and wf.get("nodes"):
        return wf
    job = c.get("prompt")
    return job if isinstance(job, dict) and job else None


def original(url: str) -> str:
    """A picture's address as it was uploaded (the file, with what it carries)."""
    return re.sub(r"/(width=\d+|original=true|anim=|transcode=)[^/]*/", "/original=true/", url)


def _file(f: dict, kind: str) -> dict:
    name = f.get("name") or ""
    return {"name": name, "size": int((f.get("sizeKB") or 0) * 1024), "url": f.get("downloadUrl") or "", "kind": f.get("type") or "Model",
            "primary": bool(f.get("primary")), "format": ((f.get("metadata") or {}).get("format")) or "", "sha256": ((f.get("hashes") or {}).get("SHA256") or "").lower(),
            "folder": "diffusion_models" if name.lower().endswith(".gguf") else ("vae" if f.get("type") == "VAE" else KINDS.get(kind.lower()) or guess_folder(name, kind))}


def _version(v: dict, kind: str, adult: bool) -> dict:
    files = [_file(f, kind) for f in v.get("files") or [] if f.get("downloadUrl") and f.get("type") in (None, "Model", "Pruned Model", "VAE", "Text Encoder")]
    return {"id": str(v.get("id")), "name": v.get("name") or "", "base": v.get("baseModel") or "", "words": [w for w in v.get("trainedWords") or [] if w],
            "published": v.get("publishedAt") or v.get("createdAt"), "files": mark(files), "pictures": _pictures(v.get("images"), adult)}


def _card(m: dict, adult: bool) -> dict:
    versions = m.get("modelVersions") or [{}]
    v = versions[0]
    pics = next((p for p in (_pictures(x.get("images"), adult) for x in versions) if p), [])  # the newest version with a picture
    st = m.get("stats") or {}
    return {"source": "civitai", "id": str(m.get("id")), "name": m.get("name") or "", "type": m.get("type") or "", "base": v.get("baseModel") or "",
            "creator": (m.get("creator") or {}).get("username") or "", "downloads": int(st.get("downloadCount") or 0), "likes": int(st.get("thumbsUpCount") or st.get("favoriteCount") or 0),
            "preview": pics[0]["thumb"] if pics else None, "adult": bool(m.get("nsfw")), "page": f"https://{site(adult)}/models/{m.get('id')}"}


def browse(q: str = "", type: str = "", base: str = "", sort: str = "", period: str = "", after: str = "", adult: bool = False) -> dict:
    host = site(adult)
    if after:  # where the site said to go on: its own address, of its own host only
        if urllib.parse.urlparse(after).hostname != host:
            raise ValueError("This page is not on the site.")
        url = after
    else:
        p: list[tuple[str, str]] = [("limit", str(PAGE)), ("nsfw", "true" if adult else "false"), ("sort", sort or SORTS[0][0])]
        if q.strip():
            p.append(("query", q.strip()))
        else:
            p.append(("period", period or "Month"))  # a search looks at all times; browsing, at what is current
        if type:
            p.append(("types", type))
        if base:
            p.append(("baseModels", base))
        url = f"https://{host}/api/v1/models?{urllib.parse.urlencode(p)}"
    data = _get(url)
    meta = data.get("metadata") or {}
    items = [_card(m, adult) for m in data.get("items") or [] if adult or not m.get("nsfw")]
    return {"items": items, "next": meta.get("nextPage") or None}


def model(id: str, adult: bool = False) -> dict:
    m = _get(f"https://{site(adult)}/api/v1/models/{urllib.parse.quote(str(id))}")
    if not m.get("id"):
        raise LookupError("no such model")
    kind = m.get("type") or ""
    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", m.get("description") or "", flags=re.IGNORECASE)
    return {**_card(m, adult), "description": re.sub(r"\n{3,}", "\n\n", re.sub(r"<[^>]+>", "", text)).strip()[:6000], "tags": [t if isinstance(t, str) else t.get("name") for t in m.get("tags") or []][:30],
            "gated": False, "versions": [_version(v, kind, adult) for v in m.get("modelVersions") or []]}


def examples(version: str, adult: bool = False) -> list[dict]:
    """Pictures people made with a version, with the prompt and settings where they shared them."""
    p = {"modelVersionId": version, "limit": 30, "sort": "Most Reactions", "nsfw": "X" if adult else "None"}
    data = _get(f"https://{site(adult)}/api/v1/images?{urllib.parse.urlencode(p)}")
    return _pictures(data.get("items"), adult)


_bases: tuple[float, list[str]] = (0.0, [])


def bases() -> list[str]:
    """The base models the site knows now (asked once an hour); a short list of the usual ones when it does not say."""
    global _bases
    if time.time() - _bases[0] > 3600 or not _bases[1]:
        try:
            e = _get("https://civitai.com/api/v1/enums")
            found = e.get("ActiveBaseModel") or e.get("BaseModel") or []
            _bases = (time.time(), [b for b in found if isinstance(b, str)] or FALLBACK_BASES)
        except Exception:  # noqa: BLE001 - the filter still works with the usual ones
            _bases = (time.time(), FALLBACK_BASES)
    return _bases[1]


SITE = Site("civitai", "Civitai", browse, model, examples, TYPES, SORTS, PERIODS, bases,
            hosts=lambda adult: ("civitai.com", "civitai.red") if adult else ("civitai.com",), rank=10)
