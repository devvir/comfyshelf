"""Clean up: what a space keeps that no image uses any more, found and deleted on demand (Library > Clean up).

An image uses something while it is in the space at all: kept, in the trash, missing its file, being made, or
waiting in the queue as a job. What none of them uses is unused:

- prompts: a prompt no image or job has (every image of it deleted for good), with its name, tags, notes;
- collections and tags: a value that only unused prompts or deleted images still carry, or a prompt whose images all
  have their own (moved to another collection, say) and for which no job waits: none of them shows it. A prompt's
  collection cleaned that way becomes the one its images share, so its next images go where the others went;
- leftovers: what deleted images still had of their own (stars, flaws, any other attribute).

Found from the space's own rows: the images and the waiting jobs give what is used (two temp tables, by index), and
each kind is one pass over the values with NOT EXISTS against them. Nothing is kept between requests."""
from __future__ import annotations

import sqlite3

from . import waiting

KINDS = ("prompts", "collections", "tags", "leftovers")
SHOWN = 50  # names listed for each kind (the rest are counted)


def _used(c: sqlite3.Connection, P: int) -> None:
    """temp.used_img (sha256 of the space's images, the waiting jobs' images-to-be too) and temp.used_prompt (their
    prompts' hashes)."""
    w = waiting.table(c)
    for t in ("used_img", "used_prompt"):
        c.execute(f"CREATE TEMP TABLE IF NOT EXISTS {t} (h TEXT PRIMARY KEY)")
        c.execute(f"DELETE FROM temp.{t}")
    c.execute("INSERT OR IGNORE INTO temp.used_img SELECT sha256 FROM images WHERE profile = ?", (P,))
    c.execute(f"INSERT OR IGNORE INTO temp.used_img SELECT sha256 FROM {w} WHERE profile = ?", (P,))
    c.execute("INSERT OR IGNORE INTO temp.used_prompt SELECT prompt_hash FROM images WHERE profile = ? AND prompt_hash IS NOT NULL", (P,))
    c.execute(f"INSERT OR IGNORE INTO temp.used_prompt SELECT prompt_hash FROM {w} WHERE profile = ? AND prompt_hash IS NOT NULL", (P,))
    # the prompts whose every image has its own value of attr, and no job waiting: their value shows nowhere
    c.execute("CREATE TEMP TABLE IF NOT EXISTS shadowed (attr TEXT, h TEXT, PRIMARY KEY (attr, h))")
    c.execute("DELETE FROM temp.shadowed")
    c.execute(f"""INSERT OR IGNORE INTO temp.shadowed SELECT DISTINCT v.attr, v.target FROM attribute_values v
                   WHERE v.profile = ? AND v.attr IN ('collection', 'tags') AND v.kind = 'prompt'
                   AND EXISTS (SELECT 1 FROM images i WHERE i.profile = v.profile AND i.prompt_hash = v.target)
                   AND NOT EXISTS (SELECT 1 FROM images i WHERE i.profile = v.profile AND i.prompt_hash = v.target
                                   AND NOT EXISTS (SELECT 1 FROM attribute_values o WHERE o.profile = i.profile AND o.attr = v.attr
                                                   AND o.kind = 'image' AND o.target = i.sha256))
                   AND NOT EXISTS (SELECT 1 FROM {w} j WHERE j.profile = v.profile AND j.prompt_hash = v.target)""", (P,))


# values on what is gone: an image's own on an image no longer in the space, a prompt's on a prompt nothing uses or
# whose images all have their own
_DEAD = """(v.kind = 'image' AND NOT EXISTS (SELECT 1 FROM temp.used_img u WHERE u.h = v.target))
            OR (v.kind = 'prompt' AND (NOT EXISTS (SELECT 1 FROM temp.used_prompt u WHERE u.h = v.target)
                                       OR EXISTS (SELECT 1 FROM temp.shadowed s WHERE s.attr = v.attr AND s.h = v.target)))"""
# the one collection a shadowed prompt's images have of their own (none when they differ)
_SHARED = """(SELECT MIN(o.value) FROM images i JOIN attribute_values o ON o.profile = i.profile AND o.attr = 'collection'
                AND o.kind = 'image' AND o.target = i.sha256
              WHERE i.profile = v.profile AND i.prompt_hash = v.target HAVING COUNT(DISTINCT lower(o.value)) = 1)"""


def _prompts(c: sqlite3.Connection, P: int) -> list[sqlite3.Row]:
    return c.execute("""SELECT p.hash, p.text, (SELECT v.value FROM attribute_values v WHERE v.profile = p.profile AND v.attr = 'collection'
                                                AND v.kind = 'prompt' AND v.target = p.hash LIMIT 1) AS name
                        FROM prompts p WHERE p.profile = ? AND NOT EXISTS (SELECT 1 FROM temp.used_prompt u WHERE u.h = p.hash)
                        ORDER BY p.first_seen""", (P,)).fetchall()


def _values(c: sqlite3.Connection, P: int, attr: str) -> list[str]:
    """The values of attr that only gone images and unused prompts carry (case aside: one value)."""
    return [r[0] for r in c.execute(f"""SELECT MIN(v.value) FROM attribute_values v WHERE v.profile = ? AND v.attr = ? AND v.value IS NOT NULL
                                        GROUP BY lower(v.value) HAVING SUM(CASE WHEN {_DEAD} THEN 0 ELSE 1 END) = 0
                                        ORDER BY lower(MIN(v.value))""", (P, attr))]


def _leftovers(c: sqlite3.Connection, P: int) -> int:
    return c.execute("""SELECT COUNT(*) FROM attribute_values v WHERE v.profile = ? AND v.kind = 'image' AND v.attr NOT IN ('collection', 'tags')
                        AND NOT EXISTS (SELECT 1 FROM temp.used_img u WHERE u.h = v.target)""", (P,)).fetchone()[0]


def _short(h: str) -> str:
    return "#" + h[:8]


def found(c: sqlite3.Connection, P: int) -> dict:
    """What is unused in the space, by kind: how many, and the first names."""
    _used(c, P)
    ps = _prompts(c, P)
    cs, ts = _values(c, P, "collection"), _values(c, P, "tags")
    return {"prompts": {"n": len(ps), "names": [r["name"] or f"{_short(r['hash'])} {(r['text'] or '')[:60]}".strip() for r in ps[:SHOWN]]},
            "collections": {"n": len(cs), "names": cs[:SHOWN]},
            "tags": {"n": len(ts), "names": ts[:SHOWN]},
            "leftovers": {"n": _leftovers(c, P), "names": []}}


def clean(c: sqlite3.Connection, P: int, kinds: list[str]) -> dict:
    """Delete what is unused of each kind asked; how many of each went."""
    # the turn to write is taken before anything is read: reading first, then deleting, fails at once ("database is
    # locked", whatever the wait allowed) when another writer commits in between, and with the queue at work one does
    c.commit()
    c.execute("BEGIN IMMEDIATE")
    try:
        return _clean(c, P, kinds)
    except BaseException:
        c.rollback()
        raise


def _clean(c: sqlite3.Connection, P: int, kinds: list[str]) -> dict:
    _used(c, P)
    gone = {k: 0 for k in kinds}
    for k, attr in (("collections", "collection"), ("tags", "tags")):
        if k in kinds:
            names = _values(c, P, attr)
            for n in names:
                if attr == "collection":  # a prompt whose images all went to one other collection follows them there
                    c.execute(f"""UPDATE attribute_values AS v SET value = {_SHARED} WHERE v.profile = ? AND v.attr = 'collection'
                                   AND v.kind = 'prompt' AND lower(v.value) = lower(?) AND {_SHARED} IS NOT NULL
                                   AND EXISTS (SELECT 1 FROM temp.shadowed s WHERE s.attr = v.attr AND s.h = v.target)""", (P, n))
                c.execute(f"DELETE FROM attribute_values AS v WHERE v.profile = ? AND v.attr = ? AND lower(v.value) = lower(?) AND ({_DEAD})", (P, attr, n))
            gone[k] = len(names)
    if "leftovers" in kinds:
        gone["leftovers"] = c.execute("""DELETE FROM attribute_values AS v WHERE v.profile = ? AND v.kind = 'image' AND v.attr NOT IN ('collection', 'tags')
                                         AND NOT EXISTS (SELECT 1 FROM temp.used_img u WHERE u.h = v.target)""", (P,)).rowcount
    if "prompts" in kinds:  # last: the collections and tags only they carried are counted above
        hashes = [r["hash"] for r in _prompts(c, P)]
        for i in range(0, len(hashes), 500):
            part = hashes[i:i + 500]
            q = ",".join("?" * len(part))
            c.execute(f"DELETE FROM attribute_values WHERE profile = ? AND kind = 'prompt' AND target IN ({q})", (P, *part))
            c.execute(f"DELETE FROM prompts WHERE profile = ? AND hash IN ({q})", (P, *part))
            # a note is its writer's, across spaces: kept while another space still has the prompt
            c.execute(f"DELETE FROM notes WHERE kind = 'prompt' AND name IN ({q}) AND NOT EXISTS (SELECT 1 FROM prompts p WHERE p.hash = notes.name)", part)
        gone["prompts"] = len(hashes)
    c.commit()
    return gone

