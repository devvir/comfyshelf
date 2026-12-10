# Spaces: users, profiles and isolation

Design notes for sharing one ComfyShelf with other people. This is a working document: what exists, what is
missing, and what has to be decided before the app is opened to anyone else. The user-facing description is in
[reference.md](reference.md), under "Users and spaces".

## The idea

A profile is a **space**: an independent container. What a person generates, names and organises in a space stays in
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
- **Queue.** A user sees, cancels and clears their own jobs only. Jobs of other users do not show at all, and a
  user is not told their place in the line. Root sees every job, with the space named. Only root reorders,
  pauses and stops the queue.
- **Names, collections and tags.** Each space names and files its own prompts and images. The same prompt in two
  spaces has two independent names, collections and sets of tags.
- **Live preview and status.** A running job shows only to its own space; others see that the engine is working
  for another space. Stopping a job and following a canvas run check the job's space.
- **The log and the engine's tools** (packs, builds, imports, start and stop) are root's.
- **Settings.** System settings are the same for everyone and only root changes them. User settings (New task
  defaults, where attributes show, notifications) belong to each user and affect only that user.
- **Workflows.** Each user's saved canvas workflows are private. Templates are shared by everyone.
- **Stars** are kept per space, like names, collections and tags.
- **Sign-in.** After five wrong passwords in a row, signing in waits before the next try, and waits longer each
  time.
- **A test in CI** signs in as two users and a guest and fails if anything of one space reaches another: images,
  names, counts, previews, files, jobs and labels.
- **Reach.** This machine, the local network, or everywhere. A tunnel's visitors count as outside.
- **Guest limits.** Jobs waiting at once, jobs per day.
- **Model downloads.** Root always may. A user may when root turned it on for them. The guest never may.
  Everyone may browse the model sites.

## Known gaps

1. **Enhance and Auto enhance use the system's settings** in every space. This is intended for now: the minimums
   and the steps are root's choice. A user cannot have Enhance defaults of their own.
2. **Root in another user's own space** cannot generate there, but can still rate, label, upload and move to the
   trash. Whether root should be limited to looking is an open question below.

## Open questions

**The queue is one line for one GPU.**
- Who goes first? Today "queue at the top" puts a job ahead of everyone, and the last person to do it wins.
  Options: no "top" across spaces (top of *your* jobs only); round-robin between users, so one user's hundred
  jobs do not starve another's one; a share per user; root always first.
- Decided: a waiting user is not told their place in the line, nor anything about other users' jobs.
- Limits for regular users? Today none, by decision: they answer to root. Revisit if abused.

**Several spaces per user.**
- Does a user see the jobs and results of their other spaces while in one? Today no: one space at a time, and
  switching is explicit. Alternative: a combined queue view with the space named, as root has.
- In a shared space, who generated an image? A job records its space, not its user. Proposal: store the user on
  the image, show it in the side panel in shared spaces, filter by it.
- Who may delete in a shared space? Today anyone with access. Options: only the author and root; or a trash per
  space that root empties.

**Root.**
- Root looks into another user's own space but cannot generate in it. Should rating, labelling, uploading and
  the trash be refused there too? Should the page mark that state more strongly
  than "(look only)" in the header? Should the user be able to see that root looked? (Decided for now: no; the
  owner has the files anyway.)

**Guest.**
- Content control: the guest is anonymous. Ideas: a prompt filter (blocked words), SFW-only models and LoRAs,
  no model downloads, a cap on image size and steps, automatic deletion after N days, root's review queue.
- Several guests share one space and see each other's images. Wanted, or a throwaway space per guest session?
- Abuse: rate limit by address as well as by the guest account; a way for root to end all guest sessions at once.

**Accounts.**
- No way to delete a user or a space, only to disable. Deleting must say what happens to the folder.
- A user cannot recover a forgotten password alone; root resets it. Acceptable.
- Renaming a user or a space would rename its folder; not possible today.

**Disk and cost.**
- No quota per space. One user can fill the disk. Idea: a size per space shown to root, an optional cap.

Closed since: the canvas serves an engine file only to the space that put it there or generated it; a job of another
space cannot be read, copied or labelled by its id; what the browser remembers (filters, sizes, open workflows) is
kept per user; every route says who may call it, and a test fails on one that does not.

## Things to verify before sharing

- The page's push channels (job status, live preview) with two users generating at once.
- A session of a disabled user, of a user whose space was unlinked, and of the guest after the guest is turned
  off, on an already open page.
- The reach check behind a tunnel, and with forged forwarding headers.

## Order of work, when the time comes

1. Queue fairness between users.
2. Authorship in shared spaces, and quotas.
3. Guest content control.
