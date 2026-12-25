"""The output folder elsewhere (Settings, Library, Output folder): the setting is applied by the builder (./shelf
output), which moves the files there and starts the API again with it (host_setting.py). What the page shows: where it
is, whether its drive is there, and how many new files wait in the staging folder meanwhile."""
from __future__ import annotations

from . import context, db, host_setting
from .states import IMG


def _tell(c, _want, said: str) -> None:
    from . import notify
    roots = [r[0] for r in c.execute("SELECT id FROM users WHERE role = 'root' AND disabled = 0")]
    notify.notify(c, roots, "output_problem", "The output folder could not be set", said, "/?settings=Library", tag="output")


def _ask(want) -> None:
    from . import manager
    manager.output_folder(want[0])


setting = host_setting.HostSetting("output", _ask, _tell, "output.changed",
                                   lambda want: f"The output folder could not be set to {want[0] or 'ComfyShelf’s data'}.")


def _adopt() -> None:
    """A folder set from the terminal (./shelf output) becomes the setting, so the setting never moves it back."""
    from . import prefs
    c, host = db.connect(), context.settings.output_host
    if db.get_setting(c, "output_folder_seen") != host:
        if (prefs.now().library.output.folder or "") != host:
            prefs.put("library.output.folder", host)
        db.set_setting(c, "output_folder_seen", host)
        c.commit()


def wanted() -> tuple[str] | None:
    """The folder Settings names, where it differs from the one in use ("" for inside ComfyShelf's data)."""
    from . import prefs
    try:
        _adopt()
        want = prefs.now().library.output.folder or ""
    except Exception:  # noqa: BLE001 - no settings (a bare database)
        return None
    return None if want == context.settings.output_host else (want,)


def work() -> None:
    setting.step(db.connect(), wanted())


def waiting(c) -> int:
    """New files in the staging folder, waiting to be filed."""
    at = str(context.settings.staging_dir).rstrip("/") + "/"
    return c.execute(f"SELECT COUNT(*) FROM images WHERE path >= ? AND path < ? AND missing = {IMG.PRESENT}", (at, at + "\uffff")).fetchone()[0]


def state(c) -> dict:
    s, want = context.settings, wanted()
    return {"folder": s.output_host, "reachable": s.output_ready(), "waiting": waiting(c) if s.output_id else 0,
            "setting": want[0] if want else None, "error": setting.error(want) if want else None}
