# Importing another ComfyShelf: design proposal

Status: built (December 2026), in the steps of section 8.

## 1. What it is

Import brings another ComfyShelf's work into this one: its images and what was said about them, its users and their
spaces, its models, workflows, uploads and node packs. It adds. It never replaces or removes anything in this
install.

- This install's settings stay: hardware, who can reach the page, root's password, the engine's release.
- What exists on both sides is kept once. Where the two sides disagree, the page asks, with a suggested answer that
  keeps this install's version.
- Running the import again brings only what is new. A move from a laptop to a new machine can be done once, then
  repeated after the laptop has made more images.
- The page and the command do the same thing, with one implementation.

## 2. How it reaches the other install

The other ComfyShelf is reached through its own page address, the way a browser reaches it. No SSH, no keys, no
shared folder.

| Needed | Why |
| --- | --- |
| Its address, such as `http://192.168.0.105:8865` | The import asks the other install for its data, as the page does |
| Its root password | Root is the only account that sees every space |
| A version with the export routes (this design) | Older installs are told to update first |
| No newer change to what an import reads | The two installs need not run the same version. An older database is brought up to date on the copy; a newer one is read by the columns both have. Only a migration marked `CHANGES_IMPORT` stops an install without it from importing |

The other install answers from new routes for root only:

| Route | Answers |
| --- | --- |
| `GET /api/export/summary` | Its version, users, spaces, counts and sizes of each kind of file |
| `GET /api/export/database` | A consistent copy of its database, made while it runs (SQLite's backup) |
| `GET /api/export/files?kind=` | The files of a kind (images, models, uploads, workflows): path, size, content hash |
| `GET /api/export/file?kind=&path=` | One file, streamed |

The receiving install does the work in a background task of its own app, in three stages. Only the last one changes
anything here.

| Stage | What happens | Takes | This install |
| --- | --- | --- | --- |
| 1. Look | The other install's database copy and its file lists come over. The summary and the questions are worked out from them | Seconds | Untouched |
| 2. Fetch | The files this install does not have yet (compared by content hash) are downloaded into a staging folder | Most of the time | Untouched: it runs and makes images as usual |
| 3. Apply | The staged files move into place, and the other database is merged into this one | Seconds to a minute | Changed, while running: no restart |

- The staging folder is inside the data folder, so the files stay under its lock, and moving them into place in
  stage 3 is a rename, not a second copy. Models are staged beside the models folder, for the same reason.
- Fetch can be stopped, and goes on from where it stopped when started again. The other install can go offline once
  stage 2 is done.
- Files already here are never downloaded, so a second import after a first fetches only what is new.

## 3. What comes over, and how it merges

| What | Matched by | Merged how |
| --- | --- | --- |
| Users | Name | A new name: the user comes over with their password. A name on both sides: question 1 |
| Spaces (profiles) | Owner, then name | A user's own space joins this install's space of the same person. A shared space joins one of the same name |
| Images | Content (sha256) and space | New ones are copied into the space's folder and come in through the usual path for new images. One already in the space is not copied again |
| Collection and tags (`image_labels`, `prompts`) | Space and image, or space and prompt | Tags are combined. A different collection: question 2 |
| Stars, your attributes (`ratings`, `attribute_values`) | Space, attribute and image | Several values (tags-like): combined. One value that differs: question 2 |
| Attribute definitions (`attribute_defs`) | Id | A new one comes over. Same id, a different type or choices: question 3 |
| Prompt names, notes (`aliases`, `notes`) | Kind, name and user | Missing ones come over. A different text for the same name: question 2 |
| Inspect results, scores, looks | Image and checker or model | Missing ones come over: they took GPU time to make |
| Models | Folder and file name | A new name: copied. Same name, same content: skipped. Same name, other content: question 4 |
| Model details (`model_info`) | Content | Missing ones come over |
| Workflows and templates | Folder and file name | As models: question 5 when the content differs |
| Uploads (`input/`) | File name | As models. These are pictures people uploaded |
| Node packs | Repository | Missing packs are added to this install's list, applied at the Manager's next Apply. Same pack at another version: question 6 |
| Queued jobs | Job | Only when asked for (an option on the page): added at the end of this queue, in their order |
| Generation times (`durations`) | Model and size | Combined: they make the queue's estimates better |

Left out, because they belong to the other machine or are worked out again here: settings, root's password, devices
for notifications, sessions, thumbnails (made again), counts (made again), file moves, submissions, the trash unless
asked for.

## 4. The questions

Each question has a suggested answer, already chosen. A question that does not apply is not shown.

| # | Question | Answers (suggested first) |
| --- | --- | --- |
| 1 | A user named Ana exists here and there. Are they the same person? | Same person: their images join one space. Different people: theirs is imported as "Ana (2)", who can be renamed later |
| 2 | Some images have different stars, collections or other values here and there. Which should be kept? | Keep this install's. Take the imported ones. One answer for all such images, with their count |
| 3 | The attribute Style is a list here and a number there. | Keep this install's (imported values that do not fit are left out). Import theirs as "Style (2)" |
| 4 | Models with the same name are different files. | Keep both (theirs renamed with a suffix). Skip theirs |
| 5 | Workflows or templates with the same name differ. | Keep both. Skip theirs |
| 6 | Node packs are at different versions. | Keep this install's. Take theirs |

## 5. What to import: the choices

What comes over is chosen with a checkbox per kind, on the page and in the command, after the look stage has counted
each one. A kind with nothing to import is shown with its count of 0 and cannot be ticked.

| Kind | Ticked by default | Notes |
| --- | --- | --- |
| Images and videos | Yes | With their thumbnails made again here |
| Their details: collections, tags, stars, your attributes, prompt names, notes | Yes | Without images, they apply to the same images already here |
| Inspect results and scores | Yes | They took GPU time to make |
| Users and their spaces | Yes | Without users, every image goes into one space chosen here (root's own, suggested) |
| Models | Yes | |
| Workflows and templates | Yes | |
| Uploads | Yes | |
| Node packs | Yes | Added to the list; the Manager's Apply builds them in |
| Generation times | Yes | They make the queue's estimates better |
| Queued jobs | No | Added at the end of this queue |
| Images in the trash | No | Kept in the trash here, with when they were trashed |

## 6. The page

Tools, Import gets a third part, beside importing a ComfyUI install and a ComfyUI queue.

1. **Another ComfyShelf.** The address and root's password, then Check.
2. **Check** shows each kind with a checkbox and what it would bring, in short numbers (1.2K images, 38 GB of
   models), what is already here, the free space it needs, and the questions that apply to the kinds ticked.
   Import is disabled while the other install cannot be reached, the password is wrong, nothing is ticked, or there
   is not enough room.
3. **Import** starts the fetch. Progress shows by kind (images, models...) with the size done, and can be stopped.
   ComfyShelf goes on working meanwhile. A stopped or interrupted fetch goes on from where it stopped.
4. When the fetch is done, the answers are applied. If something changed here in the meantime that raises a new
   question, it is asked then.
5. A summary says what came over and what was skipped, and the gallery shows the new images.

## 7. The command

`./shelf import ADDRESS` does the same from the terminal: it asks for root's password of the other install, prints
the summary and the questions, and asks each with the suggested answer as the default.

`--only images,models,...` and `--also queue,trash` change the kinds from their defaults.

Today, `./shelf import [HOST:]FOLDER` replaces this install's database with the other one's. That form is retired:
the folder and SSH forms go away, and `./shelf import FOLDER` keeps importing a plain ComfyUI install.

## 8. Steps

1. The export routes, root only, with tests.
2. Stage 1: the database copy and file lists fetched, the summary and the questions worked out.
3. Stage 2: the missing files fetched into the staging folder, resumable, with progress.
4. Stage 3: the files moved into place and the merge, table by table, with a test per row of section 3 and per
   question of section 4.
5. The page: Check, the questions, progress, the summary. Browser tests.
6. The command, using the same work through the API.
7. Docs: the reference's "Moving to another machine" rewritten as "Importing another ComfyShelf".

## 9. Decided

- The folder and SSH forms of `./shelf import` for another ComfyShelf are retired.
- Images in the trash can be imported, as a choice (not ticked by default): they may be kept on purpose, to compare
  with a final version.
- Users who exist only in the other install come over.
- What comes over is chosen per kind (section 5), not decided once for everyone.
