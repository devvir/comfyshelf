"""Process-wide objects shared by the routes: settings, the database, the engines (each ComfyUI's client and its monitor)."""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from . import comfy, config, db, prefs, reindex
from . import engines as engines_
from . import live, monitor as monitor_mod
from .monitor import Monitor
from .prompting import peek

monitor_mod.listener = live.tell  # a running job's progress goes to the pages as it happens (job.progress)
monitor_mod.log_listener = live.logged  # and an engine's new log lines are said (engine.log)
monitor_mod.back_listener = live.back   # and an engine that answers again (engine.back)
monitor_mod.text_listener = peek.engine_wrote  # and what a language model writes (prompt.progress)
from .shelf import Shelf

settings = config.load()
db.init(settings.db_path)
from . import access  # noqa: E402
access.setup()
reindex.migrate()
reindex.relocate(settings.scan_dirs[0], staging=settings.staging_dir, ready=settings.output_ready())


def _client_id() -> str:
    """Kept in the database, so tasks queued before a restart still report their progress here."""
    c = db.connect()
    cid = db.get_setting(c, "comfy_client_id")
    if not cid:
        cid = "comfyshelf-" + uuid.uuid4().hex[:8]
        db.set_setting(c, "comfy_client_id", cid)
        c.commit()
    return cid


def _keep(name: str) -> Path:
    """Where an engine's node definitions are kept between runs (comfy.Client keep)."""
    return settings.data_dir / f"engine-{name}-nodes.json"


def _engines() -> engines_.Engines:
    """One engine for each address (engines.urls: one for each card, as ./shelf set them up), each with its client
    and its live side. They share one client id, so a job's events reach us whichever engine runs it."""
    cid, models = _client_id(), settings.comfy_dir / "models" if settings.comfy_dir else None
    out = []
    for i, url in enumerate(engines_.urls(prefs.now().comfy.server.url)):
        client = comfy.Client(url, client_id=cid, models_dir=models, keep=_keep(f"gpu{i}"))
        out.append(engines_.Engine(f"gpu{i}", client, monitor=Monitor(url, cid, lost=client.restarting, engine=f"gpu{i}")))
    every, shared = engines_.shared_url() if len(out) > 1 else None, None
    if every:  # the engine that sees every card (speed.py): there, though it runs only while Speed is on
        client = comfy.Client(every, client_id=cid, models_dir=models, keep=_keep(engines_.SHARED))
        shared = engines_.Engine(engines_.SHARED, client, engines_.EVERY, Monitor(every, cid, lost=client.restarting, engine=engines_.SHARED))
    if len(out) > 1 or db.get_setting(db.connect(), engines_.KNOWN) is not None:
        engines_.renumbered(db.connect(), os.environ.get("ENGINE_CARDS", "").strip() or ",".join(e.client.url for e in out))
    side = []
    for name, url in engines_.side_urls():  # the small engines beside each card's (side.py): there, running only when their setting says
        client = comfy.Client(url, client_id=cid, models_dir=models, keep=_keep(name))
        side.append(engines_.Engine(name, client, engines_.side_label(name), Monitor(url, cid, lost=client.restarting, engine=name)))
    return engines_.Engines(out, shared, side)


engines = engines_.machine = _engines()
engines_.share_answers(engines)  # an engine that does not answer leaves what the nodes are to another
for _e in engines.all:  # what the nodes are, asked for as ComfyShelf starts: there before the first window needs it
    _e.client._refresh(comfy.EVERY_NODE)
comfy_client = engines.first.client  # what is not a job (nodes, models, uploads) asks the first: every engine has the same
# started with the web app. One engine: its own monitor, as ever; several: all of them, asked as one
monitor = engines.first.monitor if len(engines) == 1 and not engines.side else engines_.Monitors(engines)
shelf = Shelf(settings.shelf_dir)
if len(engines) == 1:  # the address in the settings is the one engine's; several are ./shelf's to set
    prefs.on("comfy.server.url", lambda url: (comfy_client.set_url(url), engines.first.monitor.set_url(url)))


def rel(path: str) -> str:
    """A stored path as the UI shows it: below the scan folder it is in, and below its space's own folder there
    (:root:, :alice:, a shared space's), which is how files are kept apart, not something to read."""
    for r in settings.scan_dirs:
        rs = str(r).rstrip("/") + "/"
        if path.startswith(rs):
            path = path[len(rs):]
            break
    else:
        return path
    first, _, rest = path.partition("/")
    return rest if rest and first in _space_folders() else path


_folders: dict = {"at": 0.0, "of": None, "names": set()}


def _space_folders() -> set[str]:
    """Every space's folder name (read at most once a second: each card asks)."""
    import time

    from . import db
    if time.time() - _folders["at"] > 1 or _folders["of"] != db._path:
        try:
            names = {r[0] for r in db.connect().execute("SELECT slug FROM profiles")}
        except Exception:  # noqa: BLE001 - no database yet (the command line): paths as they are
            names = set()
        _folders.update(at=time.time(), of=db._path, names=names)
    return _folders["names"]
