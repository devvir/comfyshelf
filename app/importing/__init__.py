"""Importing another ComfyShelf (notes/design/import.md): it adds to this one and never replaces anything here.

Three stages, one import at a time:
  check  the other install's database and file lists come over (look.py): what would come, and the questions
  fetch  the files this install lacks are downloaded into staging folders (fetching.py): this install is not touched
  apply  the staged files move into place and the other database is merged into this one (merge.py)

Each stage runs on a thread of its own: the request that starts it answers at once, and the page follows the import
through the "import.changed" event. The state is a file in the import folder (data_dir/import/state.json), so a page
opened later, or a restart, finds where it stands. The other database and the small files wait there too; images and
models wait in a hidden folder beside their own (.import), on the same disk, so moving them into place is a rename."""
from __future__ import annotations

import json
import logging
import shutil
import threading
import time
import uuid
from pathlib import Path

from .. import context, db, events, export
from . import fetching as _fetch
from .look import FILE_KINDS, KINDS, open_source, plan
from .paths import check_lists, check_packs
from .remote import Remote, Unreachable

log = logging.getLogger("comfyshelf.import")

CHECKING, READY, FETCHING, APPLYING, DONE, FAILED = "checking", "ready", "fetching", "applying", "done", "failed"
RUNNING = (CHECKING, FETCHING, APPLYING)
PUBLIC = ("stage", "address", "error", "failed", "started", "kinds", "choices", "questions", "users", "spaces", "progress", "step", "applied", "into", "room")
_lock = threading.Lock()
_stop = threading.Event()  # Stop pressed: the running stage ends at its next step
_local = threading.local()  # a stage's thread: the run it belongs to


class Busy(Exception):
    """Another import is running: one at a time."""


def folder() -> Path:
    return context.settings.data_dir / "import"


def staging(kind: str) -> Path:
    """Where a kind's fetched files wait: beside its own folder for images and models (the same disk), else here."""
    roots = export.roots()
    own = roots.get("images" if kind == "trash" else kind)
    if kind in ("images", "trash", "models") and own:
        return own / ".import" / kind
    return folder() / "files" / kind


def _saved() -> dict | None:
    try:
        return json.loads((folder() / "state.json").read_text())
    except (OSError, ValueError):
        return None


def state() -> dict | None:
    """Where the import stands; None: no import. A stage that was running when ComfyShelf stopped has failed, until
    ComfyShelf, starting, takes it up again (resume)."""
    s = _saved()
    if s and s.get("stage") in RUNNING and not any(t.name.startswith("import-") and t.is_alive() for t in threading.enumerate()):
        s = {**s, "stage": FAILED, "failed": s["stage"], "error": "ComfyShelf restarted while the import was checking the other ComfyShelf. Check it again."
             if s["stage"] == CHECKING else "ComfyShelf restarted while the import was running."}
    return s


def resume() -> bool:
    """An import that was fetching or merging when ComfyShelf stopped (an update, a restart), going on, as Import
    pressed again: a fetch from the files it has, a merge from the start (it adds nothing twice). Not a check: the
    password it signed in with is not kept. True when one went on."""
    s = _saved()
    if not s or s.get("stage") not in (FETCHING, APPLYING):
        return False
    was = s["stage"]
    with _lock:
        save({**s, "stage": READY, "error": None})
    try:
        start()
    except (ValueError, Busy) as e:  # not enough room any more, say: the page says why, and Import goes on from there
        update(stage=FAILED, failed=was, error=str(e))
        return False
    log.info("The import that was %s when ComfyShelf stopped goes on.", was)
    return True


def _saved() -> dict | None:
    try:
        return json.loads((folder() / "state.json").read_text())
    except (OSError, ValueError):
        return None


def save(s: dict) -> dict:
    folder().mkdir(parents=True, exist_ok=True)
    tmp = folder() / "state.json.new"
    tmp.write_text(json.dumps(s))
    tmp.replace(folder() / "state.json")
    _tell()
    return s


def update(**changes) -> dict:
    """The state changed. From a stage that was stopped and left behind (a check still waiting on the other machine),
    nothing: what it says comes after the page has moved on."""
    with _lock:
        s = state() or {}
        if not _current(s):
            return s
        return save({**s, **changes})


def _current(s: dict | None) -> bool:
    mine = getattr(_local, "run", None)
    return mine is None or (s or {}).get("run") == mine


def _alive() -> None:
    """In a stage's work: it was stopped and left behind, so it ends here."""
    if not _current(state()):
        raise _fetch.Stopped


def _tell() -> None:
    from .. import users
    try:
        events.emit("import.changed", None, user=users.root(db.connect())["id"])
    except Exception:  # noqa: BLE001 - the page reads the state again on its next visit
        log.debug("import.changed not sent", exc_info=True)


def public(s: dict | None) -> dict | None:
    """What the page sees of the state: not the session, not the file lists."""
    if s is None:
        return None
    return {k: s[k] for k in PUBLIC if k in s}


def _run(stage: str, work, back: str = FAILED, **start) -> dict:
    """Starts a stage on its own thread: the state says it is running at once, and says how it ended. back: the
    stage it goes back to when stopped."""
    with _lock:
        s = state()
        if s and s.get("stage") in RUNNING:
            raise Busy("An import is running. Stop it, or wait for it to end.")
        _stop.clear()
        run = uuid.uuid4().hex
        s = save({**(s or {}), **start, "stage": stage, "error": None, "started": time.time(), "run": run})

    def go():
        _local.run = run
        try:
            work()
        except _fetch.Stopped:
            update(stage=back, error=None)
        except Unreachable as e:
            update(stage=FAILED, error=str(e), failed=stage)
        except Exception as e:  # noqa: BLE001 - said on the page, and logged in full
            log.exception("The import stopped at the %s stage.", stage)
            update(stage=FAILED, error=f"The import stopped with an error: {e}", failed=stage)

    threading.Thread(target=go, name=f"import-{stage}", daemon=True).start()
    return s


def check(address: str, password: str) -> dict:
    """Stage 1, started: signs in there, brings its database and file lists, and works out what an import would bring.
    Files fetched earlier from the same address are kept: a fetch uses each one that is whole."""
    r = Remote(address)
    s = state()
    if s and s.get("address") == r.address and s.get("stage") not in RUNNING:
        for p in (folder() / "theirs.sqlite", folder() / "manifests.json", folder() / "state.json"):
            p.unlink(missing_ok=True)
    else:
        forget()

    def work():
        r.check_secure()
        if password:
            r.sign_in(password)
        summary = r.summary()
        _alive()
        if summary.get("import_version", summary["version"]) > export.version():  # it changed how imports read it
            raise Unreachable("The other ComfyShelf changed how its library is imported. Update this one first.")
        dbp = r.database(folder() / "theirs.sqlite")
        _alive()
        # a kind of file the other install does not have yet (it is older) has none to bring
        manifests = {k: r.files(k) if k in summary.get("kinds", {}) else [] for k in FILE_KINDS}
        check_lists(manifests)  # before anything is kept: a path outside its folder refuses the import
        check_packs(summary.get("packs", []))
        (folder() / "manifests.json").write_text(json.dumps(manifests))
        src = open_source(dbp)
        try:
            p = plan(summary, src, manifests)
        finally:
            src.close()
        s = update(stage=READY, cookie=r.cookie, users=summary["users"], spaces=summary["spaces"],
                   packs=summary.get("packs", []), **p)
        update(room=_fetch.room_needed(_fetch.wanted(s), staging))

    return _run(CHECKING, work, address=r.address)


def choose(choices: dict[str, bool], answers: dict[str, str], into: int | None = None) -> dict:
    """The kinds ticked and the questions answered, kept until the import is applied. A kind with nothing to import
    stays unticked; an answer a question does not offer is refused."""
    with _lock:
        s = state()
        if not s or s.get("stage") not in (READY, FAILED) or "kinds" not in s:
            raise ValueError("There is no import to choose for. Check another ComfyShelf first.")
        kinds = s["kinds"]
        picked = {k: bool(choices.get(k, s["choices"].get(k))) and kinds[k]["n"] > 0 for k in KINDS}
        qs = []
        for q in s["questions"]:
            a = answers.get(q["id"], q["answer"])
            if a not in q["answers"]:
                raise ValueError(f"The answer {a} is not one of the answers to the question {q['id']}.")
            qs.append({**q, "answer": a})
        if into is not None and not db.connect().execute("SELECT 1 FROM profiles WHERE id = ?", (into,)).fetchone():
            raise ValueError("The space chosen for the images and videos does not exist.")
        s = {**s, "choices": picked, "questions": qs, "into": into if into is not None else s.get("into")}
        return save({**s, "room": _fetch.room_needed(_fetch.wanted(s), staging)})


def start() -> dict:
    """The import, started: the files this install lacks are fetched into the staging folders (a stopped fetch goes
    on where it stopped), then everything ticked is merged into this install. Once merging has begun, a stage
    started again goes straight to merging: what was merged is not added twice."""
    s = state()
    if s and s.get("stage") in RUNNING:
        raise Busy("An import is running. Stop it, or wait for it to end.")
    if not s or "kinds" not in s or s.get("stage") == DONE:
        raise ValueError("There is nothing to import. Check another ComfyShelf first.")
    todo = _fetch.wanted(s)
    if not s.get("fetched") and (short := _fetch.room_needed(todo, staging)):
        raise ValueError(" ".join(short))
    r = Remote(s["address"], s.get("cookie", ""))

    def work():
        if not state().get("fetched"):
            from .. import prefs
            p = _fetch.run(r, todo, staging, _stop, lambda p: update(progress=p), parallel=prefs.now().library.imports.parallel)
            update(stage=APPLYING, progress=p, fetched=True)
        else:
            update(stage=APPLYING)
        apply()

    return _run(FETCHING, work, back=READY)


def apply() -> dict:
    """Merges what was fetched and what the other database holds into this install (merge.py), then removes what
    the import kept meanwhile. Not stopped half way: it only adds, and runs again without adding twice."""
    from .merge import Merge
    s = state()
    manifests = json.loads((folder() / "manifests.json").read_text())
    src = open_source(folder() / "theirs.sqlite")
    try:
        done = Merge(s, src, staging, manifests, report=lambda step: update(step=step)).run()
    finally:
        src.close()
    for k in ("images", "trash", "models"):
        shutil.rmtree(staging(k).parent, ignore_errors=True)
    for p in (folder() / "files", folder() / "theirs.sqlite", folder() / "manifests.json"):
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    return update(stage=DONE, step=None, applied=done, cookie=None, fetch=None, finished=time.time())


def stop() -> dict | None:
    """The running stage ends at its next step. A fetch keeps what it staged, for when it is started again. A check
    ends at once: it may be waiting on the other machine, and has nothing to keep."""
    _stop.set()
    s = state()
    if s and s.get("stage") == CHECKING:
        return update(stage=FAILED, failed=CHECKING, error=None, run=None)
    return s


def forget() -> None:
    """The import's folder and staged files gone: nothing of an unfinished import stays."""
    s = state()
    if s and s.get("stage") in RUNNING:
        raise Busy("An import is running. Stop it before starting again.")
    for k in ("images", "trash", "models"):
        shutil.rmtree(staging(k).parent, ignore_errors=True)
    shutil.rmtree(folder(), ignore_errors=True)
    _tell()


__all__ = ["KINDS", "Busy", "Unreachable", "check", "choose", "forget", "public", "start", "state", "stop"]
