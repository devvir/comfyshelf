"""The import's first stage (notes/design/import.md): the other install's database and file lists come over, and what
an import would bring is counted against this install, with the questions that apply. Nothing here changes."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .. import db, export
from . import match

# what can be imported, in the order the page lists it, and whether it is ticked at first
KINDS = {"images": True, "artifacts": True, "details": True, "rewrites": True, "inspections": True, "users": True, "models": True,
         "workflows": True, "uploads": True, "packs": True, "times": True, "queue": False, "trash": False}
FILE_KINDS = ("images", "trash", "artifacts", "models", "uploads", "workflows", "templates")


def open_source(p: Path) -> sqlite3.Connection:
    """The other install's database, brought up to this version's tables (its migrations run on the copy). A newer
    one is read as it is: the import reads the columns both have (migrations, CHANGES_IMPORT)."""
    c = sqlite3.connect(p, check_same_thread=False)
    c.row_factory = sqlite3.Row
    from .. import migrations
    if c.execute("PRAGMA user_version").fetchone()[0] <= len(migrations.steps()):
        db.migrate(c, backup=False)
    return c


def compare_files(theirs: list[dict], ours: list[dict]) -> dict[str, list[dict]]:
    """Files matched by path: new ones, the same ones, and ones whose content differs (a question)."""
    mine = {f["path"]: f for f in ours}
    out: dict[str, list[dict]] = {"new": [], "same": [], "differ": []}
    for f in theirs:
        o = mine.get(f["path"])
        if o is None:
            out["new"].append(f)
        elif o["size"] == f["size"] and (not o.get("sha256") or not f.get("sha256") or o["sha256"] == f["sha256"]):
            out["same"].append(f)
        else:
            out["differ"].append(f)
    return out


def compare_images(theirs: list[dict]) -> dict[str, list[dict]]:
    """Images matched by content: one already here, in any space, is not fetched again (the merge copies it)."""
    have = {r[0] for r in db.connect().execute("SELECT DISTINCT sha256 FROM images WHERE missing = 0")}
    return {"new": [f for f in theirs if f["sha256"] not in have], "same": [f for f in theirs if f["sha256"] in have], "differ": []}


def _count(src: sqlite3.Connection, sql: str) -> int:
    return src.execute(sql).fetchone()[0]


def plan(summary: dict, src: sqlite3.Connection, manifests: dict[str, list[dict]]) -> dict:
    """What each kind would bring (counts and sizes), the questions with their suggested answers, and the files the
    fetch would download."""
    files = {k: compare_images(manifests.get(k, [])) if k in ("images", "trash") else compare_files(manifests.get(k, []), export.files(k))
             for k in FILE_KINDS}
    fetch = {k: files[k]["new"] + [f | {"differs": True} for f in files[k]["differ"]] for k in FILE_KINDS}
    size = lambda fs: sum(f["size"] for f in fs)  # noqa: E731
    their_users = [dict(r) for r in src.execute("SELECT id, name, role FROM users WHERE role = 'user' ORDER BY id")]
    mapped = match.users(src)
    kinds = {
        "images": {"n": len(manifests.get("images", [])), "fetch": len(fetch["images"]), "bytes": size(fetch["images"])},
        "details": {"n": _count(src, "SELECT (SELECT COUNT(*) FROM attribute_values) + (SELECT COUNT(*) FROM aliases) + (SELECT COUNT(*) FROM notes)")},
        "inspections": {"n": _count(src, "SELECT (SELECT COUNT(*) FROM inspections) + (SELECT COUNT(*) FROM scores)")},
        "users": {"n": len(their_users), "new": sum(1 for u in their_users if mapped.get(u["id"]) is None)},
        "workflows": {"n": len(manifests.get("workflows", [])) + len(manifests.get("templates", [])),
                      "fetch": len(fetch["workflows"]) + len(fetch["templates"]), "bytes": size(fetch["workflows"]) + size(fetch["templates"])},
        "packs": {"n": len(summary.get("packs", []))},
        "times": {"n": _count(src, "SELECT COUNT(*) FROM durations")},
        "rewrites": {"n": _count(src, "SELECT COUNT(*) FROM prompt_rewrites WHERE state = 'done'")},
        "queue": {"n": summary.get("queued", 0)},
        "trash": {"n": len(manifests.get("trash", [])), "fetch": len(fetch["trash"]), "bytes": size(fetch["trash"])},
    }
    for k in ("artifacts", "models", "uploads"):
        kinds[k] = {"n": len(manifests.get(k, [])), "fetch": len(fetch[k]), "bytes": size(fetch[k])}
    return {"kinds": {k: kinds[k] for k in KINDS}, "choices": {k: on and kinds[k]["n"] > 0 for k, on in KINDS.items()},
            "questions": questions(src, summary, files, their_users, mapped), "fetch": fetch}


def questions(src, summary, files, their_users, mapped) -> list[dict]:
    """The questions that apply (notes/design/import.md, section 4), each with its suggested answer chosen."""
    out = []
    both = [u["name"] for u in their_users if mapped.get(u["id"]) is not None]
    if both:
        out.append({"id": "users", "about": "users", "items": both, "answers": ["same", "different"], "answer": "same"})
    n = len(match.differing_values(src)) + len(match.differing_names(src))
    if n:
        out.append({"id": "details", "about": "details", "n": n, "answers": ["ours", "theirs"], "answer": "ours"})
    if ids := match.differing_attributes(src):
        out.append({"id": "attributes", "about": "details", "items": ids, "answers": ["ours", "theirs"], "answer": "ours"})
    if files["models"]["differ"]:
        out.append({"id": "models", "about": "models", "items": [f["path"] for f in files["models"]["differ"]], "answers": ["both", "skip"], "answer": "both"})
    for kind, about in (("workflows", "workflows"), ("templates", "workflows"), ("uploads", "uploads")):
        if files[kind]["differ"]:
            out.append({"id": kind, "about": about, "items": [f["path"] for f in files[kind]["differ"]], "answers": ["both", "skip"], "answer": "both"})
    if packs := differing_packs(summary.get("packs", [])):
        out.append({"id": "packs", "about": "packs", "items": packs, "answers": ["ours", "theirs"], "answer": "ours"})
    return out


def differing_packs(theirs: list[dict]) -> list[str]:
    """Node packs on both lists at different commits (question 6): their repositories."""
    from ..manager import _norm, read_packs
    try:
        mine = {_norm(p.url): p.commit for p in read_packs()[1]}
    except OSError:
        mine = {}
    return [p["url"] for p in theirs if _norm(p["url"]) in mine and mine[_norm(p["url"])] != p["commit"]]
