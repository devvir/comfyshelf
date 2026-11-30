# ComfyShelf

Index, browse and sort ComfyUI images by the settings that made them.

- **Scan** reads the metadata ComfyUI embeds in every PNG (the executed graph) and stores model, LoRAs, seed, steps, CFG, sampler, scheduler, denoise and prompts in SQLite, with each file's path, size and sha256.
- **Gallery** filters by any of those. Two modes:
  - **Gallery**: all matching images or one exact prompt, picked with the navigator (`‹ abcd1234 (4/18) ›`), optionally grouped by prompt, model, LoRA, CFG, steps, seed, sampler or scheduler.
  - **Compare**: "Compare *X* across *Y*" (rows = X, e.g. model; columns = Y, e.g. seed), for all images or one exact prompt. The navigator lists the prompts with 2+ values of X, those you can actually compare.

  Each mode remembers its own prompt. Next to the navigator: back to All, copy the hash, "Filter by this prompt". The side panel shows the image's prompt hash: click it to show that prompt, or type a hash (6+ characters, `#` optional) in the search box. Arrow keys move between images while the side panel is open. Its image and the live preview zoom and pan: wheel or pinch to zoom, drag to pan, −/+/Reset in the corner on hover (keys `+`, `-`, `0` in the side panel).
  Filters select like a file manager: click selects one value, Ctrl+click adds or removes, Shift+click selects a range. Long lists (prompts, seeds, models, LoRAs, samplers, schedulers) show the most recently used few; "Show all" opens a list searched on the server. Double-click a prompt (or press F2 on it) to name it. Prompts without an alias are marked "unnamed" and counted at the top of the Prompt filter. The sidebar is resizable.
  The gallery loads 200 images per page with only what the cards show; prompts and the full graph load when an image is opened. Cards select like files too (Ctrl+click, Shift+click), and right-click opens a menu: show only this prompt, model, LoRA, seed…, name the prompts of the selected images, copy, delete. Delete moves files to `.trash/` in the images folder, and only files that are still the version shown on the page. Image ids are never reused and image URLs carry the file's hash, so a cached thumbnail can't show a different image.
- **Move** sorts files into folders and renames them:

```
sorted/<model>|<lora>|<lora>/<prompt alias or hash>/<hash>|S=<steps>|Z=<seed>|CFG=<cfg>|<sampler>|<scheduler>_00001.png
```

`S` = steps, `Z` = seed. The hash is the first 8 characters of the sha256 of the positive and negative prompt. It is in the file name too, so the same prompt can be found across models. Give a prompt an alias (Prompts tab) and its folder takes the alias. Several prompts can share one alias: small variations then live in one folder, and each file name keeps its own hash. Give a model or LoRA a short name (Model & LoRA names tab) and folders use it. `dmd2_sdxl_4step_lora` and its `_fp16` version start out as `dmd2`.

At CFG 1 ComfyUI skips the negative prompt entirely, but it still counts for the hash: two runs that differ only in an unused negative get different hashes. Share an alias between them if you want them in one folder.

## New jobs in ComfyUI

From any image (double-click, right-click, or the side panel), any prompt (right-click in the filters: it uses its newest image) or the running task (live preview), **New task** sends the image's own workflow back to ComfyUI with your changes: model, sampler, scheduler, CFG, steps, DMD2 on or off, and seeds (the same seed, N random, or a range like `1-100, 250`). The prompts and the other LoRAs stay as they were.

Nothing is sent twice. Every image stores a fingerprint of its workflow (all node settings except titles and the file name prefix); a job whose fingerprint matches an existing image, a job still queued, or one finished in the last 30 minutes is skipped. Random keeps going until it has N new seeds. Shift+click on Queue puts the jobs at the top of ComfyUI's queue. When jobs sent from here finish, a scan runs so the new images show up.

The header shows ComfyUI's queue; click it for the **live preview**. It opens by itself when tasks from here are running, and shows the running task's settings on hover (model, LoRAs, seed, steps, CFG, sampler, size, prompt).

For tasks sent from here everything comes from ComfyUI's websocket: the node running, step x/y with a progress bar, speed, time left on the node, and the sampler previews. ComfyUI sends progress and previews only to the client that queued a task, so for tasks queued in ComfyUI's own page the app shows their settings and elapsed time, and the preview only with [ComfyUI-bleh](https://github.com/blepping/ComfyUI-bleh) (`publish_last_preview: true` in its `blehconfig.yaml`). Tasks sent from here ask ComfyUI for previews (`preview_method: auto`); for the others it depends on ComfyUI's own setting.

Requirements: `COMFY_URL` in `.env`, and ComfyUI's output folder inside `IMAGES_DIR`.

## Run with Docker

```bash
cp .env.example .env      # set IMAGES_DIR, PUID/PGID (`id -u`, `id -g`)
mkdir -p data             # so it is owned by you, not root
docker compose up -d --build
```

Open http://localhost:8765. The container uses host networking, so it reaches a ComfyUI that only listens on 127.0.0.1, while its own page is served on 127.0.0.1 only.

**Updating:** `git pull`. The container runs the code straight from the repo's `app/` folder and the server restarts itself when a file changes; for the page, refresh the browser. Only a change to `requirements.txt` or the Dockerfile needs `docker compose up -d --build` (the live preview's websocket added one: rebuild once). A restart stops a running scan or move; each file's move and database update happen together, so just press the button again.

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

**Mover** (`app/mover.py`). Works only from the database, so scan first. Skips files younger than `MIN_AGE_SECONDS` (ComfyUI writes straight to the final file name, so a file can be incomplete for a moment), files already in the right place with the right name, and images without ComfyUI metadata. Numbers files in generation order and never overwrites. Updates each image's path in the same step as the move, logs every move with a batch id (for `undo`), and removes the folders it emptied (only while empty: anything written there meanwhile keeps the folder; scan roots and the sorted folder always stay). Change an alias and run Move again to rename folders.

## Settings (.env)

| Variable | Default | |
|---|---|---|
| `IMAGES_DIR` | required | host folder mounted at `/images`, scanned recursively |
| `DATA_DIR` | `./data` | sqlite database and thumbnail cache |
| `PORT` | `8765` | served on 127.0.0.1 only |
| `COMFY_URL` | `http://127.0.0.1:8188` | ComfyUI, for new jobs and the live preview |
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

## Code

Backend: `app/routes/` (one FastAPI router per area), `app/query.py` (filters as SQL), `app/facets.py` (sidebar values, prompt navigator), `app/context.py` (settings, database, ComfyUI client). Frontend: plain ES modules in `app/static/js/` (`main.js` starts it), styles in `app/static/css/app.css`, no build step.

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q
python -m tests.samples demo_images   # a folder of fake ComfyUI PNGs to play with
```
