"""ComfyUI-Manager's model list: hand-picked models, each with its folder."""
from __future__ import annotations

from ._base import Found, Source


def search(q: str, limit: int) -> list[Found]:
    from .. import manager
    return [Found(**{k: m[k] for k in ("name", "filename", "url", "folder", "type", "base", "size", "description")})
            for m in manager.search_models(q, limit)]


SOURCE = Source("comfyui-manager", "ComfyUI-Manager's list", search, rank=0)
