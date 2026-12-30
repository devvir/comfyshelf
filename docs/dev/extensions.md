---
title: Writing an extension
group: Developers
order: 92
---

# Writing an extension

An extension adds to ComfyShelf without changing it: a tool in the side panel, an attribute of images, a set of
templates. ComfyShelf's own Trim is one, written as anybody would write it. Read `extensions/trim/` for a complete
example of a few lines on each side, `extensions/movies/` for a large one with tables, jobs and an app of its own, and `examples/extensions/` for two that add attributes.

## What an extension is

A folder. Only the manifest is required.

| File or folder | What it holds |
|---|---|
| `manifest.json` | What the extension is (below) |
| `templates/` | Workflows, listed in the Templates window ([Writing a template](templates.md)) |
| `server.py`, or `server/` | Code the server runs |
| `page.js` | Code the page runs |
| `compose.yml` | Containers of its own (below) |
| `docs/` | Its pages of the documentation, as Markdown with a `title`, `group` and `order` like ComfyShelf's, and `docs/images/` |

```json
{
  "id": "trim",
  "label": "Trim",
  "version": "1.0.0",
  "description": "Cuts a video to the part you choose, in its side panel.",
  "api": 1
}
```

`id` is the folder's name: lowercase letters, digits and `_`. `api` is the version of ComfyShelf's interface the
extension was written for. An extension written for another one is not run, and Settings says so.

## What it needs

An extension says what it needs to work, and ComfyShelf looks whether it is there and offers what is missing: the files,
their sizes, Download, Download all, an archive to restore them from, a node pack to install. The extension writes none
of that.

```json
"needs": {
  "video": { "for": "Making the scenes", "template": "local:shelf/Video/h3_reference_to_video.json" },
  "writing": { "for": "Writing the scenes", "optional": true, "any": [
    { "model": "big_writer.safetensors", "folder": "text_encoders", "url": "https://..." },
    { "model": "small_writer.safetensors", "folder": "text_encoders", "url": "https://..." }
  ] }
}
```

| A need | Is met when |
|---|---|
| `model`, with `folder` and `url` | The file is in that model folder, in any precision, or in the archive |
| `template`, with `values` for settings changed | Every model and node its jobs use is there |
| `nodes` | The engine has these nodes, whatever pack they come from |
| `any` | One of the needs in the list is met. If none is, the one that lacks least is offered |
| `all` | Every need in the list is met |

`for` says what it is for, and `optional` that the extension works without it. **Settings** > **Extensions** shows what is
missing of each. In a page of the extension, `<Needs of="movies:writing" />` is a button that is there only while
something is missing. `of` also takes needs as written above, for those that depend on a choice of the user's:

```tsx
<Needs of={{ template: chosen, values }} />
```

`useNeeds(of).ready` says whether they are met. On the server, `needs.missing(needs.named("movies:writing"))` lists what
is not there.

## Installing and removing

Root installs an extension in **Settings** > **Extensions**, from a `.zip` of its folder or from an `https` link to one.
An extension with the same id is replaced once the new version's code has run. A version whose code fails leaves the
old one in place.

Switched off, an extension's code does not run and everything it adds is gone at once. Removed, its files are deleted
too. What it kept in the database stays in both cases.

An extension runs with ComfyShelf's full rights, like a ComfyUI node pack. It cannot bring Python packages of its own.
One that needs them, or any other program, brings a container.

## Containers of its own

An extension that needs a program beside ComfyShelf brings a `compose.yml` in its folder. ComfyShelf builds and starts it
when the extension is installed, and takes it away when the extension is switched off or removed. ComfyShelf's own compose
files are never changed. The video editor is an example (`extensions/editor/compose.yml`).

```yaml
services:
  talk:
    build: ./service
    network_mode: ${SHELF_NETWORK}
    user: "${PUID}:${PGID}"
    environment:
      PORT: ${TALK_PORT}
      TOKEN: ${SHELF_TOKEN}
    volumes:
      - ${SHELF_DATA}/.shelf/talk:/data
    restart: unless-stopped
```

| Variable | What it is |
|---|---|
| `SHELF_NETWORK` | The network ComfyShelf's containers share. In it, they reach each other on `127.0.0.1` |
| `<ID>_PORT` | The port to answer on: `"port"` in the manifest, or the next free one |
| `SHELF_TOKEN` | The key ComfyShelf sends as a bearer token. Refuse requests without it |
| `SHELF_DATA` | The folder with the user's data. `.shelf/<id>` in it is the extension's, and moves with the data |
| `PUID`, `PGID` | The user whose files these are |

On the server, `forward(request, "talk", path, body, headers, away)` passes a request on to it. The page never reaches the
container directly.

Every service is named after the extension: `talk`, or `talk-` and a word. An installed extension is refused containers
that ask for control of the machine, such as `privileged`, added capabilities, the host's processes or Docker's socket.
It can use folders of its own, its part of the data, the output folder, the models and the graphics cards, and no other
folder of the machine.

When a container cannot be built or started, ComfyShelf runs without it. **Settings** > **Extensions** says why, with a
button to try again. `./shelf extensions` does the same in a terminal, and shows everything the build says.

## Adding on the server

`server.py` adds by naming lists. It imports what it needs from `app.extension`, and nothing else of ComfyShelf's:
other modules can change at any time.

```python
from app.extension import APIRouter, database, events, library, may

router = APIRouter(dependencies=[may.anyone])

@router.get("/count")
def count():
    return database().execute("SELECT COUNT(*) FROM x_notes").fetchone()[0]

@events.on("image.arrived")
def arrived(event):
    ...

def first(db):
    db.execute("CREATE TABLE x_notes (id INTEGER PRIMARY KEY, text TEXT)")

MIGRATIONS = [first]
```

| Name | What it adds |
|---|---|
| `router` | Routes, under `/api/x/<id>`. Each says who may call it |
| `MODULE`, `TYPES` | Attributes of images (below) |
| `MIGRATIONS` | Its tables: a list of functions of the database, each run once, in order. A later version adds to the end |
| `WORKERS` | What runs behind the server |
| `ORDERS` | Kinds of work that make jobs, by name (below) |
| `KINDS` | Kinds of file the gallery holds, beside pictures and videos (below) |
| `OFFERS` | What it lets other extensions use (below) |
| `HOLDS` | Functions given a list of jobs, that say which ones still need their artifacts though their result is deleted |
| `TEXTS` | What it tells a model, for the user to read and change (below) |
| `@events.on(name)` | A reaction to something that happened. `app/events.py` lists the events. An extension's own are named `x.<id>.<what>` |

`app.extension` gives:

| Name | What it is |
|---|---|
| `APIRouter`, `BaseModel`, `HTTPException` | FastAPI's and Pydantic's, for routes |
| `may` | Who may call a route: `may.anyone`, `may.member`, `may.root`, and `may.adds` for one that changes a space |
| `database()` | The connection to the database |
| `library.file(id)` | A file of the user's space |
| `library.folders()`, `library.arrivals()` | Where the gallery's files are, and where a program puts a new one to be filed |
| `library.beside(path, word)` | A free name for a file made from another |
| `library.join(parts, fit)` | Videos one after another as a new one. `job=` is a name of yours that its artifacts are found by |
| `library.gather(job, parts, stay)` | Makes the files a result was joined from its artifacts. They leave the gallery, unless `stay` is set. `library.back(jobs)` puts them back |
| `library.tag(ids, add, remove)` | Gives files tags beside those they have |
| `pictures.keep(owner, name, data)`, `pictures.copy(owner, id)`, `pictures.of(owner)`, `pictures.drop(owner, id)` | Pictures that are your extension's own. They have ids and are read like any file (`library.file`, `library.url`, `templates.job`), and are not in the gallery. `copy` takes one of the gallery as another picture. In the page, `pick({ ..., own: { id, label } })` lists them beside the gallery's and answers only pictures of your own. `makeOwnPicture(own)` opens New task for a picture made from words that is kept as one of them |
| `library.take_place(id, new, label, keep)` | Puts a new file in the place of one, which is kept as its artifact |
| `library.files(ids)`, `library.made_by(jobs)` | Files by their ids, or by the jobs that made them. A row with `artifact` is a part of a result, no longer in the gallery |
| `library.url(kind, file)` | The address of a file (`file`) or its thumbnail (`thumb`) |
| `library.trash(file)` | Puts a file in the trash |
| `library.box(value)`, `library.part(file, box)` | A part of a picture, and how it looks. `templates.job(..., boxes=...)` gives a template only those parts, and `shape=16 / 9` makes the result that wide for its height. `alone=[0]` cuts whoever is in those pictures (from 0) out of their background, in a template made with `cuts_out`. With no pictures, the job is made from words |
| `media` | Reading and cutting videos and pictures |
| `queue`, `templates` | Making jobs (below) |
| `forward(request, id, path, body, headers, away)` | Passes a request on to the extension's own container, with ComfyShelf's key. `away` is what is said when it does not answer |
| `templates.for_scenes()` | The templates that make a video from pictures of people, from words or from a first picture |
| `Texts`, `TextEntry`, `TextField`, `texts` | What a model is told (above) |
| `writing` | The language models: `writing.models()` lists them, with their `size` in billions of parameters when it is known, `writing.ask(...)` queues a text, `prompt.rewritten` says when it is there, `writing.answer(...)` reads it, `writing.stop(...)` stops it. On the page, `WrittenSoFar` shows the words as they are written |
| `spaces` | The space and the user a request is from |
| `Loop` | A worker that runs a function when woken, and every so many seconds |
| `Refused` | What to raise in a kind of work that cannot be done, with a sentence for the user |
| `events` | `events.on`, `events.emit` |
| `attribute`, `Attribute`, `Module`, `Type`, `Hooks`, `Show`, `by_name` | For attributes |

### Texts for a model

Whatever an extension tells a language model, or adds to what an image or video model reads, is the user's to change. Declare
it in `TEXTS`, and ask for it with `texts.of` when it is used. It is then listed in **Tools** > **Instructions**, and a page of
the extension can show it with `<TextsEditor of="talk" />`.

```python
from app.extension import TextEntry, TextField, Texts, texts

TASKS = Texts("talk.tasks", "Tasks", "Talk", (TextField("text", "Instructions", "What the language model is told."),),
              lambda: [TextEntry("answer", "Answer", {"text": "Answer {name} in one sentence."}, holes={"name": "who asks"})])
TEXTS = [TASKS]

told = texts.fill(texts.of(TASKS)["answer"].values["text"], {"name": "Ana"})
```

The id of a set begins with the extension's. `grows` lets the user add entries, `switches` lets them turn one off, and `check`
refuses a text that cannot work, with a sentence. `always` is what is added whatever the text says, and is shown with it.

### Making jobs

Asking for work only writes it down: the request answers at once, and the jobs are made behind it. `ORDERS` names each
kind of work. `queue.ask` asks for some, for a list of ids that mean whatever your extension says.

```python
from app.extension import Outcome, queue, templates

class Portraits:
    @staticmethod
    def each(request):          # how many jobs one id becomes
        return 1

    @staticmethod
    def work(db, ids, request):
        jobs = [templates.job(request["path"], [i], {"Prompt": "a portrait"}, seed=1, task="Portrait") for i in ids]
        return Outcome(len(queue.send(jobs)), 0, 0, {})

ORDERS = {"portraits": Portraits}

@router.post("/portraits", dependencies=[may.adds])
def ask(body: Ask):
    return queue.ask("portraits", body.ids, {"path": body.path})
```

`queue.states(jobs)` says how jobs are doing, and `library.made_by(jobs)` gives the files they made. On the page,
`asked(answer, ...)` tells the user what became of the request.

### A kind of file

The gallery holds pictures and videos. `KINDS` adds a kind beside them, such as 3D models. Files with its endings are
then found in the library's folders, can be added from a device, and are listed under their own choice of the
gallery's Type.

```python
import contextlib
from app.extension import Kind

def info(path):
    """What the file carries by name (prompt, workflow), its width and its height."""
    return {}, 1024, 1024

@contextlib.contextmanager
def picture(path, at):
    """The file as a PIL image. Its thumbnail is made from this."""
    yield drawn(path)

KINDS = [Kind("3d", "3D models", "3D model", (".glb",), out=frozenset({"SaveGLB"}), info=info, picture=picture, letter="m")]
```

| Field | What it says |
|---|---|
| `id`, `label`, `one` | Its name in addresses, in the gallery's Type, and for one file in a sentence |
| `ext` | The endings of its files, in lower case. An ending belongs to one kind |
| `out` | The nodes that save such a file. A workflow with one of them makes this kind |
| `info` | What a file carries, and its size. `OSError` when the file cannot be read |
| `picture` | The file as a picture, for its thumbnail. `at` is how far into the file, from 0 to 1, where that means something |
| `slow` | An engine writes the file over some time, so a file that just changed is left alone until it is finished |
| `load`, `load_input` | The node a workflow reads such a file with, and that node's input. A template whose `applies_to` is the kind's `id` is then offered for these files |
| `letter`, `ins` | One letter for the kind, and the nodes that read such a file into a workflow. With a letter, New task knows what a template makes from what: `m` gives "Image to 3D model" (`i2m`), and `newTask(it, picked, 'kind:i2m')` opens New task on the templates that do that |

On the page, `kinds` says the same endings, and may bring the view that shows a file in the side panel and over the
whole screen. Without a view, the file's thumbnail is shown.

```tsx
import type { PageKind } from 'comfyshelf';

export const kinds: PageKind[] = [{ id: '3d', one: '3D model', ext: ['.glb'], mark: '3D', View: Turned }];
```

`View` is given the address of the file, its thumbnail, a text for it, and whether it has the whole screen. What happens inside the
view is the view's: zooming and dragging are not handled for it. `isPicture(path)` and `kindOf(path)` tell an entry
of `imageMenu` what it was opened on.

The `models3d` extension is written this way, and is the example to read.

When the extension is switched off, its kinds go with it. The files stay where they are and are the gallery's again
when the extension is back.

## Building on another extension

An extension can use what another one does. Its manifest names the other by its id:

```json
{ "id": "films", "requires": ["models3d"], "uses": ["notes"] }
```

| Key | What it means |
|---|---|
| `requires` | It cannot work without these. While one of them is switched off, not installed or does not run, this extension does not run either, and **Settings > Extensions** says which one it needs and why |
| `uses` | It does more with these, and works without them |

An extension is started after those it names, on the server and on the page. When one of them is switched on or
off, the extensions that name it are started again.

What an extension lets the others use is what it offers, and nothing else of its code:

```python
# models3d/server/__init__.py
class OFFERS:
    drawn = staticmethod(glb.drawn)   # a picture of a 3D model, from a side
```

```python
# films/server.py
from app.extension import others

def poster(path):
    models = others.get("models3d")   # None while it does not run
    return models.drawn(path) if models else None
```

On the page it is the same, with the export `offers`, and `offered(id)` or, in a component, `useOffered(id)`:

```tsx
// models3d/page/index.tsx
export const offers = { View, make };

// films/page/index.tsx
import { useOffered } from 'comfyshelf';

function Place({ file }: { file: string }) {
  const models = useOffered<{ View: ComponentType<{ file: string }> }>('models3d');
  return models ? <models.View file={file} /> : null;
}
```

Ask each time the other is needed, not once when the code first runs: an extension that is only used can be switched
off while yours runs. Two extensions cannot require each other.

## Adding on the page

`page.js` is an ES module. It adds by exporting lists.

| Export | What it adds |
|---|---|
| `imageMenu` | Entries of the menu of a picture or video, and buttons of the bar under a selection. `stands` says what a click on a card opens instead of the side panel; call `standsChanged()` when that changes |
| `sections` | Groups of the side panel |
| `taskSteps` | Steps of the top bar's New task, between choosing a file and choosing what to make of it: something done to the file first, which the user can skip. The step's view gets the file, `next(id)` to go on with a file it made (or `next()` to go on with the same one) and `foot(button)`, which draws Back and Skip beside its own button |
| `kinds` | How the page names and shows the files of a kind the server code adds (below) |
| `offers` | What it lets the page code of other extensions use (above) |
| `apps` | A program of its own, which opens as work tabs beside ComfyShelf's (below) |
| `tools` | Pages under Tools or Library |
| `windows` | Windows over the page |
| `status` | Items of the status bar |
| `menu` | Entries of the menu behind the avatar |
| `logs` | Pages of the log panel |
| `settingsPages` | Pages of Settings |
| `compareModes` | Ways to compare two images |
| `uis` | How a type or an attribute looks (below) |

React and ComfyShelf's components are given by the page: import them from `react`, `react-dom` and `comfyshelf`, and build with
those two left out of the bundle.

```tsx
import { useState } from 'react';
import { Button, call, toast, type PanelSection } from 'comfyshelf';

function Count() {
  const [n, setN] = useState<number | null>(null);
  return <Button onClick={async () => setN(await call('GET', '/api/x/notes/count'))}>{n === null ? 'Count' : `${n} notes`}</Button>;
}

export const sections: PanelSection[] = [{ id: 'notes', title: 'Notes', order: 40, View: Count }];
```

### An app with tabs of its own

`apps` is for something people work in for a while, such as a video editor. Each thing open in it has a tab beside
ComfyShelf's own. ComfyShelf keeps the tabs, over a reload too, and closes them when asked.

```tsx
import { openWork, type AppDef, type AppProps } from 'comfyshelf';

// item: what this tab is on, '' for the app's first page
function Notes({ item, turn, rename }: AppProps) {
  return item ? <Note id={item} onTitle={rename} onBack={() => turn('')} /> : <AllNotes onOpen={id => turn(id)} />;
}

export const apps: AppDef[] = [{ id: 'notes', label: 'Notes', icon: 'log', order: 50, View: Notes }];
```

`menu` gives the entries of a right click on the app's icon and on its tabs, such as beginning something new or its settings. Each
must also be reached from the app's first page.

`turn(item, title)` takes this tab on to something else. `openWork('notes', '12', 'Shopping')` opens one from anywhere,
or goes to its tab when it is open already. An app has an icon beside the menu.

`web/src/extension/index.ts` lists everything `comfyshelf` gives, with its types. `call(method, path, body)` asks the
server and throws a refusal with a sentence to show. Without a build step, the same things are on
`window.ComfyShelf`: `React`, `jsx` and `app`.

Something large that is rarely needed can come later, with React's `lazy` and `import('./Large')`. The parts built from
it are kept in `chunks/`, beside `page.js`.

For an extension kept in this repository, write `page/index.tsx` and run `npm run extensions` in `web/`. It writes
`page.js` and `chunks/`, which are committed with their source.

A package the page code imports, such as `three` for the 3D view, is installed in `web/` as a development dependency.
It is built into a part of its own under `chunks/`, so the page fetches it only when it is first needed.

Its templates can be built from specs too. A spec in `extensions/<id>/template_specs/<Group>/<name>.py` is built into
`extensions/<id>/templates/<Group>/` by `python -m tools.templates "<id>:<Group>/<name>"`
([Writing a template](templates.md)).

### What the server has

`useServer(path, events)` reads an address and reads it again when one of these events happens. `setServer(path, value)`
shows an answer at once in every view of that address.

```tsx
const { data } = useServer<Note[]>('/api/x/notes/all', ['x.notes.changed']);
```

`useTemplate` and `TemplateSettings` put a template's settings in a view of yours, and `pick` asks for files of the
gallery.

## Attributes of images

The simplest attribute is kept like those people give, in ComfyShelf's own table. `kit.attribute` makes one, with a
filter, a list of values with counts, and the field to give it, all from its type:

```python
from app.extension import Module, Show, attribute

MODULE = Module("portrait", "Portraits", attributes=(
    attribute("age", "Age", "choice", options={"choices": {"child": "child", "adult": "adult", "old": "old"}},
              show=Show(sidebar=150, panel=True, create=True)),
))
```

`attribute(id, label, type, many=False, on_prompt=False, options=None, show=Show(...), clean=None, compute=None)`:

- `type`: one of the built-in types (`text`, `path`, `labels`, `choice`, `number`, `rating`, `flag`), or one of the
  module's own.
- `many`: an image can have several values. A `labels` attribute always can.
- `on_prompt`: set on the prompt, so every image of it has the value unless the image has its own.
- `options`: what the type needs. A `choice` needs `choices`, a `rating` needs `min` and `max`.
- `show`: where it shows by default. Each user can change this.
  - `sidebar` is its default position among the gallery filters, lower first, or `None` for no filter. A user's own
    order replaces the position.
  - `menu` is a position for an entry of its own in the image menu, or `None` (the default). An attribute with
    `panel` and no `menu` is set in the image menu's Attributes window instead.
  - `card` (the gallery's cards), `create` (New task and the canvas, for an attribute set on the prompt) and `axis`
    (the Matrix and groups) are true or false.
  - `panel` says whether the side panel and the Attributes window show it. Users cannot change this one.
- `clean(value)`: the values to keep for what was given, as a list. Raise `ValueError("...")` for a value that cannot
  be, with a sentence a user can read. Without it, the type's own cleaning applies.
- `compute(attr, image)`: a value worked out for a new image, or `None`. It runs when an image arrives that has no
  value yet. `image` holds its row (`positive`, `negative`, `model`, `width`...) and `meta`, what its file says. The
  portrait example works out the sex from the prompt this way.

An attribute's id is lowercase letters, digits and `_`. Words the gallery's address uses (`limit`, `sort`, `q`...)
are refused, and so is an id another module already uses. A refused attribute is left out and logged; the rest of
the module loads.

An attribute whose values live elsewhere, such as a column of its own or another table, gives its own `Hooks`
instead. See `app/attributes/__init__.py` for each hook, and the built-in modules for examples.
Its `key` hook makes the gallery sortable by it: the SQL value of one image. `app/attributes/sorting.py` has
helpers for a column (`column`) and for several values per image (`edge`). An attribute made with `kit.attribute`
sorts without one.

### A new type

A type is declared on the server, and given its look in `page.js`:

```python
from app.extension import Type, by_name

TYPES = [Type("colour", "Colour", "text", sort=by_name)]
```

`Type(id, label, value, ranged=False, needs=(), sort=None, clean=None, match="exact", definable=False, settings=())`:

| Field | Meaning |
| --- | --- |
| `value` | What a value is: `text`, `number`, `date` or `flag` |
| `needs` | The options an attribute of this type must have |
| `sort` | How its values are listed |
| `clean(attr, value)` | One value as kept, `None` for no value; a `ValueError` with a sentence for one that cannot be |
| `match` | How a filter matches: `exact` (case aside), `number`, or `prefix` (a folder and what is below it) |
| `definable` | Root may define attributes of this type in Settings |
| `settings` | What root sets for such an attribute: `choices`, `min`, `max` |

## How an attribute looks

`page.js` exports `ui`, or `uis` for several. It builds on `window.ComfyShelf`:

| Name | What it is |
| --- | --- |
| `dom` | The page's `react-dom`, for `createPortal` |
| `React` | The page's React. Use `React.createElement`, or `jsx` (`react/jsx-runtime`) |
| `ui` | The page's components: Button, TextField, Dropdown, TagsField, StarRating... |
| `api.usePicked(key)` | The values picked in an attribute's filter |
| `api.setPicked(key, values)` | Pick values in an attribute's filter |
| `api.css` | The sidebar's class names (`h` for a heading, `chips` for a row of chips) |

A type's look, `{ type, Filter, Editor, hint, text }`:

- `Filter({ a, facet, F })`: the filter in the sidebar. `a` is the attribute, `facet.items` its values with their
  counts (`{ value, count, label }`).
- `Editor({ a, value, onChange, known, size, placeholder, className })`: the field that gives a value. `known` lists
  the values already given, for suggestions.
- `hint`: a line under the field.
- `text(value, a)`: a value as text, for the side panel.

An attribute's own look, `{ module, filters: { <attribute id>: Filter } }`, replaces its type's filter.

The palette example shows both halves:

```js
const { React, api } = window.ComfyShelf;
const h = React.createElement;

function Picker({ a, value, onChange }) {
  return h('input', { type: 'color', 'aria-label': a.label, value: value || '#808080', onChange: e => onChange(e.currentTarget.value) });
}

export const ui = { type: 'colour', Editor: Picker, text: v => v || 'none' };
```

## Values and removing

Values given to an extension's attributes belong to the space they were given in. Removing the extension, or switching
it off, leaves its values in place. Installing it again brings them back.
