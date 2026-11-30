"""Re-parse every indexed image from the graph stored in the database (no file reading).

Used when the parser or the prompt hash changes. Prompt aliases follow their images: a new
hash inherits the alias of the old hash its images had."""
from __future__ import annotations

import json
from typing import Callable

from . import comfymeta, db, workflow

SIG_VERSION = "1"
PARSE_VERSION = "2"  # 2: any sampler layout (SamplerCustomAdvanced...), model family, zeroed-out negatives


def reparse_all(log: Callable[[str], None] = print) -> dict:
    c = db.connect()
    old_alias = db.prompt_aliases(c)
    carried: dict[str, str] = {}
    stats = dict(images=0, reparsed=0, errors=0, hash_changed=0)
    rows = c.execute("SELECT id, prompt_hash, graph_json FROM images WHERE graph_json IS NOT NULL").fetchall()
    for r in rows:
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
        db.remember_prompt(c, meta)
        stats["reparsed"] += 1
        new = meta["prompt_hash"] if meta else None
        if new and new != r["prompt_hash"]:
            stats["hash_changed"] += 1
            if r["prompt_hash"] in old_alias and new not in old_alias:
                carried.setdefault(new, old_alias[r["prompt_hash"]])
    for h, alias in carried.items():
        c.execute("UPDATE prompts SET alias=? WHERE hash=? AND (alias IS NULL OR alias='')", (alias, h))
    # prompts no image refers to any more
    c.execute("DELETE FROM prompts WHERE hash NOT IN (SELECT DISTINCT prompt_hash FROM images WHERE prompt_hash IS NOT NULL)")
    db.set_setting(c, "hash_version", comfymeta.HASH_VERSION)
    db.set_setting(c, "sig_version", SIG_VERSION)
    db.set_setting(c, "parse_version", PARSE_VERSION)
    c.commit()
    log("reparse done: " + ", ".join(f"{k}={v}" for k, v in stats.items()) + f", aliases carried={len(carried)}")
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
        for r in c.execute("SELECT id, graph_json FROM images WHERE graph_json IS NOT NULL").fetchall():
            c.execute("UPDATE images SET gen_sig=? WHERE id=?", (workflow.signature(json.loads(r["graph_json"])), r["id"]))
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
