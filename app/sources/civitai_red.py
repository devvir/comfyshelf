"""civitai.red: Civitai's twin site, the same API and models, NSFW ones too. Off unless chosen; when on, civitai.com
isn't asked as well (everything there is here)."""
from __future__ import annotations

from ._base import Source
from .civitai import searcher

SOURCE = Source("civitai-red", "Civitai .red (NSFW too)", searcher("civitai.red"), hosts=("civitai.red",), token="civitai",
                default=False, covers=("civitai",), rank=21)
