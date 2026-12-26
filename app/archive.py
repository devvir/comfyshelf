"""The store: the model folder whose role is archive or backup (app/folders.py), and the moves to and from it.

With a backup, every model of the mains gets a copy there in the background: a model pushed out of a full main is
then only deleted from it, and bringing one back is a copy. With an archive, space is divided: a model pushed out
leaves the main, and one brought back leaves the archive.

Moves are asked for (Library > Models, a missing model a job needs, a model a job loaded from the store, a full main)
and done one at a time by the worker (background/archive.py), never inside a request. A move that finds the store
unreachable waits for it; root is told once per outage. model_archive lists what the store holds, so a stored model
is known while its drive cannot be read."""
from __future__ import annotations

import logging
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

from . import events, folders  # (db reads TABLES from here: it is imported where used)
from .host_setting import HostSetting
from .words import counted, plural

log = logging.getLogger("comfyshelf.archive")

STORE_KEY = "archive.store"  # the store model_archive lists: its folder's id (another store starts its list afresh)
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
CREATE TABLE IF NOT EXISTS model_seen (
  name  TEXT PRIMARY KEY,                -- a model file's name, without folders or extension
  first REAL NOT NULL                    -- when ComfyShelf first found it in a main: its arrival, whatever its file's date
);
CREATE TABLE IF NOT EXISTS model_keep (
  name TEXT PRIMARY KEY                  -- a model file's name, without folders: never archived by the size limit
);
"""

_told_unreachable = False  # root was told the archive cannot be reached: once, until it can again
progress: dict = {}         # the move under way: rel, action, done, total (bytes)


def configured() -> bool:
    return folders.store() is not None


def folder() -> str:
    """The store's folder as the host names it (shown to the user)."""
    st = folders.store()
    return st.host if st else ""


def root() -> Path:
    st = folders.store()
    return st.path if st else Path("/nonexistent")


def reachable() -> bool:
    st = folders.store()
    return bool(st) and st.reachable()


def store_name() -> str:
    """The store, as the user knows it: "the backup folder" or "the archive folder"."""
    st = folders.store()
    return f"the {st.role} folder" if st else "the archive folder"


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
    """Always keep on or off. On, a model only the store has is brought back to a main at once, and one asked to be
    moved out stays: kept means kept where it loads fast."""
    names = [n.replace("\\", "/").rsplit("/", 1)[-1] for n in names if n]
    if on:
        c.executemany("INSERT OR IGNORE INTO model_keep (name) VALUES (?)", [(n,) for n in names])
        moving = [r[0] for r in c.execute(f"SELECT rel FROM model_moves WHERE action = '{ARCHIVE}'") if r[0].rsplit("/", 1)[-1] in names]
        c.executemany("DELETE FROM model_moves WHERE rel = ?", [(r,) for r in moving])  # kept: not moved out after all
    else:
        c.executemany("DELETE FROM model_keep WHERE name = ?", [(n,) for n in names])
    c.commit()
    back = [rel for n in names if on and (rel := find(c, n)) and folders.holding(rel) is None] if configured() else []
    if back:
        ask(c, back, RESTORE)
    events.emit("archive.changed", None)


# ---------------------------------------------------------------- the models folder, and each model's last use
# whose use the images tell (every file an image's workflow loaded: model_use): the size limit archives only these
KINDS_USED = ("checkpoints", "diffusion_models", "unet", "loras", "text_encoders", "clip", "vae", "upscale_models", "latent_upscale_models",
              "clip_vision", "controlnet", "model_patches")
SETTLED = 3600  # a model first seen within this long of the first models ever noted was there before: it gets no new-model grace


def scan(f: folders.Folder) -> dict[str, dict]:
    """Every model file in one folder: {rel: {size, mtime}}. Links to files elsewhere are left out (not ours to move),
    and so are empty files and files outside the kinds' folders (ComfyUI cannot load them)."""
    from .model_folders import MODEL
    out: dict[str, dict] = {}
    if f.path is None or not f.reachable():
        return out
    kinds = folders.kinds()
    for p in f.path.rglob("*"):
        if p.suffix.lower() in MODEL and p.is_file() and not p.is_symlink() and not p.name.endswith(".part") \
                and p.relative_to(f.path).parts[0] in kinds:
            st = p.stat()
            if st.st_size:  # an empty file is a note (a model tried and deleted), not a model: never moved or copied
                out[p.relative_to(f.path).as_posix()] = {"size": st.st_size, "mtime": st.st_mtime}
    return out


def total(f: folders.Folder) -> int:
    return sum(v["size"] for v in scan(f).values())


def on_disk() -> dict[str, dict]:
    """Every model file in the mains: {rel: {size, mtime, folder}}. A file in two mains is the first one's (as
    ComfyUI loads it)."""
    out: dict[str, dict] = {}
    for f in folders.mains():
        for rel, v in scan(f).items():
            out.setdefault(rel, v | {"folder": f})
    return out


def _seen(c) -> dict[str, float]:
    """When each model in the mains arrived: when ComfyShelf first found it there. A file's date can be far older
    than its arrival (copied keeping its date, moved from another folder), so a model counts as new from when it was
    first seen, and is not pushed out before it had its chance to be used. Every model found for the first time is
    noted now (on an install that had none noted yet, all of them: nothing is pushed out for that many days)."""
    now = time.time()
    names = {_stem(rel) for rel in on_disk()}
    c.executemany("INSERT OR IGNORE INTO model_seen (name, first) VALUES (?, ?)", [(n, now) for n in names])
    c.commit()
    return {r[0]: r[1] for r in c.execute("SELECT name, first FROM model_seen")}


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
    """The store is a backup: it keeps a copy of every model."""
    st = folders.store()
    return bool(st) and st.role == folders.BACKUP


def _copy_round(c) -> None:
    """Every model of the models folder the archive lacks, asked to be copied there (after the moves asked for)."""
    if not copy_all():
        return
    # a copy that failed is tried again: the file may have been still arriving (a copy or a download under its own name)
    asked = {r[0] for r in c.execute("SELECT rel FROM model_moves WHERE NOT (why = 'copy' AND error IS NOT NULL)")}
    have = archived(c)
    missing = [rel for rel, v in on_disk().items() if rel not in asked and have.get(rel, {}).get("size") != v["size"]]
    if missing:
        ask(c, missing, COPY, why="copy")


def space(c) -> list[dict]:
    """Each folder: its role, whether it can be reached, and how full it is. For a main with a max size, also what
    the kept models alone take, and whether they alone are over it (the max then cannot be met: the page warns)."""
    k, out = kept(c), []
    reading = not use_read(c)
    _, over = _limit_plan(c) if configured() else ([], {})
    for f in folders.every():
        ok = f.reachable()
        disk = scan(f) if ok else {}
        lim = f.max_bytes()
        keep_size = sum(v["size"] for rel, v in disk.items() if rel.rsplit("/", 1)[-1] in k)
        out.append({"slot": f.slot, "label": f.label, "role": f.role, "folder": f.host, "reachable": ok,
                    "total": sum(v["size"] for v in disk.values()), "limit": lim, "kept": keep_size,
                    "kept_over": bool(lim) and keep_size > lim,
                    "reading_use": bool(lim) and reading and sum(v["size"] for v in disk.values()) > lim,
                    **({"stays_over": over[f.slot]["after"], "held_kept": over[f.slot]["held"]["kept"],
                        "held_queued": over[f.slot]["held"]["queued"]} if f.slot in over and not reading else {})})
    return out


def _limit_plan(c) -> tuple[list[str], dict[int, dict]]:
    """What the size limit moves, and for each main over its max size what keeps it over: (the models to move, {slot:
    {after, held}}): after, what the main still holds once they are moved; held, how many models stay and why (kept,
    needed by a job in line). The size alone decides: the models unused longest move until the main is under its max
    size. Only models whose use the images tell move; never one kept, one asked for already, or one a queued job needs.
    A model never used counts as used when it arrived, so a fresh download is among the last to go; a model that was
    there when the first models were noted (an install, an import) arrived long before."""
    k, used = kept(c), last_used(c)
    arrived = _seen(c)
    first = min(arrived.values(), default=0.0)
    asked = {r[0] for r in c.execute("SELECT rel FROM model_moves")}
    pick: list[str] = []
    why: dict[int, dict] = {}
    for f in folders.mains():
        lim = f.max_bytes()
        if not lim:
            continue
        disk = scan(f)
        size = sum(v["size"] for v in disk.values())
        if size <= lim:
            continue
        held = {"kept": 0, "queued": 0, "other": 0}
        cands = []
        for rel, v in disk.items():
            came = arrived.get(_stem(rel), 0.0)
            t = max(used.get(_stem(rel), 0.0), came if came > first + SETTLED else 0.0)
            if rel.split("/", 1)[0] not in KINDS_USED or folders.holding(rel) != f:
                held["other"] += 1
            elif rel.rsplit("/", 1)[-1] in k:
                held["kept"] += 1
            elif rel not in asked:
                cands.append((t, rel, v["size"]))
        for _t, rel, n in sorted(cands, key=lambda x: (x[0], -x[2], x[1])):  # unused longest first; as long unused, the larger first
            if size <= lim:
                break
            if _in_queue(c, rel):
                held["queued"] += 1
                continue
            pick.append(rel)
            size -= n
        if size > lim:
            why[f.slot] = {"after": size, "held": held}
    return pick, why


def _limit_round(c) -> None:
    """Each main over its max size: the models unused longest asked to be moved to the store until it is under
    (_limit_plan). Called once every image's use has been read (use_read())."""
    pick, _ = _limit_plan(c)
    if pick:
        log.info("mains over their max size: moving %d models to the store", len(pick))
        ask(c, pick, ARCHIVE, why="limit")


# ---------------------------------------------------------------- folders 2 and 3, as root set them
ONE_STORE = "Only one model folder can be an archive or a backup."


def _want(slot: int) -> tuple[str, str]:
    from . import prefs
    x = getattr(prefs.now().models, f"folder{slot}")
    return (x.folder or "", x.role if x.folder else "")


def _have(slot: int) -> tuple[str, str]:
    f = folders.extra(slot)
    return (f.host, f.role) if f else ("", "")


def wanted() -> tuple | None:
    """The first of folders 2 and 3 whose Settings differ from what runs: (slot, folder, role), folder "" to turn it
    off; None when every folder is as set."""
    try:
        for slot in folders.SLOTS:
            want = _want(slot)
            if want != _have(slot):
                return (slot, *want)
    except Exception:  # noqa: BLE001 - no settings (a bare database)
        return None
    return None


def _ask_folder(want) -> None:
    from . import manager
    slot, path, role = want
    manager.models_folder(slot, path, role or folders.MAIN)


folder_setting = HostSetting("folder", _ask_folder, lambda c, want, said: _tell(c, f"Model folder {want[0]} could not be set", said),
                             "archive.changed", lambda want: f"Folder {want[0]} could not be set to {want[1] or '(none)'}.")


def _apply_folder(c) -> None:
    """A folder set in Settings, set up by the builder (./shelf folder), which starts the API and the engines again
    with it (host_setting.py). Only one of folders 2 and 3 can be an archive or a backup."""
    want = wanted()
    refused = None
    if want is not None:
        slot, _, role = want
        if role in folders.STORES and _want(5 - slot)[1] in folders.STORES:  # (2 and 3: each other's)
            refused = ONE_STORE
    folder_setting.step(c, want, refused)


def setting() -> dict | None:
    """The folder being set, and why it could not be yet: what the page says while Settings and the folders differ."""
    want = wanted()
    return None if want is None else {"slot": want[0], "folder": want[1], "role": want[2], "error": folder_setting.error(want)}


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
            if not shelf.names_file(key, v) or "{" in v:
                continue
            have = client.combo(n["class_type"], key)
            if not have or v in have or families.find(v, have, pattern=""):
                continue
            rel = find(c, v)
            if rel and rel not in out:
                out.append(rel)
    return out


def from_archive(c, graph: dict) -> list[str]:
    """The models a job (its API form) would load from the store: stored, and in no main. The engine reads the
    store too, so they are not missing while its drive is there; they load more slowly."""
    from . import shelf
    if not configured():
        return []
    out: list[str] = []
    for n in graph.values():
        for key in shelf.FILE_KEYS if isinstance(n, dict) else ():
            v = n.get("inputs", {}).get(key)
            rel = find(c, v) if shelf.names_file(key, v) and "{" not in v else None
            if rel and rel not in out and folders.holding(rel) is None:
                out.append(rel)
    return out


def used(c, graph: dict, job_id: str | None = None) -> list[str]:
    """The models a job sent to an engine loads from the archive: asked to be restored, as models used now. A put:
    the job does not wait for it. The copy waits for the job to have loaded them (loaded): two readers at once
    would have a rotating drive go back and forth, and once the engine has read a file the copy finds most of it
    in the machine's memory."""
    out = from_archive(c, graph)
    if out:
        for rel in out if job_id else ():
            _loading.setdefault(rel, job_id)
        ask(c, out, RESTORE, why="used")
    return out


_loading: dict[str, str] = {}  # a stored model an engine is reading: the job that loads it (its restore waits for that)


def loaded(job_id: str) -> None:
    """A job has its models in memory (its first step was made), or ended: the copies that waited for it go."""
    mine = [rel for rel, j in _loading.items() if j == job_id]
    for rel in mine:
        _loading.pop(rel, None)
    if mine:
        _wake()


def _being_loaded(c, rel: str) -> bool:
    """Whether a restore still waits for the job that loads the file. A job no longer running does not hold it
    (its end was not heard: the server started again, say)."""
    job = _loading.get(rel)
    if job is None:
        return False
    from .states import JOB
    if c.execute("SELECT 1 FROM queue WHERE id = ? AND state IN (?, ?)", (job, JOB.WAITING, JOB.RUNNING)).fetchone():
        return True
    _loading.pop(rel, None)
    return False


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
    _use_round(c)  # Last used, for Library > Models and the max sizes: with or without a store
    _apply_folder(c)
    if not configured():
        return
    _same_store(c)
    if not reachable():
        waiting = c.execute("SELECT COUNT(*) FROM model_moves WHERE error IS NULL").fetchone()[0]
        if waiting and not _told_unreachable:
            _told_unreachable = True
            name = store_name()
            _tell(c, f"{name[0].upper()}{name[1:]} cannot be reached",
                  f"{name[0].upper()}{name[1:]} at {folder()} cannot be reached. {plural(waiting, 'model')} will be moved when it can be.")
            events.emit("archive.changed", None)
        return
    if _told_unreachable:
        _told_unreachable = False
        events.emit("archive.changed", None)
    for name in list(_tidy):
        try:
            _into_place(c, name)
        except OSError as e:
            _tell(c, f"{name} could not be moved into place", f"The files in {folder()}/{name} could not all be moved: {e.strerror or e}.")
        _tidy.discard(name)
        events.emit("archive.changed", None)
    _reconcile(c)
    _checked(c)
    _follow_moves(c)
    if time.time() - _limit_checked > 600 and use_read(c):  # Last used whole first: else a model used yesterday looks unused
        _limit_checked = time.time()
        _limit_round(c)
        _copy_round(c)
    for r in c.execute("SELECT rel, action FROM model_moves WHERE error IS NULL ORDER BY action = 'copy', asked_at").fetchall():
        if not reachable():  # the drive went away during the round: the rest wait
            return
        if r["action"] == RESTORE and _being_loaded(c, r["rel"]):
            continue  # an engine is reading it from the store: copied once that job has it in memory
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
    if verify() and reachable() and not c.execute("SELECT 1 FROM model_moves WHERE error IS NULL LIMIT 1").fetchone():
        _hash_round(c)  # nothing waits: stored files hashed, a minute a round (else only when a move needs a hash)


_reconciled = 0.0
misplaced: dict[str, list] = {}  # model files in the store outside the kinds' folders: by top folder, [count, bytes,
                                 # nested: a models folder copied whole into it (Move into place), the files in it
                                 # that differ from the store's file of the same name]
_other_content: dict[str, int] = {}  # files in such a folder found to differ from the store's by content alone: their size
_tidy: set[str] = set()  # such folders root asked to be moved into place: the worker does it


def _same_store(c) -> None:
    """model_archive lists one store's files: another folder made the store (a role changed) starts it afresh."""
    global _reconciled
    from . import db
    st = folders.store()
    now = st.id if st else ""
    was = db.get_setting(c, STORE_KEY, None)
    if was == now:
        return
    if was is not None:  # (none yet: an archive from before model folders, the same store)
        c.execute("DELETE FROM model_archive")
        c.execute("DELETE FROM model_moves WHERE action = 'copy'")
        _reconciled = 0.0
    db.set_setting(c, STORE_KEY, now)
    c.commit()


def _reconcile(c) -> None:
    """The store's list made to match its folder (files put there or removed by hand): every round. Empty files are
    notes, not models: never listed."""
    global _reconciled
    _reconciled = time.time()
    from .model_folders import MODEL
    base, have, astray, kinds = root(), {}, {}, folders.kinds()
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() in MODEL and not p.name.endswith(".part") and (n := p.stat().st_size):
            rel = p.relative_to(base)
            if rel.parts[0] in kinds:
                have[rel.as_posix()] = n
            elif len(rel.parts) > 1:
                top = astray.setdefault(rel.parts[0], [0, 0, 0, []])
                top[0] += 1
                top[1] += n
                if len(rel.parts) > 2 and rel.parts[1] in kinds:  # a models folder copied whole into the store
                    top[2] = 1
                    dst = base.joinpath(*rel.parts[1:])
                    if dst.is_file() and (dst.stat().st_size != n or _other_content.get(rel.as_posix()) == n):  # its file and the store's differ: root says which stays
                        top[3].append(Path(*rel.parts[1:]).as_posix())
    misplaced.clear()
    misplaced.update(astray)
    listed = archived(c)
    now = time.time()
    # a file of another size than listed (replaced by hand) is checked and hashed again
    c.executemany("INSERT INTO model_archive (rel, size, archived_at) VALUES (?,?,?) ON CONFLICT(rel) DO UPDATE SET "
                  "sha256 = CASE WHEN size = excluded.size THEN sha256 END, complete = CASE WHEN size = excluded.size THEN complete END, "
                  "size = excluded.size", [(r, s, now) for r, s in have.items()])
    gone = [r for r in listed if r not in have]
    c.executemany("DELETE FROM model_archive WHERE rel = ?", [(r,) for r in gone])
    c.commit()
    for r in gone:
        unreadable.pop(r, None)
    if gone or len(have) != len(listed):
        events.emit("archive.changed", None)


def _checked(c) -> None:
    """Every archived file not checked yet: whole or cut short, from its header (a few kilobytes each)."""
    from . import model_check
    for (rel,) in c.execute("SELECT rel FROM model_archive WHERE complete IS NULL").fetchall():
        ok = model_check.complete(root() / rel)
        if ok is not None:
            c.execute("UPDATE model_archive SET complete = ? WHERE rel = ?", (int(ok), rel))
    c.commit()


def _follow_moves(c) -> None:
    """The store kept in step with models that changed folder in a main (into their family's folder, or by hand): the
    store's file goes to the same place, instead of staying where the model was beside a second copy of it. Where the
    store has both already, the one no main has is removed. So is one left directly in a kind's folder when the store
    has the same file in a folder of that kind. Only for the same name and the same content, by hash. Moves someone
    waits for go first: this reads whole files."""
    disk, have = on_disk(), archived(c)
    name = lambda rel: rel.rsplit("/", 1)[-1]  # noqa: E731
    stored: dict[tuple[str, int], list[str]] = {}
    for rel, x in have.items():
        stored.setdefault((name(rel), x["size"]), []).append(rel)
    mains: dict[tuple[str, int], str] = {}
    for rel, v in disk.items():
        mains.setdefault((name(rel), v["size"]), rel)
    moving = {r[0] for r in c.execute("SELECT rel FROM model_moves WHERE error IS NULL")}
    for key, rels in stored.items():
        old = next((r for r in rels if r not in disk and r not in moving and (key in mains or (r.count("/") == 1 and len(rels) > 1))), None)
        if old is None:
            continue
        if c.execute(f"SELECT 1 FROM model_moves WHERE error IS NULL AND action != '{COPY}' LIMIT 1").fetchone() or not reachable():
            return
        now = mains.get(key)
        kind = old.split("/", 1)[0]
        there = now if now in have else None if now else next((r for r in rels if r.count("/") > 1 and r.split("/", 1)[0] == kind), None)
        if not now and not there:
            continue
        if not _same_content(c, old, there, now, disk):
            continue
        if there:
            _drop_copy(c, old, root() / there)
            log.info("%s: removed %s, the same file as %s", store_name(), old, there)
        elif copy_all():
            _rename(c, old, now)
            log.info("%s: %s is now at %s, as in the models folder", store_name(), old, now)
        else:  # space divided: a main has it, so the archive need not
            _drop_copy(c, old, disk[now]["folder"].path / now)
            log.info("%s: removed %s, which is in the models folder at %s", store_name(), old, now)
        _forget_lists()
        events.emit("archive.changed", None)


_unlike: set[tuple] = set()  # files of one name and size found to differ, as they were: not read again


def _same_content(c, old: str, there: str | None, now: str | None, disk: dict) -> bool:
    """Whether a stored file is the same, byte for byte, as the one that stays: the store's own at there, or else a
    main's at now."""
    from . import model_folders
    base = root() if there else disk[now]["folder"].path
    src, twin = root() / old, base / (there or now)
    pair = tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in (src, twin))
    if pair in _unlike:
        return False
    if model_folders.same_file(src, twin) and _hash_of(c, old, src) == (_hash_of(c, there, twin) if there else _models_hash(twin, base)):
        return True
    _unlike.add(pair)
    return False


def _rename(c, old: str, new: str) -> None:
    """A stored file, and what goes with it, to another place in the store."""
    src, dst = root() / old, root() / new
    dst.parent.mkdir(parents=True, exist_ok=True)
    for q in _companions(src):
        if not (dst.parent / q.name).exists():
            os.replace(q, dst.parent / q.name)
    os.replace(src, dst)
    c.execute("UPDATE OR REPLACE model_archive SET rel = ? WHERE rel = ?", (new, old))
    c.commit()
    _empty_folder(src.parent)


def _drop_copy(c, old: str, twin: Path) -> None:
    """A stored file that is a second copy of twin removed; a picture or info only it had goes beside twin."""
    src = root() / old
    for q in _companions(src):
        if not (twin.parent / q.name).exists():
            shutil.move(q, twin.parent / q.name)
    src.unlink()
    c.execute("DELETE FROM model_archive WHERE rel = ?", (old,))
    c.commit()
    _empty_folder(src.parent)


def _empty_folder(d: Path) -> None:
    """A folder in a kind's folder, removed once nothing is in it."""
    if len(d.relative_to(root()).parts) > 1:
        try:
            d.rmdir()
        except OSError:  # something is still in it
            pass


HASH_FOR = 60.0  # seconds of hashing in a round, when nothing else waits: a big archive is hashed over many rounds


def verify() -> bool:
    """Every stored file read whole once, in the background (Settings): off, a file is hashed only when a move needs
    to know it is the same as a main's (before deleting the main's copy)."""
    from . import prefs
    try:
        return bool(prefs.now().models.archiving.verify)
    except Exception:  # noqa: BLE001
        return False


unreadable: dict[str, tuple[int, str]] = {}  # stored files that could not be read: rel: (its size, why). Not tried
                                             # again until the file changes, so one bad file never stalls the rest


def _hash_round(c) -> None:
    """Stored files without a hash yet hashed, for a minute at most (the next round goes on). A file that cannot be
    read is set aside, shown on the page and told to root once."""
    from . import model_check
    until = time.time() + HASH_FOR
    for (rel, size) in c.execute("SELECT rel, size FROM model_archive WHERE sha256 IS NULL ORDER BY rel").fetchall():
        if unreadable.get(rel, (None,))[0] == size:
            continue
        if time.time() > until or not reachable():
            return
        p = root() / rel
        progress.update(rel=rel, action=CHECK, done=0, total=size)
        events.emit("archive.changed", None, progress=dict(progress))
        try:
            sha = model_check.sha256(p, lambda n: _progress(n))
        except OSError as e:
            why = f"{rel.rsplit('/', 1)[-1]} could not be read: {e.strerror or e}."
            first = not unreadable
            unreadable[rel] = (size, why)
            log.warning("checking %s: %s", rel, e)
            if first:
                _tell(c, f"A file in {store_name()} cannot be read", f"{why} The other files are checked meanwhile.")
            events.emit("archive.changed", None)
            continue
        finally:
            progress.clear()
        unreadable.pop(rel, None)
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
    main = folders.holding(rel)
    dst = root() / rel
    if main is None:
        if dst.is_file():
            _listed(c, rel, dst)
            return
        raise MoveError("This file is no longer in a main model folder.")
    src = main.path / rel
    n = _in_queue(c, rel)
    if n:
        raise MoveError(f"{plural(n, 'queued job')} {counted(n, 'uses', 'use')} this model. It will be archived when asked again.")
    _into_archive(c, rel, src, dst, ARCHIVE, main.path)
    for q in [src, *_companions(src)]:
        q.unlink(missing_ok=True)
    _forget_lists()
    log.info("archived %s", rel)


def _copy_in(c, rel: str) -> None:
    """A model copied into the backup, kept in its main too."""
    main = folders.holding(rel)
    if main is None:
        return  # gone, or a link to a file elsewhere: nothing of ours to copy
    _into_archive(c, rel, main.path / rel, root() / rel, COPY, main.path)


def _into_archive(c, rel: str, src: Path, dst: Path, action: str, base: Path) -> None:
    """The store made to hold this file of a main (base): copied, unless it holds the same content already (by
    hash, not by name and size). A copy there cut short is replaced; a different whole file is left, and said."""
    from . import model_check
    if model_check.complete(src) is False:
        done = f"copied to {store_name()}" if action == COPY else "moved"
        raise MoveError(f"{rel.rsplit('/', 1)[-1]} is shorter than its own header says, so it was not {done}. "
                        "If the file is still being copied, it is tried again once the copy has finished.")
    if dst.is_file() and model_check.complete(dst) is not False:
        if src.stat().st_size != dst.stat().st_size or _hash_of(c, rel, dst) != _models_hash(src, base):
            raise MoveError(f"{store_name()[0].upper()}{store_name()[1:]} has a different file of the same name. Rename one of the two files.")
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


def _models_hash(p: Path, base: Path) -> str:
    """A main's file's hash: the one Explore keeps for it when the file has not changed since, else read now."""
    from . import db, model_check
    st = p.stat()
    try:
        r = db.connect().execute("SELECT sha256 FROM model_files WHERE path = ? AND size = ? AND mtime = ?",
                                 (p.relative_to(base).as_posix(), st.st_size, st.st_mtime)).fetchone()
    except Exception:  # noqa: BLE001 - no such table yet: read it
        r = None
    return r["sha256"] if r and r["sha256"] else model_check.sha256(p)


def _restore(c, rel: str) -> None:
    if folders.holding(rel):
        return
    src = root() / rel
    if not src.is_file():
        c.execute("DELETE FROM model_archive WHERE rel = ?", (rel,))
        raise MoveError(f"{store_name()[0].upper()}{store_name()[1:]} no longer has this file.")
    from . import model_check
    if model_check.complete(src) is False:
        c.execute("UPDATE model_archive SET complete = 0 WHERE rel = ?", (rel,))
        raise MoveError(f"The copy in {store_name()} is incomplete. Download the model again.")
    main = folders.target(src.stat().st_size)
    if main is None:
        raise MoveError("No main model folder can be reached.")
    _copy(src, main.path / rel, rel, RESTORE)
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
    st = folders.store()
    return {"configured": configured(), "role": st.role if st else None, "folder": folder(), "setting": setting(),
            "reachable": reachable(), "moves": moves, "progress": dict(progress) or None, "folders": space(c),
            "unreadable": [{"rel": r, "error": why} for r, (_n, why) in sorted(unreadable.items())],
            "misplaced": [{"name": top, "folder": f"{folder()}/{top}", "count": n, "size": b, "nested": bool(nested), "moving": top in _tidy,
                           "differ": sorted(differ)[:SHOWN_DIFFER]}
                          for top, (n, b, nested, differ) in sorted(misplaced.items())]}


# ---------------------------------------------------------------- a models folder copied whole into the store
SHOWN_DIFFER = 20  # files that differ, listed by name (each with its own choice)


def tidy(name: str) -> None:
    """A put: the folder moved into place by the worker (into_place)."""
    if name in misplaced and misplaced[name][2] and misplaced[name][0] > len(misplaced[name][3]):
        _tidy.add(name)
        _wake()
        events.emit("archive.changed", None)


def _into_place(c, name: str) -> None:
    """store/<name>/loras/x moved to store/loras/x, file by file (the same drive: a rename). A file the store has
    already with the same content is the same file: the copy in <name> is deleted. One that differs stays, said.
    Folders left empty go."""
    global _reconciled
    from . import model_folders
    top = root() / name
    kept = []
    for p in sorted(top.rglob("*")):
        if not p.is_file() or len(p.relative_to(top).parts) < 2:
            continue
        dst = root() / p.relative_to(top)
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(p, dst)
        elif dst.is_file() and model_folders.same_file(p, dst, whole=True):
            p.unlink()
        else:
            _other_content[p.relative_to(root()).as_posix()] = p.stat().st_size
            kept.append(p.relative_to(top).as_posix())
    for d in sorted((d for d in top.rglob("*") if d.is_dir()), key=lambda d: len(d.parts), reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass
    try:
        top.rmdir()
    except OSError:
        pass
    _reconciled = 0.0  # (the files left, each differing from the store's, are listed on the page with a choice)


def settle(c, name: str, rel: str, keep: str) -> None:
    """A file in a models folder copied into the store that differs from the store's file of the same name: keep
    "store" deletes the copy in <name>; keep "this" puts it in the store's place (the store's file is replaced)."""
    global _reconciled
    if not (name and "/" not in name and name != ".." and safe(rel) and keep in ("store", "this")):
        return
    src, dst = root() / name / rel, root() / rel
    if not src.is_file():
        return
    if keep == "store":
        src.unlink()
    else:
        os.replace(src, dst)
        c.execute("UPDATE model_archive SET sha256 = NULL, complete = NULL, size = ? WHERE rel = ?", (dst.stat().st_size, rel))
        c.commit()
    for d in [src.parent, *src.parent.parents]:
        if d == root():
            break
        try:
            d.rmdir()
        except OSError:
            break
    _reconciled = 0.0
    _wake()


def delete_stored(c, rels: list[str]) -> None:
    """Stored files deleted, with what goes with them (previews, info): for a damaged copy. A file a main has stays
    there."""
    for rel in rels:
        if not safe(rel):
            continue
        p = root() / rel
        for q in [p, *_companions(p)] if p.is_file() else []:
            q.unlink(missing_ok=True)
        c.execute("DELETE FROM model_archive WHERE rel = ?", (rel,))
    c.commit()
    events.emit("archive.changed", None)
