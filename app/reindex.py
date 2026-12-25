"""Re-parse every indexed image from the graph stored in the database (no file reading).

Used when the parser or the prompt hash changes. What people gave a prompt follows its images: a new hash
inherits the collection (its name), tags and any other attribute set on the old hash its images had."""
from __future__ import annotations

import json
from typing import Callable

from . import comfymeta, db, workflow

SIG_VERSION = "3"  # 2: node numbers and how a number is written no longer count; 3: nor any node's file name prefix
PARSE_VERSION = "4"  # 2: any sampler layout, model family, zeroed-out negatives; 3: all template families; 4: a prompt chosen by a switch


def resign(c) -> None:
    """Every generation signature worked out again from its graph: the images' (queued ones too), and the jobs' as
    their submissions recorded them (while the job's graph is still in the queue)."""
    for r in _in_parts(c, "SELECT id, graph_json FROM images WHERE graph_json IS NOT NULL AND id > ? ORDER BY id LIMIT ?"):
        c.execute("UPDATE images SET gen_sig=? WHERE id=?", (workflow.signature(json.loads(r["graph_json"])), r["id"]))
    # (an Inspect job's is its graph and the options its results are read with: inspection/jobs.py, not worked out here)
    for r in _in_parts(c, "SELECT s.id, q.graph FROM submissions s JOIN queue q ON q.id = s.prompt_id WHERE s.kind != 'inspect' AND s.id > ? ORDER BY s.id LIMIT ?"):
        c.execute("UPDATE submissions SET gen_sig=? WHERE id=?", (workflow.signature(json.loads(r["graph"])), r["id"]))


PART = 500  # rows read at once: every image's workflow together was gigabytes for a large gallery, kept by the server for good


def _in_parts(c, sql: str):
    """A query's rows, a part at a time. sql: ordered by its first column (an id), which it takes the last seen of,
    then how many rows."""
    last = 0
    while True:
        rows = c.execute(sql, (last, PART)).fetchall()
        if not rows:
            return
        yield from rows
        last = rows[-1][0]


def reparse_all(log: Callable[[str], None] = print) -> dict:
    c = db.connect()
    given = {(r[0], r[1]) for r in c.execute("SELECT DISTINCT profile, target FROM attribute_values WHERE kind = 'prompt'")}
    carried: dict[tuple[int, str], str] = {}  # (space, new hash) -> old hash: a prompt whose hash changed keeps what it was given
    stats = dict(images=0, reparsed=0, errors=0, hash_changed=0)
    for r in _in_parts(c, "SELECT id, profile, prompt_hash, graph_json FROM images WHERE graph_json IS NOT NULL AND id > ? ORDER BY id LIMIT ?"):
        stats["images"] += 1
        graph = json.loads(r["graph_json"])
        c.execute("UPDATE images SET gen_sig=? WHERE id=?", (workflow.signature(graph), r["id"]))
        try:
            meta = comfymeta.parse_graph(graph)
            err = None
        except Exception as e:
            meta, err = None, str(e)
            stats["errors"] += 1
        vals = db.meta_values(meta)
        vals["parse_error"] = err
        c.execute(f"UPDATE images SET {', '.join(k + '=?' for k in vals)} WHERE id=?", (*vals.values(), r["id"]))
        db.remember_prompt(c, meta, r["profile"])
        stats["reparsed"] += 1
        new = meta["prompt_hash"] if meta else None
        if new and new != r["prompt_hash"]:
            stats["hash_changed"] += 1
            if (r["profile"], r["prompt_hash"]) in given:
                carried.setdefault((r["profile"], new), r["prompt_hash"])
    for (P, h), old in carried.items():  # each attribute the new hash has none of yet
        c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                     SELECT o.profile, o.attr, 'prompt', ?, o.value, o.at FROM attribute_values o
                     WHERE o.profile = ? AND o.kind = 'prompt' AND o.target = ? AND NOT EXISTS
                       (SELECT 1 FROM attribute_values n WHERE n.profile = o.profile AND n.attr = o.attr AND n.kind = 'prompt' AND n.target = ?)
                     ORDER BY o.rowid""", (h, P, old, h))
    # prompts no image of their space refers to any more, and what was given to them
    c.execute("""DELETE FROM prompts WHERE NOT EXISTS
                 (SELECT 1 FROM images i WHERE i.profile = prompts.profile AND i.prompt_hash = prompts.hash)""")
    c.execute("""DELETE FROM attribute_values WHERE kind = 'prompt' AND NOT EXISTS
                 (SELECT 1 FROM prompts p WHERE p.profile = attribute_values.profile AND p.hash = attribute_values.target)""")
    resign(c)  # the submissions' too
    db.set_setting(c, "hash_version", comfymeta.HASH_VERSION)
    db.set_setting(c, "sig_version", SIG_VERSION)
    db.set_setting(c, "parse_version", PARSE_VERSION)
    c.commit()
    log("reparse done: " + ", ".join(f"{k}={v}" for k, v in stats.items()) + f", prompts carried={len(carried)}")
    return stats


def migrate(log: Callable[[str], None] = print) -> None:
    """Bring an existing database up to the current hash version."""
    c = db.connect()
    has_images = c.execute("SELECT 1 FROM images LIMIT 1").fetchone() is not None
    current = db.get_setting(c, "hash_version")
    if not has_images:
        db.set_setting(c, "hash_version", comfymeta.HASH_VERSION)
        db.set_setting(c, "sig_version", SIG_VERSION)
        db.set_setting(c, "parse_version", PARSE_VERSION)
        c.commit()
        return
    if current != str(comfymeta.HASH_VERSION):
        log(f"prompt hash version {current or 1} -> {comfymeta.HASH_VERSION}: re-parsing stored graphs")
        reparse_all(log)
    elif db.get_setting(c, "parse_version") != PARSE_VERSION:
        log("parser updated: re-parsing stored graphs")
        reparse_all(log)
    elif db.get_setting(c, "sig_version") != SIG_VERSION:
        log("computing generation signatures from stored graphs")
        resign(c)
        db.set_setting(c, "sig_version", SIG_VERSION)
        c.commit()


def relocate(root, log: Callable[[str], None] = print) -> int:
    """The images folder moved (e.g. IMAGES_DIR -> COMFYUI_DIR/output): point the stored paths at it
    when the files are there, instead of hashing everything again as "moved"."""
    from pathlib import Path
    c = db.connect()
    new = str(root).rstrip("/")
    old = db.get_setting(c, "scan_root")
    n = 0
    if old and old != new and Path(new).is_dir():
        rows = c.execute("SELECT id, path FROM images WHERE path LIKE ?", (old + "/%",)).fetchall()
        sample = rows[:20]
        if sample and all(Path(new + r["path"][len(old):]).exists() for r in sample):
            for r in rows:
                c.execute("UPDATE images SET path=? WHERE id=?", (new + r["path"][len(old):], r["id"]))
            n = len(rows)
            log(f"images folder moved: {old} -> {new}, {n} paths updated")
    db.set_setting(c, "scan_root", new)
    c.commit()
    return n
