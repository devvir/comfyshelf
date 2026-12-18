# Templates

ComfyShelf's own templates, shown with ComfyUI's in the canvas's Templates window. Each `.json` here is one: a
workflow as ComfyUI saves it. A subfolder is a group. A picture with the same name (`.webp`, `.png`, `.jpg`) is
its thumbnail. A workflow's `extra.shelf` may set `title`, `description` and `tags`.

Yours live in the data folder's `templates/` (the canvas's "Save as template" puts them there): the same rules.

Most of the groups here are built from specs: `tools/template_specs/<group>/<name>.py`, turned into these files by
`python -m tools.templates`. Change the spec and build again rather than editing the file; a test fails when a
file and its spec differ.
