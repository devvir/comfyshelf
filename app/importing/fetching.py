"""The import's second stage (docs/design/import.md): the files this install lacks are downloaded into staging
folders. Nothing of this install changes: an import stopped here leaves it as it was.

Each file goes to <staging>/<its path>.part first and takes its name once whole and checked against its sha256. A
fetch started again goes on from what is there: whole files are kept, a .part goes on where it stopped."""
from __future__ import annotations

import hashlib
import shutil
import threading
import time
from pathlib import Path

from .remote import Remote, Unreachable

PROGRESS_EVERY_S = 1.0  # the page is told how far the fetch is at most this often
# the kinds ticked on the page, and the file lists each one fetches
LISTS = {"images": ("images",), "trash": ("trash",), "models": ("models",), "uploads": ("uploads",), "workflows": ("workflows", "templates")}
SKIPPABLE = {"models": "models", "workflows": "workflows", "templates": "templates", "uploads": "uploads"}  # list -> its question


class Stopped(Exception):
    """Stop was pressed: what is staged stays, for a fetch started again."""


def wanted(s: dict) -> dict[str, list[dict]]:
    """The files to fetch, by list: those of the ticked kinds, less those whose question says to skip theirs."""
    answers = {q["id"]: q["answer"] for q in s.get("questions", [])}
    out: dict[str, list[dict]] = {}
    for kind, lists in LISTS.items():
        if not s.get("choices", {}).get(kind):
            continue
        for name in lists:
            fs = s.get("fetch", {}).get(name, [])
            if answers.get(SKIPPABLE.get(name, "")) == "skip":
                fs = [f for f in fs if not f.get("differs")]
            out[name] = fs
    return out


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def _whole(p: Path, f: dict) -> bool:
    """A staged file that is the one listed: its size, and its content when the list has it."""
    try:
        if p.stat().st_size != f["size"]:
            return False
    except OSError:
        return False
    return not f.get("sha256") or sha256_of(p) == f["sha256"]


def room_needed(todo: dict[str, list[dict]], staging) -> list[str]:
    """Where the disk has less room than the files to fetch there need: a sentence for each."""
    need: dict[Path, int] = {}
    for name, fs in todo.items():
        where = staging(name)
        need[where] = need.get(where, 0) + sum(f["size"] for f in fs if not (where / f["path"]).exists())
    need = {_existing(w): n for w, n in need.items()}
    by_disk: dict[int, tuple[Path, int]] = {}
    for where, n in need.items():
        dev = where.stat().st_dev
        first, total = by_disk.get(dev, (where, 0))
        by_disk[dev] = (first, total + n)
    out = []
    for where, n in by_disk.values():
        free = shutil.disk_usage(where).free
        if n > free:
            out.append(f"The disk of {where} has {free / 1e9:.1f} GB free. The files to import there need {n / 1e9:.1f} GB.")
    return out


def _existing(p: Path) -> Path:
    """The folder itself, or the nearest one above it that exists (where it will be made)."""
    while not p.exists() and p.parent != p:
        p = p.parent
    return p


def run(remote: Remote, todo: dict[str, list[dict]], staging, stop: threading.Event, report) -> dict:
    """Downloads every file not staged whole yet. report(progress) is called at most every PROGRESS_EVERY_S."""
    p = {"files": sum(len(fs) for fs in todo.values()), "bytes": sum(f["size"] for fs in todo.values() for f in fs),
         "done_files": 0, "done_bytes": 0, "file": None}
    last = [0.0]

    def tell(force: bool = False) -> None:
        if force or time.monotonic() - last[0] >= PROGRESS_EVERY_S:
            last[0] = time.monotonic()
            report(dict(p))

    def add(n: int) -> None:
        if stop.is_set():
            raise Stopped
        p["done_bytes"] += n
        tell()

    for name, fs in todo.items():
        root = staging(name)
        for f in fs:
            dest = root / f["path"]
            if _whole(dest, f):
                p["done_files"] += 1
                p["done_bytes"] += f["size"]
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            part = dest.with_name(dest.name + ".part")
            p["file"] = f["path"]
            have = part.stat().st_size if part.exists() else 0
            p["done_bytes"] += have
            tell(force=True)
            remote.file(name, f["path"], part, add)
            if not _whole(part, f):
                p["done_bytes"] -= part.stat().st_size
                part.unlink(missing_ok=True)
                raise Unreachable(f"The file {f['path']} came over damaged. Start the import again to fetch it once more.")
            part.replace(dest)
            p["done_files"] += 1
    p["file"] = None
    tell(force=True)
    return p
