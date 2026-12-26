"""Extensions root installs (Settings > Extensions): a .zip, uploaded or fetched from a link root gives, holding an
extension's folder. It is unpacked in the data folder's modules/, in place of one with its id. Its code runs with the
app's own rights, like a ComfyUI custom node pack's."""
from __future__ import annotations

import io
import json
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import ID, SHIPPED, folder, forget, run

OURS = {"engine", "api", "web", "builder", "hadm", "tailscale", "net", "door", "side", "agent", "shelf", "comfyui"}  # its containers are named after it (shelf: RESERVED)
MAX = 20 << 20  # an extension's .zip, at most
MAX_FILES = 100 << 20  # what it holds, unpacked


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """A link that sends the download elsewhere is followed only to another https address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError("the link leads to an address that is not https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str) -> bytes:
    """An extension's .zip from a link (https, and https wherever the link leads). ValueError: not an https link;
    OSError: the link did not answer. At most MAX + 1 bytes are read (install refuses one that large)."""
    if not url.lower().startswith("https://"):
        raise ValueError("An extension's link starts with https://.")
    opener = urllib.request.build_opener(_HttpsOnly)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": "ComfyShelf"}), timeout=30) as r:
        return r.read(MAX + 1)


def install(data: bytes) -> str:
    """An extension from its .zip: checked (a manifest at the top, or in one folder; no path out of it), then put in
    place of one with its id. Its id."""
    if len(data) > MAX:
        raise ValueError("An extension is at most 20 MB.")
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
    if m["id"] in OURS:
        raise ValueError(f"{m['id']} is the name of a part of ComfyShelf. The extension needs another id.")
    if (SHIPPED / m["id"]).is_dir():
        raise ValueError(f"{m.get('label') or m['id']} comes with ComfyShelf and cannot be replaced.")
    root = folder()
    if root is None:
        raise ValueError("The data folder is missing.")
    tmp = root / f".{m['id']}.new"
    shutil.rmtree(tmp, ignore_errors=True)
    if sum(i.file_size for i in z.infolist()) > MAX_FILES:
        raise ValueError("An extension holds at most 100 MB of files.")
    for n in names:
        if not n.startswith(prefix):
            continue
        rel = Path(n[len(prefix):])
        if rel.is_absolute() or ".." in rel.parts:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ValueError(f"The .zip holds a file outside the extension: {n}")
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(n))
    (tmp / "manifest.json").write_text(json.dumps({**m}))  # its id as the folder's name (below)
    trial = f"trial_{m['id']}"
    try:  # its code runs before it takes the place of the version there: a broken one leaves that one working
        run(tmp, trial)
    except Exception as e:  # noqa: BLE001 - whatever its code raises
        shutil.rmtree(tmp, ignore_errors=True)
        raise ValueError(f"The extension's code failed: {type(e).__name__}: {e}") from None
    finally:
        forget(trial)
    target, old = root / m["id"], root / f".{m['id']}.old"
    shutil.rmtree(old, ignore_errors=True)
    if target.exists():
        target.rename(old)
    tmp.rename(target)
    shutil.rmtree(old, ignore_errors=True)
    return m["id"]


def remove(id: str) -> bool:
    """Its files, gone. What it kept in the database stays."""
    root = folder()
    if not root or not ID.match(id) or not (root / id).is_dir():
        return False
    shutil.rmtree(root / id)
    return True
