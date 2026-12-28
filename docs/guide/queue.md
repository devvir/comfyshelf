---
title: The queue and the GPUs
group: Engine
order: 31
---

# The queue and the GPUs

Every job waits in ComfyShelf's queue until the engine is free. The Queue tab shows what is running and what is
waiting, and lets you reorder, pause and cancel jobs.

![The Queue tab, with a job running and nine waiting](../images/queue.webp)

## The status bar

The status bar along the bottom of the page is there on every tab. On the left, it shows what the queue is doing and
whether the engine is running. A click on it opens the Queue tab. A rescan's progress and the model downloads show
beside it while they run.

On the right, it shows how busy the machine is: the share of its processors in use, the memory in use, and the swap
in use when the machine has swap. A figure turns red when it is high. To hide these figures, turn off **Show CPU and
memory** in Settings, ComfyUI, Machine. Each card's own memory is shown in the Queue tab.

**Disk** shows the fullest disk that ComfyShelf uses, with its free space. Hover over it to see every disk and what
ComfyShelf keeps on each, such as the output, the models and its own data. Folders on the same disk are counted once.

On a phone, the status bar is one line above the tabs. A tap on it opens the status page, with everything above.

## The logs

**Library log** shows what the last scans and moves did. **Engine log** shows what ComfyUI has said lately, and is
only shown to root. Both open in a panel along the bottom of the page, over the current tab. Drag the panel's top
edge to resize it. The panel keeps its height on this device. Esc closes it.

## The Queue tab

ComfyShelf keeps the queue itself and hands the engine one job at a time (one for each card, on a machine with several GPUs). The queue survives a restart of the
engine or of ComfyShelf.

The tab shows the running job with its progress, then the waiting jobs, then the finished ones. A failed job shows
its error. Each row has the prompt, model, LoRAs, size, settings and seed. ▸ opens a job's details, and a double
click opens New task from the job.

| To | Use |
|---|---|
| Select jobs | Click, Ctrl+click, Shift+click, Ctrl+A for the page, Ctrl+Shift+A for every page, or a group's header |
| New task from jobs | Space, a double click, or **New task...** in the selection bar |
| Cancel jobs | Delete, or Cancel in the selection bar |
| Sort the list | Order, or a column header. Sorting changes the list, not the queue |
| Filter and group | By prompt, model, LoRA, family or seed |
| Remove duplicates | **Remove N duplicates**. A job that repeats a job ahead of it is marked *repeat* |
| Give a collection and tags | **Attributes...**, in a job's menu or behind **More...** in the selection bar |

The list shows 100 jobs a page. **Select all**, in the bar or with Ctrl+A, selects the jobs on this page. When more
jobs are listed, a message above the bar offers **Select all N**, which takes the jobs of every page.

The selection bar holds **New task...**, **Cancel**, **Select all** and **Clear selection**. **More...** opens the
jobs' menu for the selection, with everything else. A right click on a selected job opens the same menu.

**The running jobs** are at the top, one line each. The line fills as its job goes on, and says the step and about how
long is left. Its icons show what the job does and why it was taken ahead of others. Click the line, or tap it, for the
rest: the model and settings, the card it runs on, its side panel and **Cancel**. On a computer the lines are open to
begin with, on a phone they are closed, and each stays as you left it on that device.

**Many files at once.** Generating, converting, enhancing, extending or inspecting many files does not make you wait.
The window closes at once, and the jobs are added to the queue in the background, a few at a time. The first ones can
run while the rest are still being added. The Queue tab says how many files are left. **Stop adding** leaves out the
files that are left and keeps the jobs already added. Clearing the queue also stops adding. A restart of ComfyShelf
does not: the jobs go on being added.

The list shows 100 jobs per page. Selecting, filtering and grouping cover the whole queue.

### Filtering

Type one or more words in the filter. A job is listed when it has every word, in any order.

| A word of | Is looked for in |
|---|---|
| Three letters or more | Everything: prompts, collection, model, LoRAs, settings, size, seed and `#hash` |
| One or two letters | Everything except the text of the prompts |
| One or two digits, such as `20` or `7` | Steps, CFG, seed, width and height, as the whole number |

Use `/` for the parts of a collection's name: `out/dre` finds "outdoors/dresses", and so does `o/d`.

When a word is too short for the prompts, the Queue says so next to the number of waiting jobs, and names the
word. Add letters to that word to search the prompts too.

The Prompt column shows a prompt's collection, or its text when it has none. Sorting by Prompt follows what the
column shows, then the prompt itself, as the gallery sorts prompts. The jobs of one prompt stay together.

## When the disk is full

The queue starts no job while the disk with the output folder or ComfyShelf's data is almost full. The Queue tab and the
status bar then say **waiting for disk space**, and the running job is allowed to finish. **Free space...** leads to the
places that usually help: your models, the trash, and the limit in Settings.

The queue goes on by itself once there is room. A job that still ran out of space is not marked as failed. It goes back
to the top of the queue.

By default 2 GB are kept free. Change it with **Keep free on the disk** in Settings, ComfyUI. Model downloads leave
this much free too: a download that would not fit says so before it starts.

### The system disk

The system disk counts too. With Docker, this is the disk where Docker keeps the engines and everything it built
them from, which is often not the disk of your images. It can fill up without a single image being made, and an
engine cannot start once it is full. The status bar shows the fullest disk, so a full system disk shows there.

`./shelf` lets go of what Docker has not used to build anything for three days, each time it starts. To free more
at once, run `docker builder prune`. It removes nothing ComfyShelf needs to run.

## When a job runs out of memory

A job that runs out of memory is not failed at once. ComfyShelf changes what may have caused it and runs the job again.
Each of these is tried once, when it applies:

| What is tried | When |
|---|---|
| The card with more free memory | Another card has more room than the one that failed |
| Waiting for the card | Another program uses 2 GB or more of the card's memory |
| An engine with nothing loaded | The job failed on the card's memory |
| No other job running | The engine stopped while another card was working too |

A job that waits for the card is marked *Waiting* in the Queue. Open its details to see how much memory the other
program uses. Close that program and the job starts by itself. The jobs behind it run meanwhile. **Send anyway** runs
the job without waiting.

When nothing is left to try, the job fails. Its error says what was tried. **Queue again** starts over.

New task, Enhance and the windows of the templates, such as Convert to video and Extend, say before you queue when a
job needs more memory than a card has, more RAM than the machine has, or so much RAM that only one such job fits at a
time. This is the machine's working memory, and not the space on its disk. The message names the file that takes the most. When a version of the same model that takes less is installed,
**Use the lighter file** puts it in the window.

## What a model file costs

Two files of the same model can need very different amounts of memory. ComfyShelf works this out before a file is used:

- In **Tools > Models**, hold the pointer over a file's size to see how much card memory it takes, and how much of the
  machine's memory.
- A file that needs more than this machine has is marked **Needs more memory**, there and among a model's files in
  **Explore**. The mark's tooltip says why. In Explore it also names a version of the model that takes less, when one
  is listed.

The amount for a file you have not downloaded is told from its name and size, so it is less exact than for a file you
have. A marked file may still run, because the engine can move part of a model out of the card while it works. It is
then slower.

## Failed jobs

A job that fails is kept, with its workflow and its full error, until you have seen to it. A queue left running
overnight loses nothing.

When jobs have failed, the Queue tab shows a red **N failed** button. It opens the list of failed jobs. Jobs that
failed with the same error are listed together, with how many there are and when the last one failed. ▸ on a group
shows its jobs, and ▸ on a job shows its whole error.

| To | Use |
|---|---|
| Run the jobs again as they were | **Queue again** puts them at the end of the queue. **Queue first** puts them at the top |
| Change a job before running it | **New task...** opens the New task window from the job. For a group, the window opens for all its jobs |
| See the whole workflow | **Open in canvas** |
| Remove jobs from the list | **Dismiss** |

Each button works on one job, on a group, or on every failed job.

A job queued again is the same job. When the job was made from an image, such as an enhancement, its result still
goes to that image.

An Inspect job that fails is listed here too. Queued again, it checks the same pictures, and what it finds is shown
on them as usual.

ComfyShelf keeps 5,000 failed jobs and removes the oldest beyond that. Change the number with **Failed jobs kept** in
Settings, ComfyUI. Each user sees the failed jobs of their own space only. That includes root.

**Root also runs the queue.** These controls are root's alone:

- ▶/⏸ pauses after the running job is done. ■ stops now, and the running job goes back to the top.
  A paused queue still runs the quick jobs a window is waiting for, such as a prompt rewritten in New task.
- Top, Up, Down, Bottom, a drag or Alt+↑/↓ move the selected jobs. The selection moves as one block. On a phone the
  four moves are in the menu that **More...** opens. To drag on a phone, hold a finger on a job until it dims, then
  take it where it should go. A line shows the place. Lifting the finger without moving opens the job's menu.
- Each job shows how long it should take and when it should start. The estimates come from how long earlier jobs
  with the same model, size and steps took. A job with nothing to go by shows `?`.

**Other users** see only their own jobs, as waiting or running. They can add jobs and cancel their own.

**ComfyUI's own page** is on the engine's port, on this machine only. Run `./shelf comfyui` to get its link. The
link holds the engine's key, so do not share it. The browser keeps the key after the first visit.

**Jobs queued in ComfyUI's own page** show their settings and the time they have run. ComfyUI sends progress and
previews only to the page that queued a job. A preview for those jobs needs
[ComfyUI-bleh](https://github.com/blepping/ComfyUI-bleh), with `publish_last_preview: true` in its
`blehconfig.yaml`.

### A machine with several GPUs

On a machine with two or more graphics cards of the same maker, `./shelf` sets up one engine for each card. As many
jobs run at once as there are cards. Nothing has to be set, and workflows stay as they are.

ComfyShelf chooses which waiting job each free card takes. It aims to finish the queue sooner, so jobs do not always
run in the order shown:

- A card takes a job it already has the model for, so models are loaded less often (**Prefer the loaded model**).
- A job that needs more memory than a card has free waits for a card with room, and the free card takes a smaller
  job behind it (**Wait for a card with room**). The Queue marks such a job *Fits this card*. A job is left this way
  only for a card that has the room and is taking jobs, and counts as passed over each time.
- Two jobs run side by side only when the machine's memory has room for both. The memory a job will take is set
  aside when a card takes the job. When the first job in line has no room yet, the cards take only jobs that leave
  room for it, or wait. The waiting job is marked *Waiting*, and its tooltip says how much memory it needs and how
  much is free. **Memory kept free** sets the reserve.
- How much memory a job takes is learned from the jobs that ran: for its models, and for how much it makes. A
  5-second video and a 30-second one with the same models are counted apart, so the long one does not hold the short
  ones back. A job of a size never run before is counted as the nearest larger one that ran.
- That figure is a peak, which a job holds only for a moment. So on its first try, a job starts when 85% of it is
  free (**Room needed on a first try**). A job that ran out of memory is tried again only with all of it free.
- ComfyShelf also learns where in a job the memory is taken: loading a model, sampling, or decoding at the end. A
  running job is kept room for the steps it has still to run. A video that takes the most while decoding keeps that
  room until the decode is over, and needs none after it.
- A job of a kind never run before has no steps to go by. Memory is set aside for such a job only while it may
  still be loading its models, up to three minutes. After that, the machine's free memory already shows what the
  job took.
- A card with nothing of its own to run takes Inspect jobs, even when another card is kept for Inspect. This happens
  when no other job waits, or when the first job waits for memory and no job behind it fits. The waiting job still
  comes first: the card takes it as soon as there is room.
- A job passed over many times is taken next.

A job taken ahead of others says why in the Queue, for example *Same model*. A job being run again, because its
engine stopped under it or it ran out of memory, is marked *First retry* or *Second retry* while it runs.

How much memory a job takes is measured the first time a job with the same models runs. Before that it is worked
out from the model files. Two files of the same model can differ a lot here: a file in a quantized layout, such as
ComfyUI's scaled fp8 or GGUF, is read through the system's file cache and shared by the cards, while a plain fp8 or
fp16 file is copied into memory once per card.

Root sees each card above the queue, with what it is doing and how much of its memory is free. Root can also keep
waiting jobs for one card: right click the jobs, then **Run on**. **Any card** frees them again.

**Stopping one card.** The button beside a card above the queue stops that card's engine, for example to use the
card for something else for a while. The job running on the card goes back to the front of the queue, and the other
cards carry on. The same button starts the card again.

**Choosing the cards.** Tools > ComfyUI lists every card of the machine. Untick a card and press **Use these
cards** to run ComfyShelf without it. ComfyShelf restarts, and running jobs go back to the queue. The same list has
each card's engine log. From a terminal, `./shelf cards` lists the cards, `./shelf cards 1` uses only the first,
and `./shelf cards all` uses every card.

**Every card on one job (experimental).** Turn on **Every card on one job** in Settings, ComfyUI, Several cards. A
job that is alone in the queue, with nothing running, then uses every card at once, which can make it up to twice
as fast. The Queue shows **Every card** on such a job, with the reason *Alone in the queue*.

- It only helps a job with CFG above 1. A job with CFG 1 runs on one card as before.
- With two or more jobs waiting, each card takes its own job, which finishes the queue sooner.
- The cards must be of one kind.
- Short jobs stay on one card: see **Only for jobs longer than**.
- ComfyUI documents this for matching NVIDIA cards. On other cards it may not work. A job that fails this way runs
  again on one card, and ComfyShelf waits five minutes before it tries every card again.

While the setting is on, root sees **Every card** beside the cards above the queue: *Ready*, or *Not available*
with the reason when the pointer is on it.

| Setting (Settings, ComfyUI, Several cards) | Default |
|---|---|
| Prefer the loaded model | On |
| Wait for a card with room | On |
| Memory kept free | 6% of the machine's memory |
| Room needed on a first try | 85% of what the job was seen to take |
| Take a job back after | 30 minutes without a sign of work |
| Look ahead | 20 jobs |
| Passed over at most | 10 times |
| Set a card aside after | 3 failures in a row |
| Try the card again after | 60 seconds |
| Every card on one job | Off |
| Only for jobs longer than | 20 seconds |

A card whose engine keeps failing is set aside and tried again later. Its jobs go to the other cards meanwhile.

### A card that stops working

A graphics driver can fail in a way that leaves a job running for ever: the engine still answers, and the job never
moves. ComfyShelf watches for that. A running job whose engine reports no step, no preview and no log line for 30
minutes goes back first in line, for another card. The card shows **Stuck**, gets no more jobs, and its
engine is restarted. When the engine answers again, the card takes jobs as before.

A cancelled job is not left at "Cancelling" either. If its engine neither stops it nor reports anything for two
minutes, the job is cancelled and the engine is restarted.

The first job after such a restart is given 10 minutes. If the engine stops working on that one too, the restart did
not help: the card's driver has most likely failed. The card then gets no jobs until root starts its engine, and its
line says so. Restart the machine. A job that stalls three times has failed, and says so.

The setting **Take a job back after**, with the other settings of the cards, sets the 30 minutes. 0 turns this off.

To keep a card for other programs, write the numbers of the cards to use in `.shelf/engine/cards` (for example
`1`), then run `./shelf` again.

### Side engines

A side engine is a small second engine on a card, beside the card's main one. Side engines run Inspect jobs that use
Counts alone. Those jobs then never wait behind a long job, and a long job never waits behind them.

**Side engines per card** in Settings, ComfyUI, Inspect is **Auto** at first. Auto starts side engines when Counts
jobs are queued, and stops them five minutes after the last one.

- Auto adds side engines a few at a time, while the card and the machine have memory to spare. It measures what
  each one really takes, so other programs using the card are taken into account.
- A side engine holds about 2 to 3 GB of the machine's memory while it works.
- When the machine or the card runs short of memory, Auto stops some side engines at once.
- On a card that also makes images, Auto keeps free the memory that card's last job needed.

Counts runs its detectors on the engine's card, and on the processor only where the card cannot run them. Reading
each picture and preparing it for the detectors still takes the processor, so each side engine uses one processor
thread, and Auto runs at most as many side engines as the machine has threads, less two for everything else.

With a card for Inspect (below), Auto runs side engines on that card only. Without one, it runs them on every card.
**Off** runs none, and a number runs that many on every card, whether jobs are queued or not.

While at least one side engine runs, the cards' main engines leave Counts jobs to the side engines. When none runs,
the main engines take those jobs as usual.

Inspect runs with Counts and another checker stay on the main engines. There, Counts decides which images the other
checker looks at.

**A card for Inspect.** On a machine with several cards, set **Card for Inspect** to a card's number. While Inspect
jobs wait, that card runs only Inspect jobs, and the other cards run everything else. When no Inspect job waits, the
card runs any job again. A job the card is running when Inspect jobs arrive finishes first.

With Auto, Counts then runs on as many side engines as that card has room for, and the other checkers on its main
engine at the same time.

| Setting (Settings, ComfyUI, Inspect) | Default |
|---|---|
| Side engines per card | Auto; or Off, or 1 to 16 on every card |
| Card for Inspect | 0 (none) |
| Images per Inspect job | 1, up to 64 |

**Images per Inspect job.** Each job has a fixed cost: handing it and its images to the engine, and reading the
results back. For a quick checker like Counts that cost can be most of the time. Checking several images per job
pays it once for all of them. If one image of a job fails, the whole job fails, and its images can be checked again.

`./shelf` sets up 16 side engines per card. To set up more, write `SIDE_MAX=24` in `.env`, then run `./shelf` again.
