"""The engine's input folder, kept clean. ComfyUI never removes what is put there, and it fills up: every picture
handed to the engine for a job (a source to enhance, a frame, a mask) stays. ComfyShelf puts a file there only for
the engine, and keeps the real copy elsewhere: the picture in the library, or the artifact a job kept of it.

- When a job ends, the files it named are removed, unless a job still waiting or running names them too. Each one's
  source (a file here with the same bytes) is kept in engine_files, so it is put back when a job needs it again: a
  workflow left open on the canvas still runs.
- Every so often, whatever else is there, older than the setting, and named by no waiting or running job is removed
  (a file uploaded on the canvas and never run, ComfyUI's own leftovers). One that can be put back is noted first.

Only for an engine whose input folder this process can write (an engine elsewhere keeps its own)."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from . import context, engine_files, hashes
from .states import ACTIVE, IMG

log = logging.getLogger(__name__)
SUFFIX = " [input]"  # ComfyUI accepts a file of its input folder named so


def _there() -> Path | None:
    client = context.comfy_client
    return client._own("input") if client else None


def _prefs():
    from . import prefs
    return prefs.now().library.input


def named(graph: dict) -> set[str]:
    """Every text a job's nodes are given that could name a file of the input folder (as the folder has it)."""
    out: set[str] = set()
    for n in (graph or {}).values():
        for v in ((n.get("inputs") or {}).values() if isinstance(n, dict) else ()):
            if isinstance(v, str) and v.strip() and "\n" not in v and len(v) < 500:
                out.add(v.removesuffix(SUFFIX).strip())
    return out


def _of_job(row) -> set[str]:
    try:
        names = named(json.loads(row["graph"] or "{}"))
        names |= {name for _, name in json.loads(row["inputs"] or "[]")}
    except (ValueError, TypeError):
        return set()
    return names


def in_use(c) -> set[str]:
    """What the jobs still waiting or running name."""
    used: set[str] = set()
    for r in c.execute(f"SELECT graph, inputs FROM queue WHERE state IN ({','.join('?' * len(ACTIVE))})", list(ACTIVE)):
        used |= _of_job(r)
    return used


def _source(c, name: str) -> str | None:
    """Where a file the input folder had can be read from now (the canvas shows it from there too)."""
    for r in c.execute("SELECT source FROM engine_files WHERE type = 'input' AND name = ? AND source IS NOT NULL", (name,)):
        if Path(r[0]).is_file():
            return r[0]
    return None


def _kept(c, f: Path) -> str | None:
    """A file here with the same bytes: a picture of the library, or an artifact (a job keeps what it started from)."""
    try:
        sha = hashes.of_file(f)
    except OSError:
        return None
    for q in (f"SELECT path FROM images WHERE sha256 = ? AND missing = {IMG.PRESENT}", "SELECT path FROM artifacts WHERE sha256 = ?"):
        for r in c.execute(q, (sha,)):
            if Path(r[0]).is_file():
                return r[0]
    return None


def _drop(c, there: Path, name: str, profile: int | None, *, old_enough: bool) -> bool:
    """One file removed if it can be put back (its source found, or a copy here), or if it is old enough anyway."""
    f = there / name
    src = _source(c, name) or _kept(c, f)
    if not src and not old_enough:
        return False
    if src and profile is not None:
        engine_files.record(c, "input", [name], profile, source=src)
    try:
        f.unlink()
    except OSError:
        return False
    return True


def after_job(c, job_id: str) -> int:
    """The input files a job named, removed once it ended (job.ended). How many."""
    there = _there()
    if there is None or not _prefs().clean:
        return 0
    row = c.execute("SELECT graph, inputs, profile FROM queue WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return 0
    busy, n = in_use(c), 0
    for name in sorted(_of_job(row) - busy):
        if (there / name).is_file() and _drop(c, there, name, row["profile"], old_enough=False):
            n += 1
    c.commit()
    return n


def sweep(c) -> int:
    """What else is there, older than the setting, that no job waiting or running names: removed (its source noted
    first, when there is one). Empty folders go too. How many files."""
    there = _there()
    if there is None or not _prefs().clean:
        return 0
    busy, cut, n = in_use(c), time.time() - _prefs().keep_hours * 3600, 0
    for f in sorted(p for p in there.rglob("*") if p.is_file()):
        name = f.relative_to(there).as_posix()
        if name in busy:
            continue
        try:
            old = f.stat().st_mtime < cut
        except OSError:
            continue
        if old and _drop(c, there, name, None, old_enough=True):
            n += 1
    for d in sorted((p for p in there.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        try:
            d.rmdir()  # (only an empty one)
        except OSError:
            pass
    c.commit()
    if n:
        log.info("input folder: %d files removed", n)
    return n


def put_back(c, graph: dict, client) -> None:
    """The files a job names that were removed from the input folder, put back from their sources before it runs."""
    names = named(graph)
    if not names:
        return
    own = client._own("input")
    q = ",".join("?" * len(names))
    for name, source in c.execute(f"SELECT DISTINCT name, source FROM engine_files WHERE type = 'input' AND source IS NOT NULL AND name IN ({q})", list(names)).fetchall():
        if own and (own / name).is_file():
            continue
        p = Path(source)
        if p.is_file():
            client.upload(p.read_bytes(), name)
