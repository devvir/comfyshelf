"""Hugging Face: model repositories matching the search (most downloaded first), their model files."""
from __future__ import annotations

import urllib.parse

from ._base import MODEL_FILE, SHARD, Found, Source, get_json, guess_folder

API = "https://huggingface.co/api/models"
PER_REPO = 6


def search(q: str, limit: int) -> list[Found]:
    if not q.strip():
        return []  # nothing to browse: too much
    repos = get_json(f"{API}?{urllib.parse.urlencode({'search': q, 'limit': 20, 'full': 'true', 'sort': 'downloads', 'direction': -1})}")
    out: list[Found] = []
    for r in repos if isinstance(repos, list) else []:
        rid, tags = r.get("id") or "", " ".join(r.get("tags") or [])
        files = [s["rfilename"] for s in r.get("siblings") or [] if MODEL_FILE.search(s.get("rfilename", "")) and not SHARD.search(s["rfilename"])]
        for f in files[:PER_REPO]:
            out.append(Found(name=f"{rid.split('/')[-1]} · {f.split('/')[-1]}", filename=f.split("/")[-1],
                             url=f"https://huggingface.co/{rid}/resolve/main/{urllib.parse.quote(f)}",
                             folder=guess_folder(f, rid, tags), type=r.get("pipeline_tag") or "", page=f"https://huggingface.co/{rid}",
                             downloads=int(r.get("downloads") or 0)))
        if len(out) >= limit:
            break
    return out[:limit]


SOURCE = Source("huggingface", "Hugging Face", search, hosts=("huggingface.co",), token="huggingface", rank=10,
                key_page="https://huggingface.co/settings/tokens")
