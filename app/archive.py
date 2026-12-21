"""The model archive: model files moved off the models folder to a folder elsewhere (another drive), and back when
wanted. Optional: root sets the folder in Settings (./shelf archive, through the builder), and nothing is archived
without one.

The archive holds the same tree as the models folder (diffusion_models/Wan/x.safetensors in both). With "Copy every
model to the archive" (the default), every model gets a copy there in the background: restoring is then a copy, and
archiving a model the archive has only removes it from the models folder. Without it, space is divided: a model
restored leaves the archive.

The folder has a marker (.comfyshelf-archive) whose id ./shelf keeps in .env (ARCHIVE_ID). The archive is reachable
only where that marker is: a drive that is not mounted leaves an empty folder, which is never filled.

Moves are asked for (Tools > Models, a missing model a job needs, the size limit) and done one at a time by the
worker (background/archive.py), never inside a request. A move that finds the archive unreachable waits for it;
root is told once per outage. model_archive lists what the archive holds, so an archived model is known while the
archive cannot be read."""
from __future__ import annotations

import logging
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

from . import events  # (db reads TABLES from here: it is imported where used)

log = logging.getLogger("comfyshelf.archive")

MARKER = ".comfyshelf-archive"
MOUNT = Path("/archive")  # where the API sees the archive's drive (docker-compose.yml)
ARCHIVE, RESTORE, COPY = "archive", "restore", "copy"  # copy: into the archive, kept in the models folder too
CHECK = "check"  # not a move: an archived file read whole for its hash (shown as the archive's progress)
CHUNK = 16 << 20

TABLES = """
CREATE TABLE IF NOT EXISTS model_archive (
  rel         TEXT PRIMARY KEY,          -- the file under the models folder, and under the archive (diffusion_models/Wan/x.safetensors)
  size        INTEGER NOT NULL,
  archived_at REAL NOT NULL,
  sha256      TEXT,                      -- its content's hash (made while copying it, or read in the background)
  complete    INTEGER                    -- 1: whole; 0: shorter than its own header says (cut short); NULL: not checked, or cannot tell
);
CREATE TABLE IF NOT EXISTS model_moves (
  rel      TEXT PRIMARY KEY,             -- a model file to move (as above)
  action   TEXT NOT NULL,                -- archive | restore | copy
  why      TEXT NOT NULL,                -- you | limit | job | copy (every model copied to the archive): who asked
  asked_at REAL NOT NULL,
  error    TEXT                          -- why it was not done (it stays listed until asked again or dismissed)
);
CREATE TABLE IF NOT EXISTS model_use (
  name TEXT PRIMARY KEY,                 -- a model file's name, without folders or extension: every file a job loaded
  last REAL NOT NULL                     -- when it last made an image
);
CREATE TABLE IF NOT EXISTS model_keep (
  name TEXT PRIMARY KEY                  -- a model file's name, without folders: never archived by the size limit
);
"""

_told_unreachable = False  # root was told the archive cannot be reached: once, until it can again
progress: dict = {}         # the move under way: rel, action, done, total (bytes)


def configured() -> bool:
    return bool(os.environ.get("ARCHIVE_ID"))


def folder() -> str:
    """The archive's folder as the host names it (shown to the user)."""
    return os.environ.get("ARCHIVE_DIR", "")


def root() -> Path:
    sub = os.environ.get("ARCHIVE_SUB", "")
    return MOUNT / sub if sub else MOUNT


def reachable() -> bool:
    """The archive's drive is there: its marker is, with the id ./shelf wrote."""
    if not configured():
        return False
    try:
        return (root() / MARKER).read_text().strip() == os.environ["ARCHIVE_ID"]
    except OSError:
        return False


def models_dir() -> Path | None:
    from . import context
    return context.comfy_client.models_dir if context.comfy_client else None


def safe(rel: str) -> bool:
    p = Path(rel)
    return bool(rel) and not p.is_absolute() and ".." not in p.parts and len(p.parts) >= 2


# ---------------------------------------------------------------- asking (a put: the worker does the moving)
def ask(c, rels: list[str], action: str, why: str = "you") -> int:
    """Moves asked for: listed for the worker, woken. Returns how many were listed."""
    rels = [r for r in dict.fromkeys(rels) if safe(r)]
    now = time.time()
    c.executemany("INSERT INTO model_moves (rel, action, why, asked_at, error) VALUES (?,?,?,?,NULL) "
                  "ON CONFLICT(rel) DO UPDATE SET action = excluded.action, why = excluded.why, asked_at = excluded.asked_at, error = NULL",
                  [(r, action, why, now) for r in rels])
    c.commit()
    _wake()
    events.emit("archive.changed", None)
    return len(rels)


def dismiss(c, rels: list[str]) -> None:
    c.executemany("DELETE FROM model_moves WHERE rel = ?", [(r,) for r in rels])
    c.commit()
    events.emit("archive.changed", None)


def _wake() -> None:
    try:
        from .background.archive import worker
        worker.wake()
    except Exception:  # noqa: BLE001 - no worker (a test, the command line): the moves wait for it
        pass


def archived(c) -> dict[str, dict]:
    """What the archive holds: {rel: {size, archived_at, complete}}."""
    return {r["rel"]: {"size": r["size"], "archived_at": r["archived_at"], "complete": None if r["complete"] is None else bool(r["complete"])}
            for r in c.execute("SELECT rel, size, archived_at, complete FROM model_archive")}


def find(c, name: str) -> str | None:
    """An archived file by the name a workflow gives it (with or without its folders): its rel, or None."""
    want = name.replace("\\", "/").rsplit("/", 1)[-1]
    for (rel,) in c.execute("SELECT rel FROM model_archive WHERE rel = ? OR rel LIKE ?", (name, f"%/{want}")):
        if rel.rsplit("/", 1)[-1] == want:
            return rel
    return None


# ---------------------------------------------------------------- always keep
def kept(c) -> set[str]:
    return {r[0] for r in c.execute("SELECT name FROM model_keep")}


def keep(c, names: list[str], on: bool) -> None:
    names = [n.replace("\\", "/").rsplit("/", 1)[-1] for n in names if n]
    if on:
        c.executemany("INSERT OR IGNORE INTO model_keep (name) VALUES (?)", [(n,) for n in names])
    else:
        c.executemany("DELETE FROM model_keep WHERE name = ?", [(n,) for n in names])
    c.commit()
    events.emit("archive.changed", None)


# ---------------------------------------------------------------- the models folder, and each model's last use
KINDS_USED = ("checkpoints", "diffusion_models", "unet", "loras")  # whose use the images tell: the size limit archives only these


def on_disk() -> dict[str, dict]:
    """Every model file in the models folder: {rel: {size, mtime}} (links to files elsewhere left out: not ours to move)."""
    from .model_folders import MODEL
    base, out = models_dir(), {}
    if base is None or not base.is_dir():
        return out
    for p in base.rglob("*"):
        if p.suffix.lower() in MODEL and p.is_file() and not p.is_symlink() and not p.name.endswith(".part"):
            st = p.stat()
            out[p.relative_to(base).as_posix()] = {"size": st.st_size, "mtime": st.st_mtime}
    return out


def _stem(name: str) -> str:
    return name.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]


USE_KEY, USE_BATCH = "archive.use_upto", 2000  # the last image read into model_use; how many images a round reads


def _use_round(c) -> None:
    """Every model file the images' workflows loaded (the second model of a two-pass job, its LoRAs, VAE and text
    encoders too) noted as used when each image was made: read from the images not read yet, a batch a round."""
    from . import db
    until = time.time() + 5  # a few seconds a round: a large library is read over a few minutes
    while time.time() < until:
        upto = int(db.get_setting(c, USE_KEY, "0") or 0)
        rows = c.execute("SELECT id, made_at, graph_json FROM images WHERE id > ? AND graph_json IS NOT NULL ORDER BY id LIMIT ?",
                         (upto, USE_BATCH)).fetchall()
        if not rows:
            return
        seen: dict[str, float] = {}
        for r in rows:
            for name in _files_in(r["graph_json"]):
                seen[name] = max(seen.get(name, 0.0), r["made_at"] or 0.0)
        c.executemany("INSERT INTO model_use (name, last) VALUES (?,?) ON CONFLICT(name) DO UPDATE SET last = MAX(last, excluded.last)",
                      list(seen.items()))
        db.set_setting(c, USE_KEY, str(rows[-1]["id"]))
        c.commit()


def _files_in(graph_json: str) -> set[str]:
    """The model files a job's workflow (its API form) names, by name without folders or extension."""
    from .model_folders import MODEL
    try:
        g = json.loads(graph_json)
    except ValueError:
        return set()
    out = set()
    for n in g.values() if isinstance(g, dict) else []:
        for v in (n.get("inputs") or {}).values() if isinstance(n, dict) else []:
            if isinstance(v, str) and v.lower().endswith(tuple(MODEL)):
                out.add(_stem(v))
    return out


def use_read(c) -> bool:
    """Every image's workflow read into model_use: until then Last used is not whole, and the size limit waits."""
    from . import db
    newest = c.execute("SELECT MAX(id) FROM images WHERE graph_json IS NOT NULL").fetchone()[0] or 0
    return int(db.get_setting(c, USE_KEY, "0") or 0) >= newest


def unused_for() -> float:
    """Seconds a model must have been unused before the size limit archives it."""
    from . import prefs
    try:
        return float(prefs.now().models.archive.unused_days) * 86400
    except Exception:  # noqa: BLE001
        return 7 * 86400


def last_used(c) -> dict[str, float]:
    """When each model last made an image, by its file name without folders or extension (a file moved into
    another folder is the same model): every file the images' workflows loaded (model_use, read in the background),
    and meanwhile the images' model and LoRAs."""
    out: dict[str, float] = dict(c.execute("SELECT name, last FROM model_use").fetchall())
    for f, t in c.execute("SELECT model_file, MAX(made_at) FROM images WHERE model_file IS NOT NULL AND model_file != '' GROUP BY model_file"):
        k = _stem(f)
        out[k] = max(out.get(k, 0.0), t or 0.0)
    for names, t in c.execute("SELECT lora_names, MAX(made_at) FROM images WHERE lora_names IS NOT NULL AND lora_names != '' GROUP BY lora_names"):
        for x in names.split("|"):
            if x:
                k = _stem(x)
                out[k] = max(out.get(k, 0.0), t or 0.0)
    return out


def copy_all() -> bool:
    from . import prefs
    try:
        return bool(prefs.now().models.archive.copy_all)
    except Exception:  # noqa: BLE001
        return True


def _copy_round(c) -> None:
    """Every model of the models folder the archive lacks, asked to be copied there (after the moves asked for)."""
    if not copy_all():
        return
    have, asked = archived(c), {r[0] for r in c.execute("SELECT rel FROM model_moves")}
    missing = [rel for rel, v in on_disk().items() if rel not in asked and have.get(rel, {}).get("size") != v["size"]]
    if missing:
        ask(c, missing, COPY, why="copy")


def limit_bytes() -> int:
    from . import prefs
    try:
        return int(prefs.now().models.archive.limit_gb) * 1_000_000_000
    except Exception:  # noqa: BLE001 - no settings (a bare database)
        return 0


def over_limit(c) -> dict:
    """The models folder against the size limit: total, limit, what the kept models alone take, and whether they
    alone are over it (the limit then cannot be met: the page warns)."""
    disk, k = on_disk(), kept(c)
    total = sum(v["size"] for v in disk.values())
    keep_size = sum(v["size"] for rel, v in disk.items() if rel.rsplit("/", 1)[-1] in k)
    lim = limit_bytes()
    return {"total": total, "limit": lim, "kept": keep_size, "kept_over": bool(lim) and keep_size > lim}


def _limit_round(c) -> None:
    """Over the size limit: the models unused longest are asked to be archived until the folder is under it.
    Only models whose use the images tell; never one kept, one asked for already, one a queued job needs, or one
    used (or arrived) within the days the setting says. A model never used counts from when it arrived, so a fresh
    download is not archived at once. Called once every image's use has been read (use_read())."""
    lim = limit_bytes()
    if not lim:
        return
    disk = on_disk()
    total = sum(v["size"] for v in disk.values())
    if total <= lim:
        return
    k, used = kept(c), last_used(c)
    asked = {r[0] for r in c.execute("SELECT rel FROM model_moves")}
    recent = time.time() - unused_for()  # used or arrived since: never archived by the limit
    cands = sorted((t, rel, v["size"]) for rel, v in disk.items()
                   if rel.split("/", 1)[0] in KINDS_USED and rel.rsplit("/", 1)[-1] not in k and rel not in asked
                   and (t := max(used.get(_stem(rel), 0.0), v["mtime"])) < recent)
    pick = []
    for _t, rel, size in cands:
        if total <= lim:
            break
        if _in_queue(c, rel):
            continue
        pick.append(rel)
        total -= size
    if pick:
        log.info("over the size limit: archiving %d models", len(pick))
        ask(c, pick, ARCHIVE, why="limit")


# ---------------------------------------------------------------- the archive's folder, as root set it
_folder_asked: list = [None, 0.0]  # the folder the builder was last asked to set, and when
_folder_told: str | None = None    # the folder whose failure root was told of
_folder_failed: dict[str, str] = {}  # the folder last asked for: why it could not be set (shown until it is)
RETRY = 60  # seconds between tries of a folder that could not be set (the drive mounted later, the folder made)


def wanted() -> str | None:
    """The folder root set in Settings, when it is not the archive's yet ("" to turn it off); None when it is."""
    from . import prefs
    try:
        want = prefs.now().models.archive.folder or ""
    except Exception:  # noqa: BLE001
        return None
    return None if want == folder() else want


def _apply_folder(c) -> None:
    """The folder root set in Settings, made the archive's by the builder (./shelf archive), which starts the API
    again with it. A failure (no such folder, no write access) is told to root once, shown on the page, and tried
    again every minute."""
    global _folder_told
    from . import manager
    want = wanted()
    if want is None:
        _folder_asked[0] = None
        _folder_failed.clear()
        return
    if _folder_asked[0] == want:
        try:
            st = manager.build_status()
        except manager.ManagerError:
            return
        if st.get("task") != "archive" or st.get("running") or st.get("ok") is not False:
            return  # still running, or done: the API starts again with the folder
        said = next((x for x in reversed(st.get("log") or []) if x.strip()), "") or f"The archive folder {want or '(none)'} could not be set."
        if _folder_failed.get(want) != said:
            _folder_failed.clear()
            _folder_failed[want] = said
            events.emit("archive.changed", None)
        if _folder_told != want:
            _folder_told = want
            _tell(c, "The archive folder could not be set", said)
    if time.time() - _folder_asked[1] < RETRY:
        return
    _folder_asked[:] = [want, time.time()]
    try:
        manager.archive_folder(want)
        manager.follow()
    except manager.ManagerError as e:  # the builder is busy with something else: asked again next round
        _folder_asked[:] = [None, 0.0]
        log.warning("archive folder: %s", e)
        return
    events.emit("archive.changed", None)


def setting() -> dict | None:
    """The folder being set, and why it could not be yet: what the page says while Settings and the archive differ."""
    want = wanted()
    return None if want is None else {"folder": want, "error": _folder_failed.get(want)}


# ---------------------------------------------------------------- jobs that need an archived model
_held: dict[str, list[str]] = {}  # a job's id: the archived models it waits for (restored first)


def needed(c, client, graph: dict) -> list[str]:
    """The archived models a job's graph names that the engine does not have: what to restore before it runs (the
    engine reads the archive itself while its drive is there: then nothing is held, used() brings them back)."""
    from . import families, shelf
    out = []
    for n in graph.values():
        if not isinstance(n, dict):
            continue
        for key in shelf.FILE_KEYS:
            v = n.get("inputs", {}).get(key)
            if not isinstance(v, str) or "{" in v:
                continue
            have = client.combo(n["class_type"], key)
            if not have or v in have or families.find(v, have, pattern=""):
                continue
            rel = find(c, v)
            if rel and rel not in out:
                out.append(rel)
    return out


def from_archive(c, graph: dict) -> list[str]:
    """The models a job (its API form) would load from the archive: archived, and not in the models folder. The
    engine reads the archive's folders too, so they are not missing while its drive is there; they load more slowly."""
    from . import shelf
    if not configured():
        return []
    base, out = models_dir(), []
    for n in graph.values():
        for key in shelf.FILE_KEYS if isinstance(n, dict) else ():
            v = n.get("inputs", {}).get(key)
            rel = find(c, v) if isinstance(v, str) and "{" not in v else None
            if rel and rel not in out and base is not None and not (base / rel).exists():
                out.append(rel)
    return out


def used(c, graph: dict) -> list[str]:
    """The models a job sent to an engine loads from the archive: asked to be restored, as models used now. A put:
    the job does not wait for it."""
    out = from_archive(c, graph)
    if out:
        ask(c, out, RESTORE, why="used")
    return out


def hold(c, job_id: str, rels: list[str]) -> None:
    """A job waits while its archived models are restored: asked for now, and no engine takes it meanwhile."""
    ask(c, rels, RESTORE, why="job")
    _held[job_id] = rels


def holding(c) -> set[str]:
    """The jobs still waiting for a restore. A restore that failed lets its job go: the engine then says what is
    missing. One that waits for an unreachable archive keeps it."""
    if not _held:
        return set()
    pending = {r[0] for r in c.execute("SELECT rel FROM model_moves WHERE action = 'restore' AND error IS NULL")}
    for jid, rels in list(_held.items()):
        if not any(r in pending for r in rels):
            del _held[jid]
    return set(_held)


def waiting_text(rels: list[str]) -> str:
    names = [r.rsplit("/", 1)[-1] for r in rels]
    return f"Waiting for {names[0]} to be restored from the archive." if len(names) == 1 else \
        f"Waiting for {len(names)} models to be restored from the archive."


# ---------------------------------------------------------------- the worker's round
_limit_checked = 0.0


def work() -> None:
    """One round: the folder root set applied, the archive's state noted, the size limit looked at (at most every
    ten minutes), then each move asked for, one at a time."""
    global _told_unreachable, _limit_checked
    from . import db
    c = db.connect()
    _use_round(c)  # Last used, for Tools > Models and the size limit: with or without an archive
    _apply_folder(c)
    if not configured():
        return
    if not reachable():
        waiting = c.execute("SELECT COUNT(*) FROM model_moves WHERE error IS NULL").fetchone()[0]
        if waiting and not _told_unreachable:
            _told_unreachable = True
            _tell(c, "The model archive cannot be reached",
                  f"The model archive at {folder()} cannot be reached. {waiting} model{'s' if waiting != 1 else ''} will be moved when it can.")
            events.emit("archive.changed", None)
        return
    if _told_unreachable:
        _told_unreachable = False
        events.emit("archive.changed", None)
    _reconcile(c)
    _checked(c)
    if time.time() - _limit_checked > 600 and use_read(c):  # Last used whole first: else a model used yesterday looks unused
        _limit_checked = time.time()
        _limit_round(c)
        _copy_round(c)
    for r in c.execute("SELECT rel, action FROM model_moves WHERE error IS NULL ORDER BY action = 'copy', asked_at").fetchall():
        if not reachable():  # the drive went away during the round: the rest wait
            return
        moved = None
        try:
            {ARCHIVE: _archive, RESTORE: _restore, COPY: _copy_in}[r["action"]](c, r["rel"])
            c.execute("DELETE FROM model_moves WHERE rel = ?", (r["rel"],))
            moved = r["rel"]
        except MoveError as e:
            c.execute("UPDATE model_moves SET error = ? WHERE rel = ?", (str(e), r["rel"]))
        except OSError as e:
            c.execute("UPDATE model_moves SET error = ? WHERE rel = ?", (f"The file could not be moved: {e.strerror or e}.", r["rel"]))
        finally:
            progress.clear()
            c.commit()
            events.emit("archive.changed", None, **({"moved": moved} if moved else {}))
    if reachable() and not c.execute("SELECT 1 FROM model_moves WHERE error IS NULL LIMIT 1").fetchone():
        _hash_round(c)  # nothing waits: archived files hashed, a minute a round


_reconciled = 0.0


def _reconcile(c) -> None:
    """The archive's list made to match the folder (files put there by hand, or removed): at most every ten minutes."""
    global _reconciled
    if time.time() - _reconciled < 600:
        return
    _reconciled = time.time()
    from .model_folders import MODEL
    base, have = root(), {}
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() in MODEL and not p.name.endswith(".part"):
            have[p.relative_to(base).as_posix()] = p.stat().st_size
    listed = archived(c)
    now = time.time()
    # a file of another size than listed (replaced by hand) is checked and hashed again
    c.executemany("INSERT INTO model_archive (rel, size, archived_at) VALUES (?,?,?) ON CONFLICT(rel) DO UPDATE SET "
                  "sha256 = CASE WHEN size = excluded.size THEN sha256 END, complete = CASE WHEN size = excluded.size THEN complete END, "
                  "size = excluded.size", [(r, s, now) for r, s in have.items()])
    c.executemany("DELETE FROM model_archive WHERE rel = ?", [(r,) for r in listed if r not in have])
    c.commit()


def _checked(c) -> None:
    """Every archived file not checked yet: whole or cut short, from its header (a few kilobytes each)."""
    from . import model_check
    for (rel,) in c.execute("SELECT rel FROM model_archive WHERE complete IS NULL").fetchall():
        ok = model_check.complete(root() / rel)
        if ok is not None:
            c.execute("UPDATE model_archive SET complete = ? WHERE rel = ?", (int(ok), rel))
    c.commit()


HASH_FOR = 60.0  # seconds of hashing in a round, when nothing else waits: a big archive is hashed over many rounds


def _hash_round(c) -> None:
    """Archived files without a hash yet hashed, for a minute at most (the next round goes on)."""
    from . import model_check
    until = time.time() + HASH_FOR
    for (rel, size) in c.execute("SELECT rel, size FROM model_archive WHERE sha256 IS NULL ORDER BY rel").fetchall():
        if time.time() > until or not reachable():
            return
        p = root() / rel
        progress.update(rel=rel, action=CHECK, done=0, total=size)
        try:
            sha = model_check.sha256(p, lambda n: _progress(n))
        except OSError:
            continue
        finally:
            progress.clear()
        c.execute("UPDATE model_archive SET sha256 = ? WHERE rel = ? AND size = ?", (sha, rel, size))
        c.commit()
        events.emit("archive.changed", None)


_last_said = [0.0]


def _progress(done: int) -> None:
    progress["done"] = done
    if time.time() - _last_said[0] > 1:
        _last_said[0] = time.time()
        events.emit("archive.changed", None, progress=dict(progress))


class MoveError(Exception):
    """A move that cannot be done, said for the user."""


def _companions(p: Path) -> list[Path]:
    """What goes with a model file: its preview and info files (x.preview.png, x.civitai.info, x.json)."""
    stem = p.name.rsplit(".", 1)[0]
    return [q for q in p.parent.glob(f"{stem}.*") if q != p and q.is_file()] if p.parent.is_dir() else []


def _copy(src: Path, dst: Path, rel: str, action: str) -> str:
    """src copied to dst through dst.part: complete and on disk before it has its name. Returns its SHA-256, made
    from what was copied."""
    size = src.stat().st_size
    near = dst.parent
    while not near.exists():  # the nearest folder there is: the same disk
        near = near.parent
    free = shutil.disk_usage(near).free
    if free < size + (1 << 30):
        raise MoveError(f"There is not enough space: {_gb(free)} free, and {rel.rsplit('/', 1)[-1]} needs {_gb(size)}.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_name(dst.name + ".part")
    progress.update(rel=rel, action=action, done=0, total=size)
    last, h = 0.0, hashlib.sha256()
    with open(src, "rb") as fi, open(part, "wb") as fo:
        while chunk := fi.read(CHUNK):
            fo.write(chunk)
            h.update(chunk)
            progress["done"] += len(chunk)
            if time.time() - last > 1:
                last = time.time()
                events.emit("archive.changed", None, progress=dict(progress))
        fo.flush()
        os.fsync(fo.fileno())
    if part.stat().st_size != size:
        part.unlink(missing_ok=True)
        raise MoveError(f"The copy of {rel.rsplit('/', 1)[-1]} is incomplete. It will be tried again.")
    os.replace(part, dst)
    for q in _companions(src):
        if not (dst.parent / q.name).exists():
            shutil.copy2(q, dst.parent / q.name)
    return h.hexdigest()


def _archive(c, rel: str) -> None:
    base = models_dir()
    if base is None:
        raise MoveError("ComfyShelf cannot reach the models folder.")
    src, dst = base / rel, root() / rel
    if not src.is_file():
        if dst.is_file():
            _listed(c, rel, dst)
            return
        raise MoveError("This file is no longer in the models folder.")
    if src.is_symlink():
        raise MoveError("This file is a link to a file elsewhere. ComfyShelf archives only its own files.")
    n = _in_queue(c, rel)
    if n:
        raise MoveError(f"{n} queued job{'s' if n != 1 else ''} use{'s' if n == 1 else ''} this model. It will be archived when asked again.")
    _into_archive(c, rel, src, dst, ARCHIVE)
    for q in [src, *_companions(src)]:
        q.unlink(missing_ok=True)
    _forget_lists()
    log.info("archived %s", rel)


def _copy_in(c, rel: str) -> None:
    """A model copied into the archive, kept in the models folder too."""
    base = models_dir()
    if base is None:
        raise MoveError("ComfyShelf cannot reach the models folder.")
    src, dst = base / rel, root() / rel
    if not src.is_file() or src.is_symlink():
        return  # gone, or a link to a file elsewhere: nothing of ours to copy
    _into_archive(c, rel, src, dst, COPY)


def _into_archive(c, rel: str, src: Path, dst: Path, action: str) -> None:
    """The archive made to hold this models-folder file: copied, unless it holds the same content already (by
    hash, not by name and size). A copy there cut short is replaced; a different whole file is left, and said."""
    from . import model_check
    if model_check.complete(src) is False:
        raise MoveError(f"{rel.rsplit('/', 1)[-1]} in the models folder is incomplete, so it was not archived. Download it again.")
    if dst.is_file() and model_check.complete(dst) is not False:
        if src.stat().st_size != dst.stat().st_size or _hash_of(c, rel, dst) != _models_hash(src):
            raise MoveError("The archive has a different file of the same name. Rename one of the two files.")
        return
    sha = _copy(src, dst, rel, action)  # not there, or cut short there: copied whole
    _listed(c, rel, dst, sha, model_check.complete(dst))


def _hash_of(c, rel: str, p: Path) -> str:
    """An archived file's hash: kept, else read now (and kept)."""
    from . import model_check
    r = c.execute("SELECT sha256, size FROM model_archive WHERE rel = ?", (rel,)).fetchone()
    if r and r["sha256"] and r["size"] == p.stat().st_size:
        return r["sha256"]
    sha = model_check.sha256(p)
    _listed(c, rel, p, sha, model_check.complete(p))
    return sha


def _models_hash(p: Path) -> str:
    """A models-folder file's hash: the one Explore keeps for it when the file has not changed since, else read now."""
    from . import db, model_check
    base = models_dir()
    st = p.stat()
    try:
        r = db.connect().execute("SELECT sha256 FROM model_files WHERE path = ? AND size = ? AND mtime = ?",
                                 (p.relative_to(base).as_posix() if base else "", st.st_size, st.st_mtime)).fetchone()
    except Exception:  # noqa: BLE001 - no such table yet: read it
        r = None
    return r["sha256"] if r and r["sha256"] else model_check.sha256(p)


def _restore(c, rel: str) -> None:
    base = models_dir()
    if base is None:
        raise MoveError("ComfyShelf cannot reach the models folder.")
    src, dst = root() / rel, base / rel
    if dst.is_file():
        return
    if not src.is_file():
        c.execute("DELETE FROM model_archive WHERE rel = ?", (rel,))
        raise MoveError("The archive no longer has this file.")
    from . import model_check
    if model_check.complete(src) is False:
        c.execute("UPDATE model_archive SET complete = 0 WHERE rel = ?", (rel,))
        raise MoveError("The archived copy is incomplete. Download the model again, or put a whole copy in the archive.")
    _copy(src, dst, rel, RESTORE)
    if not copy_all():  # space divided: the model leaves the archive
        for q in [src, *_companions(src)]:
            q.unlink(missing_ok=True)
        c.execute("DELETE FROM model_archive WHERE rel = ?", (rel,))
    _forget_lists()
    log.info("restored %s", rel)


def _listed(c, rel: str, p: Path, sha: str | None = None, complete: bool | None = None) -> None:
    c.execute("INSERT OR REPLACE INTO model_archive (rel, size, archived_at, sha256, complete) VALUES (?,?,?,?,?)",
              (rel, p.stat().st_size, time.time(), sha, None if complete is None else int(complete)))


def _in_queue(c, rel: str) -> int:
    """How many waiting or running jobs load this file, by the name a workflow gives it (with or without folders)."""
    from .routes.models import _in_queue as by_name
    name = rel.split("/", 1)[1] if "/" in rel else rel  # without its kind's folder: as the engine lists it
    return max(by_name(c, name), by_name(c, name.rsplit("/", 1)[-1]))


def _forget_lists() -> None:
    """The engines list their models again: a file came or went."""
    from . import context, engines
    for e in [*(engines.machine.all if engines.machine else []), *(engines.machine.side if engines.machine else [])]:
        e.client.drop()
    if context.comfy_client:
        context.comfy_client.drop()


def _tell(c, title: str, body: str) -> None:
    from . import notify
    roots = [r[0] for r in c.execute("SELECT id FROM users WHERE role = 'root' AND disabled = 0")]
    notify.notify(c, roots, "archive_problem", title, body, "/?tool=models", tag="archive")


def _gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB"


def state(c) -> dict:
    """What the page shows of the archive."""
    moves = [dict(r) for r in c.execute("SELECT rel, action, why, asked_at, error FROM model_moves ORDER BY asked_at")]
    return {"configured": configured(), "folder": folder(), "setting": setting(), "reachable": reachable(), "moves": moves,
            "progress": dict(progress) or None, "space": over_limit(c)}
