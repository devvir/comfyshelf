"""A new image: a file the library has not seen, by its content. Its metadata is read from the file, its thumbnail
made, and it gets its row: its job's queued row when a job of this space made it (placeholders.py: the row becomes
the image, with what the job gave it), else a new one, filed by what the file says it was made to have. Then the
values modules work out for it. The scanner finds the files (scanner.py); this is what a new one becomes."""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

from . import comfymeta, db, events, placeholders, thumbs, workflow
from .attributes import creation
from .states import IMG


def parse_file(path: Path) -> tuple[dict | None, str | None, int | None, int | None, str | None, str | None]:
    """(meta, graph_json, width, height, error, generation signature)."""
    try:
        graph, _workflow, w, h = comfymeta.read_png(path)
    except Exception as e:  # unreadable or not really a PNG
        return None, None, None, None, f"unreadable: {e}", None
    if graph is None:
        return None, None, w, h, "no ComfyUI metadata", None
    sig = workflow.signature(graph)
    try:
        return comfymeta.parse_graph(graph), json.dumps(graph), w, h, None, sig
    except comfymeta.ParseError as e:
        return None, json.dumps(graph), w, h, str(e), sig
    except Exception as e:  # odd graphs should never stop a scan
        return None, json.dumps(graph), w, h, f"parser error: {e!r}", sig


def sent_with(path) -> dict | None:
    """The collection and tags an image file was made to have: those of the canvas's output node that saved it
    (the job is handed to the engine with them: creation.in_file; the file's name says which node). None when it carries none."""
    from PIL import Image
    name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
    m = re.match(r"cs-(.+)_\d+_\.", name)
    try:
        with Image.open(path) as im:
            got = json.loads(im.info.get("comfyshelf") or "null")
    except (OSError, ValueError, TypeError):
        return None
    by_node = (got or {}).get("labels") if isinstance(got, dict) else None
    want = by_node.get(m.group(1)) if m and isinstance(by_node, dict) else None
    return want if isinstance(want, dict) and any(want.values()) else None


def new_image(c: sqlite3.Connection, path: Path, sha: str, st, profile: int, thumb_dir: Path | None, told: events.Batch) -> tuple[int, str | None]:
    """The image's row for a new file (st: its os.stat). (its id, what could not be read of it, if anything).
    image.arrived is added to told, said by the caller once this is committed."""
    # the slow part (reading the file, its thumbnail) first, with nothing written yet: the database is locked only
    # for the few rows below, so the queue, ratings and labels never wait on a scan
    meta, graph_json, w, h, err, sig = parse_file(path)
    if thumb_dir:
        try:
            thumbs.make(thumb_dir, path, sha)
        except Exception:  # noqa: BLE001 - a broken file: the page shows what it can
            pass
    now = time.time()
    vals = db.meta_values(meta)
    vals.update(sha256=sha, size=st.st_size, mtime_ns=st.st_mtime_ns, path=str(path), missing=IMG.PRESENT, width=w, height=h,
                made_at=st.st_mtime, first_seen=now, last_seen=now, parse_error=err, graph_json=graph_json, gen_sig=sig, profile=profile)
    iid = placeholders.arrived(c, sig, profile, vals)  # its job's queued row, which becomes it, values and all
    ours = iid is not None
    if not ours:
        iid = c.execute(f"INSERT INTO images({','.join(vals)}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values())).lastrowid
    told.add("image.arrived", profile, id=iid, sha=sha, prompt_hash=vals.get("prompt_hash"), gen_sig=sig)
    db.remember_prompt(c, meta, profile)
    if not ours:  # no job here made it: the file says what it was made to have
        creation.arrived(c, sha, vals.get("prompt_hash"), profile, sent_with(path))
    creation.computed(c, sha, vals.get("prompt_hash"), profile, {**vals, "meta": meta})
    return iid, err
