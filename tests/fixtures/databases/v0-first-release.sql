CREATE TABLE IF NOT EXISTS images (
  id          INTEGER PRIMARY KEY,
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
  graph_json  TEXT                -- the full API graph, for the detail view
);
CREATE INDEX IF NOT EXISTS ix_images_sha ON images(sha256);
CREATE INDEX IF NOT EXISTS ix_images_prompt ON images(prompt_hash);
CREATE INDEX IF NOT EXISTS ix_images_model ON images(model);

CREATE TABLE IF NOT EXISTS prompts (
  hash       TEXT PRIMARY KEY,    -- full sha256; names use the first 8 characters
  text       TEXT,
  negative   TEXT,
  alias      TEXT,
  first_seen REAL
);

CREATE TABLE IF NOT EXISTS aliases (   -- short names for models and LoRAs
  kind  TEXT NOT NULL CHECK (kind IN ('model','lora')),
  name  TEXT NOT NULL,                 -- file name without extension
  alias TEXT NOT NULL,
  PRIMARY KEY (kind, name)
);

CREATE TABLE IF NOT EXISTS moves (
  id INTEGER PRIMARY KEY, image_id INTEGER, src TEXT, dst TEXT, at REAL, batch TEXT
);
