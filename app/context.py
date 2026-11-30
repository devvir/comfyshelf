"""Process-wide objects shared by the routes: settings, the database, the ComfyUI client and its monitor."""
from __future__ import annotations

import uuid

from . import comfy, config, db, reindex
from .monitor import Monitor
from .shelf import Shelf

settings = config.load()
db.init(settings.db_path)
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


comfy_client = comfy.Client(settings.comfy_url, client_id=_client_id(),
                            models_dir=settings.comfy_dir / "models" if settings.comfy_dir else None)
monitor = Monitor(settings.comfy_url, comfy_client.client_id)  # started with the web app
shelf = Shelf(settings.shelf_dir)


def rel(path: str) -> str:
    """A stored path relative to the scan folder it is in (what the UI shows)."""
    for r in settings.scan_dirs:
        rs = str(r).rstrip("/") + "/"
        if path.startswith(rs):
            return path[len(rs):]
    return path
