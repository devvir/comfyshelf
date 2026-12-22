"""The import's second stage (notes/design/import.md): the files this install lacks are downloaded into staging
folders. Nothing of this install changes: an import stopped here leaves it as it was.

Each file goes to <staging>/<its path>.part first and takes its name once whole and checked against its sha256. A
fetch started again goes on from what is there: whole files are kept, a .part goes on where it stopped."""
from __future__ import annotations

import hashlib
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .paths import under
from .remote import Remote

PROGRESS_EVERY_S = 1.0  # the page is told how far the fetch is at most this often
# the kinds ticked on the page, and the file lists each one fetches
LISTS = {"images": ("images",), "trash": ("trash",), "artifacts": ("artifacts",), "models": ("models",), "uploads": ("uploads",),
         "workflows": ("workflows", "templates")}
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


def run(remote: Remote, todo: dict[str, list[dict]], staging, stop: threading.Event, report, parallel: int = 1) -> dict:
    """Downloads every file not staged whole yet, parallel at a time (many small files are not one wait each).
    report(progress) is called at most every PROGRESS_EVERY_S."""
    p = {"files": sum(len(fs) for fs in todo.values()), "bytes": sum(f["size"] for fs in todo.values() for f in fs),
         "done_files": 0, "done_bytes": 0, "file": None, "changed": 0}
    lock, last = threading.Lock(), [0.0]

    def tell(force: bool = False) -> None:
        with lock:
            if not force and time.monotonic() - last[0] < PROGRESS_EVERY_S:
                return
            last[0] = time.monotonic()
            now = dict(p)
        report(now)

    def add(n: int) -> None:
        if stop.is_set():
            raise Stopped
        with lock:
            p["done_bytes"] += n
        tell()

    def one(name: str, f: dict) -> None:
        dest = under(staging(name), f["path"])
        if _whole(dest, f):
            with lock:
                p["done_files"] += 1
                p["done_bytes"] += f["size"]
            return
        if stop.is_set():
            raise Stopped
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        with lock:
            p["file"] = f["path"]
            p["done_bytes"] += part.stat().st_size if part.exists() else 0
        for _ in range(2):  # a second time from the start: a .part kept from an earlier fetch may be stale
            remote.file(name, f["path"], part, add)
            if _whole(part, f):
                break
            with lock:
                p["done_bytes"] -= part.stat().st_size if part.exists() else 0
            part.unlink(missing_ok=True)
        else:  # still not the file the check listed: it changed there since. Left out, and said when the import ends
            with lock:
                p["changed"] = p.get("changed", 0) + 1
                p["done_bytes"] += f["size"]
                p["done_files"] += 1
            return
        part.replace(dest)
        with lock:
            p["done_files"] += 1

    work = [(name, f) for name, fs in todo.items() for f in fs]
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        running = [pool.submit(one, name, f) for name, f in work]
        try:
            for r in running:
                r.result()  # the first failure (or Stop) ends the fetch
        except BaseException:
            stop.set()  # the others stop at their next block, keeping what came
            for r in running:
                r.cancel()
            raise
    p["file"] = None
    tell(force=True)
    return p
