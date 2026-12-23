"""Collections and tags. A prompt has a collection (where its images live on disk: output/images/<collection>/, slashes
for subfolders; "default" when none) and tags (any number, for finding them: the sidebar, All or Any). An image
inherits its prompt's, unless it has its own: an override of the collection, of the tags, or both, each in full
(an image's tags replace its prompt's, not add to them); removing the override, it inherits again.

Both are kept like any attribute people give (app/attributes/storage.py): a prompt's under its hash, an image's own
by its content (sha256), so it survives moves and rescans. A prompt's collection is also its name (the prompt
navigator's "alias:<name>" and "cat:<category>"); the helpers below are the one place that reads and writes it."""
from __future__ import annotations

import re
import sqlite3
import time

from .attributes import storage
from .states import IMG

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


def live_prompt_names(c: sqlite3.Connection, profile: int) -> list[str]:
    """The collections of a space's prompts that still have an image, or a job that will make one (or were named in
    the last hour: its jobs may not be read yet): what lists offer. A name whose prompts are all gone is not."""
    from .attributes.storage import FRESH
    return [r[0] for r in c.execute(
        """SELECT DISTINCT v.value FROM attribute_values v WHERE v.profile = :p AND v.attr = 'collection' AND v.kind = 'prompt' AND v.value IS NOT NULL
           AND (EXISTS (SELECT 1 FROM counts k WHERE k.profile = v.profile AND k.key = 'prompt' AND k.value = v.target AND k.n > 0)
                OR v.at > :fresh
                OR EXISTS (SELECT 1 FROM job_info j JOIN queue q ON q.id = j.id WHERE j.d_hash = v.target AND q.profile = v.profile
                           AND q.state IN ('waiting', 'running')))""", {"p": profile, "fresh": time.time() - FRESH})]


def name_prompts(c: sqlite3.Connection, profile: int, hashes: list[str], name: str | None) -> int:
    """These prompts' collection (None: none); returns how many of them the space knows. The name is cleaned by
    the caller (a collection, or a prompt's name)."""
    known = [h for h in hashes if c.execute("SELECT 1 FROM prompts WHERE profile = ? AND hash = ?", (profile, h)).fetchone()]
    storage.put(c, "collection", profile, "prompt", known, [name] if name else [])
    return len(known)


def rename_prompts(c: sqlite3.Connection, profile: int, old: str, new: str | None) -> None:
    """Every prompt of a space named old is named new (None: no name). Jobs waiting to run follow: a job's collection
    is its prompt's."""
    if new:
        c.execute("UPDATE attribute_values SET value = ? WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ?", (new, profile, old))
    else:
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ?", (profile, old))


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
                        LIMIT 1""", (profile, name, profile, name)).fetchone() is not None or _waited_for(c, profile, name)


def _waited_for(c: sqlite3.Connection, profile: int, name: str) -> bool:
    """A job waits in the queue for a prompt of this collection."""
    from . import waiting
    waits = waiting.prompts(c, profile)
    return any(r[0] in waits for r in c.execute(
        "SELECT target FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt' AND value = ?", (profile, name)).fetchall())


def forget_prompts(c: sqlite3.Connection, profile: int, hashes) -> int:
    """Prompts of a space with nothing left of them: no image (in the trash or missing too, or being generated) and
    no job waiting. Their collection, tags and every other value go, and the prompt itself. How many went."""
    from . import waiting
    n, waits = 0, None
    for h in {x for x in hashes if x}:
        if c.execute("SELECT 1 FROM images WHERE profile = ? AND prompt_hash = ? LIMIT 1", (profile, h)).fetchone():
            continue
        waits = waiting.prompts(c, profile) if waits is None else waits  # asked once, and only when it matters
        if h in waits:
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
    named = {r["name"]: r["n"] for r in listed}
    total = c.execute(f"SELECT COUNT(*) FROM images WHERE missing = {IMG.PRESENT} AND profile = ?", (P,)).fetchone()[0]
    rest = total - sum(named.values())
    if rest > 0:
        named[DEFAULT] = named.get(DEFAULT, 0) + rest
    return [{"name": k, "n": n} for k, n in sorted(named.items())]


def overview(c: sqlite3.Connection, limit: int | None = 400) -> dict:
    """Every tag (with how many images have it, and when one was last made) and every collection, as the images have
    them now (their own, else their prompt's)."""
    from . import users
    P = users.profile_id()  # the request's space: another's collections and tags are not shown, not even by name
    return {"tags": storage.listing(c, "tags", True, P, limit), "collections": collections(c)}


def apply(c: sqlite3.Connection, prompts: list[str], images: list[int], jobs: list[str], collection=..., tags=..., inherit=()) -> list[str]:
    """Collection and/or tags (... leaves one as it is) of prompts, of queued jobs' prompts (recorded now if not seen
    yet), or of images (their own, over their prompt's; inherit: "collection", "tags" back to the prompt's). The
    prompts given them, the jobs' included: the caller says what changed (image.changed), and files whose collection
    changed follow (listeners/filing.py)."""
    from . import users
    if jobs:
        from . import jobqueue
        prompts = sorted({*prompts, *jobqueue.prompts_of(c, jobs)})
    if prompts:
        set_prompts(c, prompts, collection, tags, profile=users.profile_id())
    if images:
        inherit = tuple(x for x in inherit if x in ("collection", "tags"))
        if collection is not ... and not clean_collection(collection):  # its own collection cleared: its prompt's again
            collection, inherit = ..., (*inherit, "collection")
        shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE profile = ? AND id IN ({','.join('?' * len(images))})", [users.profile_id(), *images])]
        set_images(c, shas, collection, tags, inherit)
    c.commit()
    return prompts
