"""SQLite storage: one file in DATA_DIR. A rescan rebuilds what the image files say; names, collections, tags,
stars, users, settings and the queue live only here. Before an upgrade changes the file, a copy is kept beside it."""
from __future__ import annotations

import functools
import json
import re
import sqlite3
import threading
import time
from pathlib import Path

from .attributes import defined, storage

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,  -- never reused: a page loaded earlier can't point at another image
  sha256      TEXT NOT NULL,
  size        INTEGER NOT NULL,
  mtime_ns    INTEGER NOT NULL,
  path        TEXT NOT NULL UNIQUE,
  missing     INTEGER NOT NULL DEFAULT 0, -- 1: the file is gone; 2: in the trash (path is there; origin where it was)
  trashed     REAL,
  origin      TEXT,
  width       INTEGER, height INTEGER,
  made_at     REAL,               -- file mtime when first seen = generation time
  first_seen  REAL, last_seen REAL,
  has_meta    INTEGER NOT NULL DEFAULT 0,
  parse_error TEXT,
  model TEXT, model_file TEXT,
  loras_json  TEXT,               -- [{"name","short","strength_model","strength_clip"}]
  lora_names  TEXT,               -- "|short1|short2|" for filtering
  seed INTEGER, steps INTEGER, cfg REAL, sampler TEXT, scheduler TEXT, denoise REAL,
  positive TEXT, positive_g TEXT, positive_l TEXT, negative TEXT,
  prompt_hash TEXT,
  graph_json  TEXT,               -- the full API graph, for the detail view
  gen_sig     TEXT,               -- signature of the graph (workflow.signature), to skip duplicate jobs
  family      TEXT,               -- model family of the workflow (anatomy.FAMILIES): sdxl, flux, chroma...
  profile     INTEGER NOT NULL DEFAULT 0  -- whose space it is in (profiles.id; 0: root's own)
);
CREATE INDEX IF NOT EXISTS ix_images_sha ON images(sha256);
CREATE INDEX IF NOT EXISTS ix_images_profile ON images(profile, missing, made_at);
-- the gallery's pages and the sidebar's counts read these instead of the rows (which carry whole graphs and prompts):
-- a page in date order walks ix_images_new and stops; each filter's values are counted from its own index
CREATE INDEX IF NOT EXISTS ix_images_new ON images(missing, made_at, id);
CREATE INDEX IF NOT EXISTS ix_images_meta ON images(missing, has_meta, sha256, made_at);
CREATE INDEX IF NOT EXISTS ix_images_prompt2 ON images(prompt_hash, missing, made_at);
CREATE INDEX IF NOT EXISTS ix_images_model2 ON images(model, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_steps ON images(steps, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_cfg ON images(cfg, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_seed ON images(seed, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_sampler ON images(sampler, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_scheduler ON images(scheduler, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_loras ON images(lora_names, missing, has_meta, made_at);
CREATE INDEX IF NOT EXISTS ix_images_sig ON images(gen_sig);
CREATE INDEX IF NOT EXISTS ix_images_model_family ON images(model_file, family);  -- which family each model file is, read from the index alone


CREATE TABLE IF NOT EXISTS prompts (   -- a prompt as a space knows it: each space names and files its own (users.py)
  profile    INTEGER NOT NULL DEFAULT 0,
  hash       TEXT NOT NULL,       -- full sha256; names use the first 8 characters
  text       TEXT,
  negative   TEXT,
  alias      TEXT,                -- unused since migration 13: a prompt's collection (its name) is in attribute_values
  first_seen REAL,
  tags       TEXT,                -- unused since migration 10: tags are in attribute_values
  PRIMARY KEY (profile, hash)
);

CREATE TABLE IF NOT EXISTS image_labels (   -- unused since migration 13: an image's own collection and tags are in attribute_values
  profile    INTEGER NOT NULL DEFAULT 0,
  sha256     TEXT NOT NULL,
  collection TEXT,                -- unused since migration 13
  tags       TEXT,                -- unused since migration 10: tags are in attribute_values
  at         REAL,
  PRIMARY KEY (profile, sha256)
);
CREATE INDEX IF NOT EXISTS ix_prompts_alias ON prompts(profile, alias);

CREATE TABLE IF NOT EXISTS aliases (   -- short names for models, LoRAs, VAEs, text encoders: each user's own
  kind  TEXT NOT NULL,                 -- model | lora | vae | text_encoder
  name  TEXT NOT NULL,                 -- file name without extension
  alias TEXT NOT NULL,                 -- '': this user uses no short name for it
  user  INTEGER NOT NULL DEFAULT 0,    -- whose (users.id); 0: what everyone starts with
  PRIMARY KEY (kind, name, user)
);

CREATE TABLE IF NOT EXISTS ratings (   -- unused since migration 11: stars are per space, in attribute_values
  sha256 TEXT PRIMARY KEY,
  stars  INTEGER NOT NULL,             -- 1..5
  at     REAL
);

CREATE TABLE IF NOT EXISTS scores (    -- automatic scores, by content (see scores.py)
  sha256    TEXT PRIMARY KEY,
  model     TEXT NOT NULL,             -- the scorer: another one scores again
  aesthetic REAL,                      -- LAION aesthetic predictor, about 1-10; NULL: the file couldn't be read
  match     REAL,                      -- CLIP similarity with the positive prompt (x100); NULL: no prompt
  emb       BLOB,                      -- the CLIP image embedding (float16), for a model of your taste later
  at        REAL
);
CREATE INDEX IF NOT EXISTS ix_scores_aes ON scores(model, aesthetic, sha256);  -- star filters: without reading the embeddings
CREATE INDEX IF NOT EXISTS ix_scores_at ON scores(at);  -- what was scored lately, for the pages (background/scored.py)

CREATE TABLE IF NOT EXISTS notes (     -- a few words of your own about a model, LoRA, VAE, text encoder or prompt: each user's own
  kind TEXT NOT NULL,                  -- model | lora | vae | text_encoder | prompt
  name TEXT NOT NULL,                  -- file name without extension, or the prompt hash
  note TEXT NOT NULL,                  -- '': this user has none
  user INTEGER NOT NULL DEFAULT 0,     -- whose (users.id); 0: what everyone starts with
  PRIMARY KEY (kind, name, user)
);

CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS submissions (   -- jobs sent to ComfyUI
  id         INTEGER PRIMARY KEY,
  prompt_id  TEXT,                         -- ComfyUI's id
  gen_sig    TEXT NOT NULL,                -- signature of the graph sent (see workflow.signature)
  source_id  INTEGER,                      -- image it was made from
  seed       INTEGER,
  created    REAL,
  status     TEXT NOT NULL DEFAULT 'queued',  -- queued | done | error
  error      TEXT,
  kind       TEXT,                         -- what sent it: task | enhance | auto
  batch      TEXT,                         -- the submit it was part of
  profile    INTEGER NOT NULL DEFAULT 0    -- the space it was sent from: its images are found among that space's only
);
CREATE TABLE IF NOT EXISTS auto (   -- automatic enhancement: what was decided for each new image (see auto.py)
  image_id   INTEGER PRIMARY KEY,
  state      TEXT NOT NULL,              -- waiting | failed | passed (dry run) | queued | error | skipped
  reason     TEXT,
  prompt_id  TEXT,                       -- its enhancement's job, once queued
  at         REAL
);
CREATE INDEX IF NOT EXISTS ix_auto_state ON auto(state);
CREATE TABLE IF NOT EXISTS durations (   -- how long finished ComfyUI jobs took, for estimates
  prompt_id  TEXT PRIMARY KEY,
  model      TEXT,
  width      INTEGER,
  height     INTEGER,
  steps      INTEGER,
  seconds    REAL NOT NULL,
  finished   REAL
);
CREATE TABLE IF NOT EXISTS queue (   -- ComfyShelf's own queue (jobqueue.py): the engine is handed one job at a time
  id          TEXT PRIMARY KEY,         -- the job's id, the engine's too
  position    REAL NOT NULL,            -- order in line
  state       TEXT NOT NULL,            -- waiting | running | done | failed | cancelled
  graph       TEXT NOT NULL,            -- the workflow (API format)
  extra       TEXT,                     -- extra_data for the engine (the canvas's workflow, say)
  source      TEXT,                     -- who queued it: ComfyShelf, or an import
  created_at  REAL,
  started_at  REAL,
  finished_at REAL,
  error       TEXT,
  profile     INTEGER NOT NULL DEFAULT 0,  -- the space its images go to (profiles.id)
  user        INTEGER                   -- who queued it (users.id)
);
CREATE INDEX IF NOT EXISTS ix_queue_state ON queue(state, position);
CREATE INDEX IF NOT EXISTS ix_sub_sig ON submissions(gen_sig);
CREATE INDEX IF NOT EXISTS ix_sub_status ON submissions(status);
CREATE INDEX IF NOT EXISTS ix_sub_prompt ON submissions(prompt_id);  -- a job's submission, by the job's id
CREATE INDEX IF NOT EXISTS ix_sub_batch ON submissions(batch);

CREATE TABLE IF NOT EXISTS moves (
  id INTEGER PRIMARY KEY, image_id INTEGER, src TEXT, dst TEXT, at REAL, batch TEXT
);

CREATE TABLE IF NOT EXISTS users (   -- who may sign in (users.py): root (the owner), the people root adds, guest
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  name        TEXT NOT NULL UNIQUE,
  role        TEXT NOT NULL DEFAULT 'user',   -- root | user | guest
  pw_hash     TEXT,                           -- scrypt, salt$hash; NULL: no password (root on a machine of one's own, guest)
  key         TEXT NOT NULL,                  -- signs this user's sessions; a new one signs everyone out
  must_set    INTEGER NOT NULL DEFAULT 0,     -- a password given by root: the user sets their own first
  disabled    INTEGER NOT NULL DEFAULT 0,
  created_at  REAL,
  can_download INTEGER NOT NULL DEFAULT 0     -- may download models (root always may, the guest never: users.py)
);
CREATE TABLE IF NOT EXISTS profiles (   -- the spaces images live in: a folder under output/ each
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  slug        TEXT NOT NULL UNIQUE,            -- the folder's name under output/: :name: for a user's own space, else a shared one
  name        TEXT NOT NULL,
  owner       INTEGER,                        -- a user's own space (users.id); NULL: a shared one
  created_at  REAL
);
CREATE TABLE IF NOT EXISTS user_profiles (   -- shared spaces a user may use (root may use them all)
  user_id     INTEGER NOT NULL,
  profile_id  INTEGER NOT NULL,
  PRIMARY KEY (user_id, profile_id)
);
CREATE TABLE IF NOT EXISTS model_files (   -- the models folder's files, by content (explore/mine.py)
  path    TEXT PRIMARY KEY,   -- in the models folder
  size    INTEGER NOT NULL,
  mtime   REAL NOT NULL,
  sha256  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS model_info (   -- what a model site said about a file's content
  sha256   TEXT PRIMARY KEY,
  info     TEXT,              -- JSON: the model, its version, trigger words, pictures; NULL: the site does not know it
  checked  REAL NOT NULL
);
"""
MORE_INDEXES = """
CREATE INDEX IF NOT EXISTS ix_durations_finished ON durations(finished);   -- the newest ones, for estimates
CREATE INDEX IF NOT EXISTS ix_moves_batch ON moves(batch);                 -- a move undone
CREATE INDEX IF NOT EXISTS ix_moves_image ON moves(image_id);            -- an image deleted for good: its moves with it
CREATE INDEX IF NOT EXISTS ix_moves_src ON moves(src);                     -- an output looked up by where the engine saved it
"""
SCHEMA += MORE_INDEXES
SCHEMA += storage.TABLE + defined.TABLE  # attributes people give, and those root defines (app/attributes)
from . import notify as _notify  # noqa: E402 - its tables (it reads the database only when it runs)
SCHEMA += _notify.TABLE  # devices with notifications on, and each user's events
from . import engine_files as _engine_files  # noqa: E402
SCHEMA += _engine_files.TABLE  # the engine's files, by the space that put each there
from .inspection import store as _inspections  # noqa: E402
SCHEMA += _inspections.TABLE  # what Inspect's checkers found
SIGNED_OUT = """CREATE TABLE IF NOT EXISTS signed_out (   -- sessions ended by signing out, until they would have ended anyway (users.py)
  sig   TEXT PRIMARY KEY,
  until INTEGER NOT NULL
);
"""
SCHEMA += SIGNED_OUT

DEFAULT_ALIASES = [
    ("lora", "dmd2_sdxl_4step_lora", "dmd2"),
    ("lora", "dmd2_sdxl_4step_lora_fp16", "dmd2"),
]

_local = threading.local()
_path: Path | None = None


def init(path: Path) -> None:
    """Open the database: a new one gets SCHEMA, an older one the MIGRATIONS it hasn't had."""
    global _path
    _path = path
    c = connect()
    _private(path)
    if c.execute("SELECT 1 FROM sqlite_master WHERE name = 'images'").fetchone() is None:
        c.executescript(SCHEMA)
        c.execute(f"PRAGMA user_version = {len(MIGRATIONS)}")
    else:
        migrate(c)
    c.executemany("INSERT OR IGNORE INTO aliases(kind,name,alias) VALUES (?,?,?)", DEFAULT_ALIASES)
    c.commit()
    from . import attributes, counts, users  # they read the scorer's name and this module
    attributes.reload()  # with the attributes root defined, and the modules switched off
    counts.setup(c)
    users.ensure(c)  # root, root's space and guest exist (an older version's password comes with access.setup)
    tune(c)


class NewerDatabase(RuntimeError):
    """The database was last opened by a newer ComfyShelf: this one would not understand it."""


BACKUPS = 3  # copies kept (the newest ones)


def _private(path: Path) -> None:
    """The database is its owner's to read: it holds prompts, password hashes, session keys and the sites' keys."""
    for p in (path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm")):
        try:
            if p.exists():
                p.chmod(0o600)
        except OSError:  # not ours to change (a mounted folder with its own rules)
            pass


def migrate(c: sqlite3.Connection) -> None:
    """Each migration once, in order, each in its own transaction (all of it or none); PRAGMA user_version counts
    those done. A copy of the file is made first. A database a newer version made is left alone."""
    done = c.execute("PRAGMA user_version").fetchone()[0]
    if done > len(MIGRATIONS):
        raise NewerDatabase(f"The database at {_path} was made by a newer ComfyShelf (version {done}, this one knows {len(MIGRATIONS)}). "
                            "Update ComfyShelf, or put back the copy made before the upgrade.")
    if done == len(MIGRATIONS):
        return
    _backup(c, done)
    for n, step in enumerate(MIGRATIONS[done:], start=done + 1):
        c.commit()
        c.execute("BEGIN IMMEDIATE")
        try:
            step(c)
            c.execute(f"PRAGMA user_version = {n}")
            c.commit()
        except BaseException:
            c.rollback()
            raise
    c.execute("BEGIN IMMEDIATE")
    run(c, SCHEMA)  # whatever an old step could not make yet (an index on a column a later step added)
    c.commit()


def _backup(c: sqlite3.Connection, version: int) -> None:
    """The database as it is, beside itself (<name>.before-<version>-<time>): what to put back if an upgrade goes wrong."""
    if _path is None or not Path(_path).exists():
        return
    to = Path(_path).with_name(f"{Path(_path).name}.before-{version}-{time.strftime('%Y%m%d-%H%M%S')}")
    copy = sqlite3.connect(to)
    try:
        c.commit()
        c.backup(copy)
    finally:
        copy.close()
    _private(to)
    for old in sorted(Path(_path).parent.glob(Path(_path).name + ".before-*"), key=lambda f: f.stat().st_mtime)[:-BACKUPS]:
        old.unlink(missing_ok=True)


def run(c: sqlite3.Connection, sql: str, lenient: bool = False) -> None:
    """A script inside the open transaction (executescript would commit it halfway). lenient: a statement about a
    column this database gets in a later step is skipped; migrate() runs the whole schema again at the end."""
    for stmt in statements(sql):
        try:
            c.execute(stmt)
        except sqlite3.OperationalError as e:
            if not (lenient and "no such column" in str(e)):
                raise


# Migrations: SCHEMA is always the current shape (a new database), and a migration takes an older database
# one step towards it. Append only; tests/test_all.py checks a migrated database ends up as SCHEMA makes it.

def _m1_before_versions(c: sqlite3.Connection) -> None:
    """Everything before numbered migrations, as the checks that did it then: columns, a looser aliases
    table, ids never reused, the indexes of now."""
    cols = {r["name"] for r in c.execute("PRAGMA table_info(images)")}
    for col in ("gen_sig", "family"):
        if col not in cols:
            c.execute(f"ALTER TABLE images ADD COLUMN {col} TEXT")
    sub = {r["name"] for r in c.execute("PRAGMA table_info(submissions)")}
    for col in ("kind", "batch"):
        if sub and col not in sub:
            c.execute(f"ALTER TABLE submissions ADD COLUMN {col} TEXT")
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='aliases'").fetchone()
    if sql and "CHECK" in sql[0]:  # it only allowed models and LoRAs
        c.execute("ALTER TABLE aliases RENAME TO aliases_old")
        c.execute("CREATE TABLE aliases (kind TEXT NOT NULL, name TEXT NOT NULL, alias TEXT NOT NULL, PRIMARY KEY (kind, name))")
        c.execute("INSERT INTO aliases SELECT kind, name, alias FROM aliases_old")
        c.execute("DROP TABLE aliases_old")
    _no_id_reuse(c)
    for ix in ("ix_images_prompt", "ix_images_model"):
        c.execute(f"DROP INDEX IF EXISTS {ix}")
    run(c, SCHEMA, lenient=True)  # the tables and indexes added since


def statements(sql: str) -> list[str]:
    """A script's statements, one by one (inside a transaction, where executescript can't run)."""
    out, cur = [], ""
    for line in sql.splitlines(keepends=True):
        cur += line
        if sqlite3.complete_statement(cur):
            out.append(cur)
            cur = ""
    return out


_PREF_PATHS = {  # the settings as named before they had pages and sections (prefs.py)
    "comfy_url": "comfy.server.url", "auto_scan_minutes": "library.scan.every_minutes", "min_age_seconds": "library.scan.min_age",
    "exclude_dirs": "library.scan.skip",
    "scores": "gallery.scores.on", "score_threads": "gallery.scores.threads", "star_cuts": "gallery.scores.star_cuts",
    "gen_random_count": "new_task.seeds.random_count", "gen_range": "new_task.seeds.range",
    "enhance_model": "enhance.model.model", "enhance_loras": "enhance.sampling.loras", "enhance_sampler": "enhance.sampling.sampler",
    "enhance_scheduler": "enhance.sampling.scheduler", "enhance_steps": "enhance.sampling.steps", "enhance_cfg": "enhance.sampling.cfg",
    "face_denoise": "enhance.face.denoise", "face_add": "enhance.face.add", "textures_denoise": "enhance.textures.denoise",
    "textures_add": "enhance.textures.add", "textures_scale": "enhance.textures.scale",
    "auto_mode": "auto.when.mode", "auto_source": "auto.when.source", "auto_min_stars": "auto.quality.min_stars",
    "auto_min_aesthetic": "auto.quality.min_aesthetic", "auto_min_match": "auto.quality.min_match", "auto_best_n": "auto.quality.best_n",
    "auto_best_pct": "auto.quality.best_pct", "auto_face": "auto.steps.face", "auto_textures": "auto.steps.textures",
    "auto_upscale": "auto.steps.upscale", "auto_front": "auto.steps.front", "auto_model": "auto.model.model",
    "auto_loras": "auto.sampling.loras", "auto_sampler": "auto.sampling.sampler", "auto_scheduler": "auto.sampling.scheduler",
    "auto_steps": "auto.sampling.steps", "auto_cfg": "auto.sampling.cfg", "auto_face_denoise": "auto.face.denoise",
    "auto_face_add": "auto.face.add", "auto_textures_denoise": "auto.textures.denoise", "auto_textures_add": "auto.textures.add",
    "auto_textures_scale": "auto.textures.scale", "auto_upscale_model": "auto.upscale.model", "auto_upscale_scale": "auto.upscale.scale",
}


def _m2_pref_paths(c: sqlite3.Connection) -> None:
    """Settings named by their page, section and name."""
    for old, new in _PREF_PATHS.items():
        c.execute("UPDATE settings SET key = ? WHERE key = ?", ("pref:" + new, "pref:" + old))


def _m3_labels(c: sqlite3.Connection) -> None:
    """Collections and tags (labels.py): aliases are collections; an alias's parts its first tags."""
    from . import labels
    for table, col in (("prompts", "tags"), ("submissions", "labels")):
        if col not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
    c.execute("CREATE TABLE IF NOT EXISTS image_labels (sha256 TEXT PRIMARY KEY, collection TEXT, tags TEXT, at REAL)")
    for h, a in c.execute("SELECT hash, alias FROM prompts WHERE alias IS NOT NULL AND alias != ''").fetchall():
        c.execute("UPDATE prompts SET tags = ? WHERE hash = ?", (json.dumps(labels.from_alias(a)), h))


def _m4_queue(c: sqlite3.Connection) -> None:
    """ComfyShelf's own queue (jobqueue.py)."""
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS queue ("):SCHEMA.index("CREATE INDEX IF NOT EXISTS ix_sub_sig")])


def _m5_trash(c: sqlite3.Connection) -> None:
    """Deleted images stay as rows, in the trash (missing = 2), until restored or deleted for good."""
    have = {r[1] for r in c.execute("PRAGMA table_info(images)")}
    for col, typ in (("trashed", "REAL"), ("origin", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE images ADD COLUMN {col} {typ}")


def _m6_profiles(c: sqlite3.Connection) -> None:
    """Users and profiles (users.py): every image and job in a space; what was there is root's own."""
    for table in ("images", "queue"):
        if "profile" not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN profile INTEGER NOT NULL DEFAULT 0")
    if "user" not in {r[1] for r in c.execute("PRAGMA table_info(queue)")}:
        c.execute("ALTER TABLE queue ADD COLUMN user INTEGER")
    run(c, SCHEMA[SCHEMA.index("CREATE INDEX IF NOT EXISTS ix_images_profile"):SCHEMA.index("-- the gallery's pages")])
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS users ("):SCHEMA.index("CREATE TABLE IF NOT EXISTS model_files (")])


def _m7_labels_per_space(c: sqlite3.Connection) -> None:
    """Names, collections and tags belong to a space: a prompt and an image's own labels are kept per space.
    What there was goes to every space that has that prompt's (that file's) images, and to root's."""
    if "profile" in {r[1] for r in c.execute("PRAGMA table_info(prompts)")}:
        return
    c.execute("DROP INDEX IF EXISTS ix_prompts_alias")
    c.execute("ALTER TABLE prompts RENAME TO prompts_old")
    c.execute("ALTER TABLE image_labels RENAME TO image_labels_old")
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS prompts ("):SCHEMA.index("CREATE TABLE IF NOT EXISTS aliases (")])
    c.execute("""INSERT OR IGNORE INTO prompts (profile, hash, text, negative, alias, first_seen, tags)
                 SELECT s.profile, o.hash, o.text, o.negative, o.alias, o.first_seen, o.tags FROM prompts_old o
                 JOIN (SELECT DISTINCT profile, prompt_hash FROM images WHERE prompt_hash IS NOT NULL
                       UNION SELECT 0, hash FROM prompts_old) s ON s.prompt_hash = o.hash""")
    c.execute("""INSERT OR IGNORE INTO image_labels (profile, sha256, collection, tags, at)
                 SELECT s.profile, o.sha256, o.collection, o.tags, o.at FROM image_labels_old o
                 JOIN (SELECT DISTINCT profile, sha256 FROM images UNION SELECT 0, sha256 FROM image_labels_old) s ON s.sha256 = o.sha256""")
    c.execute("DROP TABLE prompts_old")
    c.execute("DROP TABLE image_labels_old")


def _m8_downloads(c: sqlite3.Connection) -> None:
    """Who may download models: a switch per user, root's to set."""
    if "can_download" not in {r[1] for r in c.execute("PRAGMA table_info(users)")}:
        c.execute("ALTER TABLE users ADD COLUMN can_download INTEGER NOT NULL DEFAULT 0")


def _m9_model_info(c: sqlite3.Connection) -> None:
    """The models folder's files by content, and what a model site said about them."""
    run(c, SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS model_files ("):])


def _m10_attribute_values(c: sqlite3.Connection) -> None:
    """Attributes people give are kept in one table (app/attributes/storage.py). Tags move there: a prompt's, and an
    image's own (an own empty list: its "none"). The old columns stay as they were, unused, for one release: an
    earlier version still finds its tags there."""
    run(c, storage.TABLE)
    now = time.time()
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT p.profile, 'tags', 'prompt', p.hash, j.value, ? FROM prompts p, json_each(coalesce(p.tags, '[]')) j
                 WHERE json_valid(coalesce(p.tags, '[]'))""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT l.profile, 'tags', 'image', l.sha256, j.value, coalesce(l.at, ?) FROM image_labels l, json_each(l.tags) j
                 WHERE l.tags IS NOT NULL AND json_valid(l.tags)""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT l.profile, 'tags', 'image', l.sha256, NULL, coalesce(l.at, ?) FROM image_labels l
                 WHERE l.tags IS NOT NULL AND json_valid(l.tags) AND json_array_length(l.tags) = 0""", (now,))


def _m11_stars_per_space(c: sqlite3.Connection) -> None:
    """Your stars belong to a space, like the rest of what people give: each rating goes to every space that has an
    image with that content (root's when none has). The ratings table stays, unused, for one release."""
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT s.profile, 'stars', 'image', r.sha256, r.stars, r.at FROM ratings r
                 JOIN (SELECT DISTINCT profile, sha256 FROM images UNION SELECT 0, sha256 FROM ratings
                       WHERE sha256 NOT IN (SELECT sha256 FROM images)) s ON s.sha256 = r.sha256""")


def _m12_attribute_defs(c: sqlite3.Connection) -> None:
    """Attributes root defines in Settings, modules switched off, and where each user shows each attribute."""
    run(c, defined.TABLE)


def _m13_collections(c: sqlite3.Connection) -> None:
    """Collections move to attribute_values, like tags: a prompt's (its name, the alias column) and an image's own.
    The old columns stay as they were, unused, for one release: an earlier version still finds its collections there."""
    now = time.time()
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT profile, 'collection', 'prompt', hash, alias, coalesce(first_seen, ?) FROM prompts
                 WHERE alias IS NOT NULL AND alias != ''""", (now,))
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT profile, 'collection', 'image', sha256, collection, coalesce(at, ?) FROM image_labels
                 WHERE collection IS NOT NULL AND collection != ''""", (now,))


def _m14_attribute_off(c: sqlite3.Connection) -> None:
    """Single attributes root switches off for everyone."""
    run(c, defined.TABLE)


def _m15_notifications(c: sqlite3.Connection) -> None:
    """Devices that turned notifications on, and the events each user changed (notify.py)."""
    from . import notify
    run(c, notify.TABLE)


def _m16_submission_jobs(c: sqlite3.Connection) -> None:
    """A job's submission found by the job's id (the queue reads what each job gives its images). An index only."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_sub_prompt ON submissions(prompt_id)")


def _m17_engine_files(c: sqlite3.Connection) -> None:
    """Whose the engine's input and temporary files are (engine_files.py)."""
    from . import engine_files
    run(c, engine_files.TABLE)


def _m19_indexes(c: sqlite3.Connection) -> None:
    """Indexes for what grew slow in a large library: a model file's family, the newest durations, moves by batch and source."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_images_model_family ON images(model_file, family)")
    run(c, MORE_INDEXES)


def _m20_names_per_user(c: sqlite3.Connection) -> None:
    """Short names and notes belong to each user. What there was stays as what everyone starts with (user 0)."""
    for table, col in (("aliases", "alias"), ("notes", "note")):
        if "user" in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            continue
        c.execute(f"ALTER TABLE {table} RENAME TO {table}_old")
        c.execute(next(x for x in statements(SCHEMA) if f"CREATE TABLE IF NOT EXISTS {table} " in x))
        c.execute(f"INSERT INTO {table} (kind, name, {col}, user) SELECT kind, name, {col}, 0 FROM {table}_old")
        c.execute(f"DROP TABLE {table}_old")


def _m18_signed_out(c: sqlite3.Connection) -> None:
    """Sessions ended by signing out (users.py)."""
    run(c, SIGNED_OUT)


def _m21_one_job_state(c: sqlite3.Connection) -> None:
    """What was sent and is no longer waiting or running takes its end from the queue (or, when the queue has
    forgotten it, is marked as removed): from here on both are written together when a job ends (jobqueue)."""
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"submissions", "queue"} <= have:
        return
    c.execute("""UPDATE submissions SET status = 'done' WHERE status = 'queued'
                 AND prompt_id IN (SELECT id FROM queue WHERE state = 'done')""")
    c.execute("""UPDATE submissions SET status = 'error', error = coalesce((SELECT error FROM queue WHERE id = submissions.prompt_id), 'removed from the queue')
                 WHERE status = 'queued' AND coalesce(prompt_id, '') NOT IN (SELECT id FROM queue WHERE state IN ('waiting', 'running'))""")


def _m22_whose_job(c: sqlite3.Connection) -> None:
    """Each job sent remembers its space (taken from the queue for those still there), so an image is never matched
    with a job of another space that happened to send the same graph."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'submissions'").fetchone():
        return
    if "profile" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}:
        c.execute("ALTER TABLE submissions ADD COLUMN profile INTEGER NOT NULL DEFAULT 0")
    cols = lambda t: {r[1] for r in c.execute(f"PRAGMA table_info({t})")}
    if "profile" in cols("queue"):
        c.execute("UPDATE submissions SET profile = (SELECT profile FROM queue WHERE id = submissions.prompt_id) WHERE prompt_id IN (SELECT id FROM queue)")
    if "profile" in cols("images") and "profile" in cols("queue"):
        c.execute("""UPDATE submissions SET profile = (SELECT profile FROM images WHERE id = submissions.source_id)
                     WHERE source_id IN (SELECT id FROM images) AND coalesce(prompt_id, '') NOT IN (SELECT id FROM queue)""")


def _m23_captions_on_cards(c: sqlite3.Connection) -> None:
    """What a card's caption has always shown (prompt, model, LoRA, seed, steps, CFG, sampler, scheduler) became a
    choice per user. A user who arranged their attributes before has them stored as not on cards, when that was
    no choice at all: they are on, as the cards have shown them."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'attribute_show'").fetchone():
        return
    for user, attr, show in c.execute("SELECT user, attr, show FROM attribute_show WHERE attr IN ('prompt','model','lora','seed','steps','cfg','sampler','scheduler')").fetchall():
        try:
            s = json.loads(show)
        except ValueError:
            continue
        if isinstance(s, dict) and "card" in s:
            c.execute("UPDATE attribute_show SET show = ? WHERE user = ? AND attr = ?", (json.dumps({**s, "card": True}), user, attr))


def _m24_indexes(c: sqlite3.Connection) -> None:
    """Two indexes added to the schema after databases were made with it: an image deleted for good finds its
    moves, and the pages hear of new scores, without reading a whole table."""
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "moves" in have:
        c.execute("CREATE INDEX IF NOT EXISTS ix_moves_image ON moves(image_id)")
    if "scores" in have:
        c.execute("CREATE INDEX IF NOT EXISTS ix_scores_at ON scores(at)")


def _m25_inspections(c: sqlite3.Connection) -> None:
    """Inspect's tables: what checkers found, and the jobs still running."""
    from .inspection import store
    c.executescript(store.TABLE)


def _m26_jobs_follow_their_prompt(c: sqlite3.Connection) -> None:
    """Replaced by _m27 (kept so the migrations keep their numbers)."""


def _m27_attributes_on_the_prompt(c: sqlite3.Connection) -> None:
    """A prompt is the one place its collection, tags and other attributes set on the prompt live: jobs waiting to
    run no longer carry their own. A job's value goes to its prompt when the prompt has none, and the job drops it
    either way. Tags saying what was done to an image (enhanced-face...) stay with the job: they are its image's."""
    import json
    import time as _t
    from . import comfymeta
    rows = c.execute("""SELECT s.prompt_id, s.labels, s.profile, q.graph FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        WHERE q.state IN ('waiting', 'running') AND s.labels IS NOT NULL""").fetchall()
    for pid, given, profile, graph in rows:
        try:
            got, meta = json.loads(given), comfymeta.parse_graph(json.loads(graph))
        except Exception:  # noqa: BLE001 - a job we cannot read is left as it is
            continue
        h = meta.get("prompt_hash")
        if not isinstance(got, dict) or not h:
            continue
        keep = {}
        for k, v in got.items():
            on_prompt = k in ("collection", "tags") or c.execute(
                "SELECT 1 FROM attribute_values WHERE attr = ? AND kind = 'prompt' LIMIT 1", (k,)).fetchone()
            if not on_prompt:
                keep[k] = v
                continue
            vals = [x for x in (v if isinstance(v, list) else [v]) if x not in (None, "")]
            if k == "tags" and any(str(t).startswith("enhanced-") for t in vals):
                keep[k] = v
                vals = [t for t in vals if not str(t).startswith("enhanced-")]
            if vals and not c.execute("SELECT 1 FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                      (profile, k, h)).fetchone():
                remember_prompt(c, meta, profile)
                c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ?", (profile, k, h))
                c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'prompt', ?, ?, ?)",
                              [(profile, k, h, x, _t.time()) for x in vals])
        if keep != got:
            c.execute("UPDATE submissions SET labels = ? WHERE prompt_id = ?", (json.dumps(keep) if keep else None, pid))


def _m28_prompts_take_their_source(c: sqlite3.Connection) -> None:
    """Jobs queued from an image whose collection or tags were its own (an override) while their prompt had none:
    the prompt takes them from that image now, as a new job does (generate._takes), so the job's images go where
    their source is."""
    import time as _t
    from . import comfymeta
    rows = c.execute("""SELECT q.graph, q.profile, i.sha256 FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        JOIN images i ON i.id = s.source_id WHERE q.state IN ('waiting', 'running')""").fetchall()
    for graph, profile, sha in rows:
        try:
            meta = comfymeta.parse_graph(json.loads(graph))
        except Exception:  # noqa: BLE001 - a job we cannot read is left as it is
            continue
        h = meta.get("prompt_hash")
        if not h:
            continue
        for attr in ("collection", "tags"):
            own = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ? AND value IS NOT NULL",
                                           (profile, attr, sha))]
            if attr == "tags":
                own = [t for t in own if not str(t).startswith("enhanced-")]
            if own and not c.execute("SELECT 1 FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                     (profile, attr, h)).fetchone():
                remember_prompt(c, meta, profile)
                c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'prompt', ?, ?, ?)",
                              [(profile, attr, h, v, _t.time()) for v in own])


def _m29_counts_leftovers(c: sqlite3.Connection) -> None:
    """What earlier ways of counting left behind: the ch_ triggers and their table, and counts kept before they were
    per space (made again, per space, by counts.setup)."""
    for (name,) in c.execute(r"SELECT name FROM sqlite_master WHERE type = 'trigger' AND name LIKE 'ch\_%' ESCAPE '\'").fetchall():
        c.execute(f"DROP TRIGGER {name}")
    c.execute("DROP TABLE IF EXISTS changed")
    if c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'counts'").fetchone() and "profile" not in {r[1] for r in c.execute("PRAGMA table_info(counts)")}:
        c.execute("DROP TABLE counts")


def _m30_job_values_on_the_queued_row(c: sqlite3.Connection) -> None:
    """What a job gives its image of its own (stars, tags saying what was done to it, an attribute set on images)
    was kept in its submission. A job waiting or running keeps them as the own values of its queued row now
    (jobvalues.py), like any image's. The submission's column goes."""
    import time as _t
    if "labels" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}:
        return
    rows = c.execute("""SELECT s.prompt_id, s.labels, q.profile FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        WHERE q.state IN ('waiting', 'running') AND s.labels IS NOT NULL ORDER BY s.id""").fetchall()
    for pid, given, profile in rows:
        try:
            got = json.loads(given)
        except ValueError:
            continue
        if not isinstance(got, dict):
            continue
        for attr, v in got.items():
            vals = v if isinstance(v, list) else [v]
            if attr == "collection" or (attr == "tags" and not any(str(t).startswith("enhanced-") for t in vals)):
                continue  # the prompt's (migration 27 gave them to it)
            c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ?", (profile, attr, "job-" + pid))
            for x in vals:
                if isinstance(x, (str, int, float)) and x != "":
                    c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'image', ?, ?, ?)",
                              (profile, attr, "job-" + pid, x, _t.time()))
    c.execute("ALTER TABLE submissions DROP COLUMN labels")


def _m31_enhanced_is_an_attribute(c: sqlite3.Connection) -> None:
    """How an image was enhanced was a tag of its own (enhanced-face), which made all its tags its own. It is an
    attribute now (Enhanced: face). Its other own tags stay only when they differ from its prompt's: an image that
    had them just to hold the enhanced tag follows its prompt's tags again."""
    import time as _t
    rows = c.execute("SELECT DISTINCT profile, target FROM attribute_values WHERE attr = 'tags' AND kind = 'image' AND value LIKE 'enhanced-%'").fetchall()
    for profile, sha in rows:
        own = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ? AND value IS NOT NULL ORDER BY rowid",
                                       (profile, sha))]
        done = [t[len("enhanced-"):] for t in own if str(t).startswith("enhanced-")]
        rest = [t for t in own if not str(t).startswith("enhanced-")]
        if done[-1:] and done[-1]:
            c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'enhanced', 'image', ?, ?, ?)", (profile, sha, done[-1], _t.time()))
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ? AND value LIKE 'enhanced-%'", (profile, sha))
        h = c.execute("SELECT prompt_hash FROM images WHERE profile = ? AND sha256 = ?", (profile, sha)).fetchone()
        theirs = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                          (profile, h[0]))] if h and h[0] else []
        if {str(t).lower() for t in rest} == {str(t).lower() for t in theirs}:
            c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ?", (profile, sha))


MIGRATIONS = [_m1_before_versions, _m2_pref_paths, _m3_labels, _m4_queue, _m5_trash, _m6_profiles, _m7_labels_per_space, _m8_downloads, _m9_model_info,
              _m10_attribute_values, _m11_stars_per_space, _m12_attribute_defs,
              _m13_collections, _m14_attribute_off, _m15_notifications,
              _m16_submission_jobs, _m17_engine_files, _m18_signed_out, _m19_indexes, _m20_names_per_user, _m21_one_job_state, _m22_whose_job, _m23_captions_on_cards, _m24_indexes,
              _m25_inspections, _m26_jobs_follow_their_prompt, _m27_attributes_on_the_prompt, _m28_prompts_take_their_source,
              _m29_counts_leftovers, _m30_job_values_on_the_queued_row, _m31_enhanced_is_an_attribute]


def _no_id_reuse(c: sqlite3.Connection) -> None:
    """Databases made before AUTOINCREMENT reuse the highest ids after a delete, so a newer image
    could take a deleted one's id (and its cached thumbnail). Rebuild the table, keeping every id."""
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='images'").fetchone()[0]
    if "AUTOINCREMENT" in sql.upper():
        return
    cols = ",".join(r["name"] for r in c.execute("PRAGMA table_info(images)"))
    # the highest id ever used, as far as anything still remembers it
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    top = max(c.execute(f"SELECT coalesce(max({col}), 0) FROM {table}").fetchone()[0]
              for table, col in (("images", "id"), ("moves", "image_id"), ("submissions", "source_id")) if table in have)
    c.execute("ALTER TABLE images RENAME TO images_old")
    for kind, name in c.execute("SELECT type, name FROM sqlite_master WHERE tbl_name='images_old' AND type IN ('index', 'trigger') AND sql IS NOT NULL").fetchall():
        c.execute(f"DROP {kind.upper()} IF EXISTS {name}")  # they went with the old table: made again on the new one
    c.execute(next(x for x in statements(SCHEMA) if "CREATE TABLE IF NOT EXISTS images" in x))
    c.execute(f"INSERT INTO images({cols}) SELECT {cols} FROM images_old")
    c.execute("DROP TABLE images_old")
    if "settings" in have:
        c.execute("DELETE FROM settings WHERE key = 'counts_version'")  # filled without the counting triggers: counted again
    c.execute("DELETE FROM sqlite_sequence WHERE name='images'")
    c.execute("INSERT INTO sqlite_sequence(name, seq) VALUES ('images', ?)", (top,))


def settle(ok: bool) -> None:
    """End whatever this thread's connection left open: kept when the work went well, undone when it failed.
    Nothing stays open for the next piece of work on this thread to commit by accident, or to hold the write lock."""
    c = getattr(_local, "conn", None)
    if c is not None and c.in_transaction:
        c.commit() if ok else c.rollback()


def owned(fn):
    """fn as one piece of work on the database: all of what it wrote and did not commit itself is kept if it
    returns, and undone if it raises. Every route, listener and worker round runs this way."""
    import functools

    @functools.wraps(fn)
    def work(*a, **kw):
        try:
            out = fn(*a, **kw)
        except BaseException:
            settle(False)
            raise
        settle(True)
        return out
    return work


def tune(c: sqlite3.Connection) -> None:
    """The planner's figures brought up to date (at start, after a scan): with them it picks the right index as
    the library grows. A sample is enough; it takes milliseconds."""
    try:
        c.execute("PRAGMA analysis_limit=1000")
        c.execute("PRAGMA optimize=0x10002")
        c.commit()
    except sqlite3.OperationalError:  # busy: next time
        pass


def media_url(kind: str, iid: int, sha: str) -> str:
    """/thumb or /file URL that names the content too: a browser cache can never show another image."""
    return f"/{kind}/{iid}?v={sha[:12]}"


def get_setting(c: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(c: sqlite3.Connection, key: str, value) -> None:
    c.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


_DIGITS = re.compile(r"\d+")


@functools.lru_cache(maxsize=65536)  # a library has few distinct names (models, samplers...), each sorted many times
def natkey(text):
    """A text's key for natural order: letters without case, and each run of digits by its value, so "img2" comes
    before "img10" and "1.1" before "2". NULL stays NULL (last, wherever it is sorted)."""
    if text is None:
        return None
    return _DIGITS.sub(lambda m: f"{len(m.group().lstrip('0')) or 1:02d}{m.group().lstrip('0') or '0'}", str(text).casefold())


def connect() -> sqlite3.Connection:
    """One connection per thread."""
    c = getattr(_local, "conn", None)
    if c is None:
        assert _path is not None, "db.init() first"
        c = sqlite3.connect(_path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA cache_size=-65536")     # 64 MB of pages kept per connection (the default is 2 MB)
        c.execute("PRAGMA mmap_size=1073741824")  # the file read through the system's own cache
        c.execute("PRAGMA temp_store=MEMORY")
        c.create_function("natkey", 1, natkey, deterministic=True)  # text in natural order (sorting.py)
        _local.conn = c
    return c


META_COLS = ("family", "model", "model_file", "seed", "steps", "cfg", "sampler", "scheduler", "denoise",
             "positive", "positive_g", "positive_l", "negative", "prompt_hash")


def meta_values(meta: dict | None) -> dict:
    """Image columns for a parse result (or the empty set when there is no metadata)."""
    if not meta:
        return {k: None for k in META_COLS} | {"loras_json": None, "lora_names": None, "has_meta": 0}
    v = {k: meta.get(k) for k in META_COLS}
    shorts = [l["short"] for l in meta.get("loras", [])]
    v["loras_json"] = json.dumps(meta.get("loras", []))
    v["lora_names"] = ("|" + "|".join(shorts) + "|") if shorts else ""
    v["has_meta"] = 1
    return v


def remember_prompt(c: sqlite3.Connection, meta: dict | None, profile: int | None = None) -> None:
    """The prompt, known to the space its image is in (the request's when not given)."""
    if meta and meta.get("prompt_hash"):
        from . import users
        c.execute("INSERT OR IGNORE INTO prompts(profile,hash,text,negative,first_seen) VALUES (?,?,?,?,?)",
                  (users.profile_id() if profile is None else profile, meta["prompt_hash"], meta["positive"], meta.get("negative"), time.time()))


def _own(c: sqlite3.Connection, table: str, col: str) -> dict[tuple[str, str], str]:
    """A user's own, over what everyone starts with; one they emptied is none for them."""
    from . import users
    rows = c.execute(f"SELECT kind, name, {col} AS v FROM {table} WHERE user IN (0, ?) ORDER BY user", (users.me(),))
    return {k: v for k, v in {(r["kind"], r["name"]): r["v"] for r in rows}.items() if v}


def _set_own(c: sqlite3.Connection, table: str, col: str, kind: str, name: str, value: str) -> None:
    from . import users
    me = users.me()
    if value or (me and c.execute(f"SELECT 1 FROM {table} WHERE kind = ? AND name = ? AND user = 0", (kind, name)).fetchone()):
        c.execute(f"INSERT INTO {table} (kind, name, {col}, user) VALUES (?, ?, ?, ?) ON CONFLICT (kind, name, user) DO UPDATE SET {col} = excluded.{col}",
                  (kind, name, value, me))  # '' over a starting value: none for this user
    else:
        c.execute(f"DELETE FROM {table} WHERE kind = ? AND name = ? AND user = ?", (kind, name, me))
    c.commit()


def aliases(c: sqlite3.Connection) -> dict[tuple[str, str], str]:
    """The short names the request's user gave models and LoRAs."""
    return _own(c, "aliases", "alias")


def set_alias(c: sqlite3.Connection, kind: str, name: str, alias: str) -> None:
    _set_own(c, "aliases", "alias", kind, name, alias.strip())


def notes(c: sqlite3.Connection) -> dict[tuple[str, str], str]:
    return _own(c, "notes", "note")


def set_note(c: sqlite3.Connection, kind: str, name: str, note: str) -> None:
    _set_own(c, "notes", "note", kind, name, note.strip())


def know_prompts(c: sqlite3.Connection, profile: int, hashes: list[str]) -> None:
    """These prompts, known to a space that has not seen them itself (an image moved in from another space):
    their text, with no name or tags of the other space's."""
    for h in hashes:
        c.execute("""INSERT OR IGNORE INTO prompts (profile, hash, text, negative, first_seen)
                     SELECT ?, hash, text, negative, ? FROM prompts WHERE hash = ? LIMIT 1""", (profile, time.time(), h))


def prompt_aliases(c: sqlite3.Connection, profile: int | None = None) -> dict[str, str]:
    """The names a space gave its prompts (the request's space when not given)."""
    from . import users
    P = users.profile_id() if profile is None else profile
    from . import labels
    return labels.prompt_names(c, P)
