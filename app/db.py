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

from .states import IMG

from .attributes import defined, storage

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,  -- never reused: a page loaded earlier can't point at another image
  sha256      TEXT NOT NULL,
  size        INTEGER NOT NULL,
  mtime_ns    INTEGER NOT NULL,
  path        TEXT NOT NULL UNIQUE,
  missing     INTEGER NOT NULL DEFAULT 0, -- 1: the file is gone; 2: in the trash (path is there; origin where it was)
  owner       TEXT,                       -- an extension's own (missing = 4, owned.py): which extension's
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
  profile     INTEGER NOT NULL DEFAULT 0, -- whose space it is in (profiles.id; 0: root's own)
  gen_w       INTEGER,            -- the size it was generated at, where a later pass enlarged it (made.py); NULL: the file's
  gen_h       INTEGER,
  job         TEXT,               -- the job that made it (queue.id), when one of ComfyShelf's did: its artifacts are that job's
  kind        TEXT NOT NULL DEFAULT 'images', -- images | videos (media.py): from the file's name, or a job's workflow
  duration    REAL                -- a video's length in seconds, read when it is added (background/durations.py fills
                                  -- what is missing); NULL: a picture, or not read yet; -1: a video that cannot be read
);
CREATE INDEX IF NOT EXISTS ix_images_job ON images(job);
CREATE INDEX IF NOT EXISTS ix_images_kind ON images(profile, kind);
CREATE TABLE IF NOT EXISTS artifacts (   -- what a job kept along the way, outside the gallery (artifacts.py)
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  job       TEXT NOT NULL,        -- the job whose image they belong to (images.job)
  kind      TEXT NOT NULL,        -- step: a picture a Keep as artifact node saved | original: the image an enhancement started from | extended: the video an extension started from
  label     TEXT NOT NULL,        -- what it shows ("Before hires pass", "Original")
  ord       INTEGER NOT NULL DEFAULT 0,  -- their order: originals first, then the steps as the job ran them
  path      TEXT NOT NULL,        -- its file, under the output folder's .artifacts/
  sha256    TEXT,
  width     INTEGER, height INTEGER,
  made_at   REAL,
  profile   INTEGER NOT NULL DEFAULT 0,
  graph_json TEXT,                -- an original's own workflow (what made it), as its image had it
  source_path TEXT,               -- an original's: where its file was in the gallery (Undo extension puts it back there)
  source_job  TEXT                -- an original's: the job its image had (its own artifacts go back to it)
);
CREATE INDEX IF NOT EXISTS ix_artifacts_job ON artifacts(job, ord);
CREATE INDEX IF NOT EXISTS ix_artifacts_sha ON artifacts(sha256);
CREATE TABLE IF NOT EXISTS prompt_rewrites (   -- the prompt helper's rewrites (app/prompting): later ones learn from them
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  profile   INTEGER NOT NULL DEFAULT 0,
  style     TEXT NOT NULL,          -- how it was written (app/prompting/styles): natural, tags, video...
  source    TEXT NOT NULL,          -- what was asked for, in any language
  examples  INTEGER NOT NULL DEFAULT 0,  -- how many past rewrites it was given as examples
  job       TEXT,                   -- the engine job that writes it
  state     TEXT NOT NULL DEFAULT 'waiting',  -- waiting | done | failed
  result    TEXT,                   -- what the language model wrote
  final     TEXT,                   -- the prompt finally used: the result, or the user's correction of it
  error     TEXT,
  at        REAL,
  told      TEXT                    -- the instructions the language model was given
);
CREATE TABLE IF NOT EXISTS segmented (id INTEGER PRIMARY KEY AUTOINCREMENT, profile INTEGER NOT NULL, source INTEGER, beside TEXT NOT NULL,  -- a long video worked on in pieces (segments.py)
    what TEXT, keep INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL, state TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS segmented_parts (job TEXT PRIMARY KEY, of INTEGER NOT NULL, n INTEGER NOT NULL, head INTEGER NOT NULL,  -- each piece's job: the frames dropped at its start, those kept, its video once made
    kept INTEGER NOT NULL, rate REAL NOT NULL, image INTEGER);
CREATE INDEX IF NOT EXISTS segmented_parts_of ON segmented_parts(of);
CREATE TABLE IF NOT EXISTS owned_jobs (job TEXT PRIMARY KEY, owner TEXT NOT NULL, profile INTEGER NOT NULL, at REAL NOT NULL);  -- jobs that make a picture for an extension (owned.py)
CREATE TABLE IF NOT EXISTS texts (             -- what a space changed of the texts ComfyShelf tells a model (app/texts)
    profile INTEGER NOT NULL, of TEXT NOT NULL, entry TEXT NOT NULL,   -- of: the set's id
    own INTEGER NOT NULL DEFAULT 0, label TEXT, grp TEXT,              -- own: added by the user
    vals TEXT NOT NULL DEFAULT '{}', off INTEGER NOT NULL DEFAULT 0,   -- vals: only what differs from ComfyShelf's
    at REAL NOT NULL, PRIMARY KEY (profile, of, entry)
);
CREATE INDEX IF NOT EXISTS ix_rewrites_style ON prompt_rewrites(profile, style, id);
CREATE INDEX IF NOT EXISTS ix_rewrites_job ON prompt_rewrites(job);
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
CREATE INDEX IF NOT EXISTS images_owner ON images(profile, owner, id) WHERE owner IS NOT NULL;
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

CREATE TABLE IF NOT EXISTS looks (     -- what each measure of likeness keeps of an image, by content (see looks/)
  sha256  TEXT NOT NULL,
  measure TEXT NOT NULL,               -- the measure: a file in app/looks
  v       BLOB NOT NULL,               -- its value (empty: nothing could be said of the file)
  at      REAL,
  PRIMARY KEY (sha256, measure)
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

CREATE TABLE IF NOT EXISTS orders (   -- what was asked for many files at once (orders/): stored as asked, and made into jobs by a worker, some files at a time. Gone once it is all in the queue
  id       INTEGER PRIMARY KEY,
  kind     TEXT NOT NULL,                  -- whose work it is: a module of app/orders/
  profile  INTEGER NOT NULL DEFAULT 0,     -- the space it was asked in
  user     INTEGER,                        -- who asked (users.id)
  sources  TEXT NOT NULL,                  -- the files, in order (JSON)
  request  TEXT NOT NULL,                  -- the rest of the request, as it came (JSON)
  total    INTEGER NOT NULL,               -- how many files
  done     INTEGER NOT NULL DEFAULT 0,     -- how many were worked out
  place    REAL,                           -- at the top of the queue: its next job's place in line, and
  step     REAL,                           -- how far apart its jobs are. NULL: at the end
  outcome  TEXT,                           -- what became of those done (JSON: orders.Outcome)
  created_at REAL
);

CREATE TABLE IF NOT EXISTS submissions (   -- jobs sent to ComfyUI
  id         INTEGER PRIMARY KEY,
  prompt_id  TEXT,                         -- ComfyUI's id
  gen_sig    TEXT NOT NULL,                -- signature of the graph sent (see workflow.signature)
  source_id  INTEGER,                      -- image it was made from
  seed       INTEGER,
  created    REAL,
  status     TEXT NOT NULL DEFAULT 'queued',  -- queued | done | error
  error      TEXT,
  kind       TEXT,                         -- what sent it: task | enhance | auto | extend | apply
  source_artifact INTEGER,                 -- the artifact it was made from (an extension tried again from the video before)
  batch      TEXT,                         -- the submit it was part of
  profile    INTEGER NOT NULL DEFAULT 0,   -- the space it was sent from: its images are found among that space's only
  keep_source INTEGER NOT NULL DEFAULT 0,  -- an enhancement's choice: its original stays in the gallery (an artifact either way)
  what       TEXT                          -- what was done to its source, said in the source's artifact label (Face, Smoother motion)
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
  finished   REAL,
  card       TEXT                       -- the kind of card that ran it ("Arc Pro B70"); NULL: one engine, or not known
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
  user        INTEGER,                  -- who queued it (users.id)
  engine      TEXT,                     -- the engine it was handed to (engines.py): gpu0, gpu1...
  pin         TEXT,                     -- the engine root said it runs on (Run on); NULL: any
  skips       INTEGER NOT NULL DEFAULT 0,  -- how often a job behind it was taken first (dispatch.py)
  why         TEXT,                     -- why it was taken ahead of others, as the Queue says it
  retried     INTEGER NOT NULL DEFAULT 0,  -- it ran out of memory on one card and was given to another (once)
  care        TEXT,                     -- what it was given to better its chances each time it was tried again, in order (care.py)
  inputs      TEXT,                     -- the pictures it needs: handed to the engine with it (JSON pairs of path and name)
  lane        TEXT,                     -- side: a quick job for the side engines (side.py); NULL: the cards'
  given       TEXT,                     -- a failed job: the values it was given (jobvalues.taken), its own again when it is queued again (failed.py)
  task        TEXT,                     -- what the job does, as the Queue names it: Extend, Redraw, Enhance · Face, Image to video, Canvas...
  -- no longer used (0054: kept in job_info, whose rows are small). Left in place: dropping them rewrites every row
  summary     TEXT,
  job_sig     TEXT,
  k_model TEXT, k_w INTEGER, k_h INTEGER, k_steps INTEGER,
  as_image    TEXT,
  kid         INTEGER                   -- what its time depends on (job_keys.kid), once it is read (queue.describe); NULL: not read yet
);
CREATE TABLE IF NOT EXISTS job_keys (    -- each model, size and steps a job's time depends on, numbered: the queue's line holds the number (ix_queue_ahead)
  kid INTEGER PRIMARY KEY,
  k   TEXT NOT NULL UNIQUE               -- [model, width, height, steps] (JSON), as job_info.d_key
);
CREATE TABLE IF NOT EXISTS run_counts (   -- what each space's jobs made since the queue was last empty (jobqueue._emptied says it, then starts again)
  profile INTEGER PRIMARY KEY,
  done    INTEGER NOT NULL DEFAULT 0,
  failed  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS job_info (   -- what a job in line is, read from its graph once (queue.describe): a job's graph never changes
  id       TEXT PRIMARY KEY,             -- the job's (queue.id)
  summary  TEXT NOT NULL,                -- as the Queue shows it (JSON)
  job_sig  TEXT,                         -- what it makes (workflow.signature): the same job, the same image
  k_model  TEXT, k_w INTEGER, k_h INTEGER, k_steps INTEGER,  -- what its time depends on (queue.Estimator)
  as_image TEXT,                         -- what its image will have, as the images table's columns (JSON): its card while it waits (waiting.py)
  -- what the Queue's list is sorted, grouped and searched by (jobdims.py): as the job's files say it, never an alias
  d_prompt TEXT, d_model TEXT, d_loras TEXT, d_size TEXT, d_settings TEXT, d_seed TEXT, d_key TEXT, d_family TEXT, d_source TEXT, d_text TEXT, d_hash TEXT,
  d_task TEXT
);
CREATE INDEX IF NOT EXISTS ix_job_info_key ON job_info(id, k_model, k_w, k_h, k_steps, job_sig);  -- the time the queue takes, summed (queue.snapshot)
CREATE INDEX IF NOT EXISTS ix_job_info_sig ON job_info(job_sig, id);  -- jobs that make the same image
CREATE INDEX IF NOT EXISTS ix_job_info_k ON job_info(k_model, k_w, k_h, k_steps);  -- the time every job takes, summed without the queue (queue._whole)
CREATE INDEX IF NOT EXISTS ix_job_info_d_prompt ON job_info(d_prompt);
CREATE INDEX IF NOT EXISTS ix_job_info_d_model ON job_info(d_model);
CREATE INDEX IF NOT EXISTS ix_job_info_d_loras ON job_info(d_loras);
CREATE INDEX IF NOT EXISTS ix_job_info_d_size ON job_info(d_size);
CREATE INDEX IF NOT EXISTS ix_job_info_d_settings ON job_info(d_settings);
CREATE INDEX IF NOT EXISTS ix_job_info_d_seed ON job_info(d_seed);
CREATE INDEX IF NOT EXISTS ix_job_info_d_key ON job_info(d_key);
CREATE INDEX IF NOT EXISTS ix_job_info_d_family ON job_info(d_family);
CREATE INDEX IF NOT EXISTS ix_job_info_d_source ON job_info(d_source);
CREATE INDEX IF NOT EXISTS ix_job_info_d_hash ON job_info(d_hash);
CREATE INDEX IF NOT EXISTS ix_job_info_d_task ON job_info(d_task);
CREATE TABLE IF NOT EXISTS needs (       -- the most memory a set of models took on a card (dispatch.py): learned from jobs that ran
  models TEXT PRIMARY KEY,               -- the model files, sorted, one per line
  peak   INTEGER NOT NULL,               -- bytes
  at     REAL,
  ram         INTEGER                   -- the machine's memory its engine's process held after it, in bytes (NULL: not seen yet)
);
CREATE TABLE IF NOT EXISTS steps_seen (  -- where in a job the machine's memory is taken (steps.py): the steps of the last job with these models at this size
  models TEXT PRIMARY KEY,               -- as in needs
  steps  TEXT NOT NULL,                  -- JSON: each node's id and kind, when it began, what the engine held then and at most meanwhile
  at     REAL
);
CREATE INDEX IF NOT EXISTS ix_queue_state ON queue(state, position);
CREATE INDEX IF NOT EXISTS ix_queue_line ON queue(state, position, id);  -- the jobs in line, their ids from the index alone (the rows hold workflows; these columns come before them, so building it reads no workflow)
-- the line with what each job's time depends on: a job's place in line and the work ahead of it, counted from this index alone (queue._ahead)
CREATE INDEX IF NOT EXISTS ix_queue_ahead ON queue(state, position, created_at, profile, kid);
-- a job's place in the line by its id, without its row (which holds its workflow): the Queue's list sorted, where each job found by a column of job_info is looked up here
CREATE INDEX IF NOT EXISTS ix_queue_place ON queue(id, state, profile, position, created_at);
CREATE INDEX IF NOT EXISTS ix_queue_lane ON queue(state, lane, position);  -- each lane's line (side.py)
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
CREATE TABLE IF NOT EXISTS user_limits (   -- what root lets each user do (limits.py): a row per switch root has set
  user  INTEGER NOT NULL,
  what  TEXT NOT NULL,                     -- the limit's id: download, adult, cloud
  may   INTEGER NOT NULL,
  PRIMARY KEY (user, what)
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
CREATE TABLE IF NOT EXISTS model_told (   -- what a model file's own header says it is (told.py)
  path    TEXT PRIMARY KEY,   -- in its models folder
  size    INTEGER NOT NULL,
  mtime   REAL NOT NULL,
  rules   INTEGER NOT NULL,   -- signatures.VERSION it was told by
  family  TEXT,               -- NULL: it does not say
  starts  TEXT                -- a video model: t2v, i2v or any; NULL: it does not say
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
CREATE INDEX IF NOT EXISTS ix_queue_user ON queue(user, state, position);  -- a user's jobs (their space's limits: jobqueue.add)
CREATE INDEX IF NOT EXISTS ix_queue_waiting ON queue(state, position, created_at);  -- which jobs wait, from the index alone (waiting.py)
"""
AHEAD = 0.001  # seconds a running card is dated after the newest image: ahead of it, not tied with it
RUNNING_NEWEST = f"""
-- an image being generated is newer than any image made: one that arrives while it runs moves it up with it, so in
-- date order it stays first (the gallery's index keeps the order; placeholders.py sets its time when it starts)
CREATE TRIGGER IF NOT EXISTS tr_images_running_newest AFTER INSERT ON images WHEN NEW.missing != {IMG.QUEUED} AND NEW.made_at IS NOT NULL
BEGIN
  UPDATE images SET made_at = NEW.made_at + {AHEAD} WHERE missing = {IMG.QUEUED} AND profile = NEW.profile AND made_at <= NEW.made_at;
END;
"""
# the words of each job in line (job_info.d_text), indexed by their runs of three letters: a search in the Queue finds
# a word anywhere in them from this index, not by reading every job. A job's words are found by its number in
# job_words (a table's own row numbers change when a file is compacted, as an export is). Kept by triggers.
JOB_TEXT = """
CREATE TABLE IF NOT EXISTS job_words (n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE);
CREATE VIRTUAL TABLE IF NOT EXISTS job_text USING fts5(text, tokenize='trigram');
CREATE TRIGGER IF NOT EXISTS tr_job_text_read AFTER INSERT ON job_info WHEN NEW.d_text IS NOT NULL
BEGIN
  DELETE FROM job_text WHERE rowid = (SELECT n FROM job_words WHERE id = NEW.id);
  INSERT INTO job_words (id) SELECT NEW.id WHERE NOT EXISTS (SELECT 1 FROM job_words WHERE id = NEW.id);
  INSERT INTO job_text (rowid, text) SELECT n, NEW.d_text FROM job_words WHERE id = NEW.id;
END;
CREATE TRIGGER IF NOT EXISTS tr_job_text_gone AFTER DELETE ON job_info
BEGIN
  DELETE FROM job_text WHERE rowid = (SELECT n FROM job_words WHERE id = OLD.id);
  DELETE FROM job_words WHERE id = OLD.id;
END;
"""
SCHEMA += MORE_INDEXES
SCHEMA += RUNNING_NEWEST
SCHEMA += JOB_TEXT
SCHEMA += storage.TABLE + defined.TABLE  # attributes people give, and those root defines (app/attributes)
from . import notify as _notify  # noqa: E402 - its tables (it reads the database only when it runs)
SCHEMA += _notify.TABLE  # devices with notifications on, and each user's events
from . import engine_files as _engine_files  # noqa: E402
SCHEMA += _engine_files.TABLE  # the engine's files, by the space that put each there
from .inspection import store as _inspections  # noqa: E402
SCHEMA += _inspections.TABLE  # what Inspect's checkers found
from . import archive as _archive  # noqa: E402
SCHEMA += _archive.TABLES  # the model archive: what it holds, and the moves asked for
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
    """Open the database: a new one gets SCHEMA, an older one the migrations it has not had (app/migrations/)."""
    global _path
    _path = path
    c = connect()
    _private(path)
    if c.execute("SELECT 1 FROM sqlite_master WHERE name = 'images'").fetchone() is None:
        c.executescript(SCHEMA)
        from . import migrations
        c.execute(f"PRAGMA user_version = {len(migrations.steps())}")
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


def migrate(c: sqlite3.Connection, backup: bool = True) -> None:
    """Each migration once (app/migrations/), in order, each in its own transaction (all of it or none); PRAGMA
    user_version counts those done. A copy of the file is made first (backup: this install's own database, not a
    copy of another's being imported). A database a newer version made is left alone."""
    from . import migrations
    steps = migrations.steps()
    done = c.execute("PRAGMA user_version").fetchone()[0]
    if done > len(steps):
        raise NewerDatabase(f"The database at {_path} was made by a newer ComfyShelf (version {done}, this one knows {len(steps)}). "
                            "Update ComfyShelf, or put back the copy made before the upgrade.")
    if done == len(steps):
        return
    if backup:
        _backup(c, done)
    for n, step in enumerate(steps[done:], start=done + 1):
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


PICTURES = "2"  # how thumbnails are made: changed (a video's frame moved), every browser fetches them again


def media_url(kind: str, iid: int, sha: str) -> str:
    """/thumb or /file URL that names the content too: a browser cache can never show another image. A thumbnail's
    also names how it is made."""
    return f"/{kind}/{iid}?v={sha[:12]}" + (f"-{PICTURES}" if kind != "file" else "")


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


def release() -> None:
    """This thread's connection closed, for a thread that is not ComfyShelf's own (a pool's): its next connect()
    opens one to the database open then."""
    c = getattr(_local, "conn", None)
    _local.conn = None
    if c is not None:
        try:
            c.close()
        except sqlite3.Error:
            pass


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
        # 8 MB of pages kept per connection. Every thread has its own connection, and a cache that fills is never
        # given back: at 64 MB a busy server held about 0.8 GB for nothing (measured: the same requests no slower at 8)
        c.execute("PRAGMA cache_size=-8192")
        c.execute("PRAGMA mmap_size=2147418112")  # the file read through the system's own cache, as far as SQLite maps one (2 GB): pages beyond are copied into the connection's cache
        c.execute("PRAGMA temp_store=MEMORY")
        c.create_function("natkey", 1, natkey, deterministic=True)  # text in natural order (sorting.py)
        c.create_function("fold", 1, lambda s: s.casefold() if isinstance(s, str) else s, deterministic=True)  # text with its case put aside, accented letters too (SQLite's own LIKE and lower() only know A-Z)
        from . import similar
        similar.register(c)  # prompt_kin: a prompt's group of similar prompts (similar.py)
        from . import looks
        looks.register(c)  # look_close: how close an image is to another (looks/)
        _local.conn = c
    return c


def begin(c: sqlite3.Connection) -> None:
    """The turn to write, taken before reading what a write is decided by: nobody else changes it in between. Until
    the caller commits. A connection that is already writing has it."""
    if not c.in_transaction:
        c.execute("BEGIN IMMEDIATE")


META_COLS = ("family", "model", "model_file", "seed", "steps", "cfg", "sampler", "scheduler", "denoise",
             "positive", "positive_g", "positive_l", "negative", "prompt_hash", "gen_w", "gen_h")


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
