"""Collections and tags. A prompt has a collection (where its images live on disk: output/images/<collection>/, slashes
for subfolders; "default" when none) and tags (any number, for finding them: the sidebar, All or Any). An image
inherits its prompt's, unless it has its own: an override of the collection, of the tags, or both, each in full
(an image's tags replace its prompt's, not add to them); removing the override, it inherits again.

Both are kept like any attribute people give (app/attributes/storage.py): a prompt's under its hash, an image's own
by its content (sha256), so it survives moves and rescans. A prompt's collection is also its name (the prompt
navigator's "alias:<name>" and "cat:<category>"); the helpers below are the one place that reads and writes it."""
from __future__ import annotations

import json
import re
import time
import sqlite3

from .attributes import storage
from .states import ACTIVE, IMG, JOB, sql_in

DEFAULT = "default"
_BAD = re.compile(r'[\\:*?"<>|\x00-\x1f]')



def prompt_coll(profile: str, h: str) -> str:
    """SQL: a prompt's collection (its name), given SQL for its space and its hash; NULL when it has none."""
    return (f"(SELECT pc.value FROM attribute_values pc WHERE pc.profile = {profile} AND pc.attr = 'collection' AND pc.kind = 'prompt'"
            f" AND pc.target = {h})")


# an image's effective collection and tags, for SQL over the images table
OWN_COLL = ("(SELECT oc.value FROM attribute_values oc WHERE oc.profile = images.profile AND oc.attr = 'collection' AND oc.kind = 'image'"
            " AND oc.target = images.sha256)")
EFF_COLL = f"COALESCE({OWN_COLL}, {prompt_coll('images.profile', 'images.prompt_hash')}, '{DEFAULT}')"
PROMPT_NAME = prompt_coll("p.profile", "p.hash")  # over the prompts table as p
EFF_TAGS = storage.as_json("tags", True)    # a JSON list
OWN_TAGS = storage.own("tags")              # true when the image has tags of its own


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


def named(profile: str = "?") -> str:
    """SQL: the hashes of a space's prompts by their collection; add the condition on value (v.value = ?, ...)."""
    return f"SELECT v.target FROM attribute_values v WHERE v.profile = {profile} AND v.attr = 'collection' AND v.kind = 'prompt'"


def prompt_collection(c: sqlite3.Connection, profile: int, h: str | None) -> str | None:
    """A prompt's collection (its name); None when it has none."""
    if not h:
        return None
    r = c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND target = ?", (profile, h)).fetchone()
    return r[0] if r else None


def prompt_names(c: sqlite3.Connection, profile: int) -> dict[str, str]:
    """Every named prompt of a space: hash -> its collection."""
    return dict(c.execute("SELECT target, value FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value IS NOT NULL",
                          (profile,)).fetchall())


def name_prompts(c: sqlite3.Connection, profile: int, hashes: list[str], name: str | None) -> int:
    """These prompts' collection (None: none); returns how many of them the space knows. The name is cleaned by
    the caller (a collection, or a prompt's name)."""
    known = [h for h in hashes if c.execute("SELECT 1 FROM prompts WHERE profile = ? AND hash = ?", (profile, h)).fetchone()]
    storage.put(c, "collection", profile, "prompt", known, [name] if name else [])
    return len(known)


def _waiting_jobs(c: sqlite3.Connection, profile: int) -> list[tuple[str, dict]]:
    """Jobs waiting to run (or running) that carry a collection of their own: (id, what they carry)."""
    import json
    out = []
    for pid, given in c.execute(f"""SELECT s.prompt_id, s.labels FROM submissions s JOIN queue q ON q.id = s.prompt_id
                                   WHERE q.state IN {sql_in(ACTIVE)} AND s.profile = ? AND s.labels LIKE '%"collection"%'""", (profile,)).fetchall():
        try:
            got = json.loads(given)
        except ValueError:
            continue
        if isinstance(got, dict) and got.get("collection"):
            out.append((pid, got))
    return out


def queued_collections(c: sqlite3.Connection, profile: int) -> set[str]:
    """The collections jobs waiting to run carry of their own."""
    return {got["collection"] for _, got in _waiting_jobs(c, profile)}


def rename_prompts(c: sqlite3.Connection, profile: int, old: str, new: str | None) -> None:
    """Every prompt of a space named old is named new (None: no name), and so is every job waiting to run that
    carries that collection of its own (New task's, the Attributes window's): its images arrive named new."""
    if new:
        c.execute("UPDATE attribute_values SET value = ? WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ?", (new, profile, old))
    else:
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ?", (profile, old))
    import json
    for pid, got in _waiting_jobs(c, profile):
        if got.get("collection") == old:
            if new:
                got["collection"] = new
            else:
                del got["collection"]
            c.execute("UPDATE submissions SET labels = ? WHERE prompt_id = ?", (json.dumps(got) if got else None, pid))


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
            n += name_prompts(c, P, [h], clean_collection(collection))
        if tags is not ...:
            storage.put(c, "tags", P, "prompt", [h], clean_tags(tags))
            n += 1
    return n


def set_images(c: sqlite3.Connection, shas: list[str], collection=..., tags=..., inherit: tuple[str, ...] = (), profile: int | None = None) -> None:
    """These images' own collection and/or tags (... leaves one as it is); inherit: 'collection', 'tags': back to
    the prompt's."""
    P = _space(profile)
    if collection is not ...:
        storage.put(c, "collection", P, "image", shas, [clean_collection(collection) or DEFAULT])
    if "collection" in inherit:
        storage.drop_own(c, "collection", P, shas)
    if tags is not ...:
        storage.put(c, "tags", P, "image", shas, clean_tags(tags))
    if "tags" in inherit:
        storage.drop_own(c, "tags", P, shas)


def given_now(c, path, sig: str | None, profile: int) -> tuple[bool, dict | None]:
    """The collection and tags the canvas's output node gives an arriving file as its job says now: a change made in
    the Attributes window while the job ran is in the job, not in the file, which has what the engine was handed.
    (found, what): found False when no job of this space made the file (one from elsewhere): the file then says."""
    if not sig:
        return False, None
    from . import jobqueue, workflow
    name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
    m = re.match(r"cs-(.+)_\d+_\.", name)
    for row in c.execute(f"""SELECT graph, extra FROM queue WHERE profile = ? AND (state = '{JOB.RUNNING}' OR (state = '{JOB.DONE}' AND finished_at > ?))
                            ORDER BY started_at DESC LIMIT 50""", (profile, time.time() - 3600)):
        try:
            if workflow.signature(json.loads(row["graph"])) != sig:
                continue
            by_node = ((json.loads(row["extra"] or "{}").get("extra_pnginfo") or {}).get("comfyshelf") or {}).get("labels")
        except (ValueError, TypeError, AttributeError):
            continue
        want = by_node.get(m.group(1)) if m and isinstance(by_node, dict) else jobqueue.own_labels(row)
        return True, (want if isinstance(want, dict) and any(want.values()) else None)
    return False, None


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
    return want if isinstance(want, dict) and any(want.values()) else None


def arrived(c: sqlite3.Connection, sha: str, prompt_hash: str | None, sig: str | None, profile: int = 0, want: dict | None = None) -> None:
    """A new image of a job sent with a collection or tags (by its job; the canvas's, given as want). They are its
    prompt's: given to it where it has none, never set over it (the prompt is the one place they live). The image
    keeps as its own only what was done to it (tags such as enhanced-face, with the rest of its tags), and all of
    them when it has no prompt we know."""
    from .attributes.creation import DONE_TO, done_to
    if want is None:
        row = c.execute("SELECT labels FROM submissions WHERE gen_sig = ? AND profile = ? AND labels IS NOT NULL ORDER BY id DESC LIMIT 1", (sig, profile)).fetchone() if sig else None
        if not row:
            return
        want = json.loads(row[0])
    p = c.execute("SELECT 1 FROM prompts WHERE profile = ? AND hash = ?", (profile, prompt_hash)).fetchone() if prompt_hash else None
    coll, tags = want.get("collection"), want.get("tags")
    if p is None:
        set_images(c, [sha], coll if coll is not None else ..., tags if tags is not None else ..., profile=profile)
        return
    plain = [t for t in tags if not str(t).startswith(DONE_TO)] if isinstance(tags, list) else tags
    fill_coll = coll if coll and not prompt_collection(c, profile, prompt_hash) else ...
    fill_tags = plain if plain and not storage.prompt_values(c, "tags", profile, prompt_hash) else ...
    if fill_coll is not ... or fill_tags is not ...:
        set_prompts(c, [prompt_hash], fill_coll, fill_tags, profile=profile)
    if done_to(tags):
        set_images(c, [sha], ..., tags, profile=profile)


def in_use(c: sqlite3.Connection, profile: int, name: str) -> bool:
    """Whether anything in a space is in a collection: an image (in the trash too, or a job's not generated yet) as its
    own, or through its prompt when it has no collection of its own."""
    return c.execute("""SELECT 1 FROM attribute_values v JOIN images i ON i.sha256 = v.target AND i.profile = v.profile
                        WHERE v.profile = ? AND v.attr = 'collection' AND v.kind = 'image' AND v.value = ?
                        UNION ALL
                        SELECT 1 FROM attribute_values v JOIN images i ON i.prompt_hash = v.target AND i.profile = v.profile
                        WHERE v.profile = ? AND v.attr = 'collection' AND v.kind = 'prompt' AND v.value = ?
                        AND NOT EXISTS (SELECT 1 FROM attribute_values o WHERE o.profile = i.profile AND o.attr = 'collection'
                                        AND o.kind = 'image' AND o.target = i.sha256)
                        LIMIT 1""", (profile, name, profile, name)).fetchone() is not None


def forget_prompts(c: sqlite3.Connection, profile: int, hashes) -> int:
    """Prompts of a space with nothing left of them: no image (in the trash or missing too) and no job waiting or
    running (placeholders.py keeps those as rows). Their collection, tags and every other value go, and the prompt
    itself. How many went."""
    from . import placeholders
    placeholders.sync(c)  # a job just queued is a row before this looks
    n = 0
    for h in {x for x in hashes if x}:
        if c.execute("SELECT 1 FROM images WHERE profile = ? AND prompt_hash = ? LIMIT 1", (profile, h)).fetchone():
            continue
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'prompt' AND target = ?", (profile, h))
        n += c.execute("DELETE FROM prompts WHERE profile = ? AND hash = ?", (profile, h)).rowcount
    c.commit()
    return n


def unused(c: sqlite3.Connection, profile: int, names) -> list[str]:
    """Of these collections, those prompts are still filed under that nothing uses any more (in_use), A-Z."""
    out = []
    for n in sorted({x for x in names if x and x != DEFAULT}):
        named = c.execute("SELECT 1 FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ? LIMIT 1",
                          (profile, n)).fetchone()
        if named and not in_use(c, profile, n):
            out.append(n)
    return out


def forget(c: sqlite3.Connection, profile: int, names: list[str]) -> list[str]:
    """Collections nothing uses taken off the prompts filed under them (checked again: one used since stays)."""
    gone = unused(c, profile, names)
    for n in gone:
        rename_prompts(c, profile, n, None)
    c.commit()
    return gone


def collections(c: sqlite3.Connection) -> list[dict]:
    """Every collection, as the images of the request's space have them now (their own, else their prompt's), with counts."""
    from . import users
    P = users.profile_id()
    # counted from the collections' side (each finds its images by index); what has none is in the default one
    listed = storage.listing(c, "collection", True, P)
    named, queued = {r["name"]: r["n"] for r in listed}, {r["name"]: r.get("queued", 0) for r in listed}
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE missing = {IMG.PRESENT} AND profile = ?", (P,)).fetchone()[0]
    rest = total - sum(named.values())
    if rest > 0:
        named[DEFAULT] = named.get(DEFAULT, 0) + rest
    return [{"name": k, "n": n, **({"queued": queued[k]} if queued.get(k) else {})} for k, n in sorted(named.items())]


def overview(c: sqlite3.Connection, limit: int | None = 400) -> dict:
    """Every tag (with how many images have it, and when one was last made) and every collection, as the images have
    them now (their own, else their prompt's)."""
    from . import users
    P = users.profile_id()  # the request's space: another's collections and tags are not shown, not even by name
    return {"tags": storage.listing(c, "tags", True, P, limit), "collections": collections(c)}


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
        moved += _prompts_set(c, users.profile_id(), prompts, collection, tags)
    if images:
        inherit = tuple(x for x in inherit if x in ("collection", "tags"))
        if collection is not ... and not clean_collection(collection):  # its own collection cleared: its prompt's again
            collection, inherit = ..., (*inherit, "collection")
        shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE profile = ? AND id IN ({','.join('?' * len(images))})", [users.profile_id(), *images])]
        set_images(c, shas, collection, tags, inherit)
        if collection is not ... or "collection" in inherit:
            moved += images
    c.commit()
    _move(moved)


def _prompts_set(c: sqlite3.Connection, profile: int, prompts: list[str], collection, tags) -> list[int]:
    """Collection and/or tags of prompts in a space; the images that follow their prompt's collection (to move)."""
    set_prompts(c, prompts, collection, tags, profile=profile)
    if collection is ...:
        return []
    return [r[0] for r in c.execute(f"""SELECT id FROM images WHERE profile = ? AND prompt_hash IN ({','.join('?' * len(prompts))})
                                        AND {OWN_COLL} IS NULL AND missing = {IMG.PRESENT}""", [profile, *prompts])]


def _move(ids: list[int]) -> None:
    if ids:
        from . import context, mover, prefs
        mover.move(prefs.sorted_dir(context.settings), context.settings.move_dirs, 0, log=lambda *_: None, ids=ids)


def apply_prompts(c: sqlite3.Connection, profile: int, prompts: list[str], collection=..., tags=...) -> None:
    """Collection and/or tags of prompts in a space (... leaves one as it is); their images whose collection changes
    move to it now."""
    moved = _prompts_set(c, profile, prompts, collection, tags)
    c.commit()
    _move(moved)
