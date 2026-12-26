---
title: The video editor module
group: Developers
order: 93
---

# The video editor module

The video editor in `extensions/editor/` is a module of its own: its own service, its own page and its own image. It knows
nothing of ComfyShelf. Everything it needs from outside comes in through interfaces it defines itself, and the rest
of ComfyShelf talks to it only through its HTTP API and its page component. Inside, it can change freely without a
line outside it changing.

It is built in layers, after domain-driven design. Read this page before changing it, and before refactoring another
part of ComfyShelf the same way.

## Layout

| Folder | Holds | May use |
|---|---|---|
| `service/reel/domain/` | What an edit is: projects, tracks, clips, transitions, effects, and every change to them | Only itself and the standard library |
| `service/reel/ports.py` | What the editor needs from outside, as interfaces it defines | The domain |
| `service/reel/service.py` | The use cases: projects, edits, undo, previews, exports, shot detection | The domain and the ports |
| `service/reel/adapters/` | The ports made real: MLT, FFmpeg, PySceneDetect, SQLite, folders | Their tools, the ports and the domain |
| `service/reel/api.py` | The service over HTTP (version 1) | The service |
| `service/reel/main.py` | The one place that builds everything from settings | Everything |
| `web/` | The page: one React component a host mounts | React and hls.js |

`service/tests/test_boundary.py` fails if the domain imports anything but itself and the standard library, or if
anything in the module imports ComfyShelf.

## The domain

A project is immutable. An edit (`domain/edits/`) takes a project and returns a new one, checked against every rule
of a project (`Project.checked`), or raises an `EditError` with a sentence for the person editing. Undo is keeping the
old project (`domain/history.py`). A batch of edits is one step: it applies whole or not at all.

Time is exact. Every position on the timeline is a whole frame at the project's rate, and source times are fractions
of a second, so 30000/1001 stays exactly that and cuts never drift.

## The ports

| Port | What it is for | Adapter shipped |
|---|---|---|
| `MediaStore` | Where a media id is read, where a finished render goes | `FolderMedia`: named folders |
| `Prober` | What a file is: video, sound or picture, its length and rate | `FFprobe` |
| `Renderer` | A project, or a part of it, to a file; one frame to a picture | `MeltRenderer` (MLT) |
| `Stills` | Pictures and sound shapes of sources, for the timeline | `FFmpegStills` |
| `Sounds` | Music and recordings the editor keeps itself, for a host whose library has none | `SoundFolder`: a folder for each space |
| `ShotDetector` | Where shots change in a source | `SceneDetectShots` (PySceneDetect) |
| `Projects` | Where projects and their history are kept | `SqliteProjects` |
| `Cache` | Rendered previews, by key | `DiskCache` |
| `Ids`, `Events`, `Workers` | New ids, telling listeners what changed, running heavy work | `runtime.py` |

The domain never sees a file path. Media is an opaque id, and the host decides what it means. The one exception is a plain
colour (`color:#rrggbbaa`), which is no file: titles stand on a clear one.

## Adding things

Each of these is one new file, and nothing else changes.

| To add | Write |
|---|---|
| An edit | `domain/edits/<name>.py`: a frozen dataclass subclassing `Edit`, with `name`, `label` and `change` |
| An effect | `domain/effects/<name>.py` defining `KIND` (its settings, with ranges and tips), and `adapters/mlt/effects/<name>.py` defining `KIND` and `filters()` |
| A transition | `domain/transitions/<name>.py` and `adapters/mlt/transitions/<name>.py`, the same way |

An effect or transition the renderer cannot make is not offered (`Editor.capabilities`). The page builds its settings
from the kind's own description, so an effect needs no page code. A setting with `when` set to the name of an on/off
setting is shown only while that one is on.

By default an effect goes whole to both parts of a split clip, and two parts join back only with equal settings. An
effect that changes over the clip's time says otherwise with `split(params, at)` and `join(left, right, at)`, where
`at` is where the cut falls as a share of the clip's length. Fade and Transform are examples.

Some effects need slow work done once before they can be drawn: Stabilise needs the clip's camera motion measured.
The renderer lists that work as `Preparation`s (`ports.Renderer.preparations`), each with a key. The service runs
each once as a `prepare` job, after an edit or when a project is opened, and an export or a saved frame waits for
it. Until it is done, a render draws the clip plainly. A project's view has a `look` token that changes when a
preparation it needs is done, and preview keys include it, so previews made before are made again. An MLT effect
that needs motion defines `measure(params)` next to `filters`.

The renderer runs MLT's Qt filters (Transform, Text) on Qt's offscreen platform, so the service needs no display.

A preview is rendered at its own size: the MLT profile is written at that size, because melt works every frame at the
profile's size. A filter therefore gets frames at the rendered size. A size measured in the project's pixels (a blur
radius, a text's height, a crop) is multiplied by the piece's `scale`, so a preview looks like the export.

## Previews

The timeline is cut into sections of about two seconds. A section's key is made from everything that can change what
it shows (`domain/preview.py`). An edit therefore changes the keys of the sections it reaches, and only those are
rendered again. The page plays the sections as an HLS stream, and while paused it asks for single frames.

## Spaces

A project belongs to a space, a name the host gives with the `X-Reel-Space` header. A request sees only its own
space's projects, jobs and events. ComfyShelf sets it to the user's space.

## In ComfyShelf

ComfyShelf's side is small, and only these files know the editor exists:

| File | Does |
|---|---|
| `extensions/editor/compose.yml` | Runs the editor's image (`service/Dockerfile`), reading the output folder |
| `extensions/editor/server.py` | Passes `/api/x/editor/v1/*` on, with the user's space. It refuses media of another space and files each export into the exporter's space |
| `extensions/editor/page/` | The editor's tabs (the page's host: API address, theme, media picker) and the gallery's Edit entry |

The extension's page code imports the page package from `web/`. After changing either, run `npm run extensions` in the
repository's `web/`, which builds both into `page.js` and `chunks/`. The package's own dependencies are installed in its
folder with `npm ci`, and React is the page's.

## Testing

| Command | Runs |
|---|---|
| `python -m pytest extensions/editor/service/tests` | The domain, a seeded random run of edits, the service with every port faked, and the adapters rendering real clips checked frame by frame (needs melt and ffmpeg) |
| `npm test` in `extensions/editor/web` | The page's logic: limits, snapping, predictions, the edit queue |
| `npx playwright test e2e/editor.spec.ts` in `web` | The Editor tab against the real editor (skipped without melt) |

The editor's image runs its own tests while it is built, so an image that fails them is never made.
