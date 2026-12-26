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
pictures picked together (Convert to video), each in a loader of its own, named so (Picture 1... when names has none). scenes: it makes the scenes of a film too (app/films.py)."""
from __future__ import annotations

import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "templates"
PICS = (".webp", ".png", ".jpg", ".jpeg")


def roots() -> dict[str, tuple[str, Path]]:
    """id: (title, folder)."""
    from . import context
    return {"shelf": ("ComfyShelf", APP), "mine": ("Yours", context.settings.data_dir / "templates")}


def _title(stem: str) -> str:
    return re.sub(r"[_-]+", " ", stem).strip().capitalize()


def index() -> list[dict]:
    """Groups like ComfyUI's index ({title, templates: [{name, title, description, tags, path, thumb}]})."""
    groups: list[dict] = []
    for rid, (title, root) in roots().items():
        by_group: dict[str, list[dict]] = {}
        for f in sorted(root.rglob("*.json"), key=lambda f: (len(f.relative_to(root).parts), str(f).lower())) if root.is_dir() else []:
            rel = f.relative_to(root)
            try:
                meta = (json.loads(f.read_text()).get("extra") or {}).get("shelf") or {}
            except (OSError, ValueError, AttributeError):
                continue
            pic = next((f.with_suffix(x) for x in PICS if f.with_suffix(x).is_file()), None)
            group = f"{title}: {_title(rel.parent.name)}" if rel.parent != Path(".") else title
            by_group.setdefault(group, []).append({
                "name": f.stem, "title": meta.get("title") or _title(f.stem), "description": meta.get("description") or "",
                "tags": meta.get("tags") or [], "path": f"local:{rid}/{rel.as_posix()}", "openSource": True,
                "purpose": meta.get("purpose") or "", "stages": meta.get("stages") or [], "vram": meta.get("vram"),
                "artifacts": meta.get("artifacts") or [],
                **({"applies_to": meta["applies_to"], "menu": meta.get("menu") or meta.get("title") or _title(f.stem),
                    "keeps_source": bool(meta.get("keeps_source")), "together": meta.get("together"), "scenes": bool(meta.get("scenes"))} if meta.get("applies_to") else {}),
                "thumb": f"local:{rid}/{pic.relative_to(root).as_posix()}" if pic else None})
        groups += [{"title": g, "local": rid, "templates": ts} for g, ts in by_group.items()]
    return groups


def ours(path: str | None) -> bool:
    """A template that comes with ComfyShelf."""
    return bool(path and path.startswith("local:shelf/"))


def file(path: str) -> Path | None:
    """A local template's file (local:ROOT/rel), None when it's not one of ours or not there."""
    rid, _, rel = path.removeprefix("local:").partition("/")
    root = roots().get(rid, (None, None))[1]
    if not path.startswith("local:") or root is None or not rel or ".." in Path(rel).parts:
        return None
    f = (root / rel).resolve()
    return f if f.is_file() and root.resolve() in f.parents else None


class Taken(ValueError):
    """A template of that name exists, and the one saving may not replace it."""


def save(name: str, workflow: dict, description: str = "", replace: bool = True) -> str:
    """The workflow kept as one of yours: its path. replace=False: a template of the same name is not replaced (the
    folder is everyone's on this machine: only root replaces what another saved)."""
    stem = re.sub(r"[^\w .()+,-]+", "_", name).strip(" ._")[:120]
    if not stem:
        raise ValueError("a name")
    root = roots()["mine"][1]
    root.mkdir(parents=True, exist_ok=True)
    extra = dict(workflow.get("extra") or {}, shelf={"title": name.strip(), "description": description.strip()})
    f = root / f"{stem}.json"
    if not replace and f.exists():
        raise Taken(f"A template named {name.strip()!r} already exists. Choose another name.")
    f.write_text(json.dumps({**workflow, "extra": extra}))
    return f"local:mine/{stem}.json"
