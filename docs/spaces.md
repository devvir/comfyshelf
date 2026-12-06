# Spaces: users, profiles and isolation

Design notes for sharing one ComfyShelf with other people. This is a working document: what exists, what is
missing, and what has to be decided before the app is opened to anyone else. The user-facing description is in
[reference.md](reference.md), under "Users and spaces".

## The idea

A profile is a **space**: an independent container. What a person makes, names and organises in a space stays in
that space. A user holds keys to one or more spaces; root holds every key.

The rule for every feature is one word: **isolation**. A user must never see, by any route, an image, a name, a
label, a job or a preview that belongs to a space they have no access to.

| Who | Spaces | Can |
| --- | --- | --- |
| root | every space | create users and shared spaces, link them, look into any space; add to its own and to shared spaces, not to another user's own |
| user | their own, plus the shared spaces root gave them | work in those spaces, switch between them |
| guest | the guest's own | work there within limits, only when the reach is Everywhere and root allows it |

This is not privacy from the owner. Root has the server and the files; the app says so by letting root look.

## What exists today

- **Accounts.** Name and password. Root creates a user with a one-time password; the user sets their own on the
  first sign-in. Root can reset a password or disable a user. Sessions are signed per user; a new password ends
  them.
- **Folders.** A folder in `output/` is a space. `output/:name:/` is a user's own (`:root:`, `:guest:`),
  `output/<name>/` is a shared one. A shared space cannot be named like `:x:`.
- **Images.** Every image row carries its space. The gallery, the filters, the counts, the side panel, the trash,
  image files and thumbnails only answer within the space of the request. An id from another space is "not found".
- **Routing.** A job carries the space it was queued from and saves under `.staging/<space>/`; the watcher files
  its images into that space.
- **Queue list.** A user sees the jobs of the space they are in. Jobs of other spaces are hidden but still count
  in the estimated start times. Root sees all jobs, with the space named. Moving, cancelling and naming act on
  one's own jobs only; pause, stop and clear are root's.
- **Settings.** The machine's settings are root's. A user may change only their New task and Enhance defaults.
- **Reach.** This machine, the local network, or everywhere. A tunnel's visitors count as outside.
- **Guest limits.** Jobs waiting at once, jobs per day.

## Known gaps (isolation is not complete)

These are real leaks or shared state. Each must be closed before sharing the app.

1. **Prompt names, collections and tags are global.** They are stored per prompt text (`prompts`) and per file
   content (`image_labels`), not per space. Two users with the same prompt share its name, collection and tags:
   labelling it in one space labels it in the other, and can move the other's files.
   *Fix:* key both tables by space. Name suggestions, the prompt list and the labels overview then read one
   space only. Migration: copy each row to every space that has an image of that prompt.
2. **The live preview is not scoped.** `/api/comfy/preview` and the status endpoint show the running job's
   picture and prompt to whoever asks. A user must only see the preview of a job in a space they have access to;
   root sees all.
   *Fix:* the preview and the status carry the job's space; the endpoint answers "another space is working"
   with no picture otherwise.
3. **Model and LoRA usage counts** (Tools, name lists) are counted over every space. The names are the
   machine's and may be shared, but the counts say what others use.
4. **Settings that are personal are stored once.** New task and Enhance defaults are one value for the machine;
   one user changing theirs changes everyone's. *Fix:* per-user values over the machine's defaults.
5. **Page state is per browser, not per user.** Filters, the chosen mode and axes are in the browser's storage.
   Two people on one browser share them. Probably acceptable; decide.
6. **Workflows and templates** (`user/`) are shared by everyone. Decide whether that is wanted (a shared
   library) or whether each user needs their own, with shared ones read-only.
7. **The canvas** runs jobs and reads run results by job id without checking the job's space.
8. **Auto-enhance** runs as the machine, over every space's new images, with root's settings.
9. **The log** (header, root's tools) shows file names and prompts of every space. It should be root's only.
10. **Duplicates.** A second copy of a file goes to the shared trash even when the first copy is in another
    space. Two users generating the same image would lose one. Duplicates must be judged per space.

## Open questions

**The queue is one line for one GPU.**
- Who goes first? Today "queue at the top" puts a job ahead of everyone, and the last person to do it wins.
  Options: no "top" across spaces (top of *your* jobs only); round-robin between users, so one user's hundred
  jobs do not starve another's one; a share per user; root always first.
- What does a waiting user see when nothing of theirs is running? Proposal: their place in line and an estimated
  start ("3 jobs ahead, about 4 minutes"), without what the other jobs are.
- Can a user pause or stop? Today only root. A user should be able to stop their own running job.
- Limits for regular users? Today none, by decision: they answer to root. Revisit if abused.

**Several spaces per user.**
- Does a user see the jobs and results of their other spaces while in one? Today no: one space at a time, and
  switching is explicit. Alternative: a combined queue view with the space named, as root has.
- In a shared space, who made an image? Today nothing records the author. Proposal: store the user on the image,
  show it in the side panel in shared spaces, filter by it.
- Who may delete in a shared space? Today anyone with access. Options: only the author and root; or a trash per
  space that root empties.

**Root.**
- Root looks into another user's own space but cannot add to it. Should the page mark that state more strongly
  than "(look only)" in the header? Should the user be able to see that root looked? (Decided for now: no; the
  owner has the files anyway.)

**Guest.**
- Content control: the guest is anonymous. Ideas: a prompt filter (blocked words), SFW-only models and LoRAs,
  no model downloads, a cap on image size and steps, automatic deletion after N days, root's review queue.
- Several guests share one space and see each other's images. Wanted, or a throwaway space per guest session?
- Abuse: rate limit by address as well as by the guest account; a way for root to end all guest sessions at once.

**Accounts.**
- No sign-in attempt limit beyond a one-second delay. Add a lockout or a growing delay per account and address.
- No way to delete a user or a space, only to disable. Deleting must say what happens to the folder.
- A user cannot recover a forgotten password alone; root resets it. Acceptable.
- Renaming a user or a space would rename its folder; not possible today.

**Disk and cost.**
- No quota per space. One user can fill the disk. Idea: a size per space shown to root, an optional cap.
- Who may download models (Explorer)? Proposal: root, plus a switch per user.

## Things to verify before sharing

- A test that walks every API route as a user of space A and asserts nothing of space B comes back: ids, names,
  counts, previews, files, thumbnails, job details, log lines.
- The same through the page's push channels (job status, live preview).
- Direct file URLs (`/file/…`, `/thumb/…`) with an id from another space.
- A session of a disabled user, of a user whose space was unlinked, and of the guest after the guest is turned
  off, on an already open page.
- The reach check behind nginx, behind a tunnel, and with forged forwarding headers.
- Two users queueing at once: order, estimates, what each sees.

## Order of work, when the time comes

1. Per-space prompt names, collections and tags (gap 1). Everything else builds on it.
2. Preview and status scoped (gap 2), then the canvas and auto-enhance (gaps 7, 8).
3. The isolation test over every route, kept in CI.
4. Queue fairness and what a waiting user sees.
5. Per-user settings, authorship in shared spaces, quotas.
6. Guest content control.
