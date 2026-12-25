---
title: Bringing in what you have
group: Start
order: 3
---

# Bringing in what you have

ComfyShelf can take in what you already have: a ComfyUI install, or another ComfyShelf. Nothing is taken without
your OK, and the source is never changed.

## Importing a ComfyUI install

When ComfyShelf finds a ComfyUI install on this computer, the first visit offers to import it. To import one later,
open Library > Import and choose the install's folder. From a terminal, run `./shelf import FOLDER`.

- Models and images on the same disk are hard-linked. They use no extra space, and deleting the ComfyUI folder
  later removes nothing from ComfyShelf.
- On another disk the files are copied, after a check that there is room.
- Workflows and input images are copied too.
- The install's node packs are added to the list in Library > Node packs, to apply when you choose.

Nothing in the ComfyUI folder changes.

## Importing another ComfyShelf

Another ComfyShelf can be added to this one: a laptop's library brought to a new machine, or a friend's images and
models. An import only adds. Nothing in this install is replaced, and nothing in the other one changes.

Both installs must be running, and this machine must reach the other one's page. Open Library > Import, enter the
other install's page address and root's password there, then press Check.

An address on your own network or on Tailscale is reached with http. Any other address is reached with https,
because root's password and the library cross the internet. A plain `http://` address outside your network is
refused for the same reason.

Check counts what each kind would bring, and what is here already. Each kind has a box. **All**, above them, ticks
every kind that has something to bring, or clears them all:

| Kind | Ticked at first | What comes |
| --- | --- | --- |
| Images and videos | Yes | Each into the space it was in there. A picture already in that space is not added again |
| Artifacts | Yes | The pictures kept on the way to each image, and the originals that Enhance replaced |
| Their details | Yes | Collections, tags, stars, your attributes, prompt names and notes |
| Prompt helper corrections | Yes | Your corrections to the prompt helper's prompts, which later prompts learn from |
| Inspect results and scores | Yes | So the checks do not run again |
| Users and their spaces | Yes | With their passwords. Without them, every image goes into one space you choose |
| Models | Yes | Into the same folders |
| Workflows and templates | Yes | |
| Uploads | Yes | The pictures uploaded to the engine |
| Node packs | Yes | Added to the engine's list. Apply in Library > Node packs builds them in |
| Generation times | Yes | They make the queue's time estimates better |
| Queued jobs | No | Added at the end of this queue |
| Images and videos in the trash | No | They stay in the trash here |

Where both installs have something different under the same name, a question is shown with a suggested answer:

- A user with the same name: the same person, or two people. The second becomes "Ana (2)".
- A different star rating, collection or other value on the same image: keep this install's, or take the other's.
  Tags and other lists are combined.
- An attribute defined differently: keep this install's, or import the other as a second attribute.
- A model, workflow, template or upload with the same name and other content: keep both, or skip the other's. Kept
  files get "-imported" at the end of their name.
- A node pack at another version: keep this install's, or take the other's.

Import downloads what this install lacks, then adds everything ticked. ComfyShelf keeps working meanwhile. A
stopped import goes on from where it stopped, and the files fetched so far are kept.

When ComfyShelf restarts during an import, such as after an update, the import goes on by itself once ComfyShelf is
back. Nothing is added twice. A restart while the other ComfyShelf is still being checked is the exception: check it
again, since its password is not kept.

From the terminal, the same import is:

```bash
./shelf import http://laptop:8865
./shelf import laptop:8865 --only images,details
./shelf import laptop:8865 --also queue,trash
```

It asks for root's password there and asks each question, with the suggested answer as the default. The kinds are
images, details, inspections, users, models, workflows, uploads, packs, times, queue and trash.

Settings, sign-ins and notification devices are not imported, because they belong to each machine.

## Files added by hand

A new image shows in the gallery about a second after the engine saves it. Files you copy into `output/` yourself
are found by a rescan of the library, every 10 minutes. **Rescan the library**, at the top right, does it at once.
