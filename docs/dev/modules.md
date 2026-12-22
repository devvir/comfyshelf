---
title: Writing a module of image attributes
group: Developers
order: 92
---

# Writing a module of image attributes

A module adds attributes that images can have, and can add new types of attribute with their own look. ComfyShelf's
own collection, tags and stars are modules too (`app/attributes/modules/`). Two complete examples are in
`examples/modules/`: `portrait` (two choices, server code only) and `palette` (a new type with its own look).

## What a module is

A module is a .zip file holding one folder, or its files at the top:

| File | What it holds |
| --- | --- |
| `manifest.json` | `{"id": "portrait", "label": "Portraits", "version": "1.0"}`. The id is lowercase letters, digits and `_`. |
| `server.py` | The attributes (`MODULE`) and any new types (`TYPES`). Run by the server. |
| `page.js` | Optional. How a new type, or one of the module's attributes, looks in the page. Run by the browser. |

Root installs it in Settings > Attributes, from the file or from an https link. A module with the same id is
replaced, once the new version's code has loaded; a version whose code fails leaves the old one in place. The code
runs inside ComfyShelf with its full rights, like a ComfyUI custom node pack. A module switched off stays listed, and
its code does not run.

## server.py

The simplest attribute is kept like those people give, in ComfyShelf's own table. `kit.attribute` makes one, with a
filter, a list of values with counts, and the field to give it, all from its type:

```python
from app.attributes import Module, Show
from app.attributes.kit import attribute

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
from app.attributes import Type
from app.attributes.types.text import by_name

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

## page.js

An ES module that exports `ui`, or `uis` for several. It builds on `window.ComfyShelf`:

| Name | What it is |
| --- | --- |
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

Values given to a module's attributes belong to the space they were given in. Removing a module, or switching it off,
leaves its values in place. Installing it again brings them back.
