"""GGUF files of the models ComfyUI knows and ComfyUI-GGUF does not yet: built into the engine's image.

ComfyUI-GGUF reads a file's architecture name and refuses any name that is not on its own short list, before it
reads a weight: "Unexpected architecture type in GGUF file: 'minimax_h3'". ComfyUI itself knows these models, and
tells which one a file is from its weights, as it does for a .safetensors file. So the names are added to
ComfyUI-GGUF's list in memory (teach.py): nothing of that pack is changed on disk, and an update of it undoes nothing.
Where ComfyUI-GGUF is not installed there is nothing to do, and this pack does nothing.
"""
from __future__ import annotations

import logging
import sys

from .teach import teach

log = logging.getLogger("comfyshelf.gguf")
_done = False


def _now() -> bool:
    global _done
    if not _done:
        added = teach(list(sys.modules.values()))
        if added is not None:
            _done = True
            if added:
                log.info("ComfyUI-GGUF also reads GGUF files of: %s", ", ".join(added))
    return _done


def _each_prompt(json_data):
    _now()  # ComfyUI-GGUF may be loaded after this pack: looked for again until it is found
    return json_data


if not _now():
    try:
        import server
        server.PromptServer.instance.add_on_prompt_handler(_each_prompt)
    except Exception:  # noqa: BLE001 - loaded outside a running ComfyUI (a test, a tool): nothing to wait for
        pass

NODE_CLASS_MAPPINGS: dict = {}
NODE_DISPLAY_NAME_MAPPINGS: dict = {}
