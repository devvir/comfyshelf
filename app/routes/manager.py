"""The Manager: the engine's ComfyUI release and node packs (changes applied by rebuilding it), the catalogue of
packs and models, which packs a workflow's missing nodes come from, model downloads."""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from .. import comfy, context, manager, may, prefs, sources, updates
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _m(fn):
    try:
        return fn()
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None


def _up(e) -> bool:
    """Whether an engine is there, as its own connection to ComfyShelf says (the monitor's, always open): not asked
    of the engine by the request, which an engine at work would keep waiting."""
    m = e.monitor
    watching = m is not None and getattr(m, "_thread", None) is not None and m._thread.is_alive()
    return not e.silent_since and (not watching or bool(m.snapshot().get("connected")))  # no monitor running: as the queue's worker found it


def _cards() -> list[dict]:
    """A machine with several cards: whether each card's engine answers (one engine: nothing to list)."""
    from .. import engines
    all_ = engines.machine.all if engines.machine else []
    if len(all_) < 2:
        return []
    out = []
    for i, e in enumerate(all_):
        out.append({"id": e.id, "label": engines.name(e, i), "up": _up(e)})
    return out


def _running() -> dict:
    """What the engine runs now: its release, and the folders of the packs that gave it nodes."""
    return {**_first(), "cards": _cards()}


def _first() -> dict:
    from .. import engines
    try:  # as the engine last said (never waited for: an engine at work, or restarting, takes its time)
        info = context.comfy_client.object_info(cache_s=30)
        stats = context.comfy_client.known().get("/system_stats", cache_s=30) or {}
    except Exception:  # noqa: BLE001 — never said, and not answering
        return {"up": False, "version": None, "dirs": []}
    first = engines.machine.first if engines.machine else None
    if first is not None and not _up(first):  # restarting, or stopped
        return {"up": False, "version": (stats.get("system") or {}).get("comfyui_version"), "dirs": []}
    mods = {str(d.get("python_module") or "") for d in info.values()}
    dirs = sorted({m.split(".", 1)[1].split(".")[0] for m in mods if m.startswith("custom_nodes.")})
    return {"up": True, "version": (stats.get("system") or {}).get("comfyui_version"), "dirs": dirs}


@router.get("/api/manager/engine", response_model=S.EngineState, dependencies=[may.root])
def engine():
    """The engine's release and packs: as set (applied at the next build), as built, and running."""
    _, packs = manager.read_packs()
    run = _running()
    return {"comfyui": manager.read_version(), "packs": [{"url": p.url, "commit": p.commit, "dir": p.dir, "notes": [n.lstrip("# ") for n in p.notes],
                                                         "loaded": p.dir in run["dirs"]} for p in packs],
            "pending": manager.pending(), "running": run, "local": manager.local_packs()}


class PackIn(BaseModel):
    url: str
    commit: str | None = None
    note: str | None = None


@router.post("/api/manager/packs", response_model=S.Ok, dependencies=[may.root])
def pack_add(body: PackIn):
    _m(lambda: manager.add_pack(body.url, body.commit, body.note))
    return {"ok": True}


@router.delete("/api/manager/packs", response_model=S.Ok, dependencies=[may.root])
def pack_remove(url: str):
    _m(lambda: manager.remove_pack(url))
    return {"ok": True}


@router.post("/api/manager/packs/update", response_model=S.Ok, dependencies=[may.root])
def pack_update(body: PackIn):
    _m(lambda: manager.update_pack(body.url))
    return {"ok": True}


@router.get("/api/manager/catalog", response_model=list[S.CatalogPack], dependencies=[may.root])
def catalog(q: str = "", limit: int = 60):
    return _m(lambda: manager.search_packs(q, min(limit, 200)))


class TypesIn(BaseModel):
    types: list[str]


@router.post("/api/manager/missing", response_model=dict[str, list[S.PackRef]], dependencies=[may.root])
def missing(body: TypesIn):
    """The packs that have these node types."""
    return _m(lambda: manager.packs_for(body.types[:200]))


class VersionIn(BaseModel):
    version: str


@router.get("/api/manager/comfyui/releases", response_model=list[str], dependencies=[may.root])
def comfy_releases():
    return _m(manager.releases)


@router.put("/api/manager/comfyui", response_model=S.Ok, dependencies=[may.root])
def comfy_version(body: VersionIn):
    v = body.version.strip()
    if not v or any(c.isspace() for c in v) or len(v) > 64:
        raise HTTPException(400, "Enter a release such as v0.47.2, or a commit.")
    manager.write_version(v)
    return {"ok": True}


@router.get("/api/manager/updates", response_model=S.Updates, dependencies=[may.root])
def look_for_updates(again: bool = False):
    """What is newer than what runs: ComfyShelf, ComfyUI, and each node pack (updates.py). Each says on its own when
    it could not be looked for. again: looked for now, not as found in the last minutes."""
    return updates.look(again)


class EngineUpdateIn(BaseModel):
    comfyui: str | None = None   # the release to change to; none: it stays
    packs: dict[str, str] = {}   # the packs to update: {url: commit}, as the look for updates found them


@router.post("/api/manager/updates/engine", response_model=S.Ok, dependencies=[may.root])
def update_engine(body: EngineUpdateIn):
    """ComfyUI and node packs set to these versions, and the engine rebuilt with them."""
    if not body.comfyui and not body.packs:
        raise HTTPException(400, "Choose what to update.")
    if body.comfyui and (any(ch.isspace() for ch in body.comfyui) or len(body.comfyui) > 64) \
            or any(not re.fullmatch(r"[0-9a-f]{7,64}", v) for v in body.packs.values()):
        raise HTTPException(400, "That is not a version to update to.")
    _m(lambda: manager.update_engine(body.comfyui, body.packs))
    updates.forget()
    return {"ok": True}


@router.post("/api/manager/updates/shelf", response_model=S.Ok, dependencies=[may.root])
def update_shelf():
    """ComfyShelf's newest version fetched, built and started (./shelf update): the server restarts with it."""
    _m(manager.update_shelf)
    updates.forget()
    return {"ok": True}


@router.post("/api/manager/apply", response_model=S.Ok, dependencies=[may.root])
def apply():
    """Rebuild the engine with its release and packs as set, and restart it."""
    _m(manager.apply)
    return {"ok": True}


@router.get("/api/manager/build", response_model=S.BuildState, dependencies=[may.root])
def build():
    return _m(manager.build_status)


@router.get("/api/manager/queue-import", response_model=S.QueueCheck, dependencies=[may.root])
def queue_check(url: str = "http://127.0.0.1:8188"):
    """What waits in another ComfyUI's queue (its own, or its Queue Manager's)."""
    from .. import queue_import
    try:
        return queue_import.check(url)
    except comfy.ComfyError as e:
        raise HTTPException(400, str(e)) from None


class QueueImportIn(BaseModel):
    url: str
    source: Literal["comfyui", "manager"]


@router.post("/api/manager/queue-import", response_model=S.Ok, dependencies=[may.root])
def queue_import_start(body: QueueImportIn):
    """Queue those jobs on the engine here, in their order (nothing changes there)."""
    from .. import queue_import
    if not body.url.startswith(("http://", "https://")):
        raise HTTPException(400, "Enter an address such as http://127.0.0.1:8188.")
    try:
        queue_import.start(body.url, body.source, context.comfy_client)
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from None
    return {"ok": True}


@router.get("/api/manager/queue-import/state", response_model=S.QueueImport, dependencies=[may.root])
def queue_import_state():
    from .. import queue_import
    return queue_import.state


@router.post("/api/manager/engine/{action}", response_model=S.Ok, dependencies=[may.root])
def engine_action(action: Literal["start", "stop", "restart"], engine: str | None = None):
    """Start, stop or restart the engine (running jobs stop with it). engine: one card's alone (its id, on a machine
    with several). The queue leaves a stopped card alone until it is started, and the job it ran goes back first
    in line for another card."""
    from .. import db, engines, jobqueue
    if engine is None:
        _m(lambda: manager.engine(action))
        if action != "stop" and engines.machine:
            engines.set_stopped(db.connect(), None, False)  # started whole: every card is the queue's again
        return {"ok": True}
    all_ = engines.machine.all if engines.machine else []
    at = next((i for i, e in enumerate(all_) if e.id == engine), None)
    if at is None or len(all_) < 2:
        raise HTTPException(404, "This machine has no such card.")
    c = db.connect()
    if action == "stop":
        engines.set_stopped(c, engine, True)  # first: the queue hands it nothing more
        jobqueue.release(c, engine)
    try:
        _m(lambda: manager.engine(action, engines.service(at)))
    except HTTPException:
        if action == "stop":
            engines.set_stopped(c, engine, False)  # not stopped after all
        raise
    if action != "stop":
        engines.set_stopped(c, engine, False)
        all_[at].aside_until, all_[at].failed = 0.0, 0  # started by hand: tried again now
        if all_[at].stuck_times > 1:  # left alone after getting stuck twice: root's start gives it another try
            all_[at].stuck_times, all_[at].stuck_since, all_[at].why = 1, 0.0, ""
        jobqueue.wake()
    return {"ok": True}


class CardsIn(BaseModel):
    cards: list[int] = []  # the numbers of the cards that have an engine; none: every card


@router.get("/api/manager/cards", response_model=list[S.MachineCard], dependencies=[may.root])
def machine_cards():
    """Every card of the machine that can have an engine, used or not. A used card has its engine's name for it."""
    from .. import engines
    found = _m(manager.cards)
    all_ = engines.machine.all if engines.machine else []
    used = [x for x in found if x["used"]]
    names = {x["n"]: engines.name(all_[i], i) for i, x in enumerate(used) if i < len(all_) and len(used) == len(all_) and len(all_) > 1}
    return [{"n": x["n"], "used": x["used"], "label": names.get(x["n"]) or f"Card {x['n']}"} for x in found]


@router.put("/api/manager/cards", response_model=S.Ok, dependencies=[may.root])
def set_machine_cards(body: CardsIn):
    """Which cards have an engine. The engines are made again as this says and ComfyShelf restarts with them, so
    every running job stops and goes back in line."""
    found = _m(manager.cards)
    want = sorted(set(body.cards))
    if any(n < 1 or n > len(found) for n in want):
        raise HTTPException(400, "This machine has no such card.")
    _m(lambda: manager.set_cards("all" if not want or len(want) == len(found) else want))
    return {"ok": True}


@router.get("/api/manager/import/offer", response_model=S.ImportOffer)
def import_offer():
    """On the first visits, until answered: the ComfyUI installs found here, to offer bringing one in."""
    from .. import db, users
    if not users.is_root() or db.get_setting(db.connect(), "import_offered"):  # bringing a ComfyUI in is root's to do
        return {"offer": False, "folders": []}
    try:
        folders = manager.import_found()
    except manager.ManagerError:
        folders = []
    return {"offer": bool(folders), "folders": folders}


class OfferIn(BaseModel):
    offered: bool = True


@router.post("/api/manager/import/offer", response_model=S.Ok, dependencies=[may.root])
def import_offered(body: OfferIn):
    """Answered (brought in, or not now): not offered again; offered=false offers it again."""
    from .. import db
    c = db.connect()
    db.set_setting(c, "import_offered", "1" if body.offered else "")
    c.commit()
    return {"ok": True}


@router.get("/api/manager/import", response_model=S.ImportCheck, dependencies=[may.root])
def import_check(folder: str):
    """What bringing in the ComfyUI install at FOLDER would do."""
    r = _m(lambda: manager.import_check(folder.strip()))
    if r.get("comfyui") != "yes":
        return {"comfyui": False, "models": "none", "images": "none"}
    return {**r, "comfyui": True, "done": r.get("done") == "yes"}


@router.post("/api/manager/import", response_model=S.Ok, dependencies=[may.root])
def import_start(body: S.ImportIn):
    """Bring in the ComfyUI install at FOLDER: models, images, workflows, inputs, node packs (the builder does it)."""
    _m(lambda: manager.start_import(body.folder.strip()))
    return {"ok": True}


@router.get("/api/manager/models", response_model=S.ModelSearch, dependencies=[may.root])
def models(q: str = "", limit: int = 80, source: list[str] | None = Query(None)):
    """Models to download, from each source enabled in the settings (or those asked for), merged."""
    enabled = [s for s in (source or prefs.now().comfy.tokens.sources) if s in sources.BY_ID]
    return sources.search(q.strip(), enabled, min(limit, 300))


class DownloadIn(BaseModel):
    url: str
    folder: str
    filename: str | None = None


def _token(url: str) -> str | None:
    return sources.token_for(url) or None


@router.post("/api/manager/downloads", response_model=S.ModelDownload, dependencies=[may.root])
def download(body: DownloadIn):
    d = _m(lambda: manager.start_download(body.url, body.folder, body.filename, _token(body.url)))
    return manager.shown(d)


@router.get("/api/manager/downloads", response_model=list[S.ModelDownload])
def downloads():
    return [manager.shown(d) for d in manager.downloads_of()]


@router.delete("/api/manager/downloads/{did}", response_model=S.Ok, dependencies=[may.root])
def download_cancel(did: str):
    _m(lambda: manager.cancel_download(did))
    return {"ok": True}


@router.get("/api/manager/partials", response_model=list[S.PartialDownload], dependencies=[may.root])
def partials():
    """Downloads that stopped and were never finished: their .part files (Library > Clean up)."""
    return manager.partials()


@router.delete("/api/manager/partials", response_model=S.PartialsGone, dependencies=[may.root])
def delete_partials():
    return {"n": manager.delete_partials()}


@router.post("/api/manager/downloads/{did}/retry", response_model=S.ModelDownload, dependencies=[may.root])
def download_retry(did: str):
    d = manager.downloads.get(did)
    return manager.shown(_m(lambda: manager.retry_download(did, _token(d.url) if d else None)))


@router.get("/api/manager/engine-log", response_model=S.EngineLog, dependencies=[may.root])
def engine_log(engine: str | None = None):
    """What the engine has said lately (loading packs, errors). engine: one card's (its id); else the first's."""
    from .. import engines
    client = next((e.client for e in (engines.machine.all if engines.machine else []) if e.id == engine), context.comfy_client)
    try:
        text = client.get("/internal/logs") or ""
    except Exception:  # noqa: BLE001 — not running
        raise HTTPException(502, "The engine is not answering.") from None
    return {"text": str(text)[-200_000:]}


@router.post("/api/manager/free", response_model=S.Ok, dependencies=[may.root])
def free_memory():
    """The engine lets go of its loaded models and the memory they took."""
    try:
        context.comfy_client._req("POST", "/free", {"unload_models": True, "free_memory": True})
    except Exception:  # noqa: BLE001
        raise HTTPException(502, "The engine is not answering.") from None
    return {"ok": True}
