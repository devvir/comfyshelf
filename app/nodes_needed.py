"""The nodes a workflow uses that the engine does not have, as what a window offers to add with one click (the
same list as missing model files: TaskNotices, NeededFiles). ComfyShelf's own nodes (named Shelf...) come with its
engine: an engine built before they existed is updated (rebuilt from this version). Any other node comes in a pack:
the pack that has it is installed (ComfyUI-Manager's map, the most starred first). A node no known pack has is
listed by its name, with nothing to press."""
from __future__ import annotations

from collections.abc import Callable

from . import canvas

OWN = "Shelf"      # ComfyShelf's own nodes (engine/comfyshelf_*) are named so
ENGINE = "engine"  # where an engine node goes, as the list says it (NeededFiles: Update the engine)
PACK = "custom_nodes"


def unknown(workflow: dict, defs: Callable[[str], dict | None]) -> list[str]:
    """The node types of a workflow (ComfyUI's page format, its subgraphs too) the engine has no definition of."""
    try:
        g = canvas._Graph(workflow, defs)
    except canvas.CanvasError:
        return []
    return sorted({n["type"] for n in g.nodes.values()
                   if n.get("mode", 0) not in (canvas.NEVER, canvas.BYPASS) and n["type"] not in canvas.VIRTUAL and g.definition(n) is None})


def unknown_in_job(job: dict, defs: Callable[[str], dict | None]) -> list[str]:
    """The same for a job (ComfyUI's API format)."""
    return sorted({n["class_type"] for n in job.values() if isinstance(n, dict) and n.get("class_type") and not defs(n["class_type"])})


def needs(types: list[str]) -> list[dict]:
    """What a window lists for these node types: {name, url, where} each (where: engine, or custom_nodes)."""
    if not types:
        return []
    own = [t for t in types if t.startswith(OWN)]
    out = [{"name": f"ComfyShelf's engine nodes: {', '.join(own)}", "url": "", "where": ENGINE}] if own else []
    rest = [t for t in types if not t.startswith(OWN)]
    try:
        from . import manager
        found = manager.packs_for(rest) if rest else {}
    except Exception:  # noqa: BLE001 - the packs' list could not be read (no network): each node by its name, nothing to press
        found = {}
    packs: dict[str, dict] = {}
    for t in rest:
        best = (found.get(t) or [None])[0]
        if best:
            p = packs.setdefault(best["url"], {"name": best["title"], "url": best["url"], "where": PACK, "nodes": []})
            p["nodes"].append(t)
        else:
            out.append({"name": f"{t} (no known pack has this node)", "url": "", "where": PACK})
    return out + [{k: v for k, v in p.items() if k != "nodes"} for p in packs.values()]
