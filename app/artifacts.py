"""Artifacts: pictures that belong to an image without being images of the gallery. They show how it was made: the
picture before a hires pass, before the faces were redrawn, or the original an enhancement started from. They are
kept so the image can be looked at beside them and compared, and they never fill the gallery.

A result's artifacts are what it was made from and on the way: the files its job was given (the picture a video
starts from), the original an enhancement started from, the video an extension continued, and the pictures saved on
the way. Being an artifact does not take a file out of the gallery: an artifact is a fork (fork(): a hard link, or a
copy where one cannot be made), each with a life of its own. Deleting the result deletes its artifacts, never the
file they were forked from; deleting that file leaves the artifacts.

The kinds:
  step      a picture a "Keep as artifact" node saved (engine/comfyshelf_artifacts). The job names its files so they
            wait in the staging folder's .artifacts/ (prefix()), where the watcher never files images; file_staged()
            moves them to the output folder's .artifacts/<job>/ and records them.
  input     a file the job was given (keep_input()): the picture an image-to-video or image-to-image job started
            from. A file uploaded for the job, which the library does not have, is kept the same way (keep_upload()). It stays in the gallery. The picture's own artifacts come before it, and a job given an artifact
            (New task made again from an extended video) gets that artifact and those before it.
  original  the image an enhancement started from, once the enhanced image arrives (keep_original()); it also
            stays in the gallery, or leaves it, as the Enhance setting says.
  extended  the same for the video an extension started from (Extend a video): every version before is kept, so
            an extension can be undone (undo_extension(): the video before goes back, the extension to the trash)
            and tried again from any of them (copy_chain()).
  part      a file joined with others into the result (a movie's scenes: extensions/movies), in their order (gather()). It
            leaves the gallery, or stays there too, as chosen. Each keeps the job it was made by (source_job), whose own
            artifacts stay as they are, for when it goes back.

An image finds its artifacts through the job that made it (images.job = artifacts.job): artifacts may arrive before
their image, and an image an enhancement replaced hands its own artifacts on to the enhanced one, so the whole way
from the first step to the last is one list. Deleting an image for good deletes its artifacts (listeners/artifacts.py).
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import time
from pathlib import Path

from .states import ACTIVE, IMG
from . import hashes, media

FOLDER = ".artifacts"   # under the output folder, and under a space's staging folder while they wait
NODE = "ShelfArtifact"  # the engine's "Keep as artifact"
ENHANCING = "('enhance', 'auto')"  # the kinds of submission that enhance their source (a New task from an image only starts from it)
EXTENDING = "('extend')"           # the kind that extends a video: its source is kept as an artifact the same way
SETTLE_S = 1.0          # how long a staged file waits before it is taken: the engine may still be writing it
_NAME = re.compile(r"cs-(.+?)~([0-9a-f]{8})_(\d+)_\.(png|jpe?g|webp)$", re.I)  # cs-<node>~<job>_<counter>_ (jobqueue.in_space)


def folder(settings) -> Path:
    return settings.scan_dirs[0] / FOLDER


def prefix(slug: str, node_mark: str, job: str) -> str:
    """The file name prefix of a Keep as artifact node in a job: in the space's staging folder, under .artifacts/."""
    return f"{slug}/{FOLDER}/cs-{node_mark}~{job[:8]}"


def _size(path: Path) -> tuple[int | None, int | None]:
    try:
        with media.opened(path) as im:
            return im.size
    except OSError:
        return None, None


def is_sound(path) -> bool:
    """A sound file (sounds.KINDS): an artifact that is heard, with no picture to show or compare."""
    from . import sounds
    return Path(str(path)).suffix.lower() in sounds.KINDS


def fork(src: Path, dest: Path) -> None:
    """dest made the same file as src, with a life of its own: a hard link (no space taken), else a copy (another
    drive, or a file system without links)."""
    import os
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dest)
    except OSError:
        shutil.copy2(src, dest)


def _first(c: sqlite3.Connection, job: str, aid: int) -> None:
    """This artifact first in its job's list (what the job started from comes before what it made on the way)."""
    rest = [x for (x,) in c.execute("SELECT id FROM artifacts WHERE job = ? AND id != ? ORDER BY ord, id", (job, aid))]
    for i, x in enumerate([aid, *rest], 1):
        c.execute("UPDATE artifacts SET ord = ? WHERE id = ?", (i, x))


def keep_input(c: sqlite3.Connection, settings, job: str, path: str, profile: int) -> bool:
    """A file the job was given, forked into its artifacts as what it started from, after the way to it: a picture's
    own artifacts (the original before it was enhanced), or, for an artifact (a video before an extension, made again
    in New task), it and those before it (copy_chain()), as it was. So a result shows everything it was made from,
    and can be made again from any step. Once per job and file. False: kept already, or gone."""
    src = Path(path)
    if not src.is_file():
        return False
    if c.execute("SELECT 1 FROM artifacts WHERE job = ? AND (source_path = ? OR path = ?) LIMIT 1", (job, path, path)).fetchone():
        return False
    if FOLDER in src.parts:  # an artifact: the first one kept of this file has the way to it
        a = c.execute("SELECT id FROM artifacts WHERE path = ? AND profile = ? ORDER BY id LIMIT 1", (path, profile)).fetchone()
        if a is None:
            return False
        copy_chain(c, a["id"], job)
        c.commit()
        return True
    if is_sound(src):  # a sound the task was given (a voice, a song): kept after what the job started from, to be heard
        sha = hashes.of_file(src)
        dest = folder(settings) / job / f"sound-{sha[:16]}{src.suffix.lower()}"
        if not dest.exists():
            fork(src, dest)
        c.execute("INSERT INTO artifacts(job, kind, label, ord, path, sha256, made_at, profile, source_path) VALUES (?, 'input', 'Sound', ?, ?, ?, ?, ?, ?)",
                  (job, _next_ord(c, job), str(dest), sha, src.stat().st_mtime, profile, path))
        c.commit()
        return True
    r = c.execute("SELECT sha256, width, height, made_at, graph_json, job FROM images WHERE path = ?", (path,)).fetchone()
    sha = r["sha256"] if r else hashes.of_file(src)
    dest = folder(settings) / job / f"input-{sha[:16]}{src.suffix.lower()}"
    if not dest.exists():
        fork(src, dest)
    w, h = (r["width"], r["height"]) if r and r["width"] else _size(dest)
    aid = c.execute("INSERT INTO artifacts(job, kind, label, ord, path, sha256, width, height, made_at, profile, graph_json, source_path, source_job) "
                    "VALUES (?, 'input', 'Started from', 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (job, str(dest), sha, w, h, r["made_at"] if r else src.stat().st_mtime, profile,
                     r["graph_json"] if r else None, path, r["job"] if r else None)).lastrowid
    _first(c, job, aid)
    if r and r["job"] and r["job"] != job:  # the picture's own way to it, before it
        last = c.execute("SELECT id FROM artifacts WHERE job = ? ORDER BY ord DESC, id DESC LIMIT 1", (r["job"],)).fetchone()
        if last:
            copy_chain(c, last["id"], job)
    c.commit()
    return True


KEPT_KINDS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".mp4", ".webm", ".mov", ".mkv")  # what an artifact shows as


def keep_upload(c: sqlite3.Connection, settings, job: str, name: str, data: bytes, profile: int) -> bool:
    """A file the job loaded that is not the library's: one uploaded to the engine for it (the canvas's Load Image, a
    photograph to restore). Kept as what the job started from, like a library file (keep_input); when the library
    has the same file, that one is kept, with the way to it. Once per job and file. False: kept already, or not a
    picture or a video."""
    import hashlib

    from . import whole
    suffix = Path(name).suffix.lower()
    if suffix not in KEPT_KINDS or not data:
        return False
    sha = hashlib.sha256(data).hexdigest()
    if c.execute("SELECT 1 FROM artifacts WHERE job = ? AND sha256 = ? LIMIT 1", (job, sha)).fetchone():
        return False
    own = c.execute(f"SELECT path FROM images WHERE sha256 = ? AND profile = ? AND missing = {IMG.PRESENT} LIMIT 1", (sha, profile)).fetchone()
    if own and Path(own["path"]).is_file():
        return keep_input(c, settings, job, own["path"], profile)
    dest = folder(settings) / job / f"input-{sha[:16]}{suffix}"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        whole.write(dest, data)
    w, h = _size(dest)
    aid = c.execute("INSERT INTO artifacts(job, kind, label, ord, path, sha256, width, height, made_at, profile) "
                    "VALUES (?, 'input', 'Started from', 0, ?, ?, ?, ?, ?, ?)", (job, str(dest), sha, w, h, time.time(), profile)).lastrowid
    _first(c, job, aid)
    c.commit()
    return True


def uploads_of(graph: dict, mine: set[str]) -> list[str]:
    """The files a job's nodes load from the engine's input folder, of those this space put there (engine_files):
    whatever the node, a value that names one of them is a file the job was given."""
    found = []
    for n in graph.values() if isinstance(graph, dict) else []:
        for v in ((n.get("inputs") or {}) if isinstance(n, dict) else {}).values():
            name = v.removesuffix(" [input]") if isinstance(v, str) else None
            if name and name in mine and name not in found:
                found.append(name)
    return found


def _next_ord(c: sqlite3.Connection, job: str) -> int:
    return (c.execute("SELECT MAX(ord) FROM artifacts WHERE job = ?", (job,)).fetchone()[0] or 0) + 1


def staged(settings) -> list[Path]:
    """The files waiting in the staging folder's .artifacts/ folders (a space's, or the staging folder's own)."""
    root = settings.staging_dir
    dirs = [root / FOLDER, *(d / FOLDER for d in root.iterdir() if d.is_dir() and not d.name.startswith("."))] if root.is_dir() else []
    return sorted(f for d in dirs if d.is_dir() for f in d.iterdir() if f.is_file() and _NAME.search(f.name))


def _job(c: sqlite3.Connection, short: str) -> sqlite3.Row | None:
    """The queued job a file's name points at (its first 8 characters), the newest when two share them."""
    return c.execute("SELECT id, graph, profile FROM queue WHERE id >= ? AND id < ? ORDER BY created_at DESC LIMIT 1",
                     (short, short + "\uffff")).fetchone()


def label_of(graph: dict, node_mark: str) -> str:
    """What a Keep as artifact node says its pictures show (its label), else its title."""
    from .jobqueue import mark
    for k, n in graph.items():
        if isinstance(n, dict) and mark(k) == node_mark:
            text = (n.get("inputs") or {}).get("label")
            title = (n.get("_meta") or {}).get("title")
            return str(text).strip() if isinstance(text, str) and text.strip() else title or "Step"
    return "Step"


def file_staged(c: sqlite3.Connection, settings) -> list[str]:
    """Staged artifact files moved to the output folder's .artifacts/<job>/ and recorded. The jobs they belong to."""
    from . import users
    from .config import STAGING
    now, jobs = time.time(), []
    slugs = users.slug_map(c)
    for f in staged(settings):
        if now - f.stat().st_mtime < SETTLE_S:
            continue
        m = _NAME.search(f.name)
        node, short, counter, ext = m.group(1), m.group(2), int(m.group(3)), m.group(4).lower()
        row = _job(c, short)
        job = row["id"] if row else short
        label = label_of(json.loads(row["graph"]), node) if row else "Step"
        profile = row["profile"] if row else users.profile_of_path(f, [settings.staging_root, settings.scan_dirs[0]], slugs, STAGING)
        dest = folder(settings) / job / f"{node}-{counter:05d}.{ext}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), dest)
        w, h = _size(dest)
        c.execute("INSERT INTO artifacts(job, kind, label, ord, path, sha256, width, height, made_at, profile) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (job, "step", label, _next_ord(c, job), str(dest), hashes.of_file(dest), w, h, dest.stat().st_mtime, profile))
        c.commit()
        jobs.append(job)
    return list(dict.fromkeys(jobs))


def keep_original(c: sqlite3.Connection, settings, source_id: int, job: str, kind: str = "original", label: str = "Original",
                  siblings: str = ENHANCING, stay: bool = False) -> bool:
    """The image an enhancement started from, made an artifact of the job that enhanced it, with its own artifacts
    first. stay: it also stays in the gallery (its file forked, its artifacts shared); else its file moves beside
    the job's artifacts, its artifacts become the job's, and it leaves the gallery. Other enhancements of it still
    under way (siblings: their kinds of submission) get it too, with its artifacts. Where its file was and its job
    are kept, so it can go back (restore()). While other jobs made of it have yet to finish it stays whatever was
    asked: the last to finish decides, and it leaves only if none asked to keep it. False: it is not in the gallery
    (gone, or kept already)."""
    r = c.execute(f"SELECT * FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (source_id,)).fetchone()
    if r is None or not Path(r["path"]).is_file():
        return False
    src = Path(r["path"])
    # The other jobs made of it that have yet to finish. While there is one, the original stays where it is: they load
    # it, and whether it leaves the gallery is decided when the last of them finishes. One that asked to keep it hands
    # that on to those still to come, so the last one knows.
    states = ",".join(f"'{x}'" for x in ACTIVE)
    waiting = [p for (p,) in c.execute(f"""SELECT s.prompt_id FROM submissions s JOIN queue q ON q.id = s.prompt_id
                                           WHERE s.source_id = ? AND s.prompt_id != ? AND s.kind IN {siblings} AND s.source_artifact IS NULL
                                             AND q.state IN ({states})""", (source_id, job))]
    if waiting and stay:
        c.execute(f"UPDATE submissions SET keep_source = 1 WHERE prompt_id IN ({','.join('?' * len(waiting))})", waiting)
    stay = stay or bool(waiting)
    if c.execute("SELECT 1 FROM artifacts WHERE job = ? AND source_path = ? LIMIT 1", (job, str(src))).fetchone():
        # it has it already: a job made of the same original finished before and gave it to this one. The last of
        # them, when none asked to keep the original: it leaves the gallery now (each has it among its artifacts)
        if not stay:
            src.unlink(missing_ok=True)
            c.execute("DELETE FROM images WHERE id = ?", (source_id,))
            c.commit()
            from . import events
            events.emit("image.gone", r["profile"], ids=[source_id], shas=[r["sha256"]], how="deleted")
        return False
    dest = folder(settings) / job / f"original-{r['sha256'][:16]}{src.suffix.lower()}"
    if stay:
        fork(src, dest)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), dest)
    # (not a retry of it: made from a video before it, it is no step on that one's way)
    others = [p for (p,) in c.execute(f"SELECT prompt_id FROM submissions WHERE source_id = ? AND prompt_id IS NOT NULL AND prompt_id != ? AND kind IN {siblings} AND source_artifact IS NULL",
                                       (source_id, job))]
    ids = lambda j: [i for (i,) in c.execute("SELECT id FROM artifacts WHERE job = ? ORDER BY ord, id", (j,))]  # noqa: E731
    after = ids(job)  # what this enhancement kept so far (read before the original's are copied to it)
    before = ids(r["job"]) if r["job"] and r["job"] != job else []  # what was kept on the way to the original
    if stay:  # the original keeps its own: this job gets them too (the same files)
        before = [c.execute(f"INSERT INTO artifacts(job, ord, {_COLS}) SELECT ?, 0, {_COLS} FROM artifacts WHERE id = ?", (job, x)).lastrowid
                  for x in before]
    add = ("INSERT INTO artifacts(job, kind, label, ord, path, sha256, width, height, made_at, profile, graph_json, source_path, source_job) "
           "VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
    vals = (kind, label, str(dest), r["sha256"], r["width"], r["height"], r["made_at"], r["profile"], r["graph_json"], str(src), r["job"])
    original = c.execute(add, (job, *vals)).lastrowid
    # one list: the steps to the original, it, then this job's; the original's own job (a trimmed video's): it comes last
    for i, aid in enumerate([*after, original] if r["job"] == job else [*before, original, *after], 1):
        c.execute("UPDATE artifacts SET job = ?, ord = ? WHERE id = ?", (job, i, aid))
    for j in others:  # other enhancements of it still under way: it and what came before it come first in theirs
        copy_chain(c, original, j)
    if stay:
        c.commit()
        return True
    c.execute("DELETE FROM images WHERE id = ?", (source_id,))
    c.commit()
    from . import events
    events.emit("image.gone", r["profile"], ids=[source_id], shas=[r["sha256"]], how="deleted")
    return True


_COLS = "kind, label, path, sha256, width, height, made_at, profile, graph_json, source_path, source_job"


def copy_chain(c: sqlite3.Connection, aid: int, job: str) -> None:
    """An artifact and those before it, given to another job too (the same files), ahead of that job's own: an
    extension tried again from a video before gets the way to it. Files are shared: forget() deletes a file only
    once no artifact uses it."""
    a = c.execute("SELECT job, ord FROM artifacts WHERE id = ?", (aid,)).fetchone()
    if a is None:
        return
    have = {p for (p,) in c.execute("SELECT path FROM artifacts WHERE job = ?", (job,))}  # a file it has already (two inputs with one past)
    chain = [r[0] for r in c.execute("SELECT id, path FROM artifacts WHERE job = ? AND (ord < ? OR id = ?) ORDER BY ord, id", (a["job"], a["ord"], aid))
             if r[1] not in have]
    own = [r[0] for r in c.execute("SELECT id FROM artifacts WHERE job = ? ORDER BY ord, id", (job,))]
    copies = [c.execute(f"INSERT INTO artifacts(job, ord, {_COLS}) SELECT ?, 0, {_COLS} FROM artifacts WHERE id = ?", (job, x)).lastrowid for x in chain]
    for i, x in enumerate([*copies, *own], 1):
        c.execute("UPDATE artifacts SET ord = ? WHERE id = ?", (i, x))


def restore(c: sqlite3.Connection, settings, aid: int) -> int:
    """A kept original or video before an extension back in the gallery, where its file was, with the artifacts
    that came before it. Its id there. A file another artifact also uses (a second try's) is copied, not moved."""
    from . import arrival, events
    settings.need_output()
    a = c.execute("SELECT * FROM artifacts WHERE id = ?", (aid,)).fetchone()
    if a is None or a["kind"] not in ("original", "extended", "part") or not Path(a["path"]).is_file():
        raise ValueError("This artifact cannot go back to the gallery.")
    src = Path(a["path"])
    dest = Path(a["source_path"]) if a["source_path"] else folder(settings).parent / src.name
    k = 2
    while dest.exists():  # a file there since: another name beside it
        dest = dest.with_name(f"{Path(a['source_path'] or src.name).stem} ({k}){dest.suffix}")
        k += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    shared = c.execute("SELECT 1 FROM artifacts WHERE path = ? AND id != ? LIMIT 1", (a["path"], aid)).fetchone()
    (shutil.copy2 if shared else shutil.move)(str(src), str(dest))
    if a["source_job"] and a["kind"] != "part":  # what came before it goes back to its own job, in order
        for i, (x,) in enumerate(c.execute("SELECT id FROM artifacts WHERE job = ? AND ord < ? ORDER BY ord, id", (a["job"], a["ord"])).fetchall(), 1):
            c.execute("UPDATE artifacts SET job = ?, ord = ? WHERE id = ?", (a["source_job"], i, x))
    c.execute("DELETE FROM artifacts WHERE id = ?", (aid,))
    told = events.Batch()
    iid, _ = arrival.new_image(c, dest, a["sha256"] or hashes.of_file(dest), dest.stat(), a["profile"], told)
    if a["source_job"]:
        c.execute("UPDATE images SET job = ? WHERE id = ?", (a["source_job"], iid))
    c.commit()
    told.flush()
    return iid


def in_gallery(c: sqlite3.Connection, sha: str | None, profile: int) -> int | None:
    """The image of the gallery (its trash too) with this content, if one is there."""
    r = c.execute(f"SELECT id FROM images WHERE sha256 = ? AND profile = ? AND missing = {IMG.PRESENT} ORDER BY trashed, id LIMIT 1", (sha, profile)).fetchone() if sha else None
    return r["id"] if r else None


def to_gallery(c: sqlite3.Connection, settings, aid: int) -> int:
    """An artifact's file in the gallery as an image of its own, to do with as with any other. The artifact stays.
    Its id there; the one already there, when the gallery has the same file."""
    from . import arrival, events
    settings.need_output()
    a = c.execute("SELECT * FROM artifacts WHERE id = ?", (aid,)).fetchone()
    if a is None or not Path(a["path"]).is_file():
        raise ValueError("The artifact's file was not found.")
    src = Path(a["path"])
    sha = a["sha256"] or hashes.of_file(src)
    if (there := in_gallery(c, sha, a["profile"])) is not None:
        return there
    first = Path(a["source_path"]) if a["source_path"] and FOLDER not in Path(a["source_path"]).parts else folder(settings).parent / src.name
    dest, k = first, 2
    while dest.exists():
        dest, k = first.with_name(f"{first.stem} ({k}){first.suffix}"), k + 1
    fork(src, dest)
    told = events.Batch()
    iid, _ = arrival.new_image(c, dest, sha, dest.stat(), a["profile"], told)
    c.commit()
    told.flush()
    return iid


def gather(c: sqlite3.Connection, settings, job: str, parts: list[tuple[str, str]], profile: int, stay: bool = False, clear: bool = False) -> int:
    """The files a result was joined from, made its artifacts, in this order: each by the job that made it, with its label. job:
    the result's. One in the gallery leaves it (its file moves beside the result's artifacts), or stays there too (stay: a fork).
    One that is an artifact already is put in its place and called so, and a copy of it that somebody put in the gallery is left
    there, unless clear says to take those too. Those the result had and are not named stay, after these.
    How many left the gallery or were added."""
    from . import events
    settings.need_output()
    had = {r["source_job"]: r for r in c.execute("SELECT * FROM artifacts WHERE job = ? AND kind = 'part' ORDER BY ord, id", (job,))}
    order, gone, n = [], [], 0
    for made_by, label in parts:
        a = had.pop(made_by, None)
        r = c.execute(f"SELECT * FROM images WHERE job = ? AND profile = ? AND missing = {IMG.PRESENT} ORDER BY id LIMIT 1", (made_by, profile)).fetchone()
        if a is None and (r is None or not Path(r["path"]).is_file()):
            continue
        if a is None:
            src = Path(r["path"])
            dest = folder(settings) / job / f"part-{r['sha256'][:16]}{src.suffix.lower()}"
            if stay:
                if not dest.exists():
                    fork(src, dest)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), dest)
            aid = c.execute("INSERT INTO artifacts(job, kind, label, ord, path, sha256, width, height, made_at, profile, graph_json, source_path, source_job) "
                            "VALUES (?, 'part', ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (job, label, str(dest), r["sha256"], r["width"], r["height"], r["made_at"], profile, r["graph_json"], str(src), made_by)).lastrowid
        else:
            aid = a["id"]
        order.append((aid, label))
        leaves = r is not None and not stay and (a is None or clear)
        if leaves:
            if a is not None:  # kept already: the gallery's copy goes
                Path(r["path"]).unlink(missing_ok=True)
            c.execute("DELETE FROM images WHERE id = ?", (r["id"],))
            gone.append(r)
        n += a is None or leaves
        c.commit()  # (one at a time: a file moved is a row changed)
    for i, (aid, label) in enumerate([*order, *((r["id"], r["label"]) for r in had.values())], 1):
        c.execute("UPDATE artifacts SET ord = ?, label = ? WHERE id = ?", (i, label, aid))
    c.commit()
    if gone:
        events.emit("image.gone", profile, ids=[r["id"] for r in gone], shas=[r["sha256"] for r in gone], how="deleted")
    events.emit("artifact.kept", profile, jobs=[job])
    return n


def held(jobs: list[str]) -> set[str]:
    """Those of these jobs whose artifacts something still needs though no image of theirs is in the library: what an extension
    says of its own (HOLDS: a function of the jobs), and the way to a file that is a part of a result (it may go back)."""
    from . import db, extensions
    c, out = db.connect(), set()
    for _e, holds in extensions.of("HOLDS"):
        out |= set(holds(jobs))
    for i in range(0, len(jobs), 500):
        some = jobs[i:i + 500]
        out |= {j for (j,) in c.execute(f"SELECT DISTINCT source_job FROM artifacts WHERE kind = 'part' AND source_job IN ({','.join('?' * len(some))})", some)}
    return out


def undo_extension(c: sqlite3.Connection, settings, image_id: int) -> int:
    """An extension undone: the video before it back in the gallery, the extension in the trash. The video's id."""
    from . import trash
    r = c.execute(f"SELECT id, sha256, job, profile FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (image_id,)).fetchone()
    before = r and r["job"] and c.execute("SELECT id FROM artifacts WHERE job = ? AND kind = 'extended' ORDER BY ord DESC LIMIT 1", (r["job"],)).fetchone()
    if not before:
        raise ValueError("This video was not made by extending another one.")
    back = restore(c, settings, before[0])
    trash.delete(c, settings, r["profile"], [(r["id"], r["sha256"])])
    return back


def of_image(c: sqlite3.Connection, image_id: int) -> list[sqlite3.Row]:
    """An image's artifacts, in order. None for an image no job of ComfyShelf's made."""
    r = c.execute("SELECT job FROM images WHERE id = ?", (image_id,)).fetchone()
    if r is None or not r["job"]:
        return []
    return c.execute("SELECT * FROM artifacts WHERE job = ? ORDER BY ord, id", (r["job"],)).fetchall()


def ahead(c: sqlite3.Connection, job: str) -> list[tuple[str, sqlite3.Row, str]]:
    """What a job whose result has not come yet is made from, in the order its result will keep them: ("image", the
    library's row, its label) or ("artifact", its row, its label). Nothing is stored ahead of the result
    (listeners/artifacts.py does that when it arrives): this reads what the job was sent with."""
    out: list[tuple[str, sqlite3.Row, str]] = []
    seen: set[str] = set()

    def add(what: str, r: sqlite3.Row, label: str) -> None:
        source = r["source_path"] if what == "artifact" else None  # (forked from a file listed already: the same one)
        if r["path"] not in seen and source not in seen:
            seen.add(r["path"])
            out.append((what, r, label))

    def chain(job_: str | None, upto: int | None = None) -> None:
        for r in c.execute("SELECT * FROM artifacts WHERE job = ? AND ord <= ? ORDER BY ord, id", (job_, 1 << 40 if upto is None else upto)) if job_ else ():
            add("artifact", r, r["label"])

    def image(r: sqlite3.Row | None, label: str) -> None:  # a file of the library, after the way to it
        if r is not None:
            chain(r["job"])
            add("image", r, label)

    def earlier(aid: int | None, path: str | None = None) -> bool:
        a = c.execute("SELECT job, ord FROM artifacts WHERE " + ("id = ?" if path is None else "path = ? ORDER BY id LIMIT 1"), (aid if path is None else path,)).fetchone()
        if a is not None:
            chain(a["job"], a["ord"])
        return a is not None

    s = c.execute("SELECT source_id, source_artifact, kind, what FROM submissions WHERE prompt_id = ?", (job,)).fetchone()
    q = c.execute("SELECT inputs FROM queue WHERE id = ?", (job,)).fetchone()
    source = None
    if s is not None and s["source_id"] and not s["source_artifact"] and s["kind"] in ("enhance", "auto", "apply", "extend"):
        source = c.execute(f"SELECT * FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (s["source_id"],)).fetchone()
    try:
        given = [p for p, _name in json.loads(q["inputs"])] if q and q["inputs"] else []
    except ValueError:
        given = []
    for path in given:
        if source is not None and path == source["path"]:
            continue  # said below, by what is done to it
        if FOLDER in Path(path).parts:
            earlier(None, path)
        else:
            image(c.execute(f"SELECT * FROM images WHERE path = ? AND missing = {IMG.PRESENT}", (path,)).fetchone(), "Started from")
    if s is not None and s["source_artifact"] and s["kind"] in ("apply", "extend"):
        earlier(s["source_artifact"])
    image(source, before(s["kind"], s["what"]) if s is not None else "")
    chain(job)  # what it has kept so far
    return out


def before(kind: str, what: str | None) -> str:
    """What the file an enhancement, a template or an extension started from is called among its result's artifacts."""
    return "Before extending" if kind == "extend" else f"Before {what[0].lower()}{what[1:]}" if what else "Original"


def _let_go(c: sqlite3.Connection, rows: list) -> None:
    """The files of artifact rows just deleted, removed where no other artifact uses them (a chain copied into a later
    job names the same file), with their thumbnails and their job's folder once it is empty."""
    for r in rows:
        if not c.execute("SELECT 1 FROM artifacts WHERE path = ? LIMIT 1", (r["path"],)).fetchone():
            p = Path(r["path"])
            p.unlink(missing_ok=True)
            _thumb(p).unlink(missing_ok=True)
            try:
                p.parent.rmdir()
            except OSError:
                pass


def forget(c: sqlite3.Connection, jobs: list[str]) -> int:
    """The artifacts of these jobs deleted: rows, and each file no other artifact uses. How many."""
    n, jobs = 0, list(jobs)
    for job in jobs:
        rows = c.execute("SELECT * FROM artifacts WHERE job = ?", (job,)).fetchall()
        c.execute("DELETE FROM artifacts WHERE job = ?", (job,))
        _let_go(c, rows)
        n += len(rows)
        for r in rows:
            if r["kind"] != "part":
                continue
            if not c.execute("SELECT 1 FROM images WHERE sha256 = ? AND profile = ? LIMIT 1", (r["sha256"], r["profile"])).fetchone():  # what was given to it (listeners/purge.py kept it)
                c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (r["profile"], r["sha256"]))
            if r["source_job"] not in jobs and not c.execute("SELECT 1 FROM images WHERE job = ? LIMIT 1", (r["source_job"],)).fetchone() and not held([r["source_job"]]):
                jobs.append(r["source_job"])  # (and the way to it)
    c.commit()
    return n


def delete(c: sqlite3.Connection, settings, ids: list[int], profile: int) -> list[str]:
    """Artifacts the user no longer wants (their image keeps the rest), deleted for good: rows, and each file no other
    artifact uses. Only this space's. The jobs whose artifacts changed."""
    settings.need_output()  # (their files are in the output folder)
    q = ",".join("?" * len(ids))
    rows = c.execute(f"SELECT id, path, job FROM artifacts WHERE id IN ({q}) AND profile = ?", (*ids, profile)).fetchall() if ids else []
    if not rows:
        return []
    c.execute(f"DELETE FROM artifacts WHERE id IN ({','.join('?' * len(rows))})", [r["id"] for r in rows])
    _let_go(c, rows)
    c.commit()
    return sorted({r["job"] for r in rows})


GRACE = 3600  # s: an artifact whose job is neither in line nor in the library is let go after this (its image may still be on its way)


def sweep(c: sqlite3.Connection, settings, now: float | None = None) -> int:
    """Artifacts nothing holds any more, deleted: those of a job with no image in the library (trashed ones count
    as held) and not in line or running, such as a job that failed or was cancelled, or an image deleted while
    ComfyShelf was not told. Then files in the artifacts folder no artifact names (and their thumbnails). How many
    artifacts and files went."""
    from .states import ACTIVE, sql_in
    now = time.time() if now is None else now
    jobs = [r[0] for r in c.execute(
        f"SELECT DISTINCT a.job FROM artifacts a WHERE COALESCE(a.made_at, 0) < ? "
        f"AND NOT EXISTS (SELECT 1 FROM images i WHERE i.job = a.job) "
        f"AND NOT EXISTS (SELECT 1 FROM queue q WHERE q.id = a.job AND q.state IN {sql_in(ACTIVE)})", (now - GRACE,))]
    keep = held(jobs) if jobs else set()
    n = forget(c, [j for j in jobs if j not in keep])
    root = folder(settings)
    if not root.is_dir():
        return n
    named = {str(Path(r[0]).resolve()) for r in c.execute("SELECT path FROM artifacts")}
    for p in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        try:
            if p.is_dir():
                p.rmdir()  # a job's folder, once empty
            elif p.name.endswith(".thumb.webp") and p.name.startswith("."):
                stem = p.name[1:-len(".thumb.webp")]
                if not any(q.stem == stem and not q.name.startswith(".") for q in p.parent.iterdir()):
                    p.unlink()  # a thumbnail whose picture is gone
            elif str(p.resolve()) not in named and p.stat().st_mtime < now - GRACE:
                p.unlink()
                n += 1
        except OSError:
            continue
    return n


THUMB = 384  # px, the longer side of an artifact's thumbnail


def _thumb(path: Path) -> Path:
    return path.with_name(f".{path.stem}.thumb.webp")


def thumb(path: Path) -> Path:
    """An artifact's thumbnail, made the first time it is asked for, beside its file."""
    t = _thumb(path)
    if not t.is_file():
        from . import media
        with media.picture(path) as im:  # a video: one of its frames
            im.thumbnail((THUMB, THUMB))
            im.convert("RGB").save(t, quality=82)
    return t
