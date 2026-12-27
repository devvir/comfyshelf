# Core and extensions

2026-12-26. The plan for making ComfyShelf composable. It follows a review in which five agents worked as outside
contributors; what they found is at the end. This page is the reference while the work goes on: a change that does not
fit it changes this page first.

## The rule

**Core is what is left when everything that can be taken out has been taken out, and ComfyShelf is still ComfyShelf.**
ComfyUI's minimum is a canvas. Ours is an app somebody can use on the first day: make a picture, see it, find it again.

Three questions decide, in this order:

1. Without it, can a newcomer still make a picture, watch it being made and find it? If not, it is core.
2. Does something else hold on to it (a frame, a list others add to, a table others read)? Then the *frame* is core
   and what is put in it is not.
3. Otherwise it is an extension, ours or not.

And one test: ComfyShelf with an empty `extensions/` folder starts, and every core page works
(`tests/test_bare.py`). Whatever breaks it is in the wrong place.

## Core

| Part | What of it is core |
|---|---|
| Shell | The tabs (Start, Gallery, Queue, Canvas), **work tabs** (below), the menu, windows, the status bar and logs, commands and keys, Settings, Help |
| Users | Signing in, users, spaces, who may reach it |
| Start | The first page, New task and its form, seeds, batches |
| Gallery | Reading the output folder, the grid and matrix, filters, sorting, grouping, search, stacks, the side panel, the viewer, selection, stars, tags, collections, trash |
| Attributes | The mechanism, its types, and what a picture says of its own making: prompt, model, seed, sampler, size |
| Queue | Jobs and their order, engines and which card takes what, pause, cancel, retry, failed jobs, the live preview |
| Orders | "Do this to these files" as a put, worked out behind (`app/orders`) |
| Canvas | ComfyUI's workflows and nodes unchanged, running them |
| Templates | The mechanism with all its card says, our basic ones (text to image, image to image, text and image to video) |
| Models | The list, folders, downloads, missing files offered, families as a mechanism |
| Artifacts | Keeping a job's steps, showing them |
| Engine | ComfyUI's version, node packs, building and updating, the events and the key between it and us |
| Extensions | Finding, installing, switching and removing them |

## Extension points

A point is a named list. Core reads it and never asks who added to it. An extension adds to it by exporting a list
under that name. **Core's own entries go in the same list, the same way.** An extension may open points of its own:
Enhance is an extension, and its steps are a point that others add to.

On the page (exports of `page.js`):

| Name | Adds |
|---|---|
| `apps` | A program of its own that opens as work tabs (the video editor, the Movie Builder) |
| `imageMenu` | Entries in the menu of a picture or video, for one or for a selection |
| `sections` | Groups of the side panel |
| `offers` | What it lets other extensions' page code use: `offered(id)`, `useOffered(id)` |
| `kinds` | How a kind of file is named and shown (its viewer), for a kind the server's `KINDS` adds |
| `tools` | Pages under Tools or Library |
| `windows` | Windows over the page |
| `status` | Items of the status bar |
| `menu` | Entries of the main menu |
| `commands` | Commands, with or without keys |
| `settingsPages` | A settings page drawn its own way |
| `compareModes` | Ways of comparing two pictures |
| `uis` | How a type or an attribute looks in filters, cards and editors |

On the server (names in `server.py`):

| Name | Adds |
|---|---|
| `router` | Routes, under `/api/x/<id>` |
| `MODULE`, `TYPES` | Attributes and types of attributes: filters, sorting, automatic values |
| `ORDERS` | Kinds of work asked for the library's files |
| `WORKERS` | What runs behind |
| `OFFERS` | What it lets other extensions use: `others.get(id)`, for one named in the manifest's `requires` or `uses` |
| `KINDS` | Kinds of file the library holds, beside pictures and videos (`app/kinds.py`: the core's two are entries of the same list) |
| `MIGRATIONS` | Its own tables, numbered by itself |
| `SETTINGS` | A page of settings, drawn from their description |
| `@events.on(...)` | Reactions to what happens: a file arrived, a job ended |
| any other name | For the extension that opened that point (`STEPS` for Enhance, `CHECKERS` for Inspect) |

As files, with no code: `templates/`, `prompt_styles/`, `families/`, `nodes/` (a ComfyUI pack), `docs/` (its guide
pages, shown in Help).

## An extension

```
extensions/trim/        ours, shipped            <data>/modules/trim/    installed, the same folder
  manifest.json         {"id", "label", "version", "description", "api": 1}
  server.py             or a package, server/
  page/index.tsx        the source of page.js
  page.js               built and kept with it: an extension is installed as it is, nothing is built at install
  templates/ prompt_styles/ families/ nodes/ docs/ tests/
```

- **Ours are loaded as theirs are.** The page fetches `page.js` from the server for both. Nothing of an extension is in
  the app's own bundle. A test fails when a `page.js` is older than its source.
- **What it may use** is one module on each side: `comfyshelf` on the page (`web/src/extension/`), `app.extension` on
  the server. Importing anything else of the app's is an error in our own extensions too (a test). When something is
  missing there, it is added there on purpose: every name is a promise.
- **Off**: its code does not run, its parts are gone at once, its data stays. **Removed**: its files go too, and its
  data only when asked. Jobs waiting for it are dropped with a sentence.
- **A mistake in one leaves that one out,** with its error in Settings > Extensions.
- It brings no Python packages: heavy work belongs in `nodes/` or in a service of its own.
- It runs with full rights, so only root installs one.

## Work tabs

The tabs of the bar are fixed. Beside them, a **work tab** is there while something is being worked on: a video
project, a film. Opening one from anywhere (a menu entry, a list) adds its tab, or goes to it when it is open already.
Going elsewhere leaves it there. Its cross closes it, which only closes the tab: the project is kept and can be opened
again from where its kind is listed. They survive a reload, and Back goes through them as through any place.

The bar, the crosses, the memory of what is open and the address are core. What opens in them is an app: `apps` says
its id, its name, its icon, its view, and the page to show with nothing open. An app asks for a tab with
`openWork(app, key, title)` and may retitle it. On a phone, the open ones are behind one button of the tab bar.

## What is what

**Extensions that ship, in the order they move:**

| Extension | Today | Notes |
|---|---|---|
| `trim` | Done | Proves the loader |
| `merge` | Done | Proves the picture's menu, a window, a route |
| `editor` | Done: `extensions/editor` | All of it: `server.py`, `page/`, the editor's own page (`web/`) and program (`service/`), its documentation. its container (`compose.yml`) |
| `movies` | Done: `extensions/movies` | A story made into a movie. It has tables, a kind of work, a worker, an app and its own documentation, and took over the films there were |
| `compare` | `features/compare` | With its modes as a point |
| `similar` | `similar.py`, `looks.py`, `core_similar` | Attribute with a process |
| `scores` | `scores.py`, `scored` | Automatic stars. Stars themselves are core |
| `inspect` | `inspection/`, `features/inspect` | Opens `CHECKERS` |
| `enhance` | `enhance.py`, `pipeline.py`, `features/enhance` | Opens `STEPS`. Auto enhance is one that builds on it |
| `prompts` | `prompting/` | The prompt helper. Styles are files |
| `convert` | `converting.py` for the menu and long videos | The choice of what works on a file is core (templates) |
| `explore` | `explore/`, `sources/` | Each source is an entry of a point |
| `notify`, `archive`, `cleanup`, `importing`, `export` | as named | Each a tool page with routes and workers |

**Data, not code:** every template beyond the basic ones, every model family beyond Stable Diffusion and Wan, every
prompt style. They move into the package they belong with, or into packages of templates alone.

**ComfyUI's side:** `comfyshelf_live` (events, key, state) is core. `comfyshelf_video`, `_photo` and `_repair` go to the
`nodes/` of what uses them. Each change to ComfyUI's own behaviour gets a switch and a line in the docs. A node tells
ComfyShelf something through one key, `{"ui": {"comfyshelf": [...]}}`, which plain ComfyUI passes through.

## Order of work

1. The loader, the two modules an extension may use, the bare test. `trim`.
2. The page's lists as points that change while the page is open. The picture's menu as one. `merge`.
3. Work tabs. `editor`.
4. Tables, orders and workers of an extension, with `movies`. Done.
5. The Movie Builder, in `movies`, using only the interface (its own plan: `movie-builder.md`). Done.
6. The others, each when it is next worked on. **From step 2 on, anything new is an extension.**
7. `movies` in a repository of its own, installed from there: the proof. (A test packs each of ours and installs it in a
   ComfyShelf that came with none: `test_ours_can_be_installed_from_a_zip_like_anybody_s`.) Then a list of extensions, in git.

## What the five contributors found

- Addable without the source: templates, prompt styles, attribute modules, node packs. Nothing else.
- Trim came out cleanly. The server did not start without Notify, Inspect, Similar, Scores, Enhance, the archive,
  Explorer or Importing: `db.py`, `query.py`, `prefs.py` and `routes/comfy.py` name them.
- On the page, `gallery/actions.ts` imported ten features by name, and the lists were closed when it was built.
- A step of Enhance and a checker of Inspect are named in schemas, settings and the page.
- Open faults: `filename_prefix` is always replaced and the canvas hides it; an attribute's automatic value is worked
  out for new files only; the checker's boxes are not kept, so nothing can be drawn on the picture.
