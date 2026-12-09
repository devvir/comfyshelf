"""What the sidebar counts, kept as data: images per value of each filter, kept up to date by triggers as
images, scores, stars and automatic decisions come, change and go. A new image adds one to its own model,
prompt, seed... and nothing else is counted again, so the sidebar reads a few rows whatever the size of the
library.

Each count is an expression over an image (I) and when that image counts. A change to a row of a table
takes out what the images it touches counted (before the change) and puts back what they count now (after)."""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass

from . import db

TABLE = """CREATE TABLE IF NOT EXISTS counts (
  profile INTEGER NOT NULL,  -- the space counted (images.profile)
  key   TEXT NOT NULL,     -- a filter (model, seed, prompt, lora_names, auto...), or: image (all, meta, missing, shown),
                           -- scored (done), aes / raes (shown images / the rated ones, per hundredth of aesthetic
                           -- score), mine (rated images per stars)
  value NOT NULL,          -- as stored: numbers stay numbers
  n     INTEGER NOT NULL,
  last  REAL,              -- the newest image with it (filters ordered by recency)
  PRIMARY KEY (profile, key, value)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS ix_counts_last ON counts(profile, key, last);
CREATE INDEX IF NOT EXISTS ix_counts_n ON counts(profile, key, n, last);
CREATE INDEX IF NOT EXISTS ix_counts_none ON counts(key) WHERE n <= 0;  -- the rows a change emptied: found at once, then deleted
"""


@dataclass(frozen=True)
class Count:
    key: str
    value: str                 # SQL over the image I; NULL: not counted
    when: str                  # SQL over I
    reads: tuple[str, ...] = ()  # other tables the value or the condition read
    newest: bool = False       # keeps "last"


SHOWN = "I.missing = 0 AND I.has_meta = 1"
BY_SHA = "I.id IN (SELECT id FROM images WHERE sha256 = {r}.sha256)"  # a row's images, by content: always through the index on it

# what is counted whatever the attributes: the images themselves
IMAGES = [
    Count("image", "'all'", "I.missing != 2"),
    Count("image", "'meta'", "I.missing != 2 AND I.has_meta = 1"),
    Count("image", "'missing'", "I.missing = 1"),
    Count("image", "'trash'", "I.missing = 2"),
    Count("image", "'shown'", SHOWN),
    # how many are scored (the sidebar's "Scored n/of"), whatever modules are on
    Count("scored", "'done'", "I.missing = 0 AND EXISTS (SELECT 1 FROM scores WHERE scores.sha256 = I.sha256 AND scores.model = '{model}')", ("scores",)),
]
# per table: the images one of its rows touches (R: the row), and the columns whose change matters
WATCHED = ("missing", "has_meta", "made_at", "sha256", "prompt_hash", "profile")


def all_counts() -> list[Count]:
    """The images', and each attribute's (its module's hooks.counts)."""
    from . import attributes, scores
    images = [Count(k.key, k.value, k.when.format(model=scores.MODEL), k.reads) for k in IMAGES]
    return [*(k for a in attributes.all() for k in a.hooks.counts), *images]


def tables() -> dict[str, tuple[str, tuple[str, ...]]]:
    from . import attributes
    watched = list(WATCHED)
    out: dict = {"scores": (BY_SHA, ("sha256", "model", "aesthetic"))}
    for a in attributes.all():
        watched += [c for c in a.hooks.watch if c not in watched]
        out |= a.hooks.tables
    return {"images": ("I.id = {r}.id", tuple(watched)), **out}


def _add(k: Count, link: str) -> str:
    last = "MAX(made_at)" if k.newest else "NULL"
    return (f"INSERT INTO counts (profile, key, value, n, last) SELECT p, '{k.key}', v, COUNT(*), {last} FROM"
            f" (SELECT I.profile p, {k.value} v, I.made_at FROM images I WHERE {link} AND {k.when}) WHERE v IS NOT NULL GROUP BY p, v"
            " ON CONFLICT (profile, key, value) DO UPDATE SET n = n + excluded.n, last = max(coalesce(last, excluded.last), coalesce(excluded.last, last));")


def _remove(k: Count, link: str) -> str:
    """What the touched images counted, taken out: found through the images (a few rows) and the counts' own key,
    never by going through every value counted (a library has as many seeds as images)."""
    return (f"INSERT INTO counts (profile, key, value, n, last) SELECT p, '{k.key}', v, -COUNT(*), NULL FROM"
            f" (SELECT I.profile p, {k.value} v FROM images I WHERE {link} AND {k.when}) WHERE v IS NOT NULL GROUP BY p, v"
            " ON CONFLICT (profile, key, value) DO UPDATE SET n = n + excluded.n;"
            f" DELETE FROM counts WHERE key = '{k.key}' AND n <= 0;")


def _newest(k: Count) -> str:
    """After an image changed or went: its old value's newest image, without it."""
    old = k.value.replace("I.", "OLD.")
    return (f"UPDATE counts SET last = (SELECT MAX(I.made_at) FROM images I WHERE I.profile = OLD.profile AND {k.value} = {old} AND {k.when})"
            f" WHERE profile = OLD.profile AND key = '{k.key}' AND value = {old};")


def triggers() -> list[str]:
    out = []
    every = all_counts()
    for t, (link, watched) in tables().items():
        ks = [k for k in every if t == "images" or t in k.reads]
        add = " ".join(_add(k, link.format(r="NEW")) for k in ks)
        remove = " ".join(_remove(k, link.format(r="OLD")) for k in ks)
        newest = " ".join(_newest(k) for k in ks if k.newest) if t == "images" else ""
        changed = " OR ".join(f"OLD.{x} IS NOT NEW.{x}" for x in watched)
        out += [f"CREATE TRIGGER cnt_{t}_ins AFTER INSERT ON {t} BEGIN {add} END",
                f"CREATE TRIGGER cnt_{t}_del BEFORE DELETE ON {t} BEGIN {remove} END",
                f"CREATE TRIGGER cnt_{t}_upd BEFORE UPDATE ON {t} WHEN {changed} BEGIN {remove} END",
                f"CREATE TRIGGER cnt_{t}_upd2 AFTER UPDATE ON {t} WHEN {changed} BEGIN {add} {newest} END"]
        if newest:
            out.append(f"CREATE TRIGGER cnt_{t}_del2 AFTER DELETE ON {t} BEGIN {newest} END")
    return out


def setup(c: sqlite3.Connection) -> None:
    """The triggers as this version writes them; everything counted again when they (or the table) changed."""
    if "profile" not in {r[1] for r in c.execute("PRAGMA table_info(counts)")}:  # counted per space now
        c.execute("DROP TABLE IF EXISTS counts")
    c.executescript(TABLE)
    for (name,) in c.execute(r"SELECT name FROM sqlite_master WHERE type = 'trigger' AND (name LIKE 'cnt\_%' ESCAPE '\' OR name LIKE 'ch\_%' ESCAPE '\')").fetchall():
        c.execute(f"DROP TRIGGER {name}")
    c.execute("DROP TABLE IF EXISTS changed")
    made = triggers()
    for t in made:
        c.execute(t)
    version = hashlib.sha1("\n".join([TABLE, *made]).encode()).hexdigest()
    if db.get_setting(c, "counts_version") != version:
        rebuild(c)
        db.set_setting(c, "counts_version", version)
    c.commit()


def rebuild(c: sqlite3.Connection) -> None:
    """Everything counted from the images, as the triggers would have."""
    c.execute("DELETE FROM counts")
    for k in all_counts():
        c.execute(_add(k, "1").split(" ON CONFLICT")[0])


def of(c: sqlite3.Connection, key: str, value=None, profile: int = 0) -> int | dict:
    """One count, or every value of a key, in a space."""
    if value is None:
        return dict(c.execute("SELECT value, n FROM counts WHERE profile = ? AND key = ?", (profile, key)).fetchall())
    r = c.execute("SELECT n FROM counts WHERE profile = ? AND key = ? AND value = ?", (profile, key, value)).fetchone()
    return r[0] if r else 0
