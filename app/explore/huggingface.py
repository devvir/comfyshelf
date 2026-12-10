"""Hugging Face in the Explorer: model repositories, their model files, and their pictures: the examples a model
card lists, pictures kept in the repository, or those its README shows. A page of models does not say which, so
a card asks for its picture when it is shown (picture())."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from ..sources._base import MODEL_FILE, SHARD, TIMEOUT, UA, guess_folder, token
from ._base import Site, mark

API = "https://huggingface.co/api/models"
TYPES = [("text-to-image", "Text to image"), ("lora", "LoRA"), ("image-to-image", "Image to image"), ("controlnet", "ControlNet"),
         ("text-to-video", "Text to video"), ("image-to-video", "Image to video"), ("gguf", "GGUF"), ("", "Any kind")]
SORTS = [("downloads", "Most downloaded"), ("likes", "Most liked"), ("trendingScore", "Trending"), ("lastModified", "Newest")]
PAGE = 24


def _get(url: str) -> tuple[object, str | None]:
    """The answer, and where the site says the next page is (its Link header)."""
    key = token("huggingface")
    req = urllib.request.Request(url, headers={**UA, **({"Authorization": f"Bearer {key}"} if key else {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        nxt = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link") or "")
        return json.loads(r.read()), nxt.group(1) if nxt else None


IMAGE = re.compile(r"\.(png|jpe?g|webp|gif)$", re.I)
NOT_A_PICTURE = re.compile(r"badge|shields\.io|logo|icon|banner|pipeline|architecture|diagram|chart|benchmark|comparison|\.svg", re.I)


def _raw(url: str) -> str:
    key = token("huggingface")
    req = urllib.request.Request(url, headers={**UA, **({"Authorization": f"Bearer {key}"} if key else {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read(400_000).decode("utf-8", "replace")


def _readme_pictures(rid: str) -> list[str]:
    """The pictures a repository's README shows, as full addresses (a path in the repository resolved), in order."""
    try:
        text = _raw(f"https://huggingface.co/{rid}/raw/main/README.md")
    except (urllib.error.URLError, TimeoutError, OSError):
        return []
    found = re.findall(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)", text) + re.findall(r"<img[^>]+src=[\"']([^\"']+)", text, re.I)
    out = []
    for u in found:
        if NOT_A_PICTURE.search(u) or u.startswith("data:"):
            continue
        if not u.startswith(("http://", "https://")):
            u = f"https://huggingface.co/{rid}/resolve/main/{u.lstrip('./')}"
        elif "huggingface.co/" in u:
            u = u.replace("/blob/", "/resolve/")
        if u not in out:
            out.append(u)
    return out


def _pictures(rid: str, data: dict, readme: bool = True) -> list[str]:
    """A repository's pictures: its card's examples, those kept in it, then those its README shows."""
    card = data.get("cardData") or {}
    res = lambda path: path if path.startswith(("http://", "https://")) else f"https://huggingface.co/{rid}/resolve/main/{urllib.parse.quote(path.lstrip('./'))}"
    out = [res(w["output"]["url"]) for w in card.get("widget") or [] if isinstance(w, dict) and isinstance(w.get("output"), dict) and w["output"].get("url")]
    out += [res(x["rfilename"]) for x in data.get("siblings") or [] if IMAGE.search(x.get("rfilename", "")) and not NOT_A_PICTURE.search(x["rfilename"])]
    if readme and not out:
        out = _readme_pictures(rid)
    return out


_seen: dict[str, tuple[float, str | None]] = {}  # repository -> (when asked, its first picture)


def picture(rid: str) -> str | None:
    """A repository's first picture, for its card (asked once a day)."""
    hit = _seen.get(rid)
    if hit and time.time() - hit[0] < 86400:
        return hit[1]
    data, _ = _get(f"{API}/{urllib.parse.quote(rid, safe='/')}")
    pics = _pictures(rid, data if isinstance(data, dict) else {})
    if len(_seen) > 5000:
        _seen.clear()
    _seen[rid] = (time.time(), pics[0] if pics else None)
    return _seen[rid][1]


def _base(tags: list[str]) -> str:
    return next((t.split(":", 1)[1].split("/")[-1] for t in tags if t.startswith("base_model:") and not t.startswith(("base_model:adapter", "base_model:finetune", "base_model:quantized", "base_model:merge"))), "")


def _card(r: dict) -> dict:
    rid, tags = r.get("id") or r.get("modelId") or "", r.get("tags") or []
    return {"source": "huggingface", "id": rid, "name": rid.split("/")[-1], "type": "LoRA" if "lora" in tags else r.get("pipeline_tag") or "", "base": _base(tags),
            "creator": rid.split("/")[0] if "/" in rid else "", "downloads": int(r.get("downloads") or 0), "likes": int(r.get("likes") or 0),
            "preview": f"/api/explore/picture?{urllib.parse.urlencode({'source': 'huggingface', 'id': rid})}" if rid else None, "adult": "not-for-all-audiences" in tags, "page": f"https://huggingface.co/{rid}"}


def browse(q: str = "", type: str = "", base: str = "", sort: str = "", period: str = "", after: str = "", adult: bool = False) -> dict:
    if after:
        if urllib.parse.urlparse(after).hostname != "huggingface.co":
            raise ValueError("This page is not on the site.")
        url = after
    else:
        p: list[tuple[str, str]] = [("limit", str(PAGE)), ("sort", sort or "downloads"), ("direction", "-1")]
        if q.strip():
            p.append(("search", q.strip()))
        if type:
            p.append(("filter", type))
        elif not q.strip():
            p.append(("filter", "text-to-image"))  # browsing with nothing asked: image models, not the whole hub
        if base:
            p.append(("filter", f"base_model:{base}"))
        url = f"{API}?{urllib.parse.urlencode(p)}"
    data, nxt = _get(url)
    items = [_card(r) for r in data if isinstance(r, dict)] if isinstance(data, list) else []
    return {"items": [i for i in items if adult or not i["adult"]], "next": nxt}


def model(id: str, adult: bool = False) -> dict:
    data, _ = _get(f"{API}/{urllib.parse.quote(id, safe='/')}?blobs=true")
    if not isinstance(data, dict) or not data.get("id"):
        raise LookupError("no such model")
    rid, tags, card = data["id"], data.get("tags") or [], data.get("cardData") or {}
    files = [{"name": s["rfilename"].split("/")[-1], "path": s["rfilename"], "size": int(s.get("size") or (s.get("lfs") or {}).get("size") or 0),
              "url": f"https://huggingface.co/{rid}/resolve/main/{urllib.parse.quote(s['rfilename'])}", "kind": "Model", "primary": False, "format": s["rfilename"].rsplit(".", 1)[-1],
              "sha256": ((s.get("lfs") or {}).get("sha256") or "").lower(), "folder": guess_folder(s["rfilename"], rid, " ".join(tags))}
             for s in data.get("siblings") or [] if MODEL_FILE.search(s.get("rfilename", "")) and not SHARD.search(s["rfilename"])]
    words = [w for w in [card.get("instance_prompt")] if isinstance(w, str) and w.strip()]
    pictures = [{"url": u, "thumb": u, "width": None, "height": None, "adult": False, "meta": None, "id": None, "more": False} for u in _pictures(rid, data)[:12]]
    prompts = [w.get("text") for w in card.get("widget") or [] if isinstance(w, dict) and isinstance(w.get("output"), dict) and w["output"].get("url")]
    for pic, text in zip(pictures, prompts):  # a card's example: the prompt it was made from
        if text:
            pic["meta"] = {"prompt": text}
    lic = card.get("license") if isinstance(card.get("license"), str) else ""
    return {**_card(data), "description": "\n".join(x for x in [f"License: {lic}" if lic else "", "Files are in the repository's main branch."] if x),
            "tags": [t for t in tags if ":" not in t][:30], "gated": bool(data.get("gated")),
            "versions": [{"id": "main", "name": "main", "base": _base(tags), "words": words, "published": data.get("lastModified"), "files": mark(files), "pictures": pictures}]}


SITE = Site("huggingface", "Hugging Face", browse, model, None, TYPES, SORTS, [], None, hosts=lambda adult: ("huggingface.co",), rank=20, picture=picture)
