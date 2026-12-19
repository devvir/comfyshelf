"""What the other install's file lists may hold. The lists come over the network, so each path is checked before
anything is fetched or written: it must name a file inside its folder, as export.path_of requires of the paths it
serves. A list that breaks this was not written by ComfyShelf, and the whole import is refused."""
from __future__ import annotations

import re
from pathlib import Path

from ..export import HIDDEN
from .remote import Unreachable

REFUSED = ("The other ComfyShelf sent a file list with a path outside its folders. "
           "Nothing was imported. Check that the address is the ComfyShelf you meant.")
SHA = re.compile(r"[0-9a-f]{64}")


class BadList(Unreachable):
    """A file list that names a place outside its folder: said on the page as the import's error."""


def bad(rel: object, kind: str = "") -> bool:
    """A path that is not a plain path inside its folder: empty, absolute, with .., an empty or hidden part, a
    backslash or a NUL. The trash's and the artifacts' paths start with their own hidden folder (.trash, .artifacts)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel or "\0" in rel:
        return True
    parts = rel.split("/")
    if kind in HIDDEN and parts[:1] == [HIDDEN[kind]]:  # the trash and the artifacts: the hidden folder each reads
        parts = parts[1:]
    return not parts or any(p in ("", ".", "..") or p.startswith(".") for p in parts)


def check_lists(manifests: dict) -> None:
    """Every entry of every list: a safe path, a sha256 (or None: a big file the other install has not hashed), a
    size, and a safe space for an image (other kinds send none: null).
    """
    for kind, files in manifests.items():
        if not isinstance(files, list):
            raise BadList(REFUSED)
        for f in files:
            sha = f.get("sha256") if isinstance(f, dict) else ""
            if (not isinstance(f, dict) or bad(f.get("path"), kind) or (sha is not None and not SHA.fullmatch(str(sha)))  # a big file not hashed yet: None
                    or not isinstance(f.get("size"), int) or f["size"] < 0
                    or (bad(f.get("space")) if kind in ("images", "trash") else f.get("space") is not None and bad(f["space"]))):
                raise BadList(REFUSED)


def under(root: Path, rel: str) -> Path:
    """root / rel, refused when it would land outside root (a link on the way counts): the check at each write."""
    p, r = (root / rel).resolve(), root.resolve()
    if p == r or r not in p.parents:
        raise BadList(REFUSED)
    return root / rel


COMMIT = re.compile(r"[0-9a-f]{7,40}")
URL = re.compile(r"https://[A-Za-z0-9.-]+(:\d+)?/[A-Za-z0-9._~/-]+")


def check_packs(packs: object) -> None:
    """Their node packs: each an https address of a repository and a commit, nothing else (they are built into the
    engine when the Manager's Apply runs, so they are shown there first)."""
    if not isinstance(packs, list) or any(not isinstance(p, dict) or not URL.fullmatch(str(p.get("url", "")))
                                          or not COMMIT.fullmatch(str(p.get("commit", ""))) for p in packs):
        raise BadList("The other ComfyShelf sent a node pack list that is not one ComfyShelf writes. Nothing was imported.")
