"""Modules root installs (Settings > Image attributes > Install): a folder in the data folder's modules/, each
with a manifest.json ({"id", "label", "version"}), and code the app runs, like a ComfyUI custom node pack:

- server.py  defines MODULE (a Module of attributes, with their hooks) and may define TYPES (new types)
- page.js    an ES module whose `ui` is a TypeUI or a ModuleUI, or `uis` a list of them (docs/modules.md)

A module is installed from a .zip (uploaded, or fetched from a link root gives); it replaces one with its id."""
from __future__ import annotations

import importlib.util
import io
import json
import logging
import re
import shutil
import sys
import zipfile
from pathlib import Path

from . import Module, Type

log = logging.getLogger("comfyshelf.attributes")
ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
MAX = 20 << 20  # a module's .zip, at most


def folder() -> Path | None:
    from .. import context
    return context.settings.data_dir / "modules" if getattr(context, "settings", None) else None


def manifest(d: Path) -> dict | None:
    try:
        m = json.loads((d / "manifest.json").read_text())
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and ID.match(str(m.get("id", ""))) and m["id"] == d.name else None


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


def load() -> tuple[list[Module], list[Type], dict[str, dict]]:
    """Every installed module's MODULE and TYPES, and its manifest (a module whose code fails is left out, logged)."""
    root = folder()
    modules, types, found = [], [], {}
    for d in sorted(root.iterdir()) if root and root.is_dir() else []:
        m = manifest(d) if d.is_dir() else None
        if not m:
            continue
        try:
            code = _run(d, m)
        except Exception:  # noqa: BLE001 - a module's mistake leaves that module out, not the app
            log.exception("module %s left out", m["id"])
            continue
        found[m["id"]] = {**m, "page": (d / "page.js").is_file()}
        types += list(getattr(code, "TYPES", ()) or ())
        mod = getattr(code, "MODULE", None)
        if isinstance(mod, Module):
            modules.append(Module(m["id"], mod.label or m.get("label") or m["id"], mod.attributes))
        elif not getattr(code, "TYPES", None):
            modules.append(Module(m["id"], m.get("label") or m["id"]))
    return modules, types, found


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
        raise ValueError(f"{m['id']} is the app's own.")
    root = folder()
    if root is None:
        raise ValueError("No data folder.")
    tmp = root / f".{m['id']}.new"
    shutil.rmtree(tmp, ignore_errors=True)
    for n in names:
        if not n.startswith(prefix):
            continue
        rel = Path(n[len(prefix):])
        if rel.is_absolute() or ".." in rel.parts:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ValueError(f"A path out of the module: {n}")
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(n))
    target = root / m["id"]
    shutil.rmtree(target, ignore_errors=True)
    tmp.rename(target)
    sys.modules.pop(f"comfyshelf_modules.{m['id']}", None)
    return m["id"]


def remove(id: str) -> bool:
    root = folder()
    if not root or not ID.match(id) or not (root / id).is_dir():
        return False
    shutil.rmtree(root / id)
    sys.modules.pop(f"comfyshelf_modules.{id}", None)
    return True


def page(id: str) -> Path | None:
    root = folder()
    p = root / id / "page.js" if root and ID.match(id) else None
    return p if p and p.is_file() else None
