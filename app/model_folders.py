"""Models in their family's folder: a model file directly in a kind's folder (checkpoints/x.safetensors) whose family is
known goes into that family's folder (checkpoints/SDXL/x.safetensors), where the folder itself tells its family. Done
when ComfyShelf starts and when a download arrives. Files already in a folder stay where they are: that is the
user's own order.

The same file already in the family's folder (an import brought it, or it was downloaded twice): the copy in the
kind's folder is removed. A different file of that name there: neither moves, and Library > Models lists it.

Workflows that name the file where it was find it under the same name (shelf.resolve, when a job is handed to the
engine), so nothing made before the move stops working."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from . import db, families, media, told, traits
from .traits import user

log = logging.getLogger("comfyshelf.models")

KINDS = told.KINDS
MODEL = media.MODEL_EXT  # (media.py: what a model file is)

unmoved: list[str] = []  # what could not go into its family's folder (a different file of that name is there)


def folder_for(family: str, file: str) -> str:
    """A family's folder name: its line of its own (Pony, Illustrious), else its name (SDXL, Flux.2, Wan)."""
    return families.kin(family, file) or families.label(family)


def same_file(a: Path, b: Path, whole: bool = False) -> bool:
    """The same file twice: the same size, start and end. whole: every byte, before one of the two is deleted (two
    versions of a model can share both ends)."""
    try:
        if os.path.samefile(a, b):
            return True
        size = a.stat().st_size
        if size != b.stat().st_size:
            return False
        part = 1 << 20
        with a.open("rb") as x, b.open("rb") as y:
            if x.read(part) != y.read(part):
                return False
            x.seek(max(0, size - part))
            y.seek(max(0, size - part))
            if x.read(part) != y.read(part):
                return False
            if whole:
                x.seek(0)
                y.seek(0)
                while piece := x.read(16 * part):
                    if piece != y.read(16 * part):
                        return False
            return True
    except OSError:
        return False


def _companions(src: Path) -> list[Path]:
    """The files that go with a model beside it: a preview picture, a model site's info (x.preview.png, x.civitai.info)."""
    stem = src.name[: -len(src.suffix)]
    return [p for p in src.parent.iterdir() if p != src and p.is_file() and p.name.startswith(stem + ".") and not p.name.endswith(".part")
            and p.suffix.lower() not in MODEL]


def place(c, root: Path, kind: str, name: str, book: traits.Book | None = None) -> str | None:
    """One file directly in a kind's folder, into its family's folder when its family is known: its new path in the
    models folder (diffusion_models/Wan/x.safetensors), or None when it stays."""
    if told.look(c, root, f"{kind}/{name}"):  # what is in it, before anyone asks what it is
        book = None
    book = book or traits.Book(c)
    family, how = book.family(name)
    if not family or family == traits.NOT_A_MODEL:
        return None
    rel = f"{folder_for(family, name)}/{name}"
    src = root / kind / name
    to = kind
    if kind == "checkpoints":  # a diffusion model alone (no VAE, no text encoder): ComfyUI loads it from diffusion_models
        from .manager import diffusion_only
        to = "diffusion_models" if diffusion_only(src) else kind
    dest = root / to / rel
    if dest.exists():
        if not same_file(src, dest, whole=True):
            unmoved.append(f"{kind}/{name}")
            return None
        for p in [src, *_companions(src)]:
            if not (dest.parent / p.name).exists():  # a picture or info only this copy had: kept with the one that stays
                os.replace(p, dest.parent / p.name)
            elif p != src:
                p.unlink()
        src.unlink(missing_ok=True)
        log.info("removed %s/%s: the same file is in %s", kind, name, rel)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        for p in _companions(src):
            if not (dest.parent / p.name).exists():
                os.replace(p, dest.parent / p.name)
        os.replace(src, dest)
        log.info("moved %s/%s into %s", kind, name, rel)
    if how == "set":  # the family you said goes with the file (each kind's files are named from their kind's folder)
        user.set_family(c, rel, family)
        user.set_family(c, name, None)
    return f"{to}/{rel}"


def tidy(root: Path | None, c=None) -> int:
    """Every model file directly in a kind's folder, into its family's folder: how many moved (or were duplicates).
    c: the connection to write a moved file's family on (an import's own, mid-import)."""
    unmoved.clear()
    if not root or not root.is_dir():
        return 0
    c = c or db.connect()
    book = traits.Book(c)
    n = 0
    for kind in KINDS:
        top = root / kind
        if not top.is_dir():
            continue
        for p in sorted(top.iterdir()):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in MODEL:
                try:
                    if place(c, root, kind, p.name, book):
                        n += 1
                except OSError as e:  # a file in use elsewhere, a read-only folder: it stays where it is
                    log.warning("could not move %s/%s: %s", kind, p.name, e)
    return n + _diffusion_out_of_checkpoints(root)


def _diffusion_out_of_checkpoints(root: Path) -> int:
    """A diffusion model alone in a subfolder of checkpoints (checkpoints/Wan/x.safetensors, put there before such
    files were told apart, or by hand) goes to the same subfolder of diffusion_models, where ComfyUI loads it. How
    many moved (or were duplicates)."""
    from .manager import diffusion_only
    top, n = root / "checkpoints", 0
    if not top.is_dir():
        return 0
    for src in sorted(p for p in top.rglob("*") if p.parent != top and p.is_file() and not p.is_symlink() and p.suffix.lower() in MODEL):
        if not diffusion_only(src):
            continue
        rel = src.relative_to(top)
        dest = root / "diffusion_models" / rel
        try:
            if dest.exists():
                if not same_file(src, dest, whole=True):
                    unmoved.append(f"checkpoints/{rel.as_posix()}")
                    continue
                for p in _companions(src):
                    if not (dest.parent / p.name).exists():
                        os.replace(p, dest.parent / p.name)
                src.unlink()
                log.info("removed checkpoints/%s: the same file is in diffusion_models", rel.as_posix())
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                for p in _companions(src):
                    if not (dest.parent / p.name).exists():
                        os.replace(p, dest.parent / p.name)
                os.replace(src, dest)
                log.info("moved checkpoints/%s into diffusion_models", rel.as_posix())
            n += 1
        except OSError as e:
            log.warning("could not move checkpoints/%s: %s", rel.as_posix(), e)
    return n
