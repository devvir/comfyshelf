"""Process-wide objects shared by the routes: settings, the database, the ComfyUI client and its monitor."""
from __future__ import annotations

import uuid

from . import comfy, config, db, prefs, reindex
from .monitor import Monitor
from .shelf import Shelf

settings = config.load()
db.init(settings.db_path)
from . import access  # noqa: E402
access.setup()
reindex.migrate()
reindex.relocate(settings.scan_dirs[0])


def _client_id() -> str:
    """Kept in the database, so tasks queued before a restart still report their progress here."""
    c = db.connect()
    cid = db.get_setting(c, "comfy_client_id")
    if not cid:
        cid = "comfyshelf-" + uuid.uuid4().hex[:8]
        db.set_setting(c, "comfy_client_id", cid)
        c.commit()
    return cid


comfy_client = comfy.Client(prefs.now().comfy.server.url, client_id=_client_id(),
                            models_dir=settings.comfy_dir / "models" if settings.comfy_dir else None)
monitor = Monitor(prefs.now().comfy.server.url, comfy_client.client_id, lost=comfy_client.restarting)  # started with the web app
shelf = Shelf(settings.shelf_dir)
prefs.on("comfy.server.url", lambda url: (comfy_client.set_url(url), monitor.set_url(url)))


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
