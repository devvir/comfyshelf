"""The disks ComfyShelf uses, and how full each one is: for the status bar. A disk is told by its device, so two
folders on the same disk (the output and the models, in one partition) are one entry, named by both.

What ComfyShelf keeps where: the output (generated images and videos, the folders it scans), its own data (the
database and the thumbnails), the model folders (the built-in one, folders 2 and 3, by their role), and the system
(SYSTEM): where ComfyShelf's own programs are, which in Docker is where Docker keeps every container, image and what
it built them from. That one fills without ComfyShelf writing a file, and an engine cannot start once it is full."""
from __future__ import annotations

import os
from pathlib import Path

last: list[dict] | None = None
SYSTEM = "The system"  # the disk the programs themselves are on (in Docker: its containers and images)


def _places() -> list[tuple[str, Path]]:
    """(what it holds, a folder of it), every one ComfyShelf uses that is there now."""
    from . import context, folders
    s = context.settings
    out: list[tuple[str, Path]] = [("Output", d) for d in s.move_dirs]
    out += [("Older images", d) for d in s.read_only]
    out.append(("ComfyShelf data", s.data_dir))
    out.append((SYSTEM, Path("/")))
    try:
        for f in folders.every():
            if f.path is not None and f.reachable():
                out.append(("Models" if f.role == folders.MAIN and f.slot == 1 else f"Models, {f.label.lower()} ({f.role})", f.path))
    except Exception:  # noqa: BLE001 - no engine set up (a bare install): its folders are not known
        pass
    return out


def read() -> list[dict]:
    """[{holds: [what], total, free}] one per disk, fullest first; a folder that cannot be read is left out. (Not
    where: the container's paths mean nothing to its user.)"""
    global last
    by: dict[int, dict] = {}
    for what, path in _places():
        try:
            dev, st = os.stat(path).st_dev, os.statvfs(path)
        except OSError:
            continue
        d = by.setdefault(dev, {"holds": [], "total": st.f_blocks * st.f_frsize, "free": st.f_bavail * st.f_frsize})
        if what not in d["holds"]:
            d["holds"].append(what)
    last = sorted(by.values(), key=lambda d: -(1 - d["free"] / d["total"]) if d["total"] else 0)
    return last
