---
title: Developing ComfyShelf
group: Developers
order: 90
---

# Developing ComfyShelf

For people who change the code. What the app does for its users is in the [guide](../guide/).

## Working on ComfyShelf

`./shelf dev` starts the same containers with the code mounted live: a change in `app/` restarts the API, a change in `web/` shows in the open page without a reload (Vite's dev server stands in for nginx).

`WEB_BUILT=1 ./shelf dev` builds the page at each start and serves it as built instead: a handful of files, the same until the next start. It suits a machine that runs from the repository and is only used, not edited.

`./shelf` afterwards puts the built images back. The engine and the builder run as always.

## The containers

Four containers, each built with everything it needs (what runs is what was built and tested):

- `engine`: ComfyUI's backend, built from `.shelf/engine/` and `custom_nodes/` (`comfyui.txt`: the release; `packs.txt`: the node packs; made
  from `engine/` the first time, then the Manager's), on port 8288 (ComfyUI's own page is there too: `./shelf comfyui` prints its link). It reads the
  models folder; its output, input and user folders are `output/`, `input/`, `user/`. It's built for the machine's GPU:
  `./shelf` looks at the hardware each time it starts (Intel Arc, NVIDIA, AMD, or none: the CPU) and, when it
  changes, builds the engine with that GPU's runtime and PyTorch and gives it the device (`compose.hardware.yml`, made
  for this machine; `HARDWARE` in `.env` to choose yourself; `./shelf hardware` says what it found).
  ComfyUI's own options: `COMFY_ARGS` in `.env`.
- `api`: scanning, moving, the database (in `.shelf/app/`), the jobs it sends the engine, the Manager (model downloads
  go into your models folder). Port 8864.
- `web`: the page, built and served by nginx, which passes `/api`, `/file` and `/thumb` on to the API. Port 8865.
- `builder`: rebuilds and restarts the engine when the Manager applies changes. It runs `docker compose` in this folder
  through Docker's socket (mounted into it), and listens on 127.0.0.1:8866 only.

Extensions can bring containers of their own, such as the video editor. `./shelf` writes `compose.extensions.yml`, which
includes a copy of the `compose.yml` of each extension that is on, and starts them after ComfyShelf's own
([Writing an extension](extensions.md#containers-of-its-own)).

On Docker Desktop (macOS, Windows), `./shelf` adds `compose.desktop.yml`. The containers there share one network of
their own (held by `net`), since `network_mode: host` is not available, and still reach each other on 127.0.0.1.
`door` opens the page's port on the computer. The builder's own `./shelf` commands go to `agent/agent.py`, a helper
`./shelf` runs on the computer: on Docker Desktop, stepping out of a container lands in Docker's virtual machine.
`app/access.py` treats `door` as this machine only while the page answers this machine alone.

On a Mac with Apple silicon, the engine is a program, not a container: `engine/native.sh` builds it in
`.shelf/native` (uv and Python at fixed versions, `engine/locks/mps.txt`) and runs it with `engine/start.sh`, as the
container does. The engine's container is in a profile that is never started. The API reaches the engine at
`host.docker.internal`, and the builder builds and restarts it through `./shelf engine`. On Windows, `./shelf` runs
in WSL2 and reaches the GPUs through WSL's own device (`/dev/dxg`).

Command line inside the container:

```bash
docker compose exec api python -m app scan
docker compose exec api python -m app move --dry-run
docker compose exec api python -m app move
docker compose exec api python -m app undo 20261128-102006-6b5efd   # batch id from the move log
docker compose exec api python -m app reparse   # re-read metadata from the stored graphs after a parser update
```

## Versions

Every dependency is held at an exact version, so an install is the same on every machine and on every day.

- Python packages: `engine/locks/` has one file per kind of hardware for the engine, and `requirements.lock` is the
  API's. `engine/locks/README.md` has the details.
- The page's packages: exact versions in `web/package.json`; `web/.npmrc` keeps new ones exact.
- Base images: named by version and digest. The engine's base is the API's Python image, named once in
  `Dockerfile`; `./shelf` reads it from there on every run. Intel's and AMD's runtimes are named in `./shelf`.
- CI actions: named by commit. Test tools: pinned in `requirements-dev.txt`.

Versions change only through a pull request, tested by CI before it is merged. Dependabot proposes newer page
packages, base images and actions every week (`.github/dependabot.yml`). The "Engine versions" workflow does the
same for Python packages, and CI builds an engine with each lock file.

## Run without Docker

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
export COMFYUI_DIR=$HOME/ComfyUI APP_DATA_DIR=./data
RELOAD=1 python -m app serve   # the API on 127.0.0.1:8764, restarting on code changes; or: scan, move --dry-run, move, undo BATCH
cd web && npm install && npm run dev   # the page on http://127.0.0.1:8765, hot reload (Node 20+)
```

## How the pieces behave

**Scanner** (`app/scanner.py`). Walks the folders recursively. A file whose path, size and mtime match the database is skipped without reading it. Anything else gets a sha256: a known hash at a path that no longer exists means the file moved (its row follows it), a known hash whose original still exists is a copy (metadata copied, not re-parsed), an unknown hash is parsed. Rows of files that disappeared are marked missing and found again if they come back.

**Parser** (`app/comfymeta.py`). Assumes one KSampler (or KSamplerAdvanced). From it, follows `model` back through LoRA, IPAdapter and other patch nodes to the checkpoint or UNet loader, collecting LoRAs on the way (upstream first). Follows `positive` and `negative` back through ControlNet and conditioning nodes to the text encoder: `CLIPTextEncode`, or `CLIPTextEncodeSDXL` with `text_g` / `text_l`. Text that comes from other nodes (Concatenate Text, primitives) is resolved. Prompts are hashed after collapsing whitespace; an SDXL encoder with identical g and l hashes the same as the basic encoder, and an empty negative hashes like no negative.

**Scores** (`app/scores.py`). A separate process (`python -m app.scores`, started by the server) at the lowest priority scores images newest first: CLIP ViT-L/14 (OpenAI's weights) turns each image into an embedding, the LAION aesthetic predictor (a small network trained on human ratings of photos and art) gives the aesthetic score, and the cosine with the prompt's embedding the match. It judges how pleasing an image looks, not whether the anatomy is right. The first time it downloads its weights (about 1 GB) into `DATA_DIR/models`; on CPU, roughly a second per image with free cores, much slower while ComfyUI keeps them busy. Scores, and the embedding (kept for a model of your own taste later), are stored by file content.

**Upgrades.** The database stores each image's graph, so a parser or hash change only needs `reparse`, not a rescan of the files. It runs by itself when the hash format changes (aliases move to the new hashes).

**Mover** (`app/mover.py`). Works only from the database, so scan first. Files only images outside their space's `images|videos|3d` folders (or the ones whose collection just changed), skipping files younger than the setting (ComfyUI writes straight to the final file name, so a file can be incomplete for a moment) and hidden folders. Never overwrites: a different file with the same name gets `-2`; the same content already there sends the copy to `.trash/duplicates/`. Updates each image's path in the same step as the move, logs every move with a batch id (for `undo`), and removes the folders it emptied (only while empty; scan roots always stay).

## Code

**States** (`app/states.py`). An image row is present, missing, in the trash, or queued (a job's image, not generated yet); a job is waiting, running, done, failed or cancelled. The database keeps numbers and words; code and SQL name them from `states.py` (`IMG.TRASHED`, `JOB.WAITING`, `ACTIVE`), never as literals.

**A job's own values** (`app/jobvalues.py`). A prompt's collection, tags and other prompt attributes live on the prompt only. What a job gives its image alone (stars, tags saying what was done to it) is kept as the own values of the job's queued row in the images table, so it is filtered, shown and counted like any image's value, and it is the image's when the file arrives.

**Images that look alike** (`app/looks/`). A measure of likeness is one file there: what it keeps of an image (worked out from the thumbnail by the `looks` worker as images arrive) and how close two of those are, from 0 to 100. Comparing is done in memory with numpy; the gallery reads it through the SQL function `look_close`, so it filters, sorts and pages like any value (`app/attributes/modules/core_similar.py`). On the page, Similar is one value in the store (`ui.like`): while it is set, `listQuery` (what the gallery lists) is the images like one and none of the filters. A new measure is a new file; a row in the settings (`Similar` in `app/prefs.py`) gives it a default each user can change.

**Thumbnails** (`app/thumbs.py`). An image's thumbnail is made once, in the background, as a reaction to the image arriving (`app/listeners/thumbnails.py` asks, the thumbnails' worker makes it). The scan never makes them. The `/thumb` route makes one on the spot if the page asks first, and after a full scan the worker walks the library for images without one.

**Files follow their collection** (`app/listeners/filing.py`). Code that changes a collection saves it and emits `image.changed`; it never moves files. The listener moves the files of the images concerned.

### Core and extensions

ComfyShelf's core is what is needed to make a picture, watch it being made and find it again. Everything else is an
extension: a folder in `extensions/`, written with the same interface anybody's uses
([Writing an extension](extensions.md)). A new feature is written as one. `notes/extensions.md` in the repository says what is
core, and which of the older features are still to be moved.

### Adding things (each is one new file, nothing else changes)

This table is for ComfyShelf's own source: most of these files are found when the images are built. Without the source,
you can add [templates](templates.md), [extensions](extensions.md), prompt helper styles and ComfyUI node
packs.

| To add | Write |
|---|---|
| An API area | `app/routes/<name>.py` with `router = APIRouter(dependencies=[may.anyone])`; a route for members or root only adds `dependencies=[may.member]` or `[may.root]` (`app/may.py`) |
| Something that runs in the background | `app/background/<name>.py` exporting `worker`, a `workers.Loop` or a `workers.Process`; it starts and stops with the server, and `/api/workers` reports it |
| A tab | `web/src/features/<name>/tab.tsx` exporting `tab: TabDef` (id, label, order, View, optional Badge, optional `place`: the ui store's field that says where in the tab you are, kept in the address and the history, optional `opens`: the bar or the menu); `web/src/app/tabs.ts` finds it |
| An app with work tabs | `web/src/features/<name>/app.tsx` exporting `apps: AppDef[]` (id, label, icon, order, View); `web/src/app/work.ts` finds it |
| An entry of the menu (the avatar's) | `web/src/features/<name>/menu.tsx` exporting `menu: MenuDef[]` (id, label, section, order, run, optional `who`: root or signed in); `web/src/app/menu.ts` finds them |
| An item of the status bar | `web/src/features/<name>/status.tsx` exporting `status: StatusDef[]` (id, order, side, View, optional `phone`: on the phone's line, its status page, or neither); `web/src/app/status.ts` finds them |
| A log in the panel above the status bar | `web/src/features/<name>/log.tsx` exporting `logs: LogDef[]` (id, label, order, View, optional `root`); `web/src/app/logs.ts` finds them |
| A page of the documentation | `docs/guide/<name>.md` (or `docs/dev/`) starting with front matter: `title`, `group` (its heading in the menu) and `order`; Help shows it, and `docs/README.md` lists it |
| A kind of field in Settings | `web/src/features/settings/kinds/<name>.tsx` exporting `kind: KindDef` (the field, and how a value reads); the setting itself names its kind in `app/prefs.py` |
| An entry of a picture's or video's menu | `web/src/features/<name>/imageMenu.ts` exporting `imageMenu: ImageAction[]` (id, label, order, entry, optional keys, optional button of the selection's bar); it is a command too. `web/src/app/imageMenu.ts` finds them |
| A window over the page | `web/src/features/<name>/window.tsx` exporting `window: WindowDef` (name, order, View); `web/src/app/windows.ts` finds it |
| A way to compare two images | `web/src/features/compare/modes/<name>.tsx` exporting `mode: CompareMode` (id, label, order, View, optional Controls and options) |
| A tool | `web/src/features/<name>/tool.tsx` exporting `tools: ToolDef[]` (id, label, page: Tools or Library, group, order, View, optional Alert); `web/src/app/tools.ts` finds them |
| A settings page of its own | `web/src/features/<name>/settings.tsx` exporting `settingsPages` (like Access); a page of plain fields is a `Page` in `app/prefs.py` (`place="tools"` shows it as a tool instead) |
| A prompt helper style | `app/prompting/styles/<name>.md`: `label`, `families` and `for` in its front matter, then the instructions the language model gets (yours: Tools > Instructions, or the data folder's `prompt_styles/`) |
| A model source | `app/sources/<name>.py` with `SOURCE = Source(id, label, search)`; it shows in Settings and in every model search |
| A place New task's workflows come from | `app/choosing/<name>.py` with `ORDER`, `takes(ask)` and `offer(ask)` (`app/choosing/_base.py`): the requests that are its own, and the workflows it has for them |
| A way to tell what a model file is | `app/traits/<name>.py` with `SOURCE = <a Source>` (`app/traits/_base.py`): its rank, and what it can say of a file. The first source that knows wins |
| A template | a workflow `.json` in `templates/` (a subfolder is a group; a same-name picture its thumbnail), or in the data folder's `templates/` for yours (see [templates.md](templates.md)). A shipped multi-stage template is best written as `tools/template_specs/<group>/<name>.py` (a `SPEC` and `build(b)` from the shared parts in `_parts.py`), then built with `python -m tools.templates`, which packs all but Basics into one subgraph (`tools/subgraphs.py`: a new kind of setting on the box is one entry in `EXPOSED`) |
| A type of image attribute | `app/attributes/types/<id>.py` with `TYPE = Type(...)`, and `web/src/features/attributes/types/<id>.tsx` exporting `ui: TypeUI` (its filter and editor) |
| A module of image attributes (shipped with the app) | `app/attributes/modules/<id>.py` with `MODULE = Module(...)`; its own look, if any, in `web/src/features/attributes/modules/<id>.tsx` |
| A feature | an extension: `extensions/<id>/`, see [extensions.md](extensions.md) |
| A reaction on the server to something that happens | `app/listeners/<name>.py` with functions decorated `@events.on("image.arrived")` (the events and what each carries: `EVENTS` in `app/events.py`) |
| A group in the side panel, for an image | `web/src/features/<name>/panel.tsx` exporting `sections: PanelSection[]` (id, title, order, when, aside, View); `web/src/app/panelSections.ts` finds them |
| A step of the top bar's New task, done to the file before the task | `web/src/features/<name>/taskStep.tsx` exporting `taskSteps: TaskStep[]` (id, title, order, when, View); `web/src/app/taskSteps.ts` finds them, and an extension exports the same list |
| Something that makes jobs of the library's files (as New task, Enhance and Inspect do) | `app/orders/<name>.py` with `work(c, sources, request)`, which says how files become jobs (`sending.Job`) and queues them with `sending.queue`, and `each(request)`; its route calls `orders.ask(...)`, and the page tells its answer with `asked(...)` (`web/src/features/queue/asking.ts`). Storing the request, adding the jobs in the background, their place in line, duplicates and what is said to the user are done for it |
| A command, with keys or without | `web/src/features/<name>/commands.ts` exporting `commands: Command[]`, or a function giving them (id, label, area, group, keys, run); `web/src/app/commands.ts` finds them, and the Shortcuts window lists them. `run` returns `false` when it has nothing to do, and the key goes on to the next area. An entry of a menu with an `id` shows that command's keys, and an `IconButton` takes `command`: never write keys as text |
| What Esc closes or clears | `web/src/features/<name>/keys.ts` exporting `keys: KeysDef` (order, onKey); `web/src/app/keys.ts` asks each in order until one takes the key |
| A reaction in the page to something that happens | `web/src/features/<name>/listeners.ts` calling `onEvent(...)` (`src/lib/events.ts`); in a component, `useEvent(...)` |
| A step of an enhancement | `app/enhance_steps/<id>.py` with `STEP = Step(...)` (what it needs, its settings, how it adds itself to the job); its settings, if any, in `app/prefs.py` |
| A change to the database of installs that exist | `app/migrations/NNNN_name.py` with `up(c)`, numbered after the last; change `SCHEMA` in `app/db.py` to match, for new installs. A released migration is never edited. One that renames, drops or changes the meaning of a column or value sets `CHANGES_IMPORT = True`, so older installs refuse to import from a newer one instead of misreading it |
| Something new that others may react to | its name and what it carries in `EVENTS` (`app/events.py`), and `events.emit(...)` where it happens, after the change is saved |

### Documentation

The user guide is `docs/guide/`, and this developer guide is `docs/dev/`. Both are Markdown, read on GitHub and shown
in the app under Documentation, in the menu. Design plans and reviews are in `notes/`, which is not documentation.

- `web/src/docs/` reads the pages at build time: their menu, links between them, pictures in `docs/images/`, and
  search. It is plain TypeScript with no React, so the app and the website use the same code.
- `web/site/` is the website: a front page, and the documentation as plain HTML pages. `npm run site` in `web/` writes
  it to `web/site-dist/`. It is published to GitHub Pages by hand, with `gh workflow run Website`.
- The screenshots are taken by a script: `tools/screenshots` writes all of them, and `tools/screenshots queue` only that
  one. Each is a test in `web/shots/`, named after its picture. They show a library drawn for them by
  `tools/demo_library.py`, so no picture in them belongs to anyone. Take them again after a change to the page.
- `web/src/ui/organisms/Markdown.tsx` draws a page. It is loaded only when a page is shown.
- The web image gets `docs/` as a second build context (`docker-compose.yml`), so the pages are part of what was built.
- The settings tables in `docs/guide/settings.md` are written from `app/prefs.py` by `python -m tools.docs_settings`.
- Tests fail on a link to a page or heading that does not exist, a picture that is not in `docs/images/`, a page
  without front matter or missing from `docs/README.md`, and a settings page that is behind `app/prefs.py`.

**Backend**

| File | Holds |
|---|---|
| `app/routes/` | One FastAPI router per area; what each answers is declared in `app/schemas/` (one file per area), and the frontend's types are generated from it: after changing a route or a schema, `npm run api` in `web/` regenerates `web/src/api/schema.d.ts`, then `tsc` shows what the page must follow |
| `app/db.py` | The schema; a change to it is also a new file in `app/migrations/` (see Adding things) |
| `app/prefs.py` | The settings: typed models, a page, a section and a field each; the settings window is drawn from them |
| `app/workers.py` | Everything that runs in the background, started and stopped with the server; the scorer as its own process; `/api/workers` says how each is doing |
| `app/graph.py` | ComfyUI graphs: built node by node, and checked against ComfyUI's node definitions before a job is sent |
| `app/pipeline.py` | The steps jobs are made of: a checkpoint with LoRAs, the prompt, face fix, resize, img2img pass... |
| `app/counts.py` | The sidebar's counts, kept by triggers |
| `app/query.py` | Filters as SQL |
| `app/facets.py` | Sidebar values, prompt navigator |
| `app/context.py` | Settings, database, ComfyUI client |
| `app/anatomy.py` | Where a workflow keeps each setting |
| `app/families.py` | The families there are, how names tell them apart, optional LoRAs |
| `app/traits/` | What a model file is: its family, what it makes, which of a pair it is. Whatever needs to know asks `traits.of(c, file)` |
| `app/recipes/` | Each family's workflows, and the download links, from `python -m tools.recipes <workflow_templates>/templates --comfy <url> --check <ComfyUI>/models`, which converts ComfyUI's templates and has a ComfyUI validate each one |
| `app/shelf.py` | The shelf workflows |
| `app/choosing/` | Which workflow a task uses: `choose()` gives New task, a batch and the queue the same answer, whatever the workflow comes from |
| `app/orders/` | What is asked for the library's files, by any action: `ask()` queues the jobs of one file, and stores a request for several, which a worker makes into jobs |
| `app/sending.py` | The one place that puts such jobs in the queue |
| `app/generate.py` | New tasks |
| `app/queue.py` | The Queue tab: moving jobs, estimates |
| `app/scores.py` | Automatic scores |

**Frontend** (`web/`)

- React + TypeScript with Mantine (components, theme in `src/theme.ts`), TanStack Query for everything read from the server (`src/api/queries.ts`: caching, reading again when an event says so, and `refresh.*` after a change, so whatever shows a name or an image updates by itself), Zustand for what the page remembers (`src/store/ui.ts`, kept in the browser) and what lives while it's open (`src/store/session.ts`). A store the browser keeps is kept per user: it calls `perUser` (`src/store/kept.ts`), so another user signing in on the same browser starts with their own.
- Components in `src/ui/`, by level (atomic design): `atoms/` (one control or piece of text each: Button, IconButton, Dropdown, NumberField with presets for denoise, CFG, steps, seed and size, TextField, Notice, Tag, SectionTitle...), `molecules/` (a few atoms as one unit: FormRow, ComfySelect, LoraList, LoraToggles, SeedsPicker, ScopePicker, QueueButton, AutoButton, Pager, InlineEdit, KeyValues, MissingNotice...), `organisms/` (Dialog with its QueueFooter, FormSection, the context menu, the selection bar, the zoomable image), `templates/` (TabView, SidebarLayout, DialogLayout).
- The views, one folder per part in `src/features/` (gallery, detail, canvas, queue, gen, enhance, settings, attributes, access and the rest), are the pages: data and wiring built from `src/ui`, never from Mantine's controls directly (`npm run lint` fails on that); a new kind of control goes into `src/ui` first.
- Windows that queue work (New task, Enhance, a template's window from the Enhance menu) are built from the same pieces, so a new one composes them rather than drawing its own:

  | Piece | Where | What it is |
  |---|---|---|
  | `TaskNotices` | `src/features/task/` | Engine down, problem, warning, missing files with Download and Install, last error |
  | `useSeedDefaults` | `src/features/task/` | The seeds a window starts with, from Settings |
  | `SeedsPicker` | `src/ui/molecules/` | This same seed, N random seeds, or a list such as 1-100, 250 |
  | `SettingField` | `src/ui/molecules/` | A model setting (steps, cfg, sampler), with Varies for a batch |
  | `ValueField` | `src/ui/molecules/` | A workflow input by its kind: number, toggle, choice, text |
  | `ScopePicker` | `src/ui/molecules/` | Which images the window acts on |
  | `QueueFooter` | `src/ui/organisms/` | Status, Close and Queue (Ctrl+Enter, Shift+Enter for the top) |
  | `DialogLayout` | `src/ui/templates/` | The picture beside the fields |

  A field a new window needs that none of these has goes into `src/ui` as a new molecule, or as an option on an existing one.
- `src/lib/` holds formatting, compare-table values, seeds and which images a window acts on.
- Features may use each other in one direction only, never in a circle. What two features both need goes to `src/app/` (the page's own wiring, such as Ctrl+F and deleting images for good) or `src/store/`.

### Events

What happens is said once, by the code that makes it happen, and whatever reacts listens: nothing reaches into
another part to be told. On the server, `events.emit("job.ended", profile, id=..., state=...)` after the commit; the
listeners (`app/listeners/`) run on their own thread, so a slow or failing one never holds up or breaks the emitter.
The page gets the events of the space it shows as a stream (`/api/events`); `src/lib/events.ts` hands each to its
listeners, and marks the ones the page itself caused (it showed those already). When the stream drops and comes back,
`stream.back` is said, and the listeners read again what they show.

The page does not poll. What changes is said by an event, and the page either takes the new value from it (a job's
progress, a download's) or reads that one thing again. Something that changes in bursts is said a few times a second
at most, and the last of a burst is always said (`events.throttled`). Data the events keep fresh is still read once a
minute (`SAFETY` in `src/api/queries.ts`), in case one was missed. What changes outside ComfyShelf, such as the
builder's tasks, is followed on the server, once for every page, and said as an event.

| Event | When |
|---|---|
| `image.arrived` | A new image is in the library |
| `image.moved` | Images' files are somewhere else (filed, or found moved) |
| `image.changed` | Images were given stars, a collection, tags or an attribute |
| `image.gone` | Images were trashed, deleted, went missing, or their file holds another picture |
| `image.restored` | Images came back from the trash |
| `job.queued`, `job.started`, `job.ended` | A job was added, handed to the engine, or ended (done, failed, cancelled) |
| `job.progress` | A running job moved on: a node, a step or a preview frame (a few a second at most) |
| `queue.empty` | The queue ran out of jobs (with how many were done and failed) |
| `queue.changed` | The queue's order, its pins or its pause changed |
| `download.started`, `download.progress`, `download.paused`, `download.ended` | A model download began, moved on (about once a second), was paused, or ended |
| `scan.changed`, `identify.changed`, `queue_import.changed`, `import.changed` | A long task moved on or ended; its state route says where it stands |
| `build.changed` | A task of the builder (a build, a container, Tailscale) moved on or ended |
| `engine.stopped`, `engine.back` | An engine stopped answering, or answers again |
| `engine.log` | An engine wrote to its log |

### Actions that show at once

An action that is expected to work changes the page first and tells the server second. Moving to the trash,
deleting, rating, giving attributes, cancelling and moving jobs, pausing, and switches in Settings all work this
way. If the server refuses, the page goes back to what it showed and a message says why.

Every such action uses `hopeful(layers, request)` from `web/src/api/hopeful.ts`. A layer says what the action does to
one kind of list. Layers stay in place until the server answers, so a list read again in the meantime does not show
the old state.

| To write | Where |
|---|---|
| A layer for the gallery's cards | `cardsChanged`, `cardsGone` in `web/src/api/cards.ts` |
| A layer for a setting | `prefSet` in `web/src/api/prefs.ts` |
| A layer for the queue | `web/src/features/queue/hopeful.ts` |
| A layer for another list | `over(kind, change)`, beside the feature that owns the list |

A layer must give the same result when it is applied twice. Actions that compute something first keep waiting for
the server: queueing a task, Enhance, scans, installs and signing in.

### Only the last request matters

A view asks again whenever its user types, sorts, changes page or moves on. Only the answer to the last request is
used, and the earlier ones are not worked out. Nothing has to be written for this: it is in place for every query
and every route.

| Where | What happens |
|---|---|
| The page (`web/src/api/queries.ts`, `client.ts`) | A request made while a query is read belongs to that query. The request is aborted when no view shows the query any more, or when the query is refreshed again before its answer. |
| The server (`app/cancellable.py`) | A `GET` under `/api/` is watched for its client going away. The database is then told to stop the work for that request, and the work is undone. |

Three rules follow:

- A route that changes something is never a `GET`. A `POST`, `PUT` or `DELETE` is carried out whoever waits.
- A read that an action waits for (`queryClient.fetchQuery`) is not aborted: no view owns it.
- A search box waits for a pause in the typing before it asks (`useDebouncedCallback`).

### When a request fails

No request answers a bare "Internal Server Error" (`app/unexpected.py`).

- The database busy with another change answers 503 and "Try again in a moment". Nothing was done.
- Anything else answers 500 with a sentence. Run as `./shelf dev`, the answer also says what failed and where in
  ComfyShelf's code (`detail`, and `debug.where`), so the browser's network tab is enough. Without dev, that stays
  in the server's log (`docker logs comfyshelf-api`).

A request that reads and then writes takes its turn to write first (`BEGIN IMMEDIATE`). Reading first fails at
once with "database is locked" when another writer commits in between, whatever the wait allowed.

### Each part answers for itself

The page, the server and the engines are three parts. None of them stops working because another is away.

- **A request never waits on an engine.** What ComfyUI offers (its nodes and their lists) is kept in memory and on
  disk (`comfy.Client`, `engine-*-nodes*.json` in the data folder), given at any age, and refreshed behind the
  scenes. Files in ComfyUI's folders are read and written directly. What an engine must be told is told beside the
  request (`jobqueue.tell`) or by the queue's worker. Before adding a call to an engine inside a request, ask what
  the request would wait on if the engine took a minute to answer.
- **The page keeps what it has when the server is away.** `AccessGate` leaves the page as it is and shows a small
  notice. Requests that only read are tried again for a few seconds (`api/client.ts`, `patient`), so a short restart
  is a pause and not an error. When the server is back, what is shown is read again.
- **The server stops within a second** (`timeout_graceful_shutdown`), so an update is a restart of two or three
  seconds.

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q
cd web && npm test && npm run typecheck && npm run lint
cd web && npx playwright install chromium && npm run e2e   # the page in a browser, against a demo library and a stand-in ComfyUI
python -m tests.samples demo_images   # a folder of fake ComfyUI PNGs to play with
```

The browser tests run side by side, one run for every two processors (four at most). Each run has its own
server, demo library and ports, and takes its share of the tests. `E2E_RUNS=3 npm run e2e` sets the number of
runs. Every test starts from a reset library, so a test never depends on the one before it.

CI runs the browser tests against the page as it ships, in as many jobs side by side as there are tests to share
out, one job for every 16 tests. Adding tests adds jobs, so a full run takes about as long however many there are.
`PW_BUNDLE=1 E2E_PART=2/3 npm run e2e` runs the second third against the built page, as the second of three jobs
does.

### Stress tests

`tools/stress` runs the app with a large library and long batches, and times each large action against a budget: the
scan, a gallery page however it is sorted or filtered, the Matrix's rows, a New task of 1,000 jobs counted and
queued, the queue listed, moved and cancelled, and stars, tags, collections and the trash for hundreds of images.
It ends with a table of the times, the closest to its budget first, and fails if any went over.

```bash
tools/stress                 # 5,000 images, batches of 1,000 jobs: about two minutes
tools/stress 20000           # that many images
tools/stress 20000 gallery   # one area only
STRESS_SLOW=3 tools/stress   # every budget three times as long, for a slow or busy machine
```

Run them by hand from time to time, and after a change to how images are queried or jobs are queued. The normal
test run and CI never run them; the `Stress` workflow on GitHub starts only when asked (`gh workflow run Stress`).
An area is one file, `tests/stress/stress_<area>.py`, found by its name. The budgets are for an ordinary laptop that
is doing nothing else.

The Python tests check every route's answer against what it declares, that every route says who may call it
(`app/may.py`), and that the generated frontend types are current (`npm run api` after an API change). Every run
uses its own temporary folders, and each test can run alone. The browser tests put the server back as it was before
each test (`web/e2e/fixtures.ts`): import `test` and `expect` from there. `ruff check .` lints the Python code;
`PW_BUNDLE=1 npx playwright test` runs the browser tests on the built page. The stand-in ComfyUI (`tests/fake_comfy.py`) serves node definitions from
`tests/fixtures/object_info.json`; after adding a recipe or a node the app builds, `python -m tests.make_object_info`.

## Templates that work on a picture or video

A template whose `extra.shelf` has `"applies_to": "videos"` (or `"images"`) and a `"menu"` name appears in the
Enhance menu of every file of that kind. The template needs a `LoadVideo` (or `LoadImage`) node at its top level:
the file goes there. The window shows the settings on the template's subgraph box. A setting named `Prompt` starts
as the file's latest prompt. A seed (a setting whose widget inside randomizes after each run) is chosen as in New task: the same seed, N random
ones, or a list. Settings the window does not change are queued as the window showed them. The routes are in
`app/routes/applying.py`.

Convert to video (`app/converting.py`) needs no key. A template that takes one picture (`LoadImage`) and saves a video,
with no video in, is found by its nodes, and its family is in the menu. An entry opens New task as `kind:i2v?family=wan`:
that kind of task, starting on that family. Each picture is put in the template's picture input and handed to the engine
as its jobs are queued. Which families each user sees is the setting `convert.menu.families`.

`"usual": true` marks the template a family is normally used with, for a kind that has several. New task starts on it,
and a finetune with no template of its own uses it. A template with a `length` is a usual one already.

Two more keys, used by Fix face and Replace person (`tools/template_specs/video/wan21_fix_face.py`, `wan22_fix_identity.py`):

| Key | Meaning |
|---|---|
| `points` | Names of text settings picked as points on the file's first frame, `[{"x", "y"}]` in its pixels. The window shows the frame; Queue waits for a click |
| `parts` | `{"frames", "step"}`: the template is built again from its spec for each video, with as many parts as its length needs. Its `build(b, parts)` makes them. The file on disk has two |

A template with `parts` must be one of ComfyShelf's own, since it is rebuilt from its spec. The API image carries
`tools/templates.py`, `tools/subgraphs.py` and `tools/template_specs/` for this.
