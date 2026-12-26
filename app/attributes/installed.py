"""Modules root installs (Settings > Attributes > Install): a folder in the data folder's modules/, each
with a manifest.json ({"id", "label", "version"}), and code the app runs, like a ComfyUI custom node pack:

- server.py  defines MODULE (a Module of attributes, with their hooks) and may define TYPES (new types)
- page.js    an ES module whose `ui` is a TypeUI or a ModuleUI, or `uis` a list of them (docs/dev/modules.md)

A module is installed from a .zip (uploaded, or fetched from a link root gives); it replaces one with its id."""
from __future__ import annotations

import importlib.util
import io
import json
import logging
import re
import shutil
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import Module, Type

log = logging.getLogger("comfyshelf.attributes")
ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
MAX = 20 << 20  # a module's .zip, at most
MAX_FILES = 100 << 20  # what it holds, unpacked


def folder() -> Path | None:
    from .. import context
    return context.settings.data_dir / "modules" if getattr(context, "settings", None) else None


def manifest(d: Path) -> dict | None:
    try:
        m = json.loads((d / "manifest.json").read_text())
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and ID.match(str(m.get("id", ""))) and m["id"] == d.name else None


def _stop(id: str) -> None:
    """The module's code as it last ran, let go: its listeners too, or each settings change would add them again."""
    from .. import events
    name = f"comfyshelf_modules.{id}"
    events.forget(name)
    sys.modules.pop(name, None)


def _run(d: Path, m: dict):
    """Its server.py, run as comfyshelf_modules.<id>."""
    path = d / "server.py"
    if not path.is_file():
        return None
    name = f"comfyshelf_modules.{m['id']}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def load(off: set[str], types: dict[str, Type]) -> tuple[list[Module], dict[str, dict]]:
    """Every installed module's MODULE, and its manifest (a module whose code fails is left out, logged). Its TYPES
    are added to those known (types); one of the app's stays the app's. A module switched off is listed (to switch it on
    again), its code not run."""
    root = folder()
    modules, found = [], {}
    for d in sorted(root.iterdir()) if root and root.is_dir() else []:
        m = manifest(d) if d.is_dir() else None
        if not m:
            continue
        _stop(m["id"])
        if m["id"] in off:
            found[m["id"]] = {**m, "page": (d / "page.js").is_file()}
            modules.append(Module(m["id"], m.get("label") or m["id"]))
            continue
        try:
            code = _run(d, m)
            new = [t for t in getattr(code, "TYPES", ()) or () if isinstance(t, Type) and t.id not in types]
            if new:  # its own attributes may be of these types: its code again, now that they are known
                types.update({t.id: t for t in new})
                _stop(m["id"])
                code = _run(d, m)
        except Exception:  # noqa: BLE001 - a module's mistake leaves that module out, not the app
            log.exception("module %s left out", m["id"])
            continue
        found[m["id"]] = {**m, "page": (d / "page.js").is_file()}
        mod = getattr(code, "MODULE", None)
        if isinstance(mod, Module):
            modules.append(Module(m["id"], mod.label or m.get("label") or m["id"], mod.attributes))
        elif not getattr(code, "TYPES", None):
            modules.append(Module(m["id"], m.get("label") or m["id"]))
    return modules, found


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """A link that sends the download elsewhere is followed only to another https address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError("the link leads to an address that is not https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str) -> bytes:
    """A module's .zip from a link (https, and https wherever the link leads). ValueError: not an https link;
    OSError: the link did not answer. At most MAX + 1 bytes are read (install refuses one that large)."""
    if not url.lower().startswith("https://"):
        raise ValueError("A module's link starts with https://.")
    opener = urllib.request.build_opener(_HttpsOnly)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": "ComfyShelf"}), timeout=30) as r:
        return r.read(MAX + 1)


def install(data: bytes) -> str:
    """A module from its .zip: checked (a manifest at the top, or in one folder; no path out of it), then put in
    place of one with its id. Its id."""
    if len(data) > MAX:
        raise ValueError("A module is at most 20 MB.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Not a .zip file.") from None
    names = [n for n in z.namelist() if not n.endswith("/")]
    tops = {n.split("/")[0] for n in names}
    prefix = f"{tops.pop()}/" if "manifest.json" not in names and len(tops) == 1 else ""
    try:
        m = json.loads(z.read(prefix + "manifest.json"))
    except (KeyError, ValueError):
        raise ValueError("The .zip has no manifest.json.") from None
    if not isinstance(m, dict) or not ID.match(str(m.get("id", ""))):
        raise ValueError("The manifest needs an id: lowercase letters, digits and _.")
    if m["id"].startswith("core_") or m["id"] == "custom":
        raise ValueError(f"{m['id']} is a built-in module and cannot be replaced.")
    root = folder()
    if root is None:
        raise ValueError("The data folder is missing.")
    tmp = root / f".{m['id']}.new"
    shutil.rmtree(tmp, ignore_errors=True)
    if sum(i.file_size for i in z.infolist()) > MAX_FILES:
        raise ValueError("A module holds at most 100 MB of files.")
    for n in names:
        if not n.startswith(prefix):
            continue
        rel = Path(n[len(prefix):])
        if rel.is_absolute() or ".." in rel.parts:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ValueError(f"The .zip holds a file outside the module: {n}")
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(n))
    (tmp / "manifest.json").write_text(json.dumps({**m}))  # its id as the folder's name (below)
    try:  # its code runs before it takes the place of the version there: a broken one leaves that one working
        _run(tmp, {**m, "id": f"_trial_{m['id']}"}) if (tmp / "server.py").is_file() else None
    except Exception as e:  # noqa: BLE001 - whatever its code raises
        shutil.rmtree(tmp, ignore_errors=True)
        sys.modules.pop(f"comfyshelf_modules._trial_{m['id']}", None)
        raise ValueError(f"The module's code failed: {type(e).__name__}: {e}") from None
    sys.modules.pop(f"comfyshelf_modules._trial_{m['id']}", None)
    target, old = root / m["id"], root / f".{m['id']}.old"
    shutil.rmtree(old, ignore_errors=True)
    if target.exists():
        target.rename(old)
    tmp.rename(target)
    shutil.rmtree(old, ignore_errors=True)
    sys.modules.pop(f"comfyshelf_modules.{m['id']}", None)
    return m["id"]


def remove(id: str) -> bool:
    root = folder()
    if not root or not ID.match(id) or not (root / id).is_dir():
        return False
    shutil.rmtree(root / id)
    _stop(id)
    return True


def page(id: str) -> Path | None:
    root = folder()
    p = root / id / "page.js" if root and ID.match(id) else None
    return p if p and p.is_file() else None
