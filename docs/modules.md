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

Root installs it in Settings > Image attributes, from the file or from an https link. A module with the same id is
replaced. The code runs inside ComfyShelf with its full rights, like a ComfyUI custom node pack.

## server.py

The simplest attribute is kept like those people give, in ComfyShelf's own table. `kit.attribute` makes one, with a
filter, a list of values with counts, and the field to give it, all from its type:

```python
from app.attributes import Module, Show
from app.attributes.kit import attribute

MODULE = Module("portrait", "Portraits", attributes=(
    attribute("age", "Age", "choice", options={"choices": {"child": "child", "adult": "adult", "old": "old"}},
              show=Show(sidebar=150, menu=150, panel=True, create=True)),
))
```

`attribute(id, label, type, many=False, on_prompt=False, options=None, show=Show(...), clean=None)`:

- `type`: one of the built-in types (`text`, `path`, `labels`, `choice`, `number`, `rating`, `flag`), or one of the
  module's own.
- `many`: an image can have several values. A `labels` attribute always can.
- `on_prompt`: set on the prompt, so every image of it has the value unless the image has its own.
- `options`: what the type needs. A `choice` needs `choices`, a `rating` needs `min` and `max`.
- `show`: where it shows by default. Each user can change this. `sidebar` and `menu` are positions, lower first, or
  `None`. `panel`, `create` (New task and the canvas) and `axis` are true or false.
- `clean(value)`: the values to keep for what was given, as a list. Raise `fastapi.HTTPException(400, "...")` for a
  value that cannot be. Without it, the type's own checks apply.

An attribute whose values live elsewhere, such as a column of its own or another table, gives its own `Hooks`
instead. See `app/attributes/__init__.py` for each hook, and the built-in modules for examples.

### A new type

A type is declared on the server, and given its look in `page.js`:

```python
from app.attributes import Type
from app.attributes.types.text import by_name

TYPES = [Type("colour", "Colour", "text", sort=by_name)]
```

`Type(id, label, value, ranged=False, needs=(), sort=None)`: `value` is what a value is (`text`, `number`, `date` or
`flag`), `needs` the options an attribute of this type must have, `sort` how its values are listed.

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
