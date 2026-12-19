# Templates

ComfyShelf's own templates, shown with ComfyUI's in the canvas's Templates window. Each `.json` here is one: a
workflow as ComfyUI saves it. A subfolder is a group. A picture with the same name (`.webp`, `.png`, `.jpg`) is
its thumbnail. A workflow's `extra.shelf` may set `title`, `description`, `tags`, `purpose` (one line) and `vram`
(in GB). All of it is optional, and only the Templates window reads it. A template is a plain ComfyUI workflow:
it opens and runs in ComfyUI as it is, and New task works out what it does from its nodes.

Yours live in the data folder's `templates/` (the canvas's "Save as template" puts them there): the same rules.

Every template here is built from a spec: `tools/template_specs/<group>/<name>.py`, turned into these files by
`python -m tools.templates`. Change the spec and build again rather than editing the file. A test fails when a
file and its spec differ.
