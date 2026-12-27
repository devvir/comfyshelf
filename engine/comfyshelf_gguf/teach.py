"""ComfyUI-GGUF's list of the diffusion models it reads, given the names it lacks (see __init__.py)."""
from __future__ import annotations

# the architecture names GGUF files of these models carry: ComfyUI reads the models themselves
KNOWN = ("minimax_h3",)


def teach(modules) -> list[str] | None:
    """The names added to ComfyUI-GGUF's list, in any of these modules; none to add: []. ComfyUI-GGUF not among
    the modules (not installed, or not loaded yet): None."""
    found, added = False, []
    for m in modules:
        try:  # (a module that loads itself when asked can fail here: not the one looked for)
            have = getattr(m, "IMG_ARCH_LIST", None)
            if not isinstance(have, (set, list)) or not hasattr(m, "gguf_sd_loader"):
                continue
        except Exception:  # noqa: BLE001
            continue
        found = True
        for name in KNOWN:
            if name not in have:
                have.add(name) if isinstance(have, set) else have.append(name)
                added.append(name)
    return added if found else None
