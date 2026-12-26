# Extensions: where we are and where to go

2026-12-26. Five agents worked as outside contributors, each on a copy of the repository at `40cc1d9` and each on
something else: a model family with its templates, a node pack, an enhancement step with a checker and a new kind of
work, an attribute with a page and menu entries, and the distribution of packages. This is what they found, and the
plan drawn from it. Nothing below "The package" is built yet.

## The goal

The app works without any extension. A feature that is not core is one package with a clear interface, and ours are
written exactly as somebody else's would be. The only difference is that ours are shipped. ComfyUI's nodes and
workflows work unchanged: ComfyShelf adds on top, and what it adds is an extension too.

## What an outsider can do today

| To add | Without the source? |
|---|---|
| A template, a prompt helper style | Yes: put a file in place, no restart |
| An image attribute | Yes: a .zip with `manifest.json`, `server.py`, `page.js` |
| A ComfyUI node pack | Yes, though a field drawn by the pack's own page code can only be edited in ComfyUI |
| A model family | No: Python tables in `app/families.py`, `signatures.py`, `card.py` |
| A step of Enhance, a checker of Inspect | No: found only in the app's folders, and named in schemas, settings and the page |
| A new kind of work (as Convert or Inspect) | No: found only in the app's folder, each with its own route and window |
| A page, a tool, a side panel group, a command, a compare mode | No: the page's lists are closed when the image is built |
| An entry in a picture's menu | No, not even for us: `gallery/actions.ts` imports ten features by name |
| A setting, a table | No: one closed class (`app/prefs.py`), one numbered line of migrations |

"One new file, nothing else changes" is true for people with the source. For everybody else it is not.

Taking our own features out one at a time showed the same from the other side. Trim came out cleanly. Merge, Films
and the editor only hold on to the picture menu. The server does not start without Notify, Inspect, Similar, Scores,
Enhance, the model archive, Explorer or Importing, because `db.py`, `query.py` and two route files name them.

## The package

One folder. The manifest is required and everything else is optional.

```
eyes/
  manifest.json     {"id": "eyes", "label": "Eyes", "version": "1.0.0", "api": 1}
  templates/        workflows
  families/         model families, a .json each
  prompt_styles/    .md files
  nodes/            an ordinary ComfyUI node pack
  server.py         lists by name: MODULE, TYPES, STEPS, CHECKERS, WORK, router, SETTINGS
  page.js           lists by name: ui, sections, tools, commands, imageMenu, compare
```

- **Four folders of data and two files of code.** Most packages need no code. A package of templates is a folder with
  a manifest.
- **It is the attribute module we have, widened.** Those that exist stay valid, and its installer already refuses a
  broken update and keeps the version that worked.
- **What the page can draw from the server's lists needs no JavaScript:** the window of a step or a kind of work, its
  menu entry, its settings with their tips, a checker's flaws.
- **The same loader reads ours** (`extensions/` in the image) **and theirs** (the data folder).
- **Off** means its code does not run. **Removed** means its files go and what it made stays, with a separate choice
  to delete its data. Jobs still waiting for it are dropped with a sentence saying so.
- **`api` is one whole number.** An extension made for another is switched off, and the list says why.

What a package may use of the app is a small module of its own (`app/extension.py`, `window.ComfyShelf`). Everything
exported there is a promise. Trim's server part uses eleven internal modules today, and that list is the first draft.

## Limits to say plainly

- An extension runs with full rights, like a ComfyUI node pack. It can read every space. Only root installs one.
- An extension brings no Python packages to the server, which is one locked environment. Heavy work belongs in
  `nodes/`, or in a service of its own as the anatomy checker is.
- `nodes/` means the engine is built again. A package without it is there at once.
- The images are fixed. An installed extension is outside them, pinned by its version and hash.
- Pages, routes and background work appear after a reload or a restart. Taking them out of a running server is more
  machinery than it is worth.

## ComfyUI

- **Fields of a pack's own** are kept and sent as they are (done). Later a pack may bring a field for our canvas:
  `web/comfyshelf/extension.json` and `page.js`, in the pack's own web folder, which ComfyUI serves already.
- **One key for what a node tells ComfyShelf:** `{"ui": {"comfyshelf": [...]}}`, which plain ComfyUI passes through.
  Kept steps, attributes and findings go there. Our own nodes and checkers are then written on it.
- **Changes to ComfyUI's own behaviour each get a switch and a line in the docs.** The nodes of `comfyshelf_live` and
  `comfyshelf_inspect` replace five functions: when the last job's results are dropped, how previews are made, when a
  card is cleared before a video is decoded, the precision on a CPU, and when the checker's model is let go.
- `comfyshelf_video`, `_photo`, `_repair` and `_artifacts` are ordinary packs already. They move to the `nodes/` of
  the packages that use them.

## Core and extension

**Core:** users and access, database, settings, library and files, gallery, queue and engines, New task, models,
canvas, node packs and the builder, events, the interface components, the loader itself, and the frames of Enhance,
Inspect, attributes and templates.

**Ready or nearly:** Trim, Merge, Scenes, Compare's modes, the video editor, Notify, Convert to video, every step of
Enhance, every checker, every model source, every prompt style, every model family.

**After untangling:** Inspect's window, Similar, Scores, the prompt helper, the model archive, Explorer, Importing.

## Order

Each step moves something of ours, so the interface is used before anybody else depends on it.

1. **The loader, with Trim as the first package.** A working prototype changed 168 lines of the app. Families become
   files in the same step.
2. **The page's lists take packages, and the picture's menu becomes a list.** Merge, Scenes and Compare's modes move.
3. **A step, a checker and a kind of work carry their own settings,** and the page draws them from the server's
   lists. Face and Counts move.
4. **The engine's half:** the `ui.comfyshelf` key, a switch for each change to ComfyUI, fields for the canvas.
5. **Settings and tables of a package's own.** The largest and riskiest: migrations are one numbered line.
6. **The repository:** a list in git with each package's version and hash, changed by pull request. No server.
7. **The rest of ours, when touched.** New features are packages from step 2 on.

Two of the five advised against moving everything at once: it would take long and show nobody anything new. A rule
does the same work: a new feature is a package, and an old one moves when it is worked on.

## Faults found on the way, fixed

- The canvas showed the fields of some packs' nodes one place off, and an edit there changed the wrong value.
- 25 of 709 nodes could not be added to the canvas, ComfyUI's Save Video among them.
- Jobs that ComfyUI accepts were refused: lists that a pack fills itself, and lists where several can be picked.
- A template drawn for four pictures and given two used its sample picture for the others.
- Requests waiting for a kind of work that no longer exists stopped every request after them.
- An installed module's code ran some 86 times at each start, and its listeners were added again at every change of
  a setting. A number type of its own had no ranges until the next reload.
- A template saved from the canvas lost its menu, its tips and its picture count. `docs/dev/templates.md` is new.

## Still open

- `filename_prefix` is always replaced by ComfyShelf's own filing, and the canvas hides the field.
- An attribute's automatic value is worked out for new images only.
- A checker that cannot be imported stops the server from starting.
- Without the Upscale step the Enhance window fails, and without Counts so does "Only images with people".
- The checker's boxes are not kept, so nothing can be drawn on the picture.
