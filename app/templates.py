"""Templates of our own, beside the engine's (ComfyUI's and its packs'): workflow files in folders, no code.

  templates/ (in the app)          ComfyShelf's: shipped with it
  DATA_DIR/templates/              yours: saved from the canvas, or dropped there

Each .json file is a template (a workflow, as ComfyUI saves it). A subfolder is a group. A picture with the same
name (.webp, .png, .jpg) is its thumbnail. A workflow's extra.shelf may say {title, description, tags}; otherwise
the title is the file's name. It may also say what the template is for (purpose, one line), its stages in order,
the video memory it needs (vram, in GB), and the steps it keeps as artifacts (their labels): the Templates window
shows them on the template's page. A template that works on one picture or video says so, applies_to ("images" or
"videos") with its name in the menu: the Enhance menu of a picture or video of that kind lists it (routes/applying.py).
keeps_source: the file it started from becomes an artifact of the result, out of the gallery (Extend a video). together: {min, max, names}: it makes one result from that many
pictures picked together (Convert to video), each in a loader of its own, named so (Picture 1... when names has none): draw it with
a loader for the most it takes, and those a job has no picture for are left out. scenes: it makes the scenes of a movie too (extensions/movies)."""
from __future__ import annotations

import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "templates"
PICS = (".webp", ".png", ".jpg", ".jpeg")


def roots() -> dict[str, tuple[str, list[Path]]]:
    """id: (title, its folders). Those of the extensions that ship with ComfyShelf are ComfyShelf's: a template keeps
    its address when it moves into one. An installed extension's are under its own name."""
    from . import context, extensions
    theirs = extensions.folders("templates")
    return {"shelf": ("ComfyShelf", [APP, *(d for e, d in theirs if e.shipped)]), "mine": ("Yours", [context.settings.data_dir / "templates"]),
            **{f"x-{e.id}": (e.label, [d]) for e, d in theirs if not e.shipped}}


def _title(stem: str) -> str:
    words = re.sub(r"[_-]+", " ", stem).strip()
    return words[:1].upper() + words[1:]  # (capitals a name has stay: a folder named 3D is 3D)


def together(wf: dict) -> dict | None:
    """How many pictures a template makes one result from ({min, max, names, tag}): never more than it has loaders
    for, unless the app builds it anew with a loader for each (its spec)."""
    meta = (wf.get("extra") or {}).get("shelf") or {}
    both = meta.get("together")
    if not both:
        return None
    if meta.get("spec"):
        return both
    have = sum(n.get("type") == "LoadImage" for n in wf.get("nodes") or [])
    return {**both, "min": min(both["min"], have), "max": min(both["max"], have)}


def index() -> list[dict]:
    """Groups like ComfyUI's index ({title, templates: [{name, title, description, tags, path, thumb}]})."""
    groups: list[dict] = []
    for rid, (title, folders) in roots().items():
        by_group: dict[str, list[dict]] = {}
        there = [(f, root) for root in folders if root.is_dir() for f in root.rglob("*.json")]
        for f, root in sorted(there, key=lambda x: (len(x[0].relative_to(x[1]).parts), str(x[0].relative_to(x[1])).lower())):
            rel = f.relative_to(root)
            try:
                wf = json.loads(f.read_text())
                meta, several = (wf.get("extra") or {}).get("shelf") or {}, together(wf)
            except (OSError, ValueError, AttributeError, TypeError, KeyError):  # not one, or its card is not as it must be
                continue
            pic = next((f.with_suffix(x) for x in PICS if f.with_suffix(x).is_file()), None)
            group = f"{title}: {_title(rel.parent.name)}" if rel.parent != Path(".") else title
            by_group.setdefault(group, []).append({
                "name": f.stem, "title": meta.get("title") or _title(f.stem), "description": meta.get("description") or "",
                "tags": meta.get("tags") or [], "path": f"local:{rid}/{rel.as_posix()}", "openSource": True,
                "purpose": meta.get("purpose") or "", "stages": meta.get("stages") or [], "vram": meta.get("vram"),
                "artifacts": meta.get("artifacts") or [],
                **({"applies_to": meta["applies_to"], "menu": meta.get("menu") or meta.get("title") or _title(f.stem),
                    "keeps_source": bool(meta.get("keeps_source")), "together": several, "scenes": bool(meta.get("scenes"))} if meta.get("applies_to") else {}),
                "thumb": f"local:{rid}/{pic.relative_to(root).as_posix()}" if pic else None})
        groups += [{"title": g, "local": rid, "templates": ts} for g, ts in by_group.items()]
    return groups


def ours(path: str | None) -> bool:
    """A template that comes with ComfyShelf."""
    return bool(path and path.startswith("local:shelf/"))


def file(path: str) -> Path | None:
    """A local template's file (local:ROOT/rel), None when it's not one of ours or not there."""
    rid, _, rel = path.removeprefix("local:").partition("/")
    if not path.startswith("local:") or not rel or ".." in Path(rel).parts:
        return None
    for root in roots().get(rid, ("", []))[1]:
        f = (root / rel).resolve()
        if f.is_file() and root.resolve() in f.parents:
            return f
    return None


class Taken(ValueError):
    """A template of that name exists, and the one saving may not replace it."""


# what a template's card says that still holds for a changed copy of it. Not what the app builds the shipped one from
# (its spec, its parts): a copy built anew from those would lose the changes
KEPT = ("purpose", "stages", "vram", "tags", "artifacts", "tips", "points", "own_model")
MENU = ("applies_to", "together", "scenes", "keeps_source")  # the menu it is listed in, and what it takes there


def _card(shelf: dict, name: str, description: str) -> dict:
    """The card of a template saved from the canvas: its name and description, and what it said before."""
    out = {k: shelf[k] for k in KEPT if k in shelf}
    if shelf.get("applies_to") and not (shelf.get("parts") or shelf.get("extends")):  # those are built for each video
        out |= {k: shelf[k] for k in MENU if k in shelf}
        out["menu"] = name  # beside the one it was made from, under its own name
    return {**out, "title": name, "description": description or shelf.get("description") or ""}


def save(name: str, workflow: dict, description: str = "", replace: bool = True) -> str:
    """The workflow kept as one of yours: its path. replace=False: a template of the same name is not replaced (the
    folder is everyone's on this machine: only root replaces what another saved)."""
    stem = re.sub(r"[^\w .()+,-]+", "_", name).strip(" ._")[:120]
    if not stem:
        raise ValueError("a name")
    root = roots()["mine"][1][0]
    root.mkdir(parents=True, exist_ok=True)
    was = workflow.get("extra") or {}
    extra = dict(was, shelf=_card(was.get("shelf") or {}, name.strip(), description.strip()))
    f = root / f"{stem}.json"
    if not replace and f.exists():
        raise Taken(f"A template named {name.strip()!r} already exists. Choose another name.")
    f.write_text(json.dumps({**workflow, "extra": extra}))
    return f"local:mine/{stem}.json"
