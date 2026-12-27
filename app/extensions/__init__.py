"""Extensions: what adds to ComfyShelf without being part of it. notes/extensions.md says what is core and what is not;
docs/dev/extensions.md, how to write one.

An extension is a folder with a manifest.json ({"id", "label", "version", "description", "api"}) and any of these parts:

    server.py, or server/ (a package)   run by the server; what it adds is in lists it names (router, MODULE, TYPES, ORDERS, ...)
    page.js                             run by the page; its exports are lists too (sections, tools, imageMenu, apps, ...)
    templates/ prompt_styles/ ...       files, found by the folder's name

Ours are in extensions/ beside app/, those root installs in the data folder's modules/ (installing.py). Both are read
here, the same way. Whoever has a point others add to asks for the list by its name: of("ORDERS") is every extension's.

An extension may build on another: its manifest names those it cannot work without ("requires") and those it does
more with ("uses"). Those are started before it. Without one it requires, it does not run and says which one and why.
What one offers the others is its OFFERS (app.extension.others).

The code of an extension runs once: when it is first seen on, and again when its files change. Off, removed or replaced,
its listeners go, and those who hold its other parts (routes, workers) are told (on_change)."""
from __future__ import annotations

import importlib.util
import json
import logging
import re
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

log = logging.getLogger("comfyshelf.extensions")
ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
SHIPPED = Path(__file__).resolve().parents[2] / "extensions"
API = 1  # what an extension may use (app/extension.py, web/src/extension): raised only when something there changes or goes
CODE = "comfyshelf_modules"  # an extension's code is imported as CODE.<id>


@dataclass
class Extension:
    id: str
    label: str
    version: str
    description: str
    dir: Path
    shipped: bool
    mark: tuple                      # its files as they were when it was read: changed, it is read again
    on: bool = True
    needs: dict[str, dict] = field(default_factory=dict)  # what it needs to work, by name (app/needs)
    requires: tuple[str, ...] = ()   # the extensions it cannot work without, by id
    uses: tuple[str, ...] = ()       # those it does more with, and works without
    built_on: tuple = ()             # those of either kind as they were when its code ran: changed, it is run again
    code: ModuleType | None = None
    error: str | None = None         # why its code does not run

    @property
    def page(self) -> bool:
        return (self.dir / "page.js").is_file()


_known: dict[str, Extension] = {}
_starting: dict[str, Extension] | None = None  # while they are being started: those started so far (one's code may ask for another's)
_told: list[Callable[[], None]] = []
_lock = threading.RLock()


def folder() -> Path | None:
    """Where root's are installed."""
    from .. import context
    return context.settings.data_dir / "modules" if getattr(context, "settings", None) else None


def manifest(d: Path) -> dict | None:
    try:
        m = json.loads((d / "manifest.json").read_text())
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and ID.match(str(m.get("id", ""))) and m["id"] == d.name else None


def _found() -> list[tuple[Path, dict, bool]]:
    """Every extension's folder and manifest, ours first. One of root's with the id of ours is not taken."""
    out: dict[str, tuple[Path, dict, bool]] = {}
    for root, ours in ((SHIPPED, True), (folder(), False)):
        for d in sorted(root.iterdir()) if root and root.is_dir() else []:
            if d.is_dir() and (m := manifest(d)) and m["id"] not in out:
                out[m["id"]] = (d, m, ours)
    return list(out.values())


def _mark(d: Path) -> tuple:
    code = [d / "manifest.json", d / "server.py", *(d / "server").rglob("*.py")]
    return tuple(sorted((str(f), f.stat().st_mtime_ns) for f in code if f.is_file()))


def _entry(d: Path) -> Path | None:
    return next((f for f in (d / "server.py", d / "server" / "__init__.py") if f.is_file()), None)


def run(d: Path, id: str) -> ModuleType | None:
    """An extension's server code, run under its id."""
    path, name = _entry(d), f"{CODE}.{id}"
    if path is None:
        return None
    if CODE not in sys.modules:  # the package they are all in: a package's own files import each other through it
        sys.modules[CODE] = ModuleType(CODE)
        sys.modules[CODE].__path__ = []  # type: ignore[attr-defined]
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=[str(path.parent)] if path.name == "__init__.py" else None)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def forget(id: str) -> None:
    """Its code as it last ran, let go, with its listeners."""
    from .. import events, kinds
    name = f"{CODE}.{id}"
    events.forget(name)
    kinds.drop_of(id)
    for k in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        sys.modules.pop(k, None)


def _start(e: Extension, types: dict) -> None:
    """Its code run, and its tables made. Its attributes may be of types it brings itself, which are only known once it
    has run: it is run again with them. A mistake of its own leaves it out, not the app."""
    from ..attributes import Type
    try:
        e.code = run(e.dir, e.id)
        new = {t.id: t for t in getattr(e.code, "TYPES", ()) or () if isinstance(t, Type) and t.id not in types}
        if new:
            types.update(new)
            forget(e.id)
            e.code = run(e.dir, e.id)
        from . import tables
        tables.migrate(e)
        import dataclasses

        from .. import kinds
        for k in getattr(e.code, "KINDS", ()) or ():  # the kinds of file it adds to the library (kinds.py)
            if isinstance(k, kinds.Kind):
                kinds.add(dataclasses.replace(k, owner=e.id))
        e.error = None
    except Exception as x:  # noqa: BLE001 - whatever its code raises
        log.exception("extension %s left out", e.id)
        forget(e.id)
        e.code, e.error = None, f"{type(x).__name__}: {x}"


def _ids(said) -> tuple[str, ...]:
    return tuple(dict.fromkeys(str(x) for x in said if isinstance(x, str) and ID.match(x))) if isinstance(said, list) else ()


def _in_order(found: list[tuple[Path, dict, bool]]) -> list[tuple[Path, dict, bool]]:
    """Each after those it builds on. Two that build on each other keep their places: neither comes first, and each is
    told so when it is started (_lacking)."""
    by = {m["id"]: (d, m, ours) for d, m, ours in found}
    out: list[str] = []

    def place(id: str, above: tuple[str, ...]) -> None:
        if id in out or id in above or id not in by:
            return
        for other in (*_ids(by[id][1].get("requires")), *_ids(by[id][1].get("uses"))):
            place(other, (*above, id))
        out.append(id)

    for id in by:
        place(id, ())
    return [by[id] for id in out]


def _lacking(e: Extension, now: dict[str, Extension], found: dict[str, dict]) -> str | None:
    """Why it cannot run for want of an extension it requires. None: every one of them runs."""
    for id in e.requires:
        other = now.get(id)
        name = str((found.get(id) or {}).get("label") or id)
        if id not in found:
            return f"It needs the extension {id}, which is not installed."
        if e.id in (*_ids(found[id].get("requires")), *_ids(found[id].get("uses"))):
            return f"It needs the extension {name}, and {name} needs it. One of the two must work without the other."
        if other is None or not other.on:
            return f"It needs the extension {name}, which is switched off."
        if other.error is not None:
            return f"It needs the extension {name}, which does not run."
    return None


def _built_on(e: Extension, now: dict[str, Extension]) -> tuple:
    """Those it builds on, as they are: whether each runs, and its files."""
    return tuple((id, bool(o and o.on and o.error is None), o.mark if o else ()) for id in (*e.requires, *e.uses) for o in [now.get(id)])


def load(off: set[str], types: dict) -> None:
    """The extensions there are, those switched off without running their code. types: the types of attributes known,
    to which theirs are added (the registry of attributes asks for this: app/attributes)."""
    from ..attributes import Type
    changed = False
    with _lock:
        now: dict[str, Extension] = {}
        global _starting
        found = _found()
        manifests = {m["id"]: m for _, m, _ in found}
        _starting = now
        try:
            for d, m, ours in _in_order(found):
                id, mark, old = m["id"], _mark(d), _known.get(m["id"])
                on = id not in off
                if old and old.on == on and old.mark == mark and old.dir == d and old.built_on == _built_on(old, now):
                    now[id] = old
                    for t in getattr(old.code, "TYPES", ()) or ():
                        if isinstance(t, Type):
                            types.setdefault(t.id, t)
                    continue
                changed = True
                forget(id)
                e = now[id] = Extension(id, str(m.get("label") or id), str(m.get("version") or ""), str(m.get("description") or ""), d, ours, mark, on,
                                          {str(k): v for k, v in needs.items() if isinstance(v, dict)} if isinstance(needs := m.get("needs"), dict) else {},
                                          _ids(m.get("requires")), tuple(x for x in _ids(m.get("uses")) if x not in _ids(m.get("requires"))))
                e.built_on = _built_on(e, now)
                if not on:
                    continue
                if m.get("api", API) != API:
                    e.error = "It was made for another version of ComfyShelf."
                    continue
                e.error = _lacking(e, now, manifests)
                if e.error is None:
                    _start(e, types)
            for id in _known.keys() - now.keys():
                changed = True
                forget(id)
            _known.clear()
            _known.update(now)
        finally:
            _starting = None
    if changed:
        for tell in list(_told):
            tell()


def on_change(tell: Callable[[], None]) -> None:
    """Told when what runs has changed, and now if something runs already."""
    _told.append(tell)
    if _known:
        tell()


def every() -> list[Extension]:
    """Every extension there is, on or off."""
    from .. import attributes
    attributes.all()  # read, if nothing has asked for it yet
    return list(_known.values())


def known() -> list[Extension]:
    """Every extension as last read, without reading them."""
    return list(_known.values())


def running() -> list[Extension]:
    return [e for e in _known.values() if e.on and e.error is None]


def of(name: str) -> list[tuple[Extension, Any]]:
    """What the extensions add under a name: each entry with the extension it is of."""
    out: list[tuple[Extension, Any]] = []
    for e in running():
        got = getattr(e.code, name, None)
        if got is not None:
            out += [(e, x) for x in (got if isinstance(got, (list, tuple)) else [got])]
    return out


def offered(id: str) -> Any:
    """What a running extension offers the others (its OFFERS). None: it is not running, or offers nothing."""
    e = (_starting if _starting is not None else _known).get(id)
    return getattr(e.code, "OFFERS", None) if e and e.on and e.error is None else None


def folders(name: str) -> list[tuple[Extension, Path]]:
    """The extensions running that have a folder of this name (templates, prompt_styles...), and the folder."""
    return [(e, e.dir / name) for e in running() if (e.dir / name).is_dir()]
