# Review: why the queue starves its first jobs

Reviewed at `main` 73541ba. Scripts are in `/tmp/review-dispatch/`. Nothing in `/home/claude/comfyshelf` was changed.
"Executed (tick)" means the real `jobqueue.tick` with two fake engines and a real SQLite queue (`sim_tick.py`, `sim_fail.py`).
"Executed (pick)" means the real `dispatch.pick` in a two-engine event simulation that mirrors `_tick`/`_hand` (`sim_pick.py`, `extra.py`).
"Read" means traced in the code only.

## Verdict

Rule 2 ("Wait for a card with room", `dispatch.py:105`) is an unbounded exclusion with no counter, and it is wrong by design.

- A card that leaves a job "for a card it fits" never checks that the other card can or will take it.
- The job it leaves is not counted as passed over (`dispatch.py:125`), so `skips` stays at 0 and "Passed over at most" can never rescue it.
- Executed (pick, `extra.py` E5): a job with `skips=10000` is still left, with `passed=()`.
- In the pick grid, every one of the 74 starving states has fit on. None starves with fit off while file sizes are known. That matches the owner's test.

I could not determine from code alone which state the owner's box was in. It needs the real figures listed at the end. The three candidates below all end when fit is turned off.

## (a) Reproduced starvation

### A1. One card too small for the video, the other held back by rule 3. Unbounded. Most likely on this box.

Executed (tick, `sim_tick.py idle`) and executed (pick, grid R3).

Conditions:
- `needs.peak` for the video's models is 29 GB.
- Card 1 room is 26 GB every time it picks. Anything else on that card does this, because `free` is card-wide: Ollama, a side engine, a display.
- Card 2 room is 31.5 GB.
- `needs.ram` for the video is 55 GB, as `_seen` records from an engine about to be killed (`jobqueue.py:742`).
- MemAvailable is 43 GB and each engine's RSS is 6 GB. Affinity on or off makes no difference.

What happens:
- Card 1: rule 2 drops the videos because they fit card 2. It takes an image, labelled "Fits this card". It never counts a skip and never waits.
- Card 2: rule 3 holds the videos (55 > 43 + 6). It takes images labelled "Needs less memory" until `skips` reaches 10, then returns None to wait for card 1 to go idle (`dispatch.py:115-117`).
- Card 1 never goes idle. It settles and picks in the same `_tick` call, and rule 2 hands it an image every time.

Result (tick, 20 s): 160 hand-outs, gpu0 149 and gpu1 11, video skips stuck at 10, `gpu1.waits=True`, no video started. With fit off, a video starts after 13 hand-outs.

Trace (pick, 3 s images):
```
t=31.3 gpu1 room=31.5 held=6 | other room=24 busy | ram_free=43 | V1.skips=9  -> i21 'Needs less memory' passed=6
t=33.0 gpu0 room=26   held=6 | other room=30 busy | ram_free=43 | V1.skips=10 -> i22 'Fits this card' passed=0
t=34.3 gpu1 room=31.5 held=6 | other room=24 busy | ram_free=43 | V1.skips=10 -> WAITS (None)
t=36.0 gpu0 room=26   held=6 | other idle        | ram_free=44 | V1.skips=10 -> i23 'Fits this card' passed=0
t=36.0 gpu1 ...                                                              -> WAITS (None)   (for ever)
```
This is also the earlier sighting of one card idle for 20+ minutes with videos first in line. The threshold is knife-edge: at `ram=50` the same run starts the video after 23 hand-outs, because 50 is not greater than 44 + 6.

### A2. The other card's room is unknown, so everything "fits" it. Unbounded.

Executed (tick, `sim_tick.py stopped`) and executed (pick, grid R5, R4b, `extra.py` E4).

- `_fits` is true when `card.room is None` (`dispatch.py:70`).
- `others` holds every engine, including stopped, set-aside and silent ones, and the card kept for Inspect (`jobqueue.py:780`).
- `engines.look` sets `room=None` whenever a state call fails (`engines.py:207-209`).

With card 2 stopped by root, card 1 at 27 GB and need 29 GB: 111 hand-outs in 15 s, all images on gpu0, video skips 0, rooms `[27.0, None]`. With fit off, the video is the third hand-out.

The same holds when need exceeds every card (34 GB against 32 GB cards). The job should then run anywhere, but one unknown room makes it wait for that card (E4).

Bounded variants, read only: a silent engine keeps its stale room for as long as it restarts, and a set-aside engine for 60 s.

### A3. Each card defers to the other, because rooms are read at different moments. Unbounded only while the cards stay in step.

Executed (pick, grid R2). In the real tick the video started at the fourth hand-out.

- A card's room at its own pick is read the moment its job ended (`jobqueue.py:704-705`).
- The other card's room is read while it works (`jobqueue.py:699-701`, `756-760`), cached for 1 s (`comfy.py:418-430`).
- If room just after a job is below need and room at work is at or above need, both cards leave the job for each other, with skips 0.

In the pick grid this starved for all 1500 hand-outs with 3 s images and a fixed 1.3 s offset. It ends at the first pick that lands within 1 s of the other card's job end, so with images of varying length it costs a few hand-outs, not hours. I do not think this is the 12-hour cause.

A mixed form also ran (pick, R2 with `ram=55`, 1.2 s images): rule 3's wait and rule 2's exclusion alternate. Each card idles about half the time, skips stay at 10, and no video starts.

### A4. Rule 3 never waits when model file sizes are not found. Unbounded, fit on or off.

Executed (tick, `sim_tick.py nosizes`).

- The wait at `dispatch.py:116` compares file sizes. `jobqueue.py:781` turns an unknown size into 0.
- Then `2*size(holds) >= size(due.models)` holds for any busy card, and nobody ever waits.

Result: skips reached 141, no card waited, both ran images, fit on and fit off alike.

`_size` looks only at `<models>/<folder>/<name>` and caches "not found" for the life of the process (`jobqueue.py:553-557`). A partial miss is enough: if only the text encoder and VAE are found (about 7 to 12 GB), a neighbour holding a 7 GB checkpoint satisfies `2*7 >= size`. Whether the Wan files resolve on the owner's box is unverified. The owner's fit-off test says this was not the cause that time.

## (b) Other starvation paths, read or pick-level only

1. **Window full of jobs the card may not take.** `LIMIT window` is applied before the pin and held-for-engine filters (`jobqueue.py:768-769`, `dispatch.py:104`). Executed (pick, E2): 20 jobs pinned to gpu1 first, a free job 21st, and gpu0 takes None. That card idles without bound.
2. **Card kept for Inspect** (`_lanes`, `jobqueue.py:893-896`). It takes only Inspect jobs but stays in `others`, so rule 2 leaves big jobs for it while any Inspect job waits. Unbounded for that time.
3. **Pin from `_again`** (`jobqueue.py:614`). The retry is pinned to the "better" card. If that card is set aside or silent, the job waits. Only a stopped card releases the pin (`jobqueue.py:771-772`).
4. **Rule 3 beside a long job.** While the other card runs a job "as large", the waiting card never waits and takes small jobs. This is bounded by the long job, but when it ends that card may take the next video itself, so the first card can pass the head job for many videos in a row.
5. **All six videos reach `skips>=10` together.** After the first starts, the rest are "late" (`dispatch.py:131`) and taken ahead of anything, two at once where rule 3 does not hold them.
6. **Affinity** is bounded by `max_skips`, but only hand-outs by a card that has the job in `mine` count. A card excluded by rule 2 adds nothing.
7. **Not found as causes:** skips are not reset by a requeue or a restart (only by a manual retry, `failed.py:74`). `_taking` and archive holds are handled before the limit. A paused queue is intended.

## (c) Proposed design

### Do the existing pieces deliver "one video at a time when RAM says so"? No.

| Piece | Problem | Status |
|---|---|---|
| `needs.ram` | It is total RSS (`state.py:53-60`, statm resident), which includes file-backed pages of mmapped model files that the kernel reclaims. It overstates. | Read |
| `needs.ram` | It is keyed by the job's models but measures the whole process, including models of earlier jobs still cached. An image run after a video learns the video's figure. E3: such an image is then held back like a video. | Executed (pick) |
| `needs.ram` | It is `MAX` for ever (`jobqueue.py:584`), and one sample from a process about to be killed becomes the figure (`:742`). Nothing lowers it. | Read |
| `needs.ram` | It is sampled by the API server every tick, at most 1/s, into `eng.job_ram`, which is in memory. A server restart mid-job loses the peak. | Read |
| `needs.peak` | Same faults: `MAX` for ever, includes whatever was already on the card, keyed without resolution or frame count, includes runs from before the fp8 fix. | Read |
| `short_of_memory` | It compares against MemAvailable now. A job the other card took a second ago has not grown yet. E1: a second 40 GB video is handed out beside one still loading, with 43 GB free. This is how two videos start together and one engine is killed. | Executed (pick) |
| `short_of_memory` | Never measured means never held back. There is no margin. Swap is ignored, so RSS understates once pages are swapped. | Read |
| "due" wait | It decides by file sizes with a hardcoded factor 2. One card waits while the other is free to keep taking jobs (A1, A4). It is not a reservation. | Executed |

### Measurement

- **In the engine:** sample `RssAnon + RssShmem + VmSwap` from `/proc/self/status` once a second on its own thread. Report `ram_now` and `ram_job_peak`, reset at `execution_start` like the card peak, plus `ram_at_start`. The peak then survives API restarts.
- **Per model set, in `needs`:** keep the last 3 completed runs' `ram_peak` and card `peak`, and use their max. A new run pushes the oldest out, so a figure that was too high corrects itself within 3 runs. Store separately `ram_floor`, the last figure seen before an engine was killed, with the neighbour's models and what the neighbour held. `ram_floor` is a lesson, not the need.
- **Never measured:** use the sum of the model files' sizes as the RAM figure, marked as an estimate, and replace it at the first completed run. If the files are not found either, run the job alone on the machine once, which measures it cleanly. Never treat unknown as zero.

### Calculation

All figures are measured on this machine. The only setting is a margin, a fraction of MemTotal.

```
budget      = MemAvailable - margin
              - Σ over engines at work or just handed a job: max(0, ram_need(their job) - their ram_now)
fits_now(j, E)     = ram_need(j) - ram_now(E) <= budget
fits_beside(j, H)  = ram_need(j) + ram_need(H) + Σ ram of running jobs + other RSS <= MemTotal - margin
impossible(j)      = ram_need(j) > MemTotal - margin - other RSS with every engine empty   (measured alone)
```
The reservation term (what running jobs will still grow to) is what today's code lacks.

### `pick` (per free engine)

1. `may` is the jobs this engine may take. Lane, pin and held-for-engine filters go in SQL, before the window limit.
2. `H = may[0]`. If `fits_now(H, E)`, take H, unless a bounded preference applies (step 5).
3. Otherwise H is reserved. Return the first `j` behind it with `fits_now(j, E)` and `fits_beside(j, H)`, labelled "Needs less memory". If there is none, return a wait together with the reason.
4. Delete the `due` logic, the factor 2 and the file-size comparison. No skip counter is needed for memory. H is blocked only by running jobs that do not fit beside it, nothing new that blocks it is started, and the engine whose job ends takes it.
5. Preferences (same model, a card with more room) may pass H only while `H.skips < max_skips`. Every pass by any engine for any reason increments `H.skips`. Rule 2 becomes a preference of this kind. It defers only to a usable card: not stopped, aside, silent or kept for Inspect, with a known room at or above the need. Unknown room never counts as fitting. On equal cards it can simply be removed.

### `_tick`

- Pass `budget` inputs: each working engine's `ram_now` and its job's `ram_need`. A job in `_taking` counts with its full need.
- When pick returns a wait, write the reason on H's `queue.why` ("Waiting for memory: needs 41 GB, 23 GB free"). Clear it at hand-over. It survives restarts and is shown on the job.
- If H does not fit with every engine idle because idle engines hold models in RAM, tell them to free, as `speed.free` does, then take H.
- Guarantee: H starts within `max_skips` + (number of engines − 1) hand-outs, or its row says why.

### Impossible versus needs care

Where today's code fails a job for good on a context failure:

- **`jobqueue.py:727-734`.** A device out-of-memory error fails the job at once unless another card has strictly more room at that moment (`_again`, `:611-612`). On two equal cards that is almost never. Executed (tick, `sim_fail.py` 1): one `UR_RESULT_ERROR_OUT_OF_DEVICE_MEMORY` on gpu0, gpu1 free with the same room, and the job is `failed` with `retried=0`.
- **`jobqueue.py:609-610`, then `:734`.** A second out-of-memory error fails the job whatever the conditions of the retry.
- **`jobqueue.py:744-748`.** Three engine restarts fail the job. Executed (tick, `sim_fail.py` 2): all three runs were handed out beside another running job. Nothing makes a retry run alone. `_lost` is in memory, so a server restart resets the count.
- **`engines.py:36`.** `short_of_memory` does not match `UR_RESULT_ERROR_OUT_OF_DEVICE_MEMORY` (executed). Intel's out-of-memory error counts as an engine fault. Three context failures set the card aside for 60 s (`engines.py:87-92`); this happened in my run. Meanwhile rule 2 keeps leaving jobs for that card.
- **`engines.py:35`.** `alloc` also matches host RAM errors ("Cannot allocate memory", "DefaultCPUAllocator"), which are then treated as card memory and sent to another card. That is the wrong lesson.

Smallest rule set. One column `queue.care` (JSON) carries what was learned. It survives restarts and replaces `_lost` and `retried`.

| Failure | Recorded | Next hand-over |
|---|---|---|
| Engine gone under the job (killed) | In `care`: attempt count, `ram_floor` (the engine's last `ram_job_peak`), MemAvailable then, the neighbour's models. In `needs`: `ram_floor`. | Back at the top. Next run uses `ram_need = max(measured, ram_floor + margin)`. If it ran beside a neighbour, run it alone: the other cards finish and take nothing, and the reason is shown. |
| Device out of memory | In `care`: the card, its `room` and `free` then, and whether anything else held card memory (`total - free - own > 0`). The card peak becomes a floor for that model set. | Back at the top. Run on the other card if its room is larger. Otherwise run on the same card after it frees its models, with nothing else on that card (side engines stopped). |
| Host RAM error in the process | As the first row. It is RAM, not card memory. | As the first row. |
| Any other error | Nothing. | Failed, as today. This is the job's own error. |

- A failure counts toward "impossible" only if it happened under the best conditions: alone on the machine, engines freed, the largest card with nothing else on it.
- One failure under best conditions marks the job "Impossible on this machine: needs more than X GB of card memory" or "more than Y GB of RAM".
- Any failure under lesser conditions is "Retrying alone" or "Retrying on card 2", shown on the job in the queue. It never goes to the failed list.
- A context failure must not count against the card (`fault`) unless jobs of different models fail there under best conditions.
- Correcting a wrong lesson: a floor is replaced by the next completed run of that model set (last-3 window). A floor never excludes a job. At most it makes the job run alone, which always terminates in success or "impossible". Nothing learned can hold a job back for ever.

## (d) Other defects, ranked for this owner

1. **Two heavy jobs start together.** Executed (pick, E1). No reservation for a job just handed out. This is the likely source of the Wan engine kills since 21 December.
2. **Learned figures are contaminated and never lowered** (`jobqueue.py:584`, `593`, `596`). Peak and RSS include earlier jobs' models. One bad row changes dispatch for ever. `needs.at` is written and never read.
3. **Context failures fail jobs for good and set cards aside** (see the section above).
4. **`_size` caches "not found" for ever and unknown becomes 0** (`jobqueue.py:557`, `781`). It silently turns the rule-3 wait off (A4).
5. **State lost at each server restart:** `_lost` (the kill counter restarts, so a job that kills its engine loops across restarts), `eng.job_ram`, `eng.failed` and `aside_until`, `eng.waits`, `_sizes`. The owner restarts on every pull.
6. **The reason is shown on the wrong job.** "Fits this card" and "Needs less memory" are written on the image that was taken. The starved video shows nothing. `eng.waits` is shown on the card only.
7. **`eng.waits` costs a second full `pick`** on every tick that takes nothing (`jobqueue.py:784`). It also reports false when rule 2 is the reason.
8. **`engines.look` sets `eng.models = frozenset()`** whenever `loaded` is empty (`engines.py:215-216`). That includes an engine still loading its first model, when looked at by the other card's pick. Affinity then treats a working card as empty.
9. **`_hand` sets `queue.engine` before sending** (`jobqueue.py:823`). An exception that is not a `ComfyError` leaves the job held for that engine with nothing to clear it until that engine picks it.
10. **Module docstring of `dispatch.py`** states the aim as "the most work done, not the line's order kept". That contradicts the owner's requirement now and should go with the redesign.

## Not verified here

No GPU and no real box. Three questions would settle which of A1, A2 or A4 held the queue:
- the rows of the `needs` table for the Wan model set (`peak`, `ram`);
- each card's `/comfyshelf/state` when idle and at work (`free`, `on_card`, `ram`);
- whether `jobqueue._size` finds the two Wan diffusion model files under the names the queued graphs use.

## From memory, for the main session

- The memory file on ComfyShelf holds a 13 December rule that throughput matters more than queue order. The owner's current statements reverse it: order is the priority, with bounded exceptions. The stored rule is stale.
- The same memory says Ollama and other LLM tools were set up on the box on 20 December. I used that only as a plausible reason for one card having less room (A1). It is not verified.

## Files

- `/tmp/review-dispatch/report.md` (this report)
- `/tmp/review-dispatch/sim_tick.py` (real tick: `mutual`, `stopped`, `idle`, `nosizes`, each with fit on then off)
- `/tmp/review-dispatch/sim_fail.py` (real tick: context failures failed for good)
- `/tmp/review-dispatch/sim_pick.py`, `grid.txt`, `trace.py` (pick grid and traces)
- `/tmp/review-dispatch/extra.py` (E1 to E5)
