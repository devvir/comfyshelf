"""Importing another ComfyShelf (docs/design/import.md): it adds to this one and never replaces anything here.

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
from pathlib import Path

from .. import context, events, export
from . import fetching as _fetch
from .look import FILE_KINDS, KINDS, open_source, plan
from .remote import Remote, Unreachable

log = logging.getLogger("comfyshelf.import")

CHECKING, READY, FETCHING, FETCHED, APPLYING, DONE, FAILED = "checking", "ready", "fetching", "fetched", "applying", "done", "failed"
RUNNING = (CHECKING, FETCHING, APPLYING)
PUBLIC = ("stage", "address", "error", "failed", "started", "kinds", "choices", "questions", "users", "spaces", "progress")
_lock = threading.Lock()
_stop = threading.Event()  # Stop pressed: the running stage ends at its next step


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


def state() -> dict | None:
    """Where the import stands; None: no import. A stage that was running when ComfyShelf stopped has failed."""
    try:
        s = json.loads((folder() / "state.json").read_text())
    except (OSError, ValueError):
        return None
    if s.get("stage") in RUNNING and not any(t.name.startswith("import-") and t.is_alive() for t in threading.enumerate()):
        s = {**s, "stage": FAILED, "failed": s["stage"], "error": "ComfyShelf restarted while the import was running."}
    return s


def save(s: dict) -> dict:
    folder().mkdir(parents=True, exist_ok=True)
    tmp = folder() / "state.json.new"
    tmp.write_text(json.dumps(s))
    tmp.replace(folder() / "state.json")
    _tell()
    return s


def update(**changes) -> dict:
    with _lock:
        return save({**(state() or {}), **changes})


def _tell() -> None:
    from .. import db, users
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
        s = save({**(s or {}), **start, "stage": stage, "error": None, "started": time.time()})

    def go():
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
    """Stage 1, started: signs in there, brings its database and file lists, and works out what an import would bring."""
    forget()
    r = Remote(address)

    def work():
        r.sign_in(password)
        summary = r.summary()
        if summary["version"] > export.version():
            raise Unreachable("The other ComfyShelf is newer than this one. Update this one first.")
        dbp = r.database(folder() / "theirs.sqlite")
        manifests = {k: r.files(k) for k in FILE_KINDS}
        src = open_source(dbp)
        try:
            p = plan(summary, src, manifests)
        finally:
            src.close()
        update(stage=READY, cookie=r.cookie, users=summary["users"], spaces=summary["spaces"],
               packs=summary.get("packs", []), **p)

    return _run(CHECKING, work, address=r.address)


def choose(choices: dict[str, bool], answers: dict[str, str]) -> dict:
    """The kinds ticked and the questions answered, kept until the import is applied. A kind with nothing to import
    stays unticked; an answer a question does not offer is refused."""
    with _lock:
        s = state()
        if not s or s.get("stage") not in (READY, FETCHED, FAILED) or "kinds" not in s:
            raise ValueError("There is no import to choose for. Check another ComfyShelf first.")
        kinds = s["kinds"]
        picked = {k: bool(choices.get(k, s["choices"].get(k))) and kinds[k]["n"] > 0 for k in KINDS}
        qs = []
        for q in s["questions"]:
            a = answers.get(q["id"], q["answer"])
            if a not in q["answers"]:
                raise ValueError(f"The answer {a} is not one of the answers to the question {q['id']}.")
            qs.append({**q, "answer": a})
        return save({**s, "choices": picked, "questions": qs})


def fetch() -> dict:
    """Stage 2, started: the files of the ticked kinds this install lacks, downloaded into the staging folders."""
    s = state()
    if s and s.get("stage") in RUNNING:
        raise Busy("An import is running. Stop it, or wait for it to end.")
    if not s or "kinds" not in s:
        raise ValueError("There is nothing to fetch. Check another ComfyShelf first.")
    todo = _fetch.wanted(s)
    if short := _fetch.room_needed(todo, staging):
        raise ValueError(" ".join(short))
    r = Remote(s["address"], s.get("cookie", ""))

    def work():
        p = _fetch.run(r, todo, staging, _stop, lambda p: update(progress=p))
        update(stage=FETCHED, progress=p)

    return _run(FETCHING, work, back=READY)


def stop() -> dict | None:
    """The running stage ends at its next step. A fetch keeps what it staged, for when it is started again."""
    _stop.set()
    return state()


def forget() -> None:
    """The import's folder and staged files gone: nothing of an unfinished import stays."""
    s = state()
    if s and s.get("stage") in RUNNING:
        raise Busy("An import is running. Stop it before starting again.")
    for k in ("images", "trash", "models"):
        shutil.rmtree(staging(k).parent, ignore_errors=True)
    shutil.rmtree(folder(), ignore_errors=True)
    _tell()


__all__ = ["KINDS", "Busy", "Unreachable", "check", "choose", "fetch", "forget", "public", "state", "stop"]
