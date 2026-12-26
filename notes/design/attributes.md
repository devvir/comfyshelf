# Image attributes: design proposal

Status: built (steps 1 to 7 below). What is left is in section 6.

## 1. What exists today

Every filter is written out by hand, in many places that each list the same fields.

| Place | What it hard-codes |
| --- | --- |
| `app/query.py` | The SQL for each filter: columns, stars (yours or predicted), seeds as ranges, prompt aliases, LoRAs, tags (all or any), collections with what is below them, made between two days, metadata and trash |
| `app/facets.py` | How each filter's values are listed and counted, with special cases for prompt, LoRA, stars and auto |
| `app/counts.py` | Counts kept by triggers, one entry per column |
| `app/labels.py`, `routes/labels.py` | Collection and tags: set on the prompt, overridden on the image, sent with a job, given when an image arrives |
| `app/mover.py` | The collection decides the folder a file is filed in |
| `web/.../Sidebar.tsx` | The order and look of each filter |
| `store/ui.ts`, `labels/filters.ts`, `ActiveLabels.tsx` | Named keys (`coll`, `tag`, `starsby`, `seeds`, `tagmode`, `made`, `meta`) |
| `LabelsDialog`, menus, `DetailPanel`, `Card` | "Collection & tags..." in the image, queue and job menus; collection and tags in the side panel; stars on the card |
| `NewTask`, canvas `Filing`, `jobqueue`, `submissions.labels` | Collection and tags given when an image is made |
| `lib/compare.ts` | The compare and group-by axes |

Two findings to fix along the way:

- Stars (`ratings`) are kept by image content for the whole install, not per space. One user's stars show in another
  user's space when both have the same image. This breaks isolation.
- The collection is also the prompt's name (`prompts.alias`). The prompt navigator, the queue and the folder names
  all read it from there.

## 2. The model

### Attribute

An attribute is something an image can have. Its definition is data:

| Field | Meaning |
| --- | --- |
| `id`, `label` | A stable key and the name shown |
| `origin` | `generation` (read from the file, cannot be changed), `system` (worked out by the app), or `user` (given by people) |
| `type` | One of the types below. The type decides the storage, matching, filter control and editor |
| `many` | False: an image has one value (collection, stars). True: it can have several (tags) |
| `options` | What the type needs: a range (`min`, `max`, either end optional), a fixed list of choices, or whether people may add new values |
| `on_prompt` | The value can be set on the prompt, and every image of the prompt has it unless the image has its own (collection and tags work this way today) |
| `role` | A special job in the app. Only one role exists: `folder`, the attribute whose value is where the file is filed |

### Type

A type is code. Each type comes in two halves, a server half and a page half, both registered by file name (open-closed):

- Server: how values are stored and cleaned, the SQL that matches a filter, and how values are listed and counted.
- Page: the filter control in the sidebar, the editor in the menus and forms, and how a value is shown on cards and
  in the side panel.

Built-in types:

| Type | Filter | Editor | Used by |
| --- | --- | --- | --- |
| `text` | Pick values by searching | One string with suggestions | |
| `path` | Pick a folder, with everything below it | One string, `/` for folders | collection |
| `labels` | Pick values, images with all of them or any | Pills | tags |
| `choice` | Chips for the fixed list | Chips or a dropdown | a new "Sex" or "Style" |
| `number` | Pick values, or type ranges | A number field | steps, CFG, seed |
| `rating` | Chips per rating, with "mine, auto, all" | Stars | stars |
| `date` | Quick spans and two days | None (system) | made |
| `flag` | Yes or no | A checkbox | |

### Module

A module is a package: one manifest, the attributes it defines, and optionally new types. Our current filters
become the modules the app ships with:

- `core.generation`: model, LoRA, LoRA strength, prompt, seed, steps, CFG, sampler, scheduler, dimensions. These
  are fixed definitions. People can show or hide them and reorder them, but not change their type.
- `core.labels`: collection (path, on the prompt, role folder) and tags (labels, many, on the prompt).
- `core.stars`: stars (rating 1 to 5, yours, else predicted from the score).
- `core.status`: made (date), metadata and trash, automatic enhancement.

### Two layers: what exists and how it is shown

1. Available: which modules are installed and enabled, and the attributes people defined themselves in Settings
   (name, type, one or many, choices).
2. Presentation, per attribute: shown in the sidebar (and where), in the image menu (and where), in the side panel,
   on cards, given when an image is made (New task and the canvas's output node), and offered as a compare axis or
   group.

Settings gets a new page, Image attributes, with both layers.

## 3. Storage and migration

User attributes share one table, so a new attribute needs no new column:

```
attribute_defs (id PK, module, def JSON, enabled, position, presentation JSON)
attribute_values (profile, attr, target_kind 'image'|'prompt', target, value, PRIMARY KEY (profile, attr, target_kind, target, value))
```

- An image is keyed by content (`sha256`), as stars and labels are today, so values survive moves and rescans.
- An image's own empty list (own tags: none) is one row whose value is NULL.
- Counts come from generic triggers on `attribute_values`, so the sidebar stays fast for every attribute.
- Generation attributes stay columns of `images`. Their definitions point at the column.

Migration, in one versioned step:

- `prompts.tags` and `image_labels.tags` become `tags` rows.
- `prompts.alias` and `image_labels.collection` become `collection` rows.
  Code that reads `prompts.alias` (the prompt navigator, the queue, folders) reads the collection instead.
- `ratings` become `stars` rows, one per space the image is in, which fixes the isolation leak above.
- Old tables are kept, unused, for one release, so a step back is possible. A later release drops them.
- Filter addresses saved in the browser (`coll`, `tag`, `starsby`...) are rewritten to the new keys once.

## 4. Order of work

Each step ships alone, with the app behaving as before, and its tests passing.

1. Registry and definitions on the server, describing today's filters exactly. No behaviour change.
2. Queries, facets and counts driven by the registry. Old addresses still accepted.
3. Sidebar, active filters, menus, side panel and cards driven by the registry on the page.
4. Storage and migration (section 3), stars per space.
5. Given at creation: New task and the canvas's output node show the attributes marked for it, instead of collection
   and tags by name. Jobs carry `attributes` instead of `labels`.
6. Settings, Image attributes: presentation, enabling, and attributes defined by people (built-in types only).
7. Modules from outside: install from a file or a link. A module with only definitions is safe. A module with new
   types runs its code in the app, see question 2.

## 5. Decisions

1. Attribute definitions are install-wide. Root installs modules and defines attributes, and every space has the same
   attributes. Each user chooses what shows where.
2. Root may install modules that bring their own code (new types), trusted like a ComfyUI custom node pack.
3. Any attribute may be set on the prompt and overridden per image. This is a switch in its definition. Collection
   and tags keep it on.

## 6. As built

| Step | Commit | What |
| --- | --- | --- |
| 1 | e8a58da | The registry, describing the filters of then |
| 2 | 8e8bfc6 | The server's filter, values, counts, axes and sorting from the attributes' hooks |
| 3 | f3d036b, e34444a | The sidebar, menus, side panel and the window to give a value, from the registry |
| 4 | f679594, a536c85 | `attribute_values`; tags there (migration 10); stars per space (migration 11) |
| 5 | 862e8e2 | New task and the canvas's output node give any attribute at creation |
| 6 | fe75182 | Settings > Image attributes: modules on or off, attributes of one's own, where each shows (migration 12) |
| 7 | 136020f | Modules root installs, with server and page code; examples in `examples/extensions/` |

Differences from the proposal, and what is left:

- The collection moved to `attribute_values` in a later step (migration 13). It is also the prompt's name: the
  prompt navigator, the queue and the folder names read it through `labels.py`, the one place that knows where it
  is kept. A prompt whose hash changes on a re-parse keeps every attribute given to it, not only its name.
- Attributes people give are compare axes, groups and stacks (3162f60), each user choosing which in Settings.
- Cards show the attributes each user puts there (cd62c75); stars keep their own place.
- Old columns (`prompts.tags`, `prompts.alias`, `image_labels`) and the `ratings` table are kept as they were, unused, for one
  release (migration 10 no longer empties them; a database migrated before 3f61032 had them emptied).

## 7. Review (Fable, cold) and what changed

| Finding | Fix |
| --- | --- |
| Tag filter and list quadratic (5.7 s at 10,000 images) | Each part looked up by index; a 10,000-image test (6e96755) |
| Any site could install a module while root has no password | Changes from another site refused; a module only as a .zip (88ea1d0) |
| An attribute named like an address word broke the gallery | Reserved words; ids checked for every module (da2c030) |
| Values given at creation not cleaned; counts stale after a switch; a custom id could take a switched-off module's | da2c030 |
| A switched-off module's code ran; a broken upgrade lost the working one | da2c030 |
| New task gave hidden attributes; same-position attributes could not move | cd62c75 |
| Type behaviour in if-chains; no number ranges; no value worked out on arrival; definitions not editable | Types carry cleaning and matching (da2c030); compute hook (3f61032); PATCH a definition |
| Stars off left stars on cards, sort, keys | cd62c75 |
| Text register | Plainer sentences in Settings and the server's errors |

Added after the review: root switches a single attribute off for everyone, its module staying on (migration 14).
Attributes the app needs (prompt, collection, the Images filter) say so (`required`) and stay on.

