"""Process-wide objects shared by the routes: settings, the database, the ComfyUI client."""
from __future__ import annotations

from . import comfy, config, db, reindex

settings = config.load()
db.init(settings.db_path)
reindex.migrate()
comfy_client = comfy.Client(settings.comfy_url)


def rel(path: str) -> str:
    """A stored path relative to the scan folder it is in (what the UI shows)."""
    for r in settings.scan_dirs:
        rs = str(r).rstrip("/") + "/"
        if path.startswith(rs):
            return path[len(rs):]
    return path
