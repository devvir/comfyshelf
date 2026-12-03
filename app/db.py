"""SQLite storage. One file in DATA_DIR; safe to delete (a rescan rebuilds everything but aliases)."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,  -- never reused: a page loaded earlier can't point at another image
  sha256      TEXT NOT NULL,
  size        INTEGER NOT NULL,
  mtime_ns    INTEGER NOT NULL,
  path        TEXT NOT NULL UNIQUE,
  missing     INTEGER NOT NULL DEFAULT 0,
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
  family      TEXT                -- model family of the workflow (anatomy.FAMILIES): sdxl, flux, chroma...
);
CREATE INDEX IF NOT EXISTS ix_images_sha ON images(sha256);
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
DROP INDEX IF EXISTS ix_images_prompt;
DROP INDEX IF EXISTS ix_images_model;


CREATE TABLE IF NOT EXISTS prompts (
  hash       TEXT PRIMARY KEY,    -- full sha256; names use the first 8 characters
  text       TEXT,
  negative   TEXT,
  alias      TEXT,                -- several prompts may share one alias (= one folder)
  first_seen REAL
);
CREATE INDEX IF NOT EXISTS ix_prompts_alias ON prompts(alias);

CREATE TABLE IF NOT EXISTS aliases (   -- short names for models, LoRAs, VAEs, text encoders
  kind  TEXT NOT NULL,                 -- model | lora | vae | text_encoder
  name  TEXT NOT NULL,                 -- file name without extension
  alias TEXT NOT NULL,
  PRIMARY KEY (kind, name)
);

CREATE TABLE IF NOT EXISTS ratings (   -- your stars for an image, by content: they survive moves and rescans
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

CREATE TABLE IF NOT EXISTS notes (     -- a few words of your own about a model, LoRA, VAE, text encoder or prompt
  kind TEXT NOT NULL,                  -- model | lora | vae | text_encoder | prompt
  name TEXT NOT NULL,                  -- file name without extension, or the prompt hash
  note TEXT NOT NULL,
  PRIMARY KEY (kind, name)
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
  error      TEXT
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
CREATE INDEX IF NOT EXISTS ix_sub_sig ON submissions(gen_sig);
CREATE INDEX IF NOT EXISTS ix_sub_status ON submissions(status);

CREATE TABLE IF NOT EXISTS moves (
  id INTEGER PRIMARY KEY, image_id INTEGER, src TEXT, dst TEXT, at REAL, batch TEXT
);
-- what the sidebar counts changed, per table: bumped by these triggers, so each count is kept until a table it
-- reads changes (facets.py)
CREATE TABLE IF NOT EXISTS changed (tbl TEXT PRIMARY KEY, n INTEGER NOT NULL);
DROP TABLE IF EXISTS changes;
INSERT OR IGNORE INTO changed VALUES ('images', 0), ('prompts', 0), ('aliases', 0), ('ratings', 0), ('scores', 0), ('auto', 0);
CREATE TRIGGER IF NOT EXISTS ch_images_ins AFTER INSERT ON images BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'images'; END;
CREATE TRIGGER IF NOT EXISTS ch_images_upd AFTER UPDATE ON images WHEN OLD.missing IS NOT NEW.missing OR OLD.has_meta IS NOT NEW.has_meta OR OLD.made_at IS NOT NEW.made_at OR OLD.sha256 IS NOT NEW.sha256 OR OLD.model IS NOT NEW.model OR OLD.steps IS NOT NEW.steps OR OLD.cfg IS NOT NEW.cfg OR OLD.seed IS NOT NEW.seed OR OLD.sampler IS NOT NEW.sampler OR OLD.scheduler IS NOT NEW.scheduler OR OLD.lora_names IS NOT NEW.lora_names OR OLD.prompt_hash IS NOT NEW.prompt_hash
  BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'images'; END;
CREATE TRIGGER IF NOT EXISTS ch_images_del AFTER DELETE ON images BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'images'; END;
CREATE TRIGGER IF NOT EXISTS ch_prompts_ins AFTER INSERT ON prompts BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'prompts'; END;
CREATE TRIGGER IF NOT EXISTS ch_prompts_upd AFTER UPDATE ON prompts BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'prompts'; END;
CREATE TRIGGER IF NOT EXISTS ch_prompts_del AFTER DELETE ON prompts BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'prompts'; END;
CREATE TRIGGER IF NOT EXISTS ch_aliases_ins AFTER INSERT ON aliases BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'aliases'; END;
CREATE TRIGGER IF NOT EXISTS ch_aliases_upd AFTER UPDATE ON aliases BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'aliases'; END;
CREATE TRIGGER IF NOT EXISTS ch_aliases_del AFTER DELETE ON aliases BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'aliases'; END;
CREATE TRIGGER IF NOT EXISTS ch_ratings_ins AFTER INSERT ON ratings BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'ratings'; END;
CREATE TRIGGER IF NOT EXISTS ch_ratings_upd AFTER UPDATE ON ratings BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'ratings'; END;
CREATE TRIGGER IF NOT EXISTS ch_ratings_del AFTER DELETE ON ratings BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'ratings'; END;
CREATE TRIGGER IF NOT EXISTS ch_scores_ins AFTER INSERT ON scores BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'scores'; END;
CREATE TRIGGER IF NOT EXISTS ch_scores_upd AFTER UPDATE ON scores BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'scores'; END;
CREATE TRIGGER IF NOT EXISTS ch_scores_del AFTER DELETE ON scores BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'scores'; END;
CREATE TRIGGER IF NOT EXISTS ch_auto_ins AFTER INSERT ON auto BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'auto'; END;
CREATE TRIGGER IF NOT EXISTS ch_auto_upd AFTER UPDATE ON auto BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'auto'; END;
CREATE TRIGGER IF NOT EXISTS ch_auto_del AFTER DELETE ON auto BEGIN UPDATE changed SET n = n + 1 WHERE tbl = 'auto'; END;
"""

DEFAULT_ALIASES = [
    ("lora", "dmd2_sdxl_4step_lora", "dmd2"),
    ("lora", "dmd2_sdxl_4step_lora_fp16", "dmd2"),
]

_local = threading.local()
_path: Path | None = None


def init(path: Path) -> None:
    global _path
    _path = path
    c = connect()
    c.executescript(SCHEMA)
    cols = {r["name"] for r in c.execute("PRAGMA table_info(images)")}
    if "gen_sig" not in cols:  # added with the ComfyUI integration; filled by reindex.migrate()
        c.execute("ALTER TABLE images ADD COLUMN gen_sig TEXT")
    if "family" not in cols:  # added with support for other model families; filled by reindex.migrate()
        c.execute("ALTER TABLE images ADD COLUMN family TEXT")
    sub = {r["name"] for r in c.execute("PRAGMA table_info(submissions)")}
    if "kind" not in sub:  # what sent the job (task | enhance | auto) and which submit it was part of
        c.execute("ALTER TABLE submissions ADD COLUMN kind TEXT")
        c.execute("ALTER TABLE submissions ADD COLUMN batch TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS ix_sub_batch ON submissions(batch)")
    _no_id_reuse(c)
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='aliases'").fetchone()[0]
    if "CHECK" in sql:  # it only allowed models and LoRAs
        c.executescript("""ALTER TABLE aliases RENAME TO aliases_old;
                           CREATE TABLE aliases (kind TEXT NOT NULL, name TEXT NOT NULL, alias TEXT NOT NULL, PRIMARY KEY (kind, name));
                           INSERT INTO aliases SELECT kind, name, alias FROM aliases_old; DROP TABLE aliases_old;""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_images_sig ON images(gen_sig)")
    c.executescript(SCHEMA)  # indexes and triggers a rebuilt table above lost
    c.executemany("INSERT OR IGNORE INTO aliases(kind,name,alias) VALUES (?,?,?)", DEFAULT_ALIASES)
    c.commit()


def _no_id_reuse(c: sqlite3.Connection) -> None:
    """Databases made before AUTOINCREMENT reuse the highest ids after a delete, so a newer image
    could take a deleted one's id (and its cached thumbnail). Rebuild the table, keeping every id."""
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='images'").fetchone()[0]
    if "AUTOINCREMENT" in sql.upper():
        return
    cols = ",".join(r["name"] for r in c.execute("PRAGMA table_info(images)"))
    # the highest id ever used, as far as anything still remembers it
    top = c.execute("""SELECT max(coalesce((SELECT max(id) FROM images), 0), coalesce((SELECT max(image_id) FROM moves), 0),
                                  coalesce((SELECT max(source_id) FROM submissions), 0))""").fetchone()[0]
    c.execute("ALTER TABLE images RENAME TO images_old")
    for kind, name in c.execute("SELECT type, name FROM sqlite_master WHERE tbl_name='images_old' AND type IN ('index', 'trigger') AND sql IS NOT NULL").fetchall():
        c.execute(f"DROP {kind.upper()} IF EXISTS {name}")  # they went with the old table: made again on the new one
    c.executescript(SCHEMA)
    c.execute(f"INSERT INTO images({cols}) SELECT {cols} FROM images_old")
    c.execute("DROP TABLE images_old")
    c.execute("DELETE FROM sqlite_sequence WHERE name='images'")
    c.execute("INSERT INTO sqlite_sequence(name, seq) VALUES ('images', ?)", (top,))
    c.commit()


def changes(c: sqlite3.Connection, *tables: str) -> tuple:
    """Numbers that grow whenever these tables change in what the sidebar counts (images, prompts, aliases, ratings,
    scores, auto): the triggers in SCHEMA keep them."""
    got = dict(c.execute(f"SELECT tbl, n FROM changed WHERE tbl IN ({','.join('?' * len(tables))})", tables).fetchall())
    return tuple(got.get(t, 0) for t in tables)


def media_url(kind: str, iid: int, sha: str) -> str:
    """/thumb or /file URL that names the content too: a browser cache can never show another image."""
    return f"/{kind}/{iid}?v={sha[:12]}"


def get_setting(c: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(c: sqlite3.Connection, key: str, value) -> None:
    c.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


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


def remember_prompt(c: sqlite3.Connection, meta: dict | None) -> None:
    if meta and meta.get("prompt_hash"):
        c.execute("INSERT OR IGNORE INTO prompts(hash,text,negative,first_seen) VALUES (?,?,?,?)",
                  (meta["prompt_hash"], meta["positive"], meta.get("negative"), time.time()))


def aliases(c: sqlite3.Connection) -> dict[tuple[str, str], str]:
    return {(r["kind"], r["name"]): r["alias"] for r in c.execute("SELECT kind,name,alias FROM aliases")}


def notes(c: sqlite3.Connection) -> dict[tuple[str, str], str]:
    return {(r["kind"], r["name"]): r["note"] for r in c.execute("SELECT kind,name,note FROM notes")}


def set_note(c: sqlite3.Connection, kind: str, name: str, note: str) -> None:
    if note.strip():
        c.execute("INSERT INTO notes(kind,name,note) VALUES (?,?,?) ON CONFLICT(kind,name) DO UPDATE SET note=excluded.note", (kind, name, note.strip()))
    else:
        c.execute("DELETE FROM notes WHERE kind=? AND name=?", (kind, name))
    c.commit()


def prompt_aliases(c: sqlite3.Connection) -> dict[str, str]:
    return {r["hash"]: r["alias"] for r in c.execute("SELECT hash,alias FROM prompts WHERE alias IS NOT NULL AND alias != ''")}
