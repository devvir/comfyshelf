# ComfyShelf

Index, browse and sort ComfyUI images by the settings that made them.

- **Scan** reads the metadata ComfyUI embeds in every PNG (the executed graph) and stores model, LoRAs, seed, steps, CFG, sampler, scheduler, denoise and prompts in SQLite, with each file's path, size and sha256.
- **Gallery** filters by any of those, and lays images out as a **rows × columns** comparison (e.g. rows = CFG, columns = seed).
  Filters select like a file manager: click selects one value, Ctrl+click adds or removes, Shift+click selects a range. Long lists (prompts, seeds, models, LoRAs, samplers, schedulers) show the most recently used few; "Show all" opens a list searched on the server. Double-click a prompt (or press F2 on it) to name it. Prompts without an alias are marked "unnamed" and counted at the top of the Prompt filter. The sidebar is resizable.
  The gallery loads 200 images per page with only what the cards show; prompts and the full graph load when an image is opened. Cards select like files too (Ctrl+click, Shift+click), and right-click opens a menu: show only this prompt, model, LoRA, seed…, name the prompts of the selected images, copy, delete. Delete moves files to `.trash/` in the images folder.
- **Move** sorts files into folders and renames them:

```
sorted/<model>|<lora>|<lora>/<prompt alias or hash>/<hash>|S=<steps>|Z=<seed>|CFG=<cfg>|<sampler>|<scheduler>_00001.png
```

`S` = steps, `Z` = seed. The hash is the first 8 characters of the sha256 of the positive and negative prompt. It is in the file name too, so the same prompt can be found across models. Give a prompt an alias (Prompts tab) and its folder takes the alias. Several prompts can share one alias: small variations then live in one folder, and each file name keeps its own hash. Give a model or LoRA a short name (Model & LoRA names tab) and folders use it. `dmd2_sdxl_4step_lora` and its `_fp16` version start out as `dmd2`.

At CFG 1 ComfyUI skips the negative prompt entirely, but it still counts for the hash: two runs that differ only in an unused negative get different hashes. Share an alias between them if you want them in one folder.

## Run with Docker

```bash
cp .env.example .env      # set IMAGES_DIR, PUID/PGID (`id -u`, `id -g`)
mkdir -p data             # so it is owned by you, not root
docker compose up -d --build
```

Open http://localhost:8765.

**Updating:** `git pull`. The container runs the code straight from the repo's `app/` folder and the server restarts itself when a file changes; for the page, refresh the browser. Only a change to `requirements.txt` or the Dockerfile needs `docker compose up -d --build`. A restart stops a running scan or move; each file's move and database update happen together, so just press the button again.

With `AUTO_SCAN_MINUTES` set, new images are indexed on their own; **Preview move** shows the plan, **Move** applies it.

Command line inside the container:

```bash
docker compose exec comfyshelf python -m app scan
docker compose exec comfyshelf python -m app move --dry-run
docker compose exec comfyshelf python -m app move
docker compose exec comfyshelf python -m app undo 20261128-102006-6b5efd   # batch id from the move log
docker compose exec comfyshelf python -m app reparse   # re-read metadata from the stored graphs after a parser update
```

## Run without Docker

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
export SCAN_DIRS=$HOME/ComfyUI/output APP_DATA_DIR=./data
python -m app serve        # or: scan, move --dry-run, move, undo BATCH
```

## How the pieces behave

**Scanner** (`app/scanner.py`). Walks the folders recursively. A file whose path, size and mtime match the database is skipped without reading it. Anything else gets a sha256: a known hash at a path that no longer exists means the file moved (its row follows it), a known hash whose original still exists is a copy (metadata copied, not re-parsed), an unknown hash is parsed. Rows of files that disappeared are marked missing and found again if they come back.

**Parser** (`app/comfymeta.py`). Assumes one KSampler (or KSamplerAdvanced). From it, follows `model` back through LoRA, IPAdapter and other patch nodes to the checkpoint or UNet loader, collecting LoRAs on the way (upstream first). Follows `positive` and `negative` back through ControlNet and conditioning nodes to the text encoder: `CLIPTextEncode`, or `CLIPTextEncodeSDXL` with `text_g` / `text_l`. Text that comes from other nodes (Concatenate Text, primitives) is resolved. Prompts are hashed after collapsing whitespace; an SDXL encoder with identical g and l hashes the same as the basic encoder, and an empty negative hashes like no negative.

**Upgrades.** The database stores each image's graph, so a parser or hash change only needs `reparse`, not a rescan of the files. It runs by itself when the hash format changes (aliases move to the new hashes).

**Mover** (`app/mover.py`). Works only from the database, so scan first. Skips files younger than `MIN_AGE_SECONDS` (ComfyUI writes straight to the final file name, so a file can be incomplete for a moment), files already in the right place with the right name, and images without ComfyUI metadata. Numbers files in generation order and never overwrites. Updates each image's path in the same step as the move, logs every move with a batch id (for `undo`), and removes folders left empty inside the sorted tree. Change an alias and run Move again to rename folders.

## Settings (.env)

| Variable | Default | |
|---|---|---|
| `IMAGES_DIR` | required | host folder mounted at `/images`, scanned recursively |
| `DATA_DIR` | `./data` | sqlite database and thumbnail cache |
| `PORT` | `8765` | published on 127.0.0.1 only |
| `PUID` / `PGID` | `1000` | the container runs as this user, so files stay yours |
| `SORTED_SUBDIR` | `sorted` | inside `IMAGES_DIR`, so moves are plain renames |
| `EXCLUDE_DIRS` | | folder names to skip; hidden folders are always skipped |
| `MIN_AGE_SECONDS` | `10` | the mover leaves newer files alone |
| `AUTO_SCAN_MINUTES` | `0` | periodic scan while running |
| `AUTO_MOVE` | `false` | run the mover after each automatic scan |

To scan more than one folder, mount each under `/images/...` in `docker-compose.yml` (moves across different host filesystems become copies plus deletes).

## Limits

- PNG only (what ComfyUI's SaveImage writes).
- One sampler per workflow. With more, the lowest node id is used and a warning is stored.
- File names contain `|`. Fine on Linux and macOS filesystems; not on Windows or SMB shares.

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q
python -m tests.samples demo_images   # a folder of fake ComfyUI PNGs to play with
```
