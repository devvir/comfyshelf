---
title: The menu, Tools and Library
group: Engine
order: 33
---

# The menu, Tools and Library

The tabs along the top are Start, Gallery, Queue, Canvas and Explore. Everything else is in the menu behind the
avatar at the top right. The film icon beside it opens the video editor.

## The menu

| Entry | What it does |
|---|---|
| Tools | Opens the Tools page. |
| Library | Opens the Library page. |
| Settings | Opens Settings. |
| Scan file system | Finds files added, moved or deleted outside ComfyShelf. Only root sees it. |
| Restart engine | Restarts ComfyUI. Any running job is cancelled. Only root sees it. |
| Update | Opens Tools > ComfyUI, to update ComfyUI. Only root sees it. |
| Documentation | Opens this guide. |
| Log out | Signs you out. Shown when ComfyShelf asks for a password. |

A mark on the avatar means that a tool wants something looked at. The same mark shows beside that tool.

## Tools and Library

**Library** holds what you have. **Tools** holds what works on it.

| Page | Group | Tools |
|---|---|---|
| Library | Your library | Models, Workflows, Prompts, Clean up |
| Library | The engine | Node packs, Model downloads, Import |
| Tools | Image tools | Enhance, Auto enhance, Convert to video, Inspect |
| Tools | The engine | ComfyUI (Start, Stop, Restart) |

The search above a page's tools narrows the open tool's list: models, workflows, prompts, node packs, downloads, or
the settings of Enhance and Auto enhance. Every word typed must appear, as in every search (see
[Typing to find](gallery.md#typing-to-find)). The search stays as you move between tools.

The engine's tools share a bar. It shows the state of the build and its log, and has the Apply button.

## Clean up

Over months of work, a space keeps things no image uses any more: prompts whose images were all deleted, the
collections and tags they had, and the stars and other values of deleted images. **Clean up** lists them by kind,
with how many there are and the first names.

An image keeps what it uses while it is in the space at all: kept, in the trash, missing its file, being made, or
waiting in the queue. A collection whose images are all in the trash still shows 0 in the sidebar, but Clean up keeps
it, because restoring them puts them back there. Empty the trash first to have it cleaned up.

A prompt's collection is also cleaned up when every image of that prompt was moved to another collection. The prompt
then takes the collection its images are in, so its next images go there too. A prompt's tags are cleaned up when
every image of that prompt has tags of its own.

Each kind has its own Delete button, and **Delete all unused** deletes every kind at once.
ComfyShelf asks before deleting. Clean up works on the space you are in.

Root also sees **Unfinished downloads**: model downloads that stopped and were never finished. Their files stay in
the models folder for a retry and can be several GB each. One button deletes them all.
