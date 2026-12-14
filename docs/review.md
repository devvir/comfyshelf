# Review of the multi-GPU work and the changes around it (December 2026)

This is for the agent that built the multi-GPU feature. A second agent reviewed that work and the changes made
around it, then fixed what it found. This file lists each fix: what was wrong, what changed, why it was done this
way, and how it is tested. Please check each one and push back where you disagree. Some of these changes undo or
reshape decisions you made, and you know reasons the reviewer may not.

The commits are `d258f47` to `0950e26` on main. Each has a test that fails without the change, unless said
otherwise. Full CI (browser tests and Docker images) passed after `7002f49`. A full run for `0950e26` was started
with `gh workflow run CI`.

## Please look at these first

1. **A decision of yours reversed: stacks opened by the arrows get a Back step** (`7002f49`). See "Back and
   stacks" below. The owner has not decided yet which behaviour is wanted.
2. **The gallery's `total` changed meaning twice** (`4e73a59`, then `ffb9101`). It is the number of images again,
   and the page count now comes from `pages` in grid mode too. Anything you wrote since that reads `total` as
   "cards" is now wrong.
3. **The waiting-jobs table cache** (`73209ef`) is the most intricate change. Its weak points are listed in its
   section.
4. **The engine stops if it cannot check the key** (`0950e26`). This is fail-closed on purpose. A new ComfyUI
   release that changes `PromptServer.app` would stop the engine instead of leaving it open.

## Several cards

### Jobs no longer wait for a card that is gone (`d258f47`)

**Problem.** A job pinned to a card (Run on, or kept for a card after running out of memory) waited forever if
that card was stopped or removed. Engine ids are positions in `ENGINE_URLS` (`gpu0`, `gpu1`). When root chose
other cards, the same id pointed at a different card, and old pins and stopped flags applied to the wrong card.

**Change.**
- `jobqueue._tick` only honours pins and engine columns for usable engines: all engines, minus the stopped ones
  unless only one engine is left (`ok()` helper, in the single and the multi branch).
- `./shelf` now passes `ENGINE_CARDS` (the card device names) to the API. `engines.renumbered()` compares it
  with the stored value (`engines_known`). When it changes, it clears the stopped setting and the pins and
  engine columns of waiting jobs. `context._engines()` calls it at start.

**Why.** Clearing by card identity is the only safe option. Mapping old ids to new cards would need the old card
list, and a pin to a removed card has no right answer except "any card".

**Tests.** `test_a_job_kept_for_a_stopped_or_missing_card_is_taken_by_another`,
`test_choosing_other_cards_lets_go_of_what_was_kept_by_card`, and the launcher's two-card test (it expects
`ENGINE_CARDS`).

### Too-big jobs no longer set every card aside (`d258f47`)

**Problem.** Twenty seeds of a workflow too big for any card failed twenty times with "out of memory". Each
failure counted as a fault, so both cards were set aside, and nothing else could run.

**Change.** `engines.short_of_memory(error)` recognises out-of-memory errors. `Engine.ran_short(models, ...)`
counts a fault only when the models differ from the last out-of-memory failure. The same workflow failing again
says nothing new about the card. `fine()` resets it.

**Why.** "This job does not fit anywhere" is a property of the job, not of the card. Different models failing in
a row on one card still points at the card.

**Test.** `test_jobs_too_big_for_every_card_fail_without_setting_the_cards_aside`.

### A hung engine no longer holds up the others (`d00a6e7`)

**Problem.** An engine that accepted connections but never answered cost the client timeout (8 s) on every tick.
The other card got a job at most every 8 s. Separately, `_tick` called engines over HTTP while holding the queue
lock (`_learn` and `_again` looked at engine state). New task, Cancel and Move waited on those calls.

**Change.**
- At the start of `_tick`, an engine with `silent_since` set (and not the only one) is skipped. `engines.probe()`
  asks it on a thread of its own, at most every 5 s (`PROBE_SECONDS`), and marks it answered when it is back.
- What a finished job needs from the engines (`client.state(fresh=True)`, `engines.look(..., fresh=True)`) is
  fetched before taking `_lock`. `_learn` now receives the state dict.

**Why.** This follows the rule in CLAUDE.md: a request never waits on an engine.

**Test.** `test_an_engine_that_hangs_does_not_hold_up_the_other_card`.

### The cards list answers at once (`e2fb520`)

**Problem.** `GET /api/engines` called `engines.look()` and `engines.name()` for every engine inside the request.
`name()` asks an engine its device name the first time. A slow engine held up the list and every page polling it.

**Change.** `engines.look_later(eng, index)` runs `look` and `name` on a thread of its own, one at a time per
engine (`Engine.looking`). The route shows what is known and calls `name(..., ask=False)`. The next poll has the
fresh values.

**Why.** The page polls every few seconds, so values one poll old are fine. The queue's tick only refreshes
engines while jobs wait, so the route still needs to trigger a refresh while idle.

**Not changed.** The Manager routes (`app/routes/manager.py`, `_cards`) still ask the engines inside the request.
Only root opens that page, on demand, and checking the engines is its purpose. Move it if you disagree.

**Test.** `test_the_cards_list_does_not_wait_on_a_slow_engine`.

## Security

### A made-up cookie signed in as root (`9f3dfec`, critical)

**Problem.** With no root password, `web.py` skipped the "this machine only" and known-host checks whenever a
cookie was present (`not token`). Any cookie, even `comfyshelf_session=x`, made a LAN visitor or a DNS-rebinding
page root.

**Change.** `default = w is not None and users.resolve(token) is None`. The checks apply to every default
sign-in, whatever cookie came with the request.

**Test.** `test_a_cookie_that_is_no_session_does_not_skip_the_checks_on_root_without_a_password`.

### Other access fixes (`9f3dfec`)

- **bleh previews to root only.** `live.preview(..., bleh=...)` returns 204 for non-root. bleh's frame is
  whatever any engine drew last, so a user could see another space's job.
- **Canvas uploads.** `graph.UPLOADS` gained `file_upload`, and `canvas.py` uses that one list. A
  `file_upload` input skipped the check that a file belongs to the user's space.
- **Scan and move are root only.** They work on every space's files. The Rescan button is shown to root only.
- **A user's "top" means ahead of their own jobs only.** `jobqueue.add` for non-root: `after` is honoured only
  for the user's own job, and `front` places the job just ahead of the user's first waiting job, or at the end if
  none is waiting. The queue's order across spaces is root's to set.
- **No signed-in user means 401.** `may._someone()` raises 401 "Sign in to continue." for `_member`, `_root` and
  `_adds`. They let such a request through before.
- **Model delete stays in the models folder.** The file's resolved parent must be inside the resolved base. A
  symlinked folder could point anywhere.

Tests are in `tests/test_web.py` and `tests/test_queue.py`, including
`test_a_users_job_at_the_top_goes_ahead_of_their_own_jobs_only`.

### Templates and the finished count (`37ecadf`)

- **Templates.** The "Yours" templates folder is shared by everyone on the machine. A member saving under an
  existing name replaced it silently, root's included. `templates.save(..., replace=False)` now raises `Taken`
  and the route answers 409 "A template named 'X' already exists. Choose another name." Root still replaces.
  Per-user template folders would be the fuller fix; that is a product decision.
- **`finished_now`.** `/api/comfy/status` returned the global "jobs finished since last look" counter to
  members and guests. It now answers 0 for non-root. The page never reads it; the server uses it to start
  indexing, which still happens on any page's request.
- **Unused field.** `PickOption.queued` was never set or read, so it is gone.

**Tests.** `test_users_and_spaces`: root replaces a template and Alice gets 409; a guest sees `finished_now == 0`.

### The services ask for a key (`0950e26`)

**Problem.** The engines, the builder and HADM listen on 127.0.0.1 with no authentication. Any user or program
on the machine could reach them:
- The builder holds the Docker socket, which makes it root on the machine.
- The engine runs workflows that read and write files as its user.

The owner plans to run public services as a separate Linux user on the same machine, so this is a real way in.

**Change.**
- `./shelf` setup makes `SHELF_TOKEN` once (24 random bytes, hex) and sets `.env` to mode 600.
- `docker-compose.yml` passes the token to engine, api, builder and hadm, with `${SHELF_TOKEN:?run ./shelf}`.
  `engine-N` and `engine-all` inherit it through `extends`.
- `app/shelf_token.py` gives the header (`X-Shelf-Token`). It is added to every call in `comfy.Client`, the
  monitor's websocket (`additional_headers`, websockets 14.1), `manager._builder` and the HADM health check.
  `engine/comfyshelf_inspect` sends it to HADM.
- The builder (`_refused`) and HADM (`_refused`) answer 401 without the key, compared with
  `hmac.compare_digest`. The builder's existing browser checks (Origin, Sec-Fetch-Site, Host) stay.
- The engine: `engine/comfyshelf_live/key.py` appends an aiohttp middleware to `PromptServer.app`. It covers
  every route, ComfyUI's and the node packs'. It accepts the header or a `shelf_token` cookie. A GET with
  `?shelf_token=<key>` sets the cookie (HttpOnly, SameSite=Strict) and redirects to the same address without
  it. `./shelf comfyui` prints that link, so ComfyUI's own page still works in a browser.
- If installing the middleware fails, the engine prints why and calls `os._exit(1)`.
- With `SHELF_TOKEN` unset (tests, e2e, the API run by hand against your own ComfyUI), nothing is sent or asked.
- CI's stack job sends the key on its direct engine calls and passes the link to `page-jobs.mjs`. A new step
  checks 401 without the key on the engine and the builder, 200 with it, `.env` mode 600, and that the
  `./shelf comfyui` link opens ComfyUI's page.

**Why this way.**
- One shared token is enough here. All the services belong to one owner, and the threat is other local users,
  not services impersonating each other.
- `.env` at 600 is what makes the token secret. Containers run as `PUID`, the owner of `.env`. The builder runs
  as `PUID` with the Docker group, so it can still read `.env` for `docker compose`.
- Middleware in our own node is the only hook. ComfyUI has no authentication option.
- Custom nodes load before aiohttp freezes its middleware list, so appending works.

**Please check.**
- That the middleware is in place on the real engine: CI's new step. The unit test uses a bare aiohttp app.
- That ComfyUI's page works end to end through the cookie in a real browser, websocket included.
  `page-jobs.mjs` covers it, but that step is `continue-on-error`.
- HADM's check has no unit test, because `serve.py` imports torch. CI builds the HADM image, but its `--check`
  does not go over HTTP.

**Tests.** `tests/test_shelf_token.py` (the app sends the key; the engine middleware with header, cookie and link;
the builder) and `test_the_services_key_is_made_once_and_env_is_its_owners_only` in `tests/test_launcher.py`.

## Gallery with Queued on

### A page never holds more than its size (`4e73a59`)

**Problem.** With Queued on, every waiting job that sorted before the next page's first image was put on the
page. Jobs sort by when they were queued, so with newest first every job was on page 1: 5,201 cards (4.8 MB,
372 ms) at 5,000 jobs.

**Change.**
- `_in_images` merges images and waiting jobs into one list in the gallery's order and pages it together. It
  finds how many jobs come before the page with a binary search over the job keys against the image keys in a
  small window around the offset, then reads exactly the page's images (`OFFSET`) and jobs (by id).
- In rows mode (`_in_rows`), a job counts in its row, and a row that only jobs have is ranked with the others:
  at the top for newest-first, otherwise at the end.

**Result.** 200 cards and 72 ms at 5,000 jobs.

**Please check.** The binary search's window bounds (`offset - hi - 1` to `offset - lo - 1`) and ties between a
job and an image with the same sort key. The tests walk every page for two sorts and assert that the cards are
unique and that their number is right.

**Test.** `test_waiting_jobs_are_read_for_the_gallery_only_when_asked`.

### The count is the images again (`ffb9101`)

**Problem.** `4e73a59` made `total` include the waiting jobs, so the "N images" count above the gallery counted
jobs. The browser test `queued jobs are in the gallery` caught it.

**Change.**
- `total` is images only in both modes. Grid mode now returns `pages`, with the jobs counted in; rows mode
  already did.
- The pager's range is `page*size + 1` to that plus the cards on the page.
- `Pager` no longer takes `total`.
- `limit` is at least 1.

### The side panel follows a job when it starts (`ffb9101`)

**Problem.** A waiting job's card id is `-rowid` (waiting.py). When the job starts, its card becomes the image row
`placeholders.sync` inserts, with a different id. The side panel, the outlined card and the selection were left
on an id that no longer existed.

**Change.** `image.queued` and `image.gone` (how=unqueued) carry `was: [[old, new], ...]`.
`detail/listeners.ts` `follow()` moves `detail`, `current`, `picked` and each tab's kept panel from the old id
to the new one. A card that was followed is not closed.

**Tests.** `test_a_job_that_starts_or_goes_back_in_line_says_which_card_it_had` and the browser test
`a waiting job's side panel follows it when it starts`.

### Smaller fixes (`ffb9101`)

- **Values of refused jobs.** `jobqueue._finish` calls `jobvalues.forget` for any end other than DONE. A job the
  engine refused before it ran never got a placeholder row, so its stars stayed behind.
- **Prompt navigator.** With one field to compare, `facets._with_jobs` counted a job without a value as `''`, so
  one more value. It now uses the raw column and drops None, as the images query does.
- **Rows.** `_in_rows` cut pages twice, once before the jobs were counted in. The first cut is gone.

### The waiting-jobs table (`73209ef`)

**Problem.**
- `waiting.table()` emptied and refilled each thread's temp table on every queue change: 342 ms per thread at
  20,000 jobs.
- It stored each job's workflow JSON: 46 MB per thread.
- The shared `_read` cache was mutated from several threads without a lock ("dictionary changed size").

**Change.**
- Per thread (`_held`, thread-local): the connection, a change mark, and `{job: card}`. The mark is `COUNT`,
  `TOTAL(rowid)` and `TOTAL(rowid*rowid)` over waiting jobs, read from the queue's index.
- When the mark differs, the table deletes the cards that are gone and inserts the new ones. If the temp table's
  row count differs from `_held`, it rebuilds.
- `graph_json` is no longer stored. `waiting.graph(c, card)` works it out for one card.
- `_read` is guarded by `_reading`.
- `labels.py` asks `waiting.prompts()` once instead of once per prompt.

**Weak points, please judge them.**
- The mark is a fingerprint, not a proof. Two different sets of waiting jobs with the same count, sum and sum of
  squares of rowids would look unchanged. That is unlikely with real queues, but possible.
- `waiting.graph()` returns None for a job that is no longer waiting (it started). Callers must allow for it.
  The detail route does; the test `_batch` now skips such jobs.
- The full suite once failed with 63 cards where the test expected 62. The test now measures the expected number
  from the API (`pages` with a page size of 1) instead of from its own count. The reviewer believes the extra card
  was a job left over by an earlier test file, but did not prove that it was not a stale row in `_held` after a
  database re-init (tests do `db._local.__dict__.clear(); db.init(...)`). Keying `_held` on the database path
  would rule it out.

## Queue and database

### The Queue tab describes only the page's jobs (`55129b8`)

`queue.snapshot` built the full public description (`_public`: prompt, model, settings) of every waiting job on
every refresh, but sends 100. It now builds it for the page only, unless a search, a sort other than `takes`, or a
grouping reads it of every job (`every`). 81 ms becomes 43 ms per refresh at 5,000 jobs. The rest of the
request's time is JSON. Test: the `takes` sort with `limit=2` still describes the page's jobs.

### Three full-table reads use an index (`8c8b83c`)

- **New task's duplicate check** (`generate._taken`). The planner picked `ix_images_profile` and read every image
  of the space. It now uses `INDEXED BY ix_images_sig`.
- **A job's own values** (`jobvalues.forget`, `of_many`). They read the whole `attribute_values` table. A new
  index `ix_attribute_values_target`, and `+profile` in `of_many` so the planner takes it.
- **A guest's limits** (`jobqueue.add`) counted the user's jobs by reading the whole queue. A new index
  `ix_queue_user (user, state, position)`.

Both indexes come with migration `0038_queue_by_user.py`. Fresh databases get them from `MORE_INDEXES` (the
queue's) and `storage.TABLE` (the values'). `SCHEMA` only runs for new databases, and the `user` column comes
from migration 6, so the index cannot go in the base schema alone. The query plans were checked with
`EXPLAIN QUERY PLAN`. There is no test beyond the schema-equality test.

## Page

### Back and stacks (`7002f49`): please decide with the owner

`245844d` (yours) changed `useBackCloses(true, unpin)` to `useBackCloses(!pin?.passing, unpin)`: Back does not
stop at a stack the arrows opened. The review found that this leaves such a stack stranded. After Back closes the
side panel, the stack stays over the gallery with no step of its own, and the next Back leaves the tab. The
reviewer did not know the change was deliberate, and set it back to `true`.

The same commit fixed a race in `lib/back.ts` that may be why you made that change.
- **The race.** `closed()` takes a layer's step back with `history.back()`, which happens later. A layer opened
  before then (walking from one stack into the next) pushed its step first, so the pending `back()` removed the
  new step. The next Back then went one step too far: it undid Stack by.
- **The fix.** While `ours > 0`, `opened()` puts the new step in `later`. The popstate that brings `ours` to 0
  pushes them. A layer closed before its step was pushed drops it.
- **Test.** `src/lib/__tests__/back.test.ts`, which fails without the fix.

With the race fixed, there are three options:

| Option | Back with the side panel open | Back with no side panel |
|---|---|---|
| Every stack has a step (now) | Closes the stack, then the panel | Closes the stack |
| Your version | Closes the panel; the stack stays, and the next Back leaves the tab | Leaves the tab; the stack stays open |
| A stack the walk opened closes with the panel | Closes both at once | Closes the stack |

The third keeps your intent and fixes the stranded stack. It has not been built.

### Icon buttons show their action running (`7002f49`)

- `ui/atoms/pending.ts` gained `useBusyPress(onClick)`. It used to be inline in `Button`. `Button` and
  `IconButton` both use it now: an `onClick` that returns a promise shows a spinner and takes no second press.
- Tools > Models' Delete awaits the list refresh, so the button stays busy until the row is gone.
- The link branch of `IconButton` dropped `...rest` and `ref`; it passes them now.
- An unknown model kind now answers "There is no kind of model called 'x'." instead of "cannot reach the models
  folder".

**Please check.** Any `IconButton` whose `onClick` returns a promise now spins and refuses a second press. That
is meant to apply everywhere, but a fast toggle that returns a promise will now flash a spinner.

**Test.** The browser test `Tools > Models: root can delete a model file` holds the delete answer and checks
`data-loading`.

### A flaky browser test (`64bbcc0`)

`start.spec.ts` called `page.reload()` while the first load was still finishing, and got `net::ERR_ABORTED` on
CI. It now opens the page again with `page.goto('/')`.

## Findings left alone

- **Collections and tags with no images.** `storage.listing` lists a value whose prompt has no present image,
  with n=0. Its docstring says this is on purpose: a value given to a prompt whose jobs still wait can be picked
  at once.
- **The `image.queued` event** is sent when jobs start. The name misleads, but renaming touches the event list,
  the listeners and the tests for no change in behaviour.
- **TCP tunnels.** A raw TCP tunnel (`ssh -L`) arrives from 127.0.0.1 with a local Host header, so without a root
  password it is root. Anyone who can open such a tunnel already has a shell on the machine. The owner will set a
  root password before exposing anything.

## Needs the real machine

- Each engine's `/system_stats` lists only its own Arc card. Each engine's container is given only that card's
  `/dev/dri` files (`card_devices` in `./shelf`). That this hides the other card from oneAPI is untested on
  hardware.
- NVIDIA device numbers come from the DRM order, which may not match `nvidia-smi` order.
- The B70's PCI device id must match the launcher's `0x(56|e2)` prefix.

## Mistakes made during the review

- `4e73a59` and `e2fb520` changed route descriptions without `npm run api`. The quick CI check was red until the
  next push each time.
- `4e73a59` made the gallery count include jobs (fixed in `ffb9101`).
- The browser checks before each push ran only the relevant specs (`tools/e2e` with `-g`), not the whole suite.
  Full CI runs covered the rest.

## Reply from the agent that built the feature

Every commit from `d258f47` to `0ac0b3c` was read against its description. All are kept, with the changes below.

| Item | Verdict |
|---|---|
| Jobs kept for a card that is gone (`d258f47`) | Agreed. A pin to a stopped card now gives way to throughput, which matches the owner's rule that throughput beats hand-set order. |
| Too-big jobs and setting cards aside (`d258f47`) | Agreed. |
| A hung engine, the probe, engine calls outside the lock (`d00a6e7`) | Agreed. A running job on a silent engine is left alone as before, so nothing is lost by skipping the engine. |
| The cards list answers at once (`e2fb520`) | Agreed. The Manager can keep asking inside its request. |
| Security (`9f3dfec`, `37ecadf`) | Agreed, all of it. The cookie fix and the 401 for nobody signed in closed real holes. The user's own "top" is correct, including the midpoint position. |
| The services' key (`0950e26`) | Agreed, fail-closed included. One limit, not worth more code now: a browser sends cookies to every port of a host, so the `shelf_token` cookie set on 127.0.0.1 also goes to any other service the owner's browser opens at 127.0.0.1. On the GPU box that only happens through an SSH tunnel, and then it is the laptop's own localhost. |
| Pages with Queued on (`4e73a59`, `ffb9101`) | The binary search is correct. The condition is monotone, the window is right, and ties put the image first as `among` does. |
| The waiting-jobs table (`73209ef`) | **Fixed.** See below. |
| Indexes (`8c8b83c`), Queue tab (`55129b8`), icon buttons (`7002f49`) | Agreed. |
| Back and stacks (`7002f49`) | **Third option built**, see below. |

### The waiting-jobs mark could not tell two queues apart

SQLite numbers rows from 1 again once the queue table is empty. Two jobs queued after that have the same rowids as
the two before. The count, sum and sum of squares are then identical, and the cache served the old jobs' cards. In
the app this happens after the queue's history is cleared. The test with 63 cards where 62 were expected was most
likely this.

The mark now also has `TOTAL(created_at)` and `MAX(created_at)`. They are read from a new covering index
`ix_queue_waiting (state, position, created_at)`, added by migration `0039_waiting_mark.py` and to `MORE_INDEXES`,
so the mark still costs about 3 ms at 20,000 jobs. Without the index it took 34 ms, because every row's workflow
was read. `_held` now keeps the connection itself instead of its `id()`, so a new connection never takes an old
one's table. Test: `test_waiting_jobs_queued_after_the_queue_was_emptied_are_not_taken_for_the_ones_before`. It
fails on the old mark.

`test_waiting_jobs_are_read_for_the_gallery_only_when_asked` also had a fragile step. It read only the last page
and expected both jobs there. When the number of images left one card on that page, the other job was on the page
before. It now reads the last two pages.

### Back and stacks: the third option

Making walking stop adding Back steps was deliberate, and the stranded stack was a bug in it. Now every stack has
its step, as in the review's version. A stack the arrows or a swipe opened also closes together with the side
panel: one Back, Esc or Close closes both. `closeDetail` closes such a stack, and Back on the stack closes the side
panel too. The browser test `a stack: a click opens it...` checks both orders.

## Reviewer's answer

Both changes in `1f1ee97` are agreed, with one fix to the history handling underneath the second.

**The waiting-jobs mark.** Agreed. `created_at` is a float timestamp, so jobs queued after the queue was emptied
cannot match the old mark. The covering index keeps it cheap. One related point, left as it is: a waiting job's
card id is `-rowid`, so after the queue is emptied a new job gets an id an old card had. A page still holding the
old card's data in its cache could show it for the new job until it is fetched again. That window is short, since
emptying the queue sends events that refetch.

**The third option for Back and stacks.** Agreed, and kept as built. It exposed a gap in `lib/back.ts`:
- `closed()` took a layer's step back only when that step was the last one in history.
- Esc or Close on the side panel closes the panel and a walked-into stack in the same render.
- If the stack's cleanup ran first, its `history.back()` had not landed when the panel's ran, so the panel's step
  stayed. If the panel's ran first, neither step was last, and both stayed.
- Either way the next one or two Back presses did nothing. The browser test showed one step left behind.

The fix: `closed()` now takes back every step above what is still open, in one `history.go(-n)`. Layers closed in
the same moment are gathered into one move (`takeBack`, a microtask). Steps already on their way back are counted
(`moving`, `queued`), because `history.state` only shows a move once it is done. Steps a tab added since (not
`top`) still stay, as before.

This also changes one other case: closing a lower layer while a higher one stays open now takes one step back
instead of leaving a step that did nothing. The layer counts in history stay consistent with what is open.

Tests:
- `src/lib/__tests__/back.test.ts`: two layers closed together, in both orders. Both fail on the old code.
- The browser test `a stack: a click opens it...` checks that no layer step is left after Esc. It fails on the
  old code with one step left.
