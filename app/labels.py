"""Collections and tags. A prompt has a collection (where its images live on disk: output/images/<collection>/, slashes
for subfolders; "default" when none) and tags (any number, for finding them: the sidebar, All or Any). An image
inherits its prompt's, unless it has its own: an override of the collection, of the tags, or both, each in full
(an image's tags replace its prompt's, not add to them); removing the override, it inherits again.

The prompt's collection is the alias column of older versions (aliases became collections); tags are a JSON list.
Image overrides are kept by content (image_labels, by sha256), like stars: they survive moves and rescans."""
from __future__ import annotations

import json
import re
import sqlite3
import time

DEFAULT = "default"
_BAD = re.compile(r'[\\:*?"<>|\x00-\x1f]')

# an image's effective collection and tags, for SQL over the images table
OWN_COLL = "(SELECT l.collection FROM image_labels l WHERE l.profile = images.profile AND l.sha256 = images.sha256)"
OWN_TAGS = "(SELECT l.tags FROM image_labels l WHERE l.profile = images.profile AND l.sha256 = images.sha256)"
EFF_COLL = f"COALESCE({OWN_COLL}, (SELECT p.alias FROM prompts p WHERE p.profile = images.profile AND p.hash = images.prompt_hash), '{DEFAULT}')"
EFF_TAGS = f"COALESCE({OWN_TAGS}, (SELECT p.tags FROM prompts p WHERE p.profile = images.profile AND p.hash = images.prompt_hash), '[]')"


def clean_collection(s: str | None) -> str | None:
    """'Outdoors / old town/' -> 'Outdoors/old town': folder names, each safe; nothing (or 'default') -> None."""
    parts = [_BAD.sub("_", p).strip().lstrip(".")[:80] for p in (s or "").replace("\\", "/").split("/")]
    out = "/".join(p for p in parts if p)
    return out if out and out != DEFAULT else None


def clean_tags(tags) -> list[str]:
    """Each once (whatever its case), trimmed, in the order given; commas split."""
    items = [part for x in (tags if isinstance(tags, list) else [tags or ""]) for part in str(x).split(",")]
    out, seen = [], set()
    for t in (str(x).strip()[:60] for x in items):
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def from_alias(alias: str | None) -> list[str]:
    """An older alias's tags: its parts ('outdoors/park' -> outdoors, park)."""
    return clean_tags((alias or "").split("/"))


def _space(profile: int | None) -> int:
    from . import users
    return users.profile_id() if profile is None else profile


def set_prompts(c: sqlite3.Connection, hashes: list[str], collection=..., tags=..., profile: int | None = None) -> int:
    """Collection and/or tags of these prompts in a space (the request's when not given; ... leaves one as it is)."""
    n, P = 0, _space(profile)
    from . import db
    db.know_prompts(c, P, hashes)
    for h in hashes:
        if collection is not ...:
            n += c.execute("UPDATE prompts SET alias = ? WHERE profile = ? AND hash = ?", (clean_collection(collection), P, h)).rowcount
        if tags is not ...:
            n += c.execute("UPDATE prompts SET tags = ? WHERE profile = ? AND hash = ?", (json.dumps(clean_tags(tags)), P, h)).rowcount
    return n


def set_images(c: sqlite3.Connection, shas: list[str], collection=..., tags=..., inherit: tuple[str, ...] = (), profile: int | None = None) -> None:
    """These images' own collection and/or tags (... leaves one as it is); inherit: 'collection', 'tags': back to
    the prompt's."""
    P = _space(profile)
    for s in shas:
        c.execute("INSERT OR IGNORE INTO image_labels (profile, sha256, at) VALUES (?, ?, ?)", (P, s, time.time()))
        if collection is not ...:
            c.execute("UPDATE image_labels SET collection = ? WHERE profile = ? AND sha256 = ?", (clean_collection(collection) or DEFAULT, P, s))
        if tags is not ...:
            c.execute("UPDATE image_labels SET tags = ? WHERE profile = ? AND sha256 = ?", (json.dumps(clean_tags(tags)), P, s))
        for f in inherit:
            c.execute(f"UPDATE image_labels SET {'collection' if f == 'collection' else 'tags'} = NULL WHERE profile = ? AND sha256 = ?", (P, s))
    c.execute("DELETE FROM image_labels WHERE collection IS NULL AND tags IS NULL")


def queued(c: sqlite3.Connection, graph: dict, want: dict | None, profile: int) -> None:
    """A job queued with a collection or tags (the canvas's output node): its prompt gets them now when it has none
    yet, so the queue names the job at once. A prompt that has its own keeps them: the job's go to its images, as
    they arrive (arrived), and the queue shows the job's own (jobqueue.own_labels)."""
    from . import comfymeta, db
    if not want or not (want.get("collection") or want.get("tags")):
        return
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - not a workflow we understand: its images get them on arrival
        return
    h = meta.get("prompt_hash")
    if not h:
        return
    db.remember_prompt(c, meta, profile)
    p = c.execute("SELECT alias, tags FROM prompts WHERE profile = ? AND hash = ?", (profile, h)).fetchone()
    if p is not None and not p[0] and not json.loads(p[1] or "[]"):
        set_prompts(c, [h], want["collection"] if want.get("collection") is not None else ..., want["tags"] if want.get("tags") is not None else ..., profile=profile)
    c.commit()


def sent_with(path) -> dict | None:
    """The collection and tags an image file was made to have: those of the canvas's output node that saved it
    (jobqueue.add puts them in the file; its name says which node). None when it carries none."""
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
    return want if isinstance(want, dict) and (want.get("collection") or want.get("tags")) else None


def arrived(c: sqlite3.Connection, sha: str, prompt_hash: str | None, sig: str | None, profile: int = 0, want: dict | None = None) -> None:
    """A new image of a job sent with a collection or tags (the New task's, by its job; the canvas's, given as
    want): its prompt gets them when it has none yet; else the image keeps them as its own, where they differ."""
    if want is None:
        row = c.execute("SELECT labels FROM submissions WHERE gen_sig = ? AND labels IS NOT NULL ORDER BY id DESC LIMIT 1", (sig,)).fetchone() if sig else None
        if not row:
            return
        want = json.loads(row[0])
    p = c.execute("SELECT alias, tags FROM prompts WHERE profile = ? AND hash = ?", (profile, prompt_hash)).fetchone() if prompt_hash else None
    coll, tags = want.get("collection"), want.get("tags")
    if p is not None and not p[0] and not json.loads(p[1] or "[]"):
        set_prompts(c, [prompt_hash], coll if coll is not None else ..., tags if tags is not None else ..., profile=profile)
        return
    have_coll, have_tags = (p[0] if p else None) or DEFAULT, json.loads((p[1] if p else None) or "[]")
    set_images(c, [sha], coll if coll is not None and (clean_collection(coll) or DEFAULT) != have_coll else ...,
               tags if tags is not None and [t.lower() for t in clean_tags(tags)] != [t.lower() for t in have_tags] else ..., profile=profile)


def overview(c: sqlite3.Connection, limit: int | None = 400) -> dict:
    """Every tag (with how many images have it, and when one was last made) and every collection, as the images have
    them now (their own, else their prompt's)."""
    from . import users
    P = users.profile_id()  # the request's space: another's collections and tags are not shown, not even by name
    tags = c.execute(f"""SELECT j.value AS name, COUNT(*) AS n, MAX(images.made_at) AS last FROM images, json_each({EFF_TAGS}) j
                         WHERE images.missing = 0 AND images.profile = ? GROUP BY lower(j.value) ORDER BY last DESC LIMIT ?""", (P, -1 if limit is None else limit)).fetchall()
    colls = c.execute(f"""SELECT {EFF_COLL} AS name, COUNT(*) AS n FROM images WHERE missing = 0 AND profile = ? GROUP BY name ORDER BY name""", (P,)).fetchall()
    return {"tags": [dict(r) for r in tags], "collections": [dict(r) for r in colls]}


def apply(c: sqlite3.Connection, prompts: list[str], images: list[int], jobs: list[str], collection=..., tags=..., inherit=()) -> None:
    """Collection and/or tags (... leaves one as it is) of prompts, of queued jobs' prompts (recorded now if not seen
    yet), or of images (their own, over their prompt's; inherit: "collection", "tags" back to the prompt's). Images
    whose collection changes are moved to it now."""
    from . import users
    if jobs:
        from . import queue
        prompts = sorted({*prompts, *queue.prompts_of(c, jobs)})
    moved: list[int] = []
    if prompts:
        set_prompts(c, prompts, collection, tags)
        if collection is not ...:
            moved += [r[0] for r in c.execute(f"""SELECT id FROM images WHERE profile = ? AND prompt_hash IN ({','.join('?' * len(prompts))})
                                                 AND {OWN_COLL} IS NULL""", [users.profile_id(), *prompts])]
    if images:
        inherit = tuple(x for x in inherit if x in ("collection", "tags"))
        if collection is not ... and not clean_collection(collection):  # its own collection cleared: its prompt's again
            collection, inherit = ..., (*inherit, "collection")
        shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE profile = ? AND id IN ({','.join('?' * len(images))})", [users.profile_id(), *images])]
        set_images(c, shas, collection, tags, inherit)
        if collection is not ... or "collection" in inherit:
            moved += images
    c.commit()
    if moved:
        from . import context, mover, prefs
        mover.move(prefs.sorted_dir(context.settings), context.settings.move_dirs, 0, log=lambda *_: None, ids=moved)
