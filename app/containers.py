"""The containers extensions bring (an extension's compose.yml). ./shelf runs them, beside ComfyShelf's own (shelf:
with_extensions, start_extensions), and writes how each is in containers.json, in the data folder: {id: {"port": N}} for
one that runs, {id: {"error": "..."}} for one that does not. The app only reads that. It says which extensions are
switched off (extensions.off), and when one is installed, switched, removed or tried again it has the builder run
./shelf extensions: beside the request, and as soon as the builder has done with whatever it is at."""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from . import context, extensions
from .workers import Loop

log = logging.getLogger("comfyshelf.extensions")
_asked = False           # a change is still to be handed to the builder
_working: float | None = None  # since when the builder is at it
STARTING = "starting"
FAILED = "Its containers could not be set up. Run ./shelf extensions in a terminal to see why."


def _file(name: str) -> Path:
    return context.settings.data_dir / name


def brings(e: extensions.Extension) -> bool:
    return (e.dir / "compose.yml").is_file()


def told() -> dict[str, dict] | None:
    """What ./shelf said of each. None: nothing yet (ComfyShelf runs without it: a test, a program of one's own)."""
    try:
        got = json.loads(_file("containers.json").read_text())
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def _tell(now: dict) -> None:
    f = _file("containers.json")
    f.with_suffix(".tmp").write_text(json.dumps(now))
    f.with_suffix(".tmp").replace(f)


def state(e: extensions.Extension) -> tuple[str | None, str | None]:
    """(running | starting | failed, why it failed); (None, None) for an extension without containers, or while nothing
    is known of them."""
    now = told() if e.on and brings(e) else None
    if now is None:
        return None, None
    one = now.get(e.id)
    if one is None:
        return STARTING, None
    return ("failed", str(one["error"])) if one.get("error") else ("running", None)


def address(id: str) -> str:
    """Where an extension's service answers. ID_URL in the environment is one run by other means (the tests)."""
    if url := os.environ.get(f"{id.upper()}_URL"):
        return url
    port = ((told() or {}).get(id) or {}).get("port")
    if not port:
        e = next((e for e in extensions.every() if e.id == id), None)
        port = (extensions.manifest(e.dir) or {}).get("port") if e else None
    return f"http://127.0.0.1:{port or 9}"


def write_off() -> None:
    """The extensions switched off, one a line, for ./shelf."""
    if getattr(context, "settings", None):
        off = "".join(f"{e.id}\n" for e in extensions.known() if not e.on)
        f = _file("extensions.off")
        if off != (f.read_text() if f.is_file() else ""):
            f.write_text(off)


def set_up(id: str) -> None:
    """An extension's containers brought in line with it: it was installed, switched, removed, or is tried again. Returns
    at once; Settings shows how it goes."""
    global _asked
    write_off()
    e, now = next((e for e in extensions.every() if e.id == id), None), told()
    if now is None or not (id in now or (e and brings(e))):
        return
    now.pop(id, None)
    _tell(now)
    _asked = True
    worker.wake()


def _round() -> None:
    from . import events, manager
    global _asked, _working
    if _asked:
        try:
            code, _ = manager._builder("POST", "/extensions")
        except manager.ManagerError:
            return  # not running now: the next round
        if code == 409:
            return  # busy with something else
        _asked, _working = False, time.monotonic()
        if code >= 300:
            log.warning("the builder does not set up containers (%s)", code)
    if _working is not None:
        try:
            busy = manager.build_status().get("running")
        except manager.ManagerError:  # (it may be starting again itself)
            busy = time.monotonic() - _working < 600
        if not busy:
            _working = None
            now = told() or {}
            left = {e.id: {"error": FAILED} for e in extensions.every() if e.on and brings(e) and e.id not in now}
            if left:
                _tell({**now, **left})
        events.emit("extensions.changed", None)


worker = Loop("containers", lambda: 2.0 if _asked or _working is not None else 3600.0, _round)
extensions.on_change(write_off)
