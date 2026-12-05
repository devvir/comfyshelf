"""Civitai: models matching the search, their latest version's files (with Civitai's own kind: checkpoint, LoRA...)."""
from __future__ import annotations

import re
import urllib.parse

from ._base import Found, Source, get_json, guess_folder, human, token

API = "https://civitai.com/api/v1/models"
KINDS = {"checkpoint": "checkpoints", "lora": "loras", "locon": "loras", "dora": "loras", "lycoris": "loras", "textualinversion": "embeddings",
         "vae": "vae", "controlnet": "controlnet", "upscaler": "upscale_models", "hypernetwork": "hypernetworks", "motionmodule": "animatediff_models"}


def search(q: str, limit: int) -> list[Found]:
    if not q.strip():
        return []  # nothing to browse: too much
    key = token("civitai")
    data = get_json(f"{API}?{urllib.parse.urlencode({'query': q, 'limit': min(limit, 40)})}", {"Authorization": f"Bearer {key}"} if key else None)
    out: list[Found] = []
    for m in (data or {}).get("items") or []:  # type: ignore[union-attr]
        kind = (m.get("type") or "").lower()
        v = (m.get("modelVersions") or [{}])[0]
        for f in v.get("files") or []:
            if f.get("type") not in (None, "Model", "Pruned Model") or not f.get("downloadUrl"):
                continue
            out.append(Found(name=f"{m.get('name', '')} · {v.get('name', '')}", filename=f.get("name") or "", url=f["downloadUrl"],
                             folder="diffusion_models" if (f.get("name") or "").lower().endswith(".gguf") else KINDS.get(kind) or guess_folder(f.get("name") or "", kind), type=m.get("type") or "",
                             base=v.get("baseModel") or "", size=human((f.get("sizeKB") or 0) * 1024) if f.get("sizeKB") else "",
                             description=re.sub(r"<[^>]+>", " ", m.get("description") or "")[:300].strip(),
                             page=f"https://civitai.com/models/{m.get('id')}", downloads=int((m.get("stats") or {}).get("downloadCount") or 0)))
            break  # the version's main file
    return out[:limit]


SOURCE = Source("civitai", "Civitai", search, note="some need an API key (below)", hosts=("civitai.com",), rank=20)
