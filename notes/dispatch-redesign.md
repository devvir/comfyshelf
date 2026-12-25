# Handing jobs to cards: what it must do

Status: requirements from the owner (2026-12-23), after videos first in line waited twelve hours behind 70,000
images and Wan 2.2 jobs began to fail. The review that reproduced the starvation is `notes/dispatch-review.md`; its
simulations are kept as tests in `tests/test_dispatch.py`. This page is the brief the redesign is built from.

## The owner's requirements, in his words

Queue order is the priority: "a job that's supposed to be high priority stays in the queue until there's nothing left
to do, which is obviously not correct".

On memory: "with my current ram, I cannot do more than one video at a time, due to RAM not VRAM constraints... The
solution is to hold both cards when it needs to run a video, but of course that cannot be hardcoded, that has to be a
calculation on the reality of the box and its resources."

On failures: "we also need to separate 'impossible' from 'needs care'. We cannot simply fail jobs because they failed
on a certain context, the same we fail a job that needs, say, 34GB VRAM that we don't have." And: "the ones that have
a solution need to go back to the queue for a retry, learning from the first failure".

The list:

1. We need to know the cards to have an educated guess of what can or cannot run.
2. We need to know what can run in isolation only (reserving both cards even if it uses one).
3. We need to learn when something fails how to give it a better chance of success.
4. We need to analyze failures to try to pin what caused it, and whether it's solvable.
5. We need to use our educated guesses to tell the user, when queuing, if the job needs special handling.
6. We need to retry things we think can succeed with more care, and retry them with those cares.
7. So retrying is not doing the same thing over and over, but doing it with higher chances (e.g. reserving both cards).
8. Retries are not forever, we just retry when we have something to improve its chances, and when we tried everything
   we fail for good.
9. We always let the door open for the user to retry, assuming they may know better and our guess was simply flawed.

And the ground it stands on: "it is a must to understand and properly codify how the cards are loaded from RAM, what
will end up in the cards at the same time and what is one at a time, and same for RAM: loading 80GB of models for one
job does not mean 80GB need to be at the same time on the card(s) or in RAM, we need to fully understand the process
to make the best educated guesses".

And on what else uses the cards: "the user may be loading other stuff outside comfyshelf in those cards. So we need a
reality check, and we need to be able to tell the user when they need to free the cards if they want a job done, and
those jobs stay queued until they do. As always, they have the chance to say 'no, send it anyway' at their own risk".

And on what is kept: "other users will share this comfyshelf, so any logs must not keep personal or identifiable data.
Prompts, paths in the user's machine, user itself, don't belong in logs. Only generic info such as the source image's
dimensions or the settings".

## What follows from them

- Nothing is hardcoded per model or per machine. Every figure is read from this machine or measured on it.
- An estimate exists before a job has ever run (from its graph and its files), and is replaced by measurement.
- The first job in line starts within a bounded number of hand-outs, or the job itself says why it waits.
- A job that cannot start beside what is running reserves the machine: other cards take only what is known to fit
  beside it, or nothing.
- A failure is classified: the job's own error, the context it ran in (memory taken by a neighbour, by what the
  engine still held, by another program on the card), or impossible on this machine.
- A context failure records what was measured, goes back to the top of the queue, and is retried with a named
  measure of care (alone on the machine, on the other card, after the engines let go of what they hold). Each measure
  is tried once. With none left, the job fails for good, and says what was tried.
- What was learned is stored (it survives a restart) and can be unlearned: a later run corrects a figure that was
  too high.
- The user can always queue a failed job again, as it was or with changes.
- What is learned and logged is about the machine and the models, never about a person: model file names, sizes
  and layouts, a picture's dimensions and frame count, settings, memory figures, which rule decided. No prompt, no
  path on the user's computer, no user or space. A job's own error stays with the job, which only its space and root
  can open; what is kept beside the job for learning (the `needs` table, the lesson of a failure, the server's log)
  holds none of it.
- What a card has free is checked against reality at every decision: memory taken by another program (not by
  ComfyShelf's engines) is seen, not assumed away. A job that would fit the card but for that memory stays queued, and
  says so ("Card 1 has 9 GB taken by another program. Free it to run this job."), with a "Send it anyway" for the
  user who knows better. It is not failed and not retried in a loop meanwhile.

## Stages

1. Done: "Wait for a card with room" is bounded and counted, and never waits for a card that is stopped, set aside,
   silent or whose room is not known. The window of jobs looked at counts only jobs the card may take.
2. Done: for the machine's memory, how ComfyUI holds a model file is in `notes/wan-review.md` (section 7), and
   `app/ram.py` works a job's figure out from its files.
   The card's is worked out from the graph (`app/card.py`, the review's formula for `card_peak`): the largest step, not
   the sum of the files. Its factors are ComfyUI's own, for the families where they could be read; others get 1 GB.
3. Done: the engine reports its own memory apart from the files it reads through the cache, and the figure kept
   per set of models is the last run's. The engine samples its own peak four times a second while a job runs (`comfyshelf_live/state.py`),
   so a restart of the server mid-job loses nothing.
4. Done: one calculation with memory set aside for jobs still loading (`dispatch.fits_now`); the first job in line
   waited for (`fits_beside`); the reason on the job. An engine at rest is told to let go of what it holds when a
   job needs that memory and it would be enough (`dispatch.let_go`).
5. Done: `app/care.py`. A failure for memory is tried again with the next measure that fits it, each once, kept on the
   job (`queue.care`). A job whose models just failed with everything tried is not taken through it all again.
6. Done: `app/forecast.py`, said beside the Queue button of New task, Enhance and the templates' windows.
7. Done, on evidence: a job waits for a card another program uses only after it ran out of memory there. Holding every
   job whose estimate does not fit was left out on purpose: ComfyUI often runs such a job by moving part of the model
   to the machine's memory, and on a small card with a desktop on it most jobs would then never start.
8. Done: `app/costs.py`. A file's cost is shown in Tools > Models and in Explore, and a queueing window offers an
   installed version that takes less. A file at a site is told by its name and size, not its header. The owner (2026-12-23): "if there are already solutions in
   the community that's a better approach (and it means we could try to automate this same argument and tell users
   something like 'this model will require more memory because X and it could work better if we find an alternative
   version Y')". From a file's header ComfyShelf knows its layout: scaled fp8 (read through the system's cache,
   shared by the engines), plain fp8 or fp16 (copied into each engine's memory, and kept there under a LoRA), GGUF
   (its own loader). The model's page, the versions list when downloading, and the queueing window say what a file
   costs on this machine and name the version of the same model that costs less, when one is listed.
