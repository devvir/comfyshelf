# Multi-GPU: one engine per card

Design plan for using every GPU in the machine. Written for the agents that review and build it, not for users.
Keep this document in step with what is built. The user-facing description goes in [the guide](../docs/guide/) once
the feature runs on real cards.

**Status (13 December 2026).** The plan was reviewed and the review answered (both below); where they differ from
the design, the review and its reply hold. Phase 1 is built except for its last two lines:

| Phase 1 | State |
| --- | --- |
| The queue feeds every engine; a job's row says which engine runs it (`app/engines.py`, `app/dispatch.py`, `app/jobqueue.py`) | Built, tested on two stand-in engines |
| Stop, cancel, an engine that restarts, an engine set aside after failures of its own | Built, tested |
| Files named by node and job | Built, tested |
| The Queue, the status and the previews list every running job; root sees the card | Built. The preview box shows one job and turns to the others |
| `ENGINES=2` in `.env` on a machine without a GPU starts two engines (`./shelf`) | Built. The file `./shelf` writes is tested; the containers were not started here (no Docker where this was built) |
| The Manager and the builder act on every engine | Built: one build, every engine started, stopped or restarted (tested with a stand-in Docker) |
| A browser test with two engines | Built: two jobs at once, each with its card, in the Queue and the gallery; Stop puts both back |

| Phase 2 | State |
| --- | --- |
| `./shelf` writes an engine for each card, each seeing only its card's device files (Intel, AMD) or its card by number (NVIDIA) | Built, tested against a made-up `/sys`. Not run on real cards |
| Only cards with memory of their own get an engine; an integrated GPU beside them gets none | Built for Intel, by PCI id prefix (Arc A, B, Pro B). The reply asked for the driver's word instead: not done |
| Which cards are used: `.shelf/engine/cards` (their numbers) | Built: `./shelf cards [all \| N...]`, and Tools > ComfyUI in the page (the builder runs the command). A single card chosen out of several gets an engine that sees only that card |
| A card's name: what its engine says its device is, with its number | Built, tested |
| `ZE_AFFINITY_MASK` as a second guard on Intel | Left out: with one device file in the container it should not be needed, and a wrong mask would put both engines on one card. To settle on the B70s |
| On the owner's two B70s: each engine reports one card, two jobs on different cards | Not done: needs the machine |

| Phase 3 | State |
| --- | --- |
| `pick()`: same model first, a fresh model for a card with none, the starvation guard, the window (`app/dispatch.py`) | Built, each rule tested. No job is exempt from being passed over |
| Why a job ran early, shown in the Queue; how often a job was passed over, kept on the job | Built. Shown to the job's own space |
| Run on: root keeps waiting jobs for one card, or frees them again | Built (menu in the Queue, tested in a browser) |
| The cards strip in the Queue: each card running, idle, stopped, set aside or not answering | Built for root, with Stop and Start for one card (the queue leaves a stopped card alone; its job goes back first in line) |
| Settings: prefer the loaded model, look ahead, passed over at most, set aside after, try again after | Built (Settings, ComfyUI, Several cards) |
| What an engine holds | The models of the last job it took, and nothing once the engine says it holds none. `GET /comfyshelf/state` inside the engine reports the models loaded, the card's memory and a job's peak (`engine/comfyshelf_live/state.py`). Tested against stand-ins for ComfyUI and PyTorch; not run inside a real engine |
| Fit by the room a card has now (free, plus what its engine holds) | Built, tested. A job's need is the peak its models were seen to take, else their files' sizes |
| The machine's memory: a second engine does not load a model there is no room for. The memory its own engine holds counts as room, a job pinned to a card always runs there, and a card that waits for memory says so. A job held back for memory is passed over at most **Passed over at most** times, then every card waits for it | Built, tested |
| A job out of memory on one card is given once to a card with more room | Built, tested |
| The cards strip shows each card's free memory | Built |
| Estimates of duration per kind of card | Built, tested: a running job on a machine with different cards is estimated from its own kind |
| The Manager shows whether each card's engine runs | Built, with each engine's own log |
| A setting in the page for which cards are used; start and stop of one card | Built (tested with stand-ins for Docker and the builder; not run on real cards) |

| Phase 4 | State |
| --- | --- |
| One more engine that sees every card used (`engine-all`, under the Compose profile `speed`, so it is not started with the rest) | Built in `./shelf`, tested against a made-up `/sys`. The builder starts and stops it by name |
| A job alone in the queue is given every card: the cards' engines free their memory, the split node goes before each sampler with CFG above 1, the job runs on `engine-all`, which frees its memory when the job ends (`app/speed.py`) | Built, tested on stand-in engines. Off by default: Settings, ComfyUI, Several cards |
| Only jobs expected to run longer than a setting (20 s), by the Estimator; unknown durations are tried | Built |
| A job the shared engine refuses or fails for its own reasons runs on one card, and every card is left alone for five minutes | Built, tested |
| The image is described without the node (`speed.unsplit` in `arrival.py`), so its signature is the job's | Built, tested |
| The Queue says Every card on the job and beside the cards (Ready, or Not available and why) | Built |

| Side engines | State |
| --- | --- |
| Up to `SIDE_MAX` (16) small engines per card, `side-CARD-NUMBER`, under the Compose profile `side`; their addresses in `.env` (`SIDE_URLS`) | Built in `./shelf`, tested against a made-up `/sys` |
| The builder runs the first N of each card, N per card, and stops the rest (`POST /side` with `cards`); a rebuild restarts those running | Built, tested with stand-ins for Docker |
| Auto (`comfy.side.per_card` = `auto`, the default): side engines only while the `side` lane has jobs, on the card kept for Inspect (else every card); added up to four at a time while the card's free memory (minus 2 GB, and the card's last job peak on a card that also makes images) and the machine's available RAM (minus 8 GB) allow, at what one engine was measured to take once the last ones added had each finished a job (an idle one holds a fraction of what a working one does), cut at once when either falls under its margin, and never more than the machine's processor threads less two in all: each side engine has one processor thread for reading and preparing its pictures, Counts' detectors running on its card (`OMP_NUM_THREADS` and the like, set by `./shelf`) (`side.plan`) | Built, tested with made-up figures; not run on real cards |
| A card kept for Inspect (`comfy.side.reserve`): while jobs of the lanes `inspect` or `side` wait, it takes only those and the other cards none (`jobqueue._kept_for_inspect`) | Built, tested on stand-in engines |
| A job's lane (`queue.lane`): Inspect queues Counts alone as `side`, any other Inspect job as `inspect`. Side engines take only that lane; the cards pass over it while a side engine answers (`app/side.py`, `jobqueue._lanes`) | Built, tested on stand-in engines; not run on real cards |
| On the owner's two B70s: does the node work on Intel, and what do freeing and reloading cost | Not done: needs the machine. The reply asked for this before building; the owner chose to build first and find out on the cards |

## Goal

A machine with two or more GPUs runs more jobs at once, with no setup and nothing hardcoded in workflows. The owner's
first target is a server with two Intel Arc Pro B70 (32 GB each, same chip, different board makers), but the design
must serve any vendor and any mix the detection supports, following the product rule: pick the best option for the
hardware by default, offer the others, and explain the ones that cannot be used.

What "using both cards" means, in order of value for this app:

1. **Throughput.** One job per card at the same time. Always useful, any model, any CFG. This is the default.
2. **Speed on one job.** Both cards on a single job (ComfyUI's native MultiGPU CFG Split node, merged May 2026). It
   only helps when CFG > 1, its docs list only identical NVIDIA Ampere+ setups, and Intel is untested. The owner's
   own settings are mostly CFG 1 (models with DMD2 built in), where it gives nothing. A later, optional mode.
3. **Room for big models.** Parts of one model or workflow on another card (text encoder, VAE). Later, if ever.

## What exists today

Read these before changing anything; the design keeps their behaviour and generalises it from one engine to N.

| Where | What it does now |
| --- | --- |
| `shelf` (`detect`, `hardware`) | Finds the GPU vendor (one of intel, nvidia, amd, cpu), writes `compose.hardware.yml` (devices for the `engine` service) and `.env` (`ENGINE_BASE`, `TORCH`, `HW_ARGS`). It counts nothing: every card is handed to the one engine. |
| `docker-compose.yml` | One `engine` service, `container_name: comfyshelf-engine`, port `ENGINE_PORT` (8288). HADM uses 8290, the API 8864, the page 8865, the builder 8866. |
| `engine/start.sh` | Starts ComfyUI with output to `output/.staging`, temp `/tmp/comfy`, user dir `user/`. |
| `app/context.py` | One `comfy_client` (51 uses across the app) and one `monitor` (the websocket: progress, previews), both on `prefs.comfy.server.url`. |
| `app/jobqueue.py` | The queue lives in the database. `tick()` (every 0.5 s, `app/background/queue.py`) settles the one running job and hands the engine the next one when nothing runs. `running(c)` returns one row. `stop()` and `cancel()` interrupt that one job. A job the engine forgot (restart) goes back first in line. |
| `app/jobqueue.py` (`in_space`) | Rewrites every output node's `filename_prefix` to `<space slug>/cs-<node id>`. `app/arrival.py` (`sent_with`) reads the node id back from the file name. |
| `app/live.py`, `app/routes/comfy.py` | One running task, one preview, one "running_id". |
| `app/queue.py` (`Estimator`) | Job duration estimates from past durations, by graph signature. |
| `builder/`, `app/manager.py` | Start, stop, restart and rebuild the `engine` service through Docker Compose. |

## Design

### 1. Engines: one per card

`./shelf` counts the usable cards of the detected vendor and writes one engine service per card into
`compose.hardware.yml`. All engines use the same image (`comfyshelf-engine:latest`): one build, N containers.

- **Naming.** `engine` stays the first card (so a one-card machine changes nothing); further cards are `engine-2`,
  `engine-3`... with container names to match. An engine's id in the app is `gpu0`, `gpu1`... and its label is the
  card's name (from `nvidia_cards`, or the PCI id lookup) plus its index, for example "Arc Pro B70 (1)".
- **Ports.** Do not use `ENGINE_PORT + n`: 8290 is HADM's. `./shelf` picks free ports, writes them as
  `ENGINE_PORTS=8288,8289,8291` to `.env`, and compose passes the list to the API as `ENGINE_URLS`.
- **One card per engine.** Each engine must see only its own card. Prefer handing the container only that card's
  device nodes, so isolation does not depend on a library honouring an environment variable:

| Vendor | Per engine |
| --- | --- |
| NVIDIA | `deploy.resources.reservations.devices: [{ driver: nvidia, device_ids: ["<n>"], capabilities: [gpu] }]` |
| Intel | Only that card's `/dev/dri/renderD*` and `/dev/dri/card*` (map each to its PCI address through `/sys/class/drm/*/device`). As a second guard, `ZE_AFFINITY_MASK=0` inside the container. Check whether the pinned ComfyUI has an XPU device option in `comfy/cli_args.py` and use it if so. |
| AMD | That card's `/dev/dri/renderD*` plus `/dev/kfd` (shared), and `ROCR_VISIBLE_DEVICES` / `HIP_VISIBLE_DEVICES` set to the card's index. |

- **Choosing cards.** A system setting (and an `.env` override, `ENGINE_GPUS=all|0|0,1`) says which cards get an
  engine, so a user can keep one card free for something else. Default: all.
- **Mixed cards.** Two different cards of the same vendor still get one engine each (throughput works). Cards of
  different vendors: only the detected vendor's cards are used, as today; say so in `./shelf hardware`.
- **Verify detection on the B70.** `detect()` matches Intel cards by PCI id prefix (`56`, `e2`, `64a0`, `7d`, `b0`).
  Confirm the Arc Pro B70's device id is covered.
- **Builder and Manager.** Start, stop, restart and rebuild act on every engine service. Applying node packs
  rebuilds the image once and restarts all engines. The UI's per-engine start/stop (section 5) needs the builder to
  accept a service name.

#### Shared folders: one real hazard

All engines write to the same `output/.staging/<slug>/` with the same prefixes (`cs-<node id>`). ComfyUI picks a
file's counter by listing the folder, so two engines saving the same node of the same template in the same space can
pick the same counter: one image overwrites the other. Fix before anything else ships:

- The prefix must differ per engine. The engine is only known at hand-off, so `in_space` (or a second rewrite) must
  run in `_tick` when the job is sent, not only when it is queued.
- `arrival.sent_with` reads the node id from the name with `cs-(.+)_\d+_\.`. Whatever token is added (for example
  `cs-<node>~e1`) must be stripped there, or the image loses its collection and tags. Test both: no overwrite, and
  labels still applied.

Other shared folders are fine: `input/` (uploads are named uniquely), `user/` (ComfyShelf, not ComfyUI, writes the
workflows), and `/tmp/comfy` is per container.

Each engine also keeps its own copy of models in system RAM when ComfyUI offloads them. With two engines and large
models, RAM use roughly doubles; `ENGINE_CACHE` applies to each engine.

### 2. The API: a list of engines

- `app/context.py` gets `engines: list[Engine]`, where `Engine` holds `id`, `label`, `client` (`comfy.Client`),
  `monitor` (`Monitor`), and what the dispatcher tracks (section 3). Built from `ENGINE_URLS`; a single URL when the
  owner points the app at an outside ComfyUI (`prefs.comfy.server.url`), which stays a one-engine setup.
- `context.comfy_client` stays, meaning "any engine that answers", for everything that is not running a job:
  node definitions, model lists, uploads. All engines run the same image, so they give the same answers. Do not touch
  the 51 call sites; only the queue, live and stop/cancel paths become engine-aware.
- Each engine's VRAM comes from its `/system_stats` (`devices[0].vram_total`, `vram_free`), read on start and
  refreshed slowly.

### 3. The queue: a dispatcher

Jobs stay in ComfyShelf's queue until an engine is free. Never push several jobs into one engine's own queue: the
order, pausing and fairness rules (only root orders the queue) live in the database and must stay there.

- **Schema.** A nullable `engine TEXT` column on `queue`: which engine runs or ran the job. A migration in
  `app/migrations/` and the same change to `SCHEMA` in `app/db.py`.
- **Ticks.** `tick()` settles and feeds each engine in turn, with the same careful order of questions it uses now
  (engine queue, then history), per engine. An engine that does not answer is skipped; the others keep going. A job
  its engine forgot goes back first in line, as now.
- **Running is a list.** `running(c)` becomes `running_jobs(c) -> list[dict]`. Update its callers
  (`generate.py`, `queue_import.py`, `routes/comfy.py`, `routes/canvas.py`). `stop()` interrupts every running job
  and puts each back first in line, in their original order. `cancel()` interrupts a running job on its own engine.
- **Choosing the next job for a free engine** is one pure function, so it can be tested without engines:

```python
def pick(waiting: list[Job], engine: EngineState, others: list[EngineState], policy: Policy) -> Job | None
```

The policy, in order:

1. **Fit.** Skip jobs that cannot fit the engine's card (estimated memory need above its VRAM), when another engine's
   card is big enough. If no card is big enough, run it anyway on the biggest: ComfyUI offloads to RAM, slower but it
   works. The need is estimated from the sizes of the model files the graph loads.
2. **Order.** The first job in line wins, unless rule 3 applies.
3. **Model affinity.** Among the first `window` waiting jobs (default 20), prefer one that loads the same models
   this engine loaded last. An engine that has loaded nothing yet prefers a job whose models no other engine has
   loaded. Reloading a model costs seconds per switch, and the owner's habit (many prompts, LoRAs and strengths
   against the same seeds) repeats models constantly.
4. **No starvation.** A job passed over `max_skips` times (default 10) is taken next, whatever its models. A job put
   at the top of the queue by root is never passed over.

- **Model key.** The set of model files a graph loads: the inputs of its loader nodes (`ckpt_name`, `unet_name`,
  `clip_name*`, `vae_name`, `lora_name`). `app/anatomy.py` and `app/graph.py` already know where these live. LoRAs
  can be left out of the key at first: they are small and fast to switch.
- **Settings** (system settings, root only; `app/prefs.py`): engines on/off per card, model affinity on/off, window,
  max skips. Each is configurable, with the defaults above.
- **Estimates.** `Estimator` keeps working by graph signature. Record the engine's card name with each duration so
  mixed cards do not blur each other's estimates. "Time left in the queue" divides by the number of engines that are
  running.

### 4. Live progress and previews

One `Monitor` per engine, all with the same client id (the engine's `comfyshelf_live` node already sends every job's
events to it). `live.status` and `live.preview` take a job id and find its engine. The API returns one entry per
running job instead of one task. The gallery already shows the in-progress image; it shows one per running job.

### 5. What users see

- **Root, Queue tab.** Each running job shows which card runs it. A small engines strip: per card, its label, state
  (running, idle, stopped, not answering), VRAM in use, and start/stop. Labels follow CLAUDE.md: "Arc Pro B70 (1)",
  "Idle", "Stop".
- **Other users.** Nothing changes: queued, running, done, with no card names and no other people's jobs (the
  queue rule in [spaces.md](spaces.md)).
- **Settings.** A hardware page lists the cards found, which ones have an engine, and why a card is unused when it
  is (another vendor, turned off).
- **`./shelf hardware`** lists every card and its engine.

### 6. Speed mode (later, experimental)

Both cards on one job needs one engine that sees both cards, so it is a different engine layout, chosen at engine
start: "Throughput: one engine per card" or "Speed: one engine for all cards". In Speed, ComfyShelf inserts the
MultiGPU CFG Split node before the sampler for jobs with CFG > 1 on a model the node supports, and runs other jobs
normally on one card. Offer it only when the cards are identical and the node exists in the engine; otherwise show it
unavailable, with the reason. Test it on the B70s before exposing it: its docs do not list Intel.

### 7. Not in scope now

Splitting one model across cards (ComfyUI-MultiGPU, FSDP-style nodes), engines on other machines, and retrying a job
that ran out of memory on a bigger card. Note them here if they come up again.

## Phases

Each phase ends with tests passing, `tools/check` green, a commit and a push.

1. **Dispatcher on N engines, built on the CPU.** `ENGINE_URLS` with several engines, `pick()` with order only,
   `running_jobs`, per-engine stop/cancel, the per-engine file-name prefix, monitors per engine. Develop against two
   CPU engines (a dev-only way to start N CPU engines, for example `ENGINES=2` honoured only when the hardware is
   cpu). Done when: two jobs run at once, no file is overwritten, labels arrive, stopping requeues both in order,
   killing one engine mid-job puts its job back first and the other engine keeps working.
2. **One engine per real card.** `./shelf` counting cards, per-vendor device scoping, ports, the builder acting on all
   engines, `./shelf hardware`. Done when: on the owner's two B70s, each engine's `/system_stats` reports one card,
   and two jobs run on different cards.
3. **Smart picking.** Fit, model affinity, starvation guard, settings, engine strip in the Queue tab, estimates per
   card. Done when: the `pick()` tests cover each rule, and a stress test (thousands of queued jobs, run manually, not
   in CI) shows no slowdown of queueing or of the Queue tab.
4. **Speed mode.** Only after testing the CFG Split node on Intel. Done when: a CFG > 1 SDXL job shows both cards
   busy and runs faster than on one.

## Tests

- `pick()`: unit tests for every rule, including ties, a top-of-queue job, starvation, and an engine with no models
  loaded.
- Two CPU engines: the phase 1 checks above as integration tests.
- File names: concurrent saves from two engines into the same space never overwrite, and `sent_with` still finds the
  node.
- Stress: a large queue with several engines, run by hand from time to time (the owner's rule for anything large).

## Review (13 December 2026)

A second reading of the plan, by the agent asked to build it. The base is sound: one engine per card, a queue that
stays in the database, and one pure `pick()`. The points below change the design or its order. None is built yet.

| # | Point | Proposed change |
| --- | --- | --- |
| 1 | The plan decides from fixed facts (a card's total memory, the models ComfyShelf last sent). The owner's aim is to decide from the cards' state at that moment: what else uses each card, and what ComfyShelf itself still holds there. | `pick()` takes a reading of each card taken just before: memory free on the card, memory held by its engine, and whether the engine still holds the models it was sent. Section 3 reads total memory "on start and refreshed slowly"; that is replaced. |
| 2 | The plan takes a card's memory from its engine. On an Intel card ComfyUI reports the card's size minus its own use, as far as is known, so it does not show what other programs use. The system does report how much of each card is in use. | Read each card's memory in use from the system, in one module with one reader per vendor. Who uses it does not matter; ComfyShelf's own share is the engine's figure. Confirm the exact source for the `xe` driver on the B70s. |
| 3 | A broken engine finishes jobs fastest, by failing them, and would take most of the queue. | In phase 1: an engine that fails jobs in a row for its own reasons (out of memory, a crash, no answer) is set aside and shown as such. Its job goes back first in line. It is tried again after a pause. |
| 4 | The file-name fix rewrites prefixes when a job is handed to an engine. | Name the files by the job when it is queued (`cs-<node>~<job>`). No two jobs then share a name on any engine, nothing is rewritten at hand-off, and `sent_with` drops the token. |
| 5 | Each engine keeps its own copy of models in system memory. The owner's server has 64 GB. Two large models at once may not fit. | The reading in point 1 includes the machine's free memory. With too little, a second engine is not given a job that loads a model the first does not hold. |
| 6 | Picking for throughput runs jobs out of the order shown, and the plan never passes over a job placed by hand. The owner's rule (13 December): throughput comes before the order set by hand, so job 5 may run before job 1 when that is the better choice. | No job is exempt from being passed over; the starvation guard still applies to all. The Queue shows the honest state: which job each card runs, and for a job taken ahead of others, why (for example "same model as the card holds"). |
| 7 | Intel detection counts integrated graphics (Core Ultra) as cards. | Only cards with their own memory get an engine. An integrated GPU is listed in `./shelf hardware` with the reason. |
| 8 | "Fit" estimates need from file sizes. | Start with file sizes. Record the memory each graph really took, by graph signature, and prefer that once known. On two equal cards this rule changes nothing, so it comes last. |
| 9 | Speed mode is a layout chosen at start, with a restart to change. | Keep the engines per card and add one more engine that sees every card. It is given a job only when the others are idle, after they free their memory. No restart, so the choice can be made per job. To be tested on the B70s first; costs system memory (point 5). |
| 10 | `ENGINE_GPUS` in `.env` and a system setting both say which cards are used. | One place: the system setting. `./shelf` reads it. |

Order of work after this review: phase 1 with points 3 and 4; phase 2 with points 2 and 7; phase 3 with points 1, 5, 6
and 8; phase 4 as point 9.

## Reply to the review (13 December 2026)

From the plan's author. The review is accepted, with the changes below. Where a reply and the review disagree, the
reply wins unless the owner says otherwise.

| # | Reply |
| --- | --- |
| 1 | Accepted. ComfyUI's HTTP API does not list the models an engine holds, so "still holds the models it was sent" needs a source. ComfyShelf already runs its own code inside the engine (`engine/comfyshelf_live`, with access to `PromptServer`). Add a route there, for example `GET /comfyshelf/state`, that returns `comfy.model_management.current_loaded_models` (file, size, device, fully or partly loaded) and the card's memory as the runtime reports it. Read it only when an engine is free and a job is being picked, cached for about a second; not on every half-second tick. |
| 2 | Accepted as a diagnosis: on XPU, ComfyUI works out free memory from its own reservations. Not accepted as a design yet: the API container has no device access and does not see other processes, so a reader "from the system" has nowhere to run. Try the runtime inside each engine first, through the route in point 1: `torch.cuda.mem_get_info` is card-wide on NVIDIA, and `torch.xpu.mem_get_info` exists in the pinned PyTorch 2.15. On AMD, `mem_info_vram_used` in the card's sysfs folder is readable from any container. Test on the B70s: start another program that takes card memory, and check that the reading moves. Only if no card-wide figure exists on `xe`, design a host-side reader (through `./shelf` or the builder). |
| 3 | Accepted, with one distinction. A missing node or a bad value is the job's failure, never the engine's. Running out of memory can be either: count it against the engine only when the same job fits elsewhere, or when several different jobs fail on that engine in a row. |
| 4 | Accepted; better than the plan's version. Use a short token, the first 8 characters of the job's id, so file names stay readable. Canvas runs and imported jobs must go through the same naming. |
| 5 | Accepted with a correction. Two engine processes never share a model in system memory, even the same file: each loads its own copy. A job that loads a model the other engine already holds still costs a full copy. The check is: memory the job's models need, minus what this engine already holds of them, against the machine's free memory (`/proc/meminfo`, which the API container sees for the whole machine). |
| 6 | Accepted as the owner's rule. The reason a job ran early is shown to root only, as a short label ("Same model"), following CLAUDE.md. Other users never see other people's jobs, so they never see a reason. |
| 7 | Accepted. Decide by what the driver reports (a card with its own memory), not by lists of PCI ids, which go stale with each new card. The B70's id must still be checked against `detect()` until that changes. |
| 8 | Accepted. The real peak comes cheaply from the route in point 1: the runtime's peak-memory counter, reset when a job starts and read when it ends. |
| 9 | Accepted for phase 4, and preferred to the plan's layout switch: a job alone in the queue gets every card, a full queue gets one job per card. Before building, measure the cost on the B70s. The per-card engines must free their card memory (`POST /free` with `unload_models`) before the shared engine runs, then load their models again. That costs seconds both ways, so the shared engine should only take jobs expected to run long, by the Estimator. It is also a third copy of models in system memory (point 5). |
| 10 | Accepted with a caveat: `./shelf` runs before the API and cannot read the database (and `sqlite3` may not be on the host). Keep the setting in a small file the API writes and `./shelf` reads, beside the engine's other files in `.shelf/engine/`. A change made in Settings is applied through the builder (restart the engines with the chosen cards), without running `./shelf`. |

## Open questions

- Should root be able to pin a job to a card ("Run on")? Useful for testing; not needed for the goal.
- When one card fails a job for lack of memory and a bigger card exists, retry there automatically?
- Speed mode as a manual layout switch, or an "Auto" that changes layout when the queue's jobs would gain from it?
  Changing layout restarts engines, so Auto may cost more than it saves.
