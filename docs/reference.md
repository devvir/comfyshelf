# ComfyShelf reference

Everything the app does, in detail. For an overview, see the [README](../README.md).

## The gallery

- **Scan** reads the metadata ComfyUI embeds in every PNG (the executed graph) and stores model, LoRAs, seed, steps, CFG, sampler, scheduler, denoise and prompts in SQLite, with each file's path, size and sha256.
- **Gallery** filters by any of those. Two modes:
  - **Gallery**: all matching images or one exact prompt, picked with the navigator (`‹ abcd1234 (4/18) ›`), optionally grouped by prompt, model, LoRA, CFG, steps, seed, sampler or scheduler.
  - **Compare**: "Compare *X* across *Y*" (rows = X, e.g. model; columns = Y, e.g. seed), for all images or one exact prompt. X and Y each take up to 3 fields (e.g. model + sampler): every combination of their values is one row or column. The navigator lists the prompts with 2+ values of X, those you can actually compare. Arrow keys read the table like text: left/right go along each line of images (a row's first images across its cells, then its second ones...) and on to the next row; up/down go down each column (through a cell, then the next row) and on to the next column.

  **Stack by** packs variations of one picture into one card. Pick up to two fields, such as CFG and seed: images that differ only in those stack, with the top image showing and the next two turned behind it. Hold the pointer on a stack for two seconds (or long-press it) for a preview: the images laid out on a grid, the first field across and the second down, which folds back when the pointer leaves. Click the stack to pin that grid open: it is then the gallery for a while, limited to the stack's images. Select, use the arrows, Ctrl+A, the side panel and the menus as usual; the panel has its own size (Ctrl+wheel, or − and + in its header) and scrolls or drags to pan. The pin in its header, Esc, or a click outside the panel return to the gallery. **Layer** steps through the stacks' values one at a time (PageUp / PageDown): every stack shows its image for that value, in place.

  Each mode remembers its own prompt, and in Compare each prompt its own axes (All uses the general ones, also the start for a prompt not set yet). Next to the navigator: back to All, copy the hash, "Filter by this prompt". The side panel opens over the right side of the gallery or the queue, which keep their width. It shows the image's prompt hash: click it to show that prompt, or type a hash (6+ characters, `#` optional) in the search box. Its image and the live preview zoom and pan: wheel or pinch to zoom, drag to pan, −/+/Reset in the corner on hover (keys `+`, `-`, `0` in the side panel).
  Filters select like a file manager: click selects one value, Ctrl+click adds or removes, Shift+click selects a range. Long lists (prompts, models, LoRAs, samplers, schedulers) show the most recently used few; "Show all" opens a list searched on the server. Seeds show the six most used, and a box takes any others as seeds and ranges (`2-8,100,2300-2400`), together with the picked ones. Double-click a prompt (or press F2 on it) to name it. Prompts without an alias are marked "unnamed" and counted at the top of the Prompt filter. The sidebar is resizable.
  The gallery loads 200 images per page with only what the cards show; prompts and the full graph load when an image is opened. Cards select like files too (Ctrl+click, Shift+click), and right-click opens a menu, its groups in submenus beside it like a file manager's: New task, Enhance (All, Face, Textures), Show only (this prompt, model, LoRA, seed…), Prompt (name the selected images' prompts, copy), then open, copy the path, delete. Delete moves files to `.trash/` in the images folder (only files that are still the version shown on the page); the image keeps everything it had in ComfyShelf. The sidebar's Images filter has a **trash** view: there, right-click an image to **Restore** it (the file goes back where it was, the image back in the gallery with its settings, labels and stars) or **Delete permanently**; "empty trash" under the count deletes them all. **Made** filters by the day the images were made: today, the last 7 or 30 days, or any two days. Image ids are never reused and image URLs carry the file's hash, so a cached thumbnail can't show a different image.
  **Collections and tags**: a prompt has a collection (`default` unless given; slashes make folders: `outdoors/park`) and tags, and every image of it has them too. An image can override them with values of its own (see Giving attributes below). Set them from the side panel, or with Attributes... in the right-click menu or the selection bar. The sidebar lists the collections (picking one shows it and everything under it) and the most recent tags, with a search for the rest; picked tags show in the top bar (× on hover takes one off) with All / Any once there are two. New task, opened while a collection or tags are picked, starts with them.
  **New task keys**: Ctrl+Enter queues at the end, Shift+Enter at the top (like ComfyUI), focus staying where it is: pick the next model, queue again.
  **Naming prompts ahead**: in the Queue, name a waiting job's prompt (right-click, the selection bar or the job's details): that's its collection, and its images arrive in it.
  **To ComfyUI**: drag an image, a queue row (waiting, running or finished) or the live preview onto ComfyUI's canvas to open its workflow there, in a new tab named after it (the layout too when ComfyUI's editor queued it; ComfyUI lays out the rest). Hold Alt while dropping an image for a Load Image node instead (ComfyUI's own rule).
  Keys in the gallery: arrows move the current card (outlined), Shift+arrows select, Enter opens the side panel (then arrows move it), Space opens New task, Delete deletes, 1–5 give stars (the same again: off) to the selection or the current card; the side panel has them to click too. Stars are kept by file content, in each space, so they survive moves and rescans; filter by them in the sidebar or sort by them.
  **Automatic scores** (off until you turn them on in Settings > Gallery; the first time downloads the CLIP model, about 1 GB, from Hugging Face): every image also gets predicted stars, outlined until you give yours (the same number confirms them). They come from an aesthetic score (about 1 to 10) mapped by fixed cut points (a setting), so an image's predicted stars never depend on the rest of the library. The Stars filter counts yours where you gave them, else the predicted ones (all), or only yours (mine), or only the predicted (auto). The side panel shows the score and how well the image matches its prompt.
- **Filing**: new images are moved into their space's folder (see Users and spaces), then their collection's folder, named by their content:

```
output/:root:/images/<collection>/<hash>.png      (videos/ and 3d/ the same way; a shared space: output/<space>/...)
```

`<hash>` is the first 16 characters of the file's sha256 (`-2` after it in the rare case of a different file with the same start). No model, LoRA or settings in paths: those are in the database, and filters find them. A second copy of a file already there goes to `output/.trash/duplicates/`. Changing a collection moves its images at once. Only files outside a space's `images|videos|3d` folders are filed after a scan; filed ones stay where they are. A library from an earlier version, at `output/images/`, is filed into `output/:root:/` the same way (renames on the same disk; recorded like any move).

## Image attributes

Everything an image can be filtered by is an attribute. Some come from the image's file and never change: the model,
LoRAs, seed, steps, CFG, sampler, scheduler and prompt. Others are given by people: the collection, tags and stars.
The app also keeps a few of its own, such as when an image was made.

**Settings > Image attributes** has three parts:

- **Modules** (root). Attributes come in modules. The built-in ones can be switched off, except those the app needs.
  A single attribute can also be switched off for everyone, while the rest of its module stays on. Its values are
  kept and come back when it is switched on again. The prompt, the collection and the Images filter always stay on.
  Root can install more modules, see below.
- **Your attributes** (root). Define an attribute of your own, such as a Style with the choices anime and photo. Give
  it a name and a type, and say whether it is set on the prompt, so that every image of the prompt has it unless the
  image has its own. A number or a rating takes a lowest and a highest value. Its name, its choices and whether it is
  set on the prompt can be changed later; its values stay. Deleting an attribute deletes every value given to it.
- **Where each shows** (each user, for themselves). For each attribute: the sidebar, an entry of its own in the
  image menu (both in an order you choose), the side panel and the Attributes window, New task and the canvas's
  output node, compare and group, and cards. An attribute with its own menu entry is not in the Attributes window.

Types to define an attribute with:

| Type | Filter | Given with |
| --- | --- | --- |
| Text | Pick values by searching | A text field with suggestions |
| Folder path | Pick a folder, with everything below it | A text field, `/` between folders |
| Labels | Pick values; images with all of them or any | Pills |
| Choice | A chip for each value | A list of the choices |
| Number | Pick values by searching, or type ranges (`2-8,100`) | A number field |
| Rating | A chip for each value | Stars |
| Yes or no | Two chips | A checkbox |

**Giving attributes.** Attributes... in the image menu or the selection bar opens one window with a field for each
attribute. When the selected images have different values, the field says Mixed. Only the fields you change are
saved.

**Overrides.** A collection and tags belong to the prompt. Setting them changes every image of that prompt. To give
some images different values, press Override beside the field. The field is then marked Override, and the prompt
keeps its own values. An image with an override shows an Override label in the side panel. Use the prompt's removes
the override. Other attributes belong to each image, so they have no overrides.

**Queued jobs.** Attributes... in the Queue tab gives a collection and tags to the jobs' prompts. A job cannot
override its prompt. Other attributes go with the job to the images it makes.

A value in the side panel opens the same window for that attribute alone, and so does its own menu entry. Attributes
are also given at creation, in New task and on the canvas. Values belong to a space, like the images.

**Installing a module.** A module is a .zip file. Install it from a file or a link in Settings > Image attributes. A
module runs its own code in ComfyShelf, on the server and in the page, so install only modules from people you trust.
Removing a module removes its attributes. Values already given to them stay, and come back if it is installed again.
While root has no password, a page of another site cannot make changes here, so it cannot install a module either.
Writing a module is in [modules.md](modules.md).

## On a phone

The page lays itself out for a narrow screen. The tabs sit along the bottom. In the gallery, **Filters** opens the filters as a sheet, and **Select** turns a tap into picking (in place of Ctrl+click); a long press on an image opens its menu (in place of a right click). Images show two across. The side panel and every window fill the screen; in the side panel, swipe left or right across the picture for the next or previous image, and drag the bar under it to give the picture or its details more room. A stack unfolds on a long press and pins on a tap. The canvas needs a large screen: the tab says so and offers to open it anyway.

**Full screen** (the button beside Select, or a pinch out in the gallery) shows the images alone, one per screen.
Swipe up and down to move through them. A pinch in, or the × that a tap shows in the corner, goes back to the
gallery at the image you were on.

On a touch screen there is no Ctrl to add a filter value, so a tap adds it, and a tap on a picked value removes it.
In Compare, each row's name sits on a line above the row, so the images keep the screen's width.

The queue shows each job's place, prompt and start time. Open a job's details for its model, settings and seed.
Use Order to sort the list, and tap a job to move or cancel it.

Full screen and the side panel load a lighter picture of each image, sized for the screen. Zooming in loads the image file itself.

## New jobs in ComfyUI

From any image (double-click, right-click, or the side panel), any prompt (right-click in the filters: it uses its newest image) or the running task (live preview), **New task** queues new images in ComfyUI:

- **Model**: every checkpoint and diffusion model ComfyUI has (GGUF too), grouped by family. The family comes from the folder (`SDXL/`, `Pony/`, `Pony V7/`, `Chroma/`, `Flux.2/`...), refined by the file name within a line (`Flux/flux-2-klein-9b…` is Klein 9B), else the file name, else the images made with it; or set it in Models.
- **Workflow**: the one meant for the model first (Flux schnell, Krea dev, Z-Image base, Klein base, turbo variants…). For a model of the image's own family, "This image's" (its whole workflow, IPAdapter and all) or that family's shelf workflows; for another family, its shelf workflows. Only workflows that load that kind of file (checkpoint, or diffusion model) can be picked; regular and GGUF diffusion models swap loaders by themselves. 📂 opens any API-format workflow from ComfyUI's `user/default/workflows/`: one for another family than the model's is refused. "Add to shelf" keeps it as one of the family's workflows.
- **Prompt**: editable. Negative only where the workflow uses one (not Z-Image turbo, Flux, Krea 2...). SDXL's `txt2img-gl` workflow has separate G and L prompts. A fixed system prompt in front (NetaYume) stays; a prompt built from several nodes otherwise stays read-only. Prompt upsamplers and layout prompts in ComfyUI's templates are left out.
- **Size**: the image's; in another family, the same aspect at that family's native area (its workflow's own size).
- **Settings**: in a workflow that splits its steps between samplers (NitroFusion2's two steps, base + refiner), only the seed: steps, CFG and the rest belong to the split.
- **Settings** otherwise: only the ones the workflow has, wherever it keeps them: sampler, scheduler, CFG, Flux guidance, steps, shift.
- **LoRAs**: the family's optional speed/quality LoRAs, on or off (SDXL: DMD2; Chroma: Hyper low-step and rescaled CFG; Flux: Turbo Alpha; Flux.2: Turbo; Qwen-Image: Lightning v1 and 2512; Anima: Turbo).
- **Seeds**: the same seed, N random, or a range like `1-100, 250`.
- **Collection, tags and other attributes**: the new images get the source image's values. Change a field to give
  them something else. A task started from nothing begins with what the gallery's filters pick.

**Several images at once.** Select images, then choose New task from the right-click menu, the selection bar, or
the Space key. You can also pick Images: Selected or All shown inside the window. In the Queue tab, the same works
for selected jobs. The result is the same as opening each image alone and making the same changes.

- A field shows the value all the images share. Where they differ, it shows Varies.
- Only the fields you change apply to every image. Everything else stays as each image has it: its prompt, size,
  model, settings and LoRAs. A LoRA offers own, on or off.
- Collection, tags and other attributes work the same way. Each new image gets its source image's values, unless a
  value is given here for all. Emptying a field that shows Varies goes back to each image's own.
- A prompt field that varies has Prepend and Append. The text goes before or after each image's own prompt.
- The seed options work per image. This same seed keeps each image's own seed. A range like 1-10 gives every image
  those seeds. Seeds already made or queued are skipped, as for one image.
- Jobs that several images would make are counted once.
- With another model for all, a different family's images get that family's native size.

Up to 1000 jobs go at once. Images that can't be made again are counted, with the reason.

### Enhance

Right-click an image (or the side panel's image) and choose **Enhance**. An enhancement is a light second pass over
the image itself. The result is a new image under the same prompt.

| Enhancement | What it does | Needs |
|---|---|---|
| Face | Finds each face and redraws it larger | Impact Pack, Impact Subpack, `face_yolov8m.pt` |
| Hands | The same for hands | `hand_yolov8s.pt` |
| People | The same for whole people, along their outline | `person_yolov8m-seg.pt` |
| Textures | A low-denoise pass over the whole image, at 1 to 2 times its size | nothing |
| Upscale | A larger image, through an upscale model or a plain resize | an upscale model, optional |
| Everything | Face, Hands, People and Textures, one after the other in one job | as above |

When something is missing, the window says what, with a link. Everything leaves out Hands or People when their
detector is not installed.

The window sets everything for that run:

- **Model**: each image's own, or one checkpoint for all.
- **Sampler, Scheduler, Steps, CFG**: each one set, or left empty for each image's own. A distilled model needs its
  own few steps and a low CFG: set them here, or as defaults.
- **Each step**: denoise, words added to the prompt, and the detector when there are several.
- **Upscale**: off unless you turn it on. Face, Hands, People, Textures and Everything can upscale the result, with
  the scale and the upscale model you pick.
- **Images**: this one, the selection, or everything shown, up to 1000. A batch keeps each image's seed. Finished
  images are skipped.

Tools > **Enhance** holds the defaults the window starts with. Ctrl+click in the menu queues at once with those
defaults; Shift+click queues at the top.

An enhanced image keeps the collection and tags of its source and gets one more tag that says what was done:
`enhanced-face`, `enhanced-people`, `enhanced-everything`, and with upscaling `enhanced-face-upscaled`. Filter by
that tag to compare the results of one way of enhancing. A new task started from an enhanced image does not carry
the tag.

### Automatic enhancement

Gear > **Auto enhance** enhances the good ones among new images by itself, so a batch comes back curated. Once an image is scored (the background scorer, on the CPU), it's judged: stars (yours, else predicted), aesthetic and prompt match against their minimums (0: any); in a New task batch, only the best N or top % pass, once the whole batch is done. One that passes gets its steps queued (Face, Textures, and an Upscale step: an upscale model or a plain resize, no diffusion), with this page's own model, sampling and step settings: they start from Enhance's but are never tied to them.

- **Mode**: Off, **Dry run** (marks images, queues nothing: for tuning the minimums), On. Only images seen after you switch it on count; an enhancement's result is never judged.
- **Images**: from New task only, or every new image (made in ComfyUI directly too; best N and top % apply to New task batches).
- **Preset**: CPU only (best 2 of a batch, Face and a plain 2× resize), Balanced, GPU fast, GPU quality (slow). A preset sets every setting on the page; change one and it reads Custom.
- Under the minimums, a line says how many of your last 200 images they'd let through, and why the others wouldn't.

Each decision is kept with its reason: the sidebar's **Auto enhance** filter (enhanced, failed, waiting, would pass, skipped), an "enhanced" tag on cards, and in the side panel the decision with **Enhance anyway**. Giving an image fewer stars than the minimum takes back its enhancement while it still waits in ComfyUI's queue.

### Model families and the Workflows tab

Every open-weight text-to-image family ComfyUI ships a template for: SDXL (Pony V6, Illustrious, NoobAI), SD 1.5, Flux (dev, schnell, Krea dev), Flux.2 dev, Flux.2 Klein 9B and 4B, Flux 3 Klein, Chroma, Chroma Radiance, Z-Image (turbo, base, NitroFusion2 in 1 or 2 steps), Qwen-Image (v1, 2512), Qwen-Image 2 (2.0, 2.1), Krea 2, AuraFlow (Pony V7), SD 3.5, HiDream (I1 full/dev/fast), HiDream O1, Lumina 2 (NetaYume), NewBie, Anima, ERNIE-Image, Ideogram 4, MiniMax H3, P-H3, MOSS-Image, Lens, Boogu, Mage-Flow, Ming Image, LongCat, Ovis, Kandinsky 5, Capybara, PixelDiT, OmniGen2. Settings are found wherever a workflow keeps them: a single KSampler, or ComfyUI's split nodes (SamplerCustomAdvanced with RandomNoise, KSamplerSelect, BasicScheduler, CFGGuider), FluxGuidance, ModelSampling shift.

ComfyShelf's workflows are API-format files in ComfyUI's `user/default/workflows/shelf/<Family>/<name>.json`. A family with models gets its `txt2img` and variants (SDXL `txt2img-gl`; Flux `-krea`, `-schnell`; `-aio` for all-in-one checkpoints; `-base`, `-turbo`, `-dev`...), built from ComfyUI's official templates, with your last-used model of that kind and your copies of the text encoders and VAEs (GGUF ones too). From then on the file is yours: run a task, open it from the queue in ComfyUI, edit it, and Workflow > Export (API) over the same file. Any other `.json` in the folder is another workflow for that family.

The **Workflows** tab shows each family with models: its workflows and how many of your models each can load, files they need that ComfyUI doesn't have (download link, or pick which of your files it is), and the optional LoRAs. ⚠ marks what needs attention. Families without models are listed under Not installed, with their workflows and a link to the main model: nothing is written for them, and they aren't offered in New task.

The **Prompts** tab lists alias groups (open one to see and move its prompts) and the unnamed prompts. The **Models** tab has Denoisers and LoRAs by family (with how the family was told, images made, and short names for folder names; a file of no known family, or one that isn't a model at all, can be set there) and Others: VAEs and text encoders, with the shelf workflows using each. Both tabs take a short note (up to 120 characters) per prompt or file, seen only there.

Nothing is sent twice. Every image stores a fingerprint of its workflow (all node settings except titles and the file name prefix); a job whose fingerprint matches an existing image, a job still queued, or one finished in the last 30 minutes is skipped. Random keeps going until it has N new seeds. Shift+click on Queue puts the jobs at the top of ComfyUI's queue. When jobs sent from here finish, a scan runs so the new images show up.

The **live preview** (bottom right) opens by itself when tasks from here are running, and shows the running task's settings on hover (model, LoRAs, seed, steps, CFG, sampler, size, prompt).

Click the live preview to open the image being made in the side panel. Give it stars and attributes there while it
is still being made. They are applied when the image arrives. When the image is done, the side panel shows the
finished image in its place.

## The Queue tab

ComfyShelf keeps its own queue, in its database: jobs wait there in order and the engine is handed one at a time, so the queue survives restarts of the engine and of ComfyShelf. The tab shows the running job with its progress, then the waiting ones in order: prompt (its collection, if it has one), model, LoRAs, size, settings, seed, how long each should take and when it should start. ▶/⏸ pauses once the running job is done; ■ stops now, and the running job goes back to the top of the queue. ▸ shows a job's details; double-click opens New task from it. Below, the finished jobs with how long they took, and the errors of the failed ones.

- **Sort the list** with Order (▴/▾: direction) or a column header (again: descending, again: queue order): only the list, not the queue.
- **Pages** of 100; filtering, grouping, selecting (Ctrl+A, a group header) and moving cover the whole queue.
- **Select** like files (click, Ctrl, Shift, Ctrl+A, ↑/↓, Shift+↑/↓); a group header selects its jobs.
- **Move** them: Top, Up, Down, Bottom, right-click, or drag (Alt+↑/↓ steps). The selection moves as one block, in the order seen: sort first to have it in that order, go back to queue order first to keep theirs. Up and down go by the selected job furthest that way in the queue. The running job stays where it is.
- **Cancel** them (Delete).
- **Filter** (prompt, model, LoRA, family, seed...) and **group by** prompt, model, family, LoRAs or who queued them.
- **Duplicates**: a job identical to one ahead of it (same fingerprint: it would make the same image) is marked *repeat*; one whose image is already in the gallery, *made*. "Remove N duplicates" takes them all out.
- **Estimates** come from how long finished jobs took, kept by ComfyShelf (ComfyUI forgets on restart): the same model, size and steps, else that model's time per megapixel-step, else everyone's. A job with nothing to go by shows `?`, and the start times after it too.

For tasks sent from here everything comes from ComfyUI's websocket: the node running, step x/y with a progress bar, speed, time left on the node, and the sampler previews. ComfyUI sends progress and previews only to the client that queued a task, so for tasks queued in ComfyUI's own page the app shows their settings and elapsed time, and the preview only with [ComfyUI-bleh](https://github.com/blepping/ComfyUI-bleh) (`publish_last_preview: true` in its `blehconfig.yaml`). Tasks sent from here ask ComfyUI for previews (`preview_method: auto`); for the others it depends on ComfyUI's own setting.

Requirements: `COMFYUI_DIR` in `.env`, ComfyUI's address in Settings (default `http://127.0.0.1:8188`).

## The Canvas tab

ComfyShelf's own canvas for ComfyUI workflows, in place of ComfyUI's page. Open a saved workflow, ComfyUI's templates,
a file (JSON, or a PNG that carries one), or an image from the gallery (its menu, or drop it on the canvas). Nodes have
their sockets and fields as ComfyUI's page makes them (a dynamic list's choice brings its own; every widget can take a
link); wire, add (search, or drop a link on empty canvas), mute, bypass, copy, paste, undo, group, colour, widen.
Subgraphs open on their own canvas, nodes become a subgraph and back. Nodes that load an image take an upload and a
painted mask. Run (a count beside it: seeds move on each time) shows each node's progress, the sampler's preview, and
what the nodes made. What the workflow needs that the engine lacks shows over the canvas, with the packs that have the
missing nodes (ticked and installed at a click: the engine rebuilt and restarted, the workflow complete) and the
models (one you have instead, the workflow's own link, one found in the model sources, or a link you give). Templates:
ComfyUI's (narrowed to what runs here, by kind, most used first, with their models' size), ComfyShelf's and yours
(Export > Save as template); opening one offers what it lacks at once. Jobs are made as ComfyUI's page makes them; CI checks that against the page
itself, on its own test workflows and every node's widgets.

**Where the images go.** A node that saves images has the attributes shown at creation (a Collection and Tags at first), all optional, in place of ComfyUI's
filename prefix. ComfyShelf names and files the images itself. Leave both empty and the images follow their prompt's
collection and tags. A workflow opened from an image starts with that image's collection and tags.

**Menus.** A right click opens the menu of what is under the pointer: a node, a group, a link's middle dot, or
the empty canvas (Add node by category, Add group, Paste). Selected nodes also get a bar above them: delete,
color, align, group, convert to a subgraph, bypass, run the selected outputs, and the rest of the node's menu.
A node that shows a picture adds Open image, Copy image and Save image to its menu.

**Links.** Let a link go on a node and it joins the node's first matching input. Let it go on empty canvas and a
menu offers a search, a few fitting nodes, and a reroute. Dragged from an output, the nodes listed take it. Dragged
from an input, the nodes listed give it. With Shift held, the search opens at once.

A middle click on a socket adds a reroute beside it, already linked. Deleting a node in a chain keeps the chain
linked where the types match.

**Numbers.** Drag across a number to change it, or use − and +. Click it to type; a sum such as `512*2` is
worked out.

**Keys and gestures.** The canvas follows ComfyUI's. Each key also has a control: the toolbar, the Edit menu or a node's menu.

| Key or gesture | What it does |
| --- | --- |
| Ctrl + drag, Shift + drag | Select every node the box touches |
| Double click on a title | Rename a node or a group; elsewhere on a node's title bar, collapse it |
| Ctrl + click, Shift + click | Add a node to the selection |
| Alt + drag | Leave a copy where the nodes are dropped |
| Space + drag | Move the canvas |
| Double click on the canvas | Search for a node to add |
| Ctrl + Enter, Ctrl + Shift + Enter | Run, run first |
| Ctrl + Alt + Enter | Stop |
| Ctrl + Z, Ctrl + Y | Undo, redo |
| Ctrl + S, Ctrl + O | Save, open |
| Ctrl + C, Ctrl + V, Ctrl + Shift + V | Copy, paste, paste with inputs |
| Ctrl + A | Select all |
| Ctrl + M, Ctrl + B | Mute, bypass |
| Alt + C | Collapse a node to its title |
| P | Pin a node in place |
| Ctrl + G | Group |
| Alt + =, Alt + - | Zoom in, zoom out |
| . | Fit the view to the selection |
| R | Reload the node definitions |
| H, V | Hand (the canvas only pans), select |
| Alt + Shift + M | Show or hide the minimap |
| Middle click on a socket | Add a reroute, linked |
| Ctrl + Up, Ctrl + Down in a prompt | Give the selected words more or less weight |
| Delete | Delete |

**View.** The buttons at the bottom left zoom, fit the view, switch between select and hand, and show or hide the
minimap and the links. Hidden links still work; they are only not drawn.

**Resizing.** Drag any side or corner of a node, selected or not. A node is never shorter than what it shows.

**Seeds.** The button beside a seed sets what the seed does after each run: fixed, increment, decrement or randomize.

## Comparing two images

Select two and press Compare (the selection bar, or the menu's "Compare these 2"), or "Compare with..." on one and
pick the other: the same prompt's images first, or what the gallery shows. Side by side (zoom or pan one and both
follow), a slider (before and after), or the difference (black where they're the same, a gain for small changes).
The settings that differ (seed, steps, model...) are listed; Swap, Another B, zoom and Fit are in the bar.

## The Tools tab

Tools work on your things; Settings (the gear) are taste and don't depend on what you have. Tools, in a sidebar:
your library (Models, Workflows, Prompts), image tools (Enhance and Auto enhance: which models and how), and the
engine (Node packs, Model downloads, ComfyUI with Start/Stop/Restart, Import). The engine's tools share a bar: the
builder's state and log, and Apply (its question lists the changes).

## Access

You are root, the owner. A password is optional while only this machine reaches the page: the first visit asks
(No password is fine), and Settings > Access sets, changes or removes it (the current one first). With one, the
page asks to sign in, and the API answers nothing else without the session (30 days; a new password signs that
user out everywhere). Forgot root's password: `./shelf password` removes it.

A password has at least 8 characters. After five wrong passwords in a row, signing in waits before the next try,
longer each time. Signing out ends that session for good.

**Reach** (Settings > Access, root): this machine only, the local network, or everywhere. Beyond this machine root
needs a password. The page's address on your network is shown; "the local network" also refuses requests from
public addresses. "Everywhere" accepts them, but ComfyShelf does not open your router: reaching it from outside
takes a port forwarded to this machine, or a tunnel. With [ngrok](https://ngrok.com) installed, `ngrok http 8865`
on this machine is enough: ComfyShelf sees the tunnel and shows its address under From outside. Visitors a tunnel
brings are treated as coming from outside, so they get in only when the reach is Everywhere.

## Install and notifications

ComfyShelf can be installed as an app, with its own window and icon, and it can send notifications to your
devices, even while it is closed. Browsers allow both only on a secure address (HTTPS), or on the machine
ComfyShelf runs on. From another device, the address on your network (`http://...:8865`) is not secure, so use
Tailscale.

**Tailscale** gives ComfyShelf a secure address that only your own devices can reach, at home or away. Turn it on in
Settings > Access, Tailscale (root, with a password set), or with `./shelf tailscale on`.

1. The first time, sign this machine in to Tailscale with the button (or the link `./shelf tailscale on` prints).
2. If Tailscale says HTTPS certificates are off, turn on HTTPS Certificates on the DNS page of Tailscale's admin
   console, at login.tailscale.com/admin/dns.
3. Install Tailscale on your phone or laptop and sign in to the same account.
4. Open the address shown, like `https://comfyshelf.your-tailnet.ts.net`.

Devices on your tailnet count as your local network. `./shelf tailscale status` says how it is, and
`./shelf tailscale off` stops it; its sign-in is kept for next time. It runs as a container of its own, beside
any Tailscale this machine already runs.

**Installing.** Settings > App and notifications, This device, Install. On an iPhone or iPad, use Safari's
Share button, then Add to Home Screen.

**Notifications.** In the same place, turn on Notifications on this device. The browser asks for permission first.
Send a test checks that one arrives. On an iPhone or iPad, install the app first: Apple allows notifications only
in installed apps. While ComfyShelf is open on screen, a notification shows inside the page instead.

Choose what you are told about. Each user chooses for themselves:

| Event | Off unless chosen |
| --- | --- |
| Each job done | yes |
| The queue is done | no |
| A job failed | no |
| A download finished | no |
| The engine stopped | no |

You hear about jobs in your own space and in the shared spaces you are given; root also hears about shared spaces.
Downloads are told to whoever started them. Your devices are listed, and any of them can be removed.

Notifications travel through the push service of each device's browser: Google's for Chrome, Apple's for Safari,
Mozilla's for Firefox. They are encrypted for that device, so the push service cannot read them. Root can turn
this off for everyone: For everyone, Push services.

## Staying in the app

While you work, the browser's own keys and gestures should not take you out of ComfyShelf. Settings > App and
notifications, Keys stay in the app, is on unless you turn it off. It is kept per browser.

- **Back and forward** move between ComfyShelf's tabs: the browser's buttons, the mouse's side buttons and
  Alt+Left or Alt+Right. Back stops at the first tab you opened; only the browser's own Back button can still
  leave from there.
- **A sideways swipe** on a trackpad does not go back a page.
- **Alt+1 to Alt+9** opens the first to ninth tab.
- **On the canvas**, Alt+T opens a new workflow and Alt+W closes the current one. A workflow with unsaved changes
  asks first.

Some keys only reach the page in the installed app, in its own window. There, Ctrl+W and Ctrl+T do what Alt+W and
Alt+T do, Ctrl+Tab and Ctrl+Shift+Tab move between tabs, and Ctrl+N does nothing. In a browser tab these keys stay
the browser's. Alt+Tab and your system's own keys are never the page's.

## Users and spaces

Isolation between spaces is not complete yet: what is done, the known gaps and the open questions are in
[spaces.md](spaces.md). Read it before sharing ComfyShelf with anyone.

A space is a folder in `output/`: a user's own space is `output/:name:/` (root's is `output/:root:/`), a shared one
`output/<name>/`. Images, filters, counts and the queue's list are those of the space you are in; the engine,
the models, the workflows and the settings are the machine's.

Settings > Users (root): add a user by name. They get a one-time password, shown once, and set their own the first
time they sign in, so what they make is theirs. Each user has their own space, which only they and root see. Add
a shared space and give it to any users: they all see the same images there. Root sees every space and switches
between them from the header; in another user's own space root can look, not add. A user with several spaces
switches from the header too; with one, nothing shows. Reset a user's password (a new one-time password) or
disable them from the same page.

**The guest** (Settings > Access, root, only when the page reaches everywhere): anyone reaching the page can
continue as guest, without a password, in the guest's own space, within limits: jobs waiting at once and jobs per
day (settings). Turning the guest off, or the reach down, ends every guest session.

## The Manager (engine tools)

What the engine is built with: ComfyUI's release, and its node packs (each pinned to a commit). Find packs in
ComfyUI-Manager's list (or add one by its git URL), update or remove them, pick another release; the changes are
listed until you apply them, which rebuilds the engine's image with them and restarts it (the build's log is there; a
failed build leaves the engine as it was; each pack's clone and downloads are kept between builds, so adding one
fetches that one only). Models: one search across the sources chosen in Settings (ComfyUI-Manager's list, Hugging
Face, Civitai), or a URL; they download into your models folder (Hugging Face and Civitai tokens in Settings).
Import brings in a ComfyUI install from its folder.

## The Explore tab

Models at Civitai and Hugging Face, browsed without leaving ComfyShelf. Pick a site, search, and narrow by kind,
base model, order and period. Browsing needs no account at either site. More models load as you scroll, and on a
large screen they load until the screen is full.

A card opens the model. Its window shows the versions, the trigger words (click one to copy it) and the files. Below
them are the pictures: those the author published, and at Civitai those other people made with the model.

A picture opens large. Step through the pictures with the arrows beside it or the arrow keys. A picture with a dot
knows how it was made, and its prompt and settings show beside it. Copy them, or press New task to start a job with
that prompt, sampler, steps and seed already filled in.

Open in canvas puts the picture's workflow on the canvas. When the site kept the whole ComfyUI workflow, or the
picture's file carries it, that workflow opens as it was. Otherwise ComfyShelf builds a plain text-to-image workflow
from the prompt and settings, with this model in it. A message says when the workflow is only that partial one.

Each file has a folder, already chosen from the kind of model, and a Download button. A file that is in your models
folder is marked Installed. The Downloads button in the toolbar lists what is on its way and what arrived.

| Who | May download |
| --- | --- |
| Root | Always |
| A user | When root turned on Downloads for them (Settings > Users) |
| The guest | Never |

**Installed** lists the models in your models folder. Root can press Identify: ComfyShelf reads each file and asks
Civitai which model has that fingerprint. Only the fingerprint is sent. An identified model shows its picture, its
version and an Update mark when Civitai has a newer version. Its card opens the model, where the newer file can be
downloaded. A file Civitai does not know stays listed by its name. Identified LoRAs also show their trigger words
in Tools > Models.

Some files need an account at the site. Put the site's token in Settings > ComfyUI; both sites give one for free.

Adult content is hidden. Root can allow it in Settings > ComfyUI > Explore. The Explore toolbar then has an NSFW
switch, off until you turn it on, and the browser remembers it. With the switch on, Civitai's models come from
civitai.red, adult ones included. While the setting is off, the switch is not there and everyone sees SFW content only.

## The Start tab

Where a first visit lands: a prompt, a model, a size, Create (ComfyShelf's Simple image template, run as is; "How
it's made" opens it on the canvas). No model yet: download SDXL, find another, or bring in your ComfyUI. Popular
templates that run here, a short tour of the tabs, and the canvas for those who know ComfyUI. The engine's log, and freeing its memory.

## Run it

You need Docker (with its compose plugin). Then:

```bash
./shelf            # builds and starts everything, then shows what it does; Ctrl+C stops it
./shelf -d         # the same, left running in the background (./shelf stop stops it)
```

Open http://localhost:8865. Everything lives in this folder, laid out as in ComfyUI: `models/` (`checkpoints/`,
`loras/`, `vae/`...), `custom_nodes/` (packs of your own: copy or clone one in, it's built into the engine at the next
start), `output/`, `input/`, `user/` (workflows; `user/templates/`: your templates). `.shelf/` is ComfyShelf's own
(database, thumbnails, the engine's packs list). Nothing to configure, nothing outside it. An install from before
(its `data/` folder) is moved into this layout on the next start. **Bringing in a ComfyUI install** (the page offers one it finds on the first visit; later
from Tools > Import with the install's folder, or `./shelf import [FOLDER]`): its models and images are hard-linked when they're on the same disk (the same files, no
space used twice, and deleting the ComfyUI folder later takes nothing from ComfyShelf); on another disk they're
copied (it checks there's room). Its workflows and input images come along, and its node packs are
added to the engine's list for the Manager to apply (ComfyUI-Manager excepted). Nothing in the ComfyUI folder changes.

`./shelf help` lists the rest: `update` (pull the latest and start it), `stop`, `restart`, `status`, `logs`,
`password` (remove a forgotten password), `remote on|off` (other devices), `tailscale on|off|status` (a secure
address for your devices),
`hardware`, and the command-line tools (`scan`, `move --dry-run`, `move`, `undo BATCH`, `reparse`, `canvas-check`).

Four containers, each built with everything it needs (what runs is what was built and tested):

- `engine`: ComfyUI's backend, built from `.shelf/engine/` and `custom_nodes/` (`comfyui.txt`: the release; `packs.txt`: the node packs; made
  from `engine/` the first time, then the Manager's), on port 8288 (ComfyUI's own page is there too). It reads the
  models folder; its output, input and user folders are `output/`, `input/`, `user/`. It's built for the machine's GPU:
  `./shelf` looks at the hardware each time it starts (Intel Arc, NVIDIA, AMD, or none: the CPU) and, when it
  changes, builds the engine with that GPU's runtime and PyTorch and gives it the device (`compose.hardware.yml`, made
  for this machine; `HARDWARE` in `.env` to choose yourself; `./shelf hardware` says what it found).
  ComfyUI's own options: `COMFY_ARGS` in `.env`.
- `api`: scanning, moving, the database (in `.shelf/app/`), the jobs it sends the engine, the Manager (model downloads
  go into your models folder). Port 8864.
- `web`: the page, built and served by nginx, which passes `/api`, `/file` and `/thumb` on to the API. Port 8865.
- `builder`: rebuilds and restarts the engine when the Manager applies changes. It runs `docker compose` in this folder
  through Docker's socket (mounted into it), and listens on 127.0.0.1:8866 only.

The engine writes new images to `output/.staging`. ComfyShelf watches that folder every second, indexes what lands there and files it into its space's `images/<collection>/` folder, so a new image shows up in the gallery about a second after it is saved. Nothing to run. The whole library is rescanned every 10 minutes (a setting) for anything changed outside the app, and the rescan icon at the top right does that now.

Command line inside the container:

```bash
docker compose exec comfyshelf python -m app scan
docker compose exec comfyshelf python -m app move --dry-run
docker compose exec comfyshelf python -m app move
docker compose exec comfyshelf python -m app undo 20261128-102006-6b5efd   # batch id from the move log
docker compose exec comfyshelf python -m app reparse   # re-read metadata from the stored graphs after a parser update
```

## Working on ComfyShelf

`./shelf dev` starts the same containers with the code mounted live: a change in `app/` restarts the API, a change in `web/` shows in the open page without a reload (Vite's dev server stands in for nginx). `./shelf` afterwards puts the built images back. The engine and the builder run as always.

## Run without Docker

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
export COMFYUI_DIR=$HOME/ComfyUI APP_DATA_DIR=./data
RELOAD=1 python -m app serve   # the API on 127.0.0.1:8764, restarting on code changes; or: scan, move --dry-run, move, undo BATCH
cd web && npm install && npm run dev   # the page on http://127.0.0.1:8765, hot reload (Node 20+)
```

## How the pieces behave

**Scanner** (`app/scanner.py`). Walks the folders recursively. A file whose path, size and mtime match the database is skipped without reading it. Anything else gets a sha256: a known hash at a path that no longer exists means the file moved (its row follows it), a known hash whose original still exists is a copy (metadata copied, not re-parsed), an unknown hash is parsed. Rows of files that disappeared are marked missing and found again if they come back.

**Parser** (`app/comfymeta.py`). Assumes one KSampler (or KSamplerAdvanced). From it, follows `model` back through LoRA, IPAdapter and other patch nodes to the checkpoint or UNet loader, collecting LoRAs on the way (upstream first). Follows `positive` and `negative` back through ControlNet and conditioning nodes to the text encoder: `CLIPTextEncode`, or `CLIPTextEncodeSDXL` with `text_g` / `text_l`. Text that comes from other nodes (Concatenate Text, primitives) is resolved. Prompts are hashed after collapsing whitespace; an SDXL encoder with identical g and l hashes the same as the basic encoder, and an empty negative hashes like no negative.

**Scores** (`app/scores.py`). A separate process (`python -m app.scores`, started by the server) at the lowest priority scores images newest first: CLIP ViT-L/14 (OpenAI's weights) turns each image into an embedding, the LAION aesthetic predictor (a small network trained on human ratings of photos and art) gives the aesthetic score, and the cosine with the prompt's embedding the match. It judges how pleasing an image looks, not whether the anatomy is right. The first time it downloads its weights (about 1 GB) into `DATA_DIR/models`; on CPU, roughly a second per image with free cores, much slower while ComfyUI keeps them busy. Scores, and the embedding (kept for a model of your own taste later), are stored by file content.

**Upgrades.** The database stores each image's graph, so a parser or hash change only needs `reparse`, not a rescan of the files. It runs by itself when the hash format changes (aliases move to the new hashes).

**Mover** (`app/mover.py`). Works only from the database, so scan first. Files only images outside their space's `images|videos|3d` folders (or the ones whose collection just changed), skipping files younger than the setting (ComfyUI writes straight to the final file name, so a file can be incomplete for a moment) and hidden folders. Never overwrites: a different file with the same name gets `-2`; the same content already there sends the copy to `.trash/duplicates/`. Updates each image's path in the same step as the move, logs every move with a batch id (for `undo`), and removes the folders it emptied (only while empty; scan roots always stay).

## Settings

The gear (top right) holds what the app does, a page per part (a sidebar; tabs on a phone), each page's settings under headings. Each change is saved and applies at once; Auto puts one back to the app's own value:

- **ComfyUI**: its address (new tasks, the queue, the live preview).
- **Library**: rescan everything every N minutes (0: never), leave files younger than N seconds alone (ComfyUI may still be writing them), folders to skip (hidden ones always are).
- **Gallery**: Sidebar: how many prompts it lists, and names per category, before Show all. Scores: on or off, threads (never more than the machine has), the star cuts (aesthetic score where 2, 3, 4 and 5 predicted stars start).
- **New task**: the random seed count and range it starts with.
- **Enhance**: Model: the default for every enhancement (Auto: each image's own). Sampling, with that model only: LoRAs on it with a strength each, sampler, scheduler, steps, CFG. Face and Textures: denoise, words added to the prompt; Textures' scale (1× to 2×).
- **Auto enhance**: mode, which images, a preset; minimums and best of each batch; the steps; the model, sampling, Face, Textures and Upscale settings it uses.

`.env` only says where things are:

| Variable | Default | |
|---|---|---|
| `COMFYUI_DIR` | required | ComfyUI's folder, mounted at `/comfyui`: images from `output/` (recursively), workflows in `user/default/workflows/shelf/` |
| `DATA_DIR` | `./data` | sqlite database (settings included) and thumbnail cache |
| `PORT` | `8765` | the page, served on 127.0.0.1 only |
| `API_PORT` | `8764` | the API (the page passes `/api` to it) |
| `PUID` / `PGID` | `1000` | the container runs as this user, so files stay yours |

If ComfyUI writes its images elsewhere (`--output-directory`), mount that folder and set `SCAN_DIRS` to it in `docker-compose.yml`. Moving from the old `IMAGES_DIR` setting needs no rescan: the stored paths follow.

## Limits

- PNG only (what ComfyUI's SaveImage writes).
- One sampler per workflow. With more, the lowest node id is used and a warning is stored.
- File names contain `|`. Fine on Linux and macOS filesystems; not on Windows or SMB shares.

## Code

### Adding things (each is one new file, nothing else changes)

| To add | Write |
|---|---|
| An API area | `app/routes/<name>.py` with `router = APIRouter(dependencies=[may.anyone])`; a route for members or root only adds `dependencies=[may.member]` or `[may.root]` (`app/may.py`) |
| A tab | `web/src/features/<name>/tab.tsx` exporting `tab: TabDef` (id, label, order, View, optional Badge); `web/src/app/tabs.ts` finds it |
| A way to compare two images | `web/src/features/compare/modes/<name>.tsx` exporting `mode: CompareMode` (id, label, order, View, optional Controls and options) |
| A tool | `web/src/features/<name>/tool.tsx` exporting `tools: ToolDef[]` (id, label, group, order, View, optional Alert); `web/src/app/tools.ts` finds them |
| A settings page of its own | `web/src/features/<name>/settings.tsx` exporting `settingsPages` (like Access); a page of plain fields is a `Page` in `app/prefs.py` (`place="tools"` shows it as a tool instead) |
| A model source | `app/sources/<name>.py` with `SOURCE = Source(id, label, search)`; it shows in Settings and in every model search |
| A template | a workflow `.json` in `templates/` (a subfolder is a group; a same-name picture its thumbnail), or in the data folder's `templates/` for yours |
| A type of image attribute | `app/attributes/types/<id>.py` with `TYPE = Type(...)`, and `web/src/features/attributes/types/<id>.tsx` exporting `ui: TypeUI` (its filter and editor) |
| A module of image attributes (shipped with the app) | `app/attributes/modules/<id>.py` with `MODULE = Module(...)`; its own look, if any, in `web/src/features/attributes/modules/<id>.tsx` |
| A module of image attributes (installed) | a .zip with `manifest.json`, `server.py`, optionally `page.js`: see [modules.md](modules.md) |
| A kind of setting field | one entry in `FIELDS` (`web/src/features/settings/Settings.tsx`), named by `S(..., kind)` in `app/prefs.py` |
| A reaction on the server to something that happens | `app/listeners/<name>.py` with functions decorated `@events.on("image.arrived")` (the events and what each carries: `EVENTS` in `app/events.py`) |
| A reaction in the page to something that happens | `web/src/features/<name>/listeners.ts` calling `onEvent(...)` (`src/lib/events.ts`); in a component, `useEvent(...)` |
| Something new that others may react to | its name and what it carries in `EVENTS` (`app/events.py`), and `events.emit(...)` where it happens, after the change is saved |

Backend: `app/routes/` (one FastAPI router per area; what each answers is declared in `app/schemas.py`, and the frontend's types are generated from it: after changing a route or a schema, `npm run api` in `web/` regenerates `web/src/api/schema.d.ts`, then `tsc` shows what the page must follow), `app/db.py` (the schema; a change to it is a new numbered migration at the end of `MIGRATIONS`), `app/prefs.py` (the settings: typed models, a page, a section and a field each; the settings window is drawn from them), `app/workers.py` (everything that runs in the background, started and stopped with the server; the scorer as its own process; `/api/workers` says how each is doing), `app/graph.py` (ComfyUI graphs: built node by node, and checked against ComfyUI's node definitions before a job is sent), `app/pipeline.py` (the steps jobs are made of: a checkpoint with LoRAs, the prompt, face fix, resize, img2img pass...), `app/counts.py` (the sidebar's counts, kept by triggers), `app/query.py` (filters as SQL), `app/facets.py` (sidebar values, prompt navigator), `app/context.py` (settings, database, ComfyUI client), `app/anatomy.py` (where a workflow keeps each setting), `app/families.py` (families, how they're told apart, optional LoRAs), `app/recipes/` (each family's workflows, and the download links, from `python -m tools.recipes <workflow_templates>/templates --comfy <url> --check <ComfyUI>/models`, which converts ComfyUI's templates and has a ComfyUI validate each one), `app/shelf.py` (the shelf workflows), `app/generate.py` (new tasks), `app/queue.py` (the Queue tab: moving jobs, estimates), `app/scores.py` (automatic scores). Frontend (`web/`): React + TypeScript with Mantine (components, theme in `src/theme.ts`), TanStack Query for everything read from the server (`src/api/queries.ts`: polling, caching, and `refresh.*` after a change, so whatever shows a name or an image updates by itself), Zustand for what the page remembers (`src/store/ui.ts`, kept in the browser) and what lives while it's open (`src/store/session.ts`). Components in `src/ui/`, by level (atomic design): `atoms/` (one control or piece of text each: Button, IconButton, Dropdown, NumberField with presets for denoise, CFG, steps, seed and size, TextField, Notice, Tag, SectionTitle...), `molecules/` (a few atoms as one unit: FormRow, ComfySelect, LoraList, LoraToggles, SeedsPicker, ScopePicker, QueueButton, AutoButton, Pager, InlineEdit, KeyValues, MissingNotice...), `organisms/` (Dialog with its QueueFooter, FormSection, the context menu, the selection bar, the zoomable image), `templates/` (TabView, SidebarLayout, DialogLayout). The views, one folder per part in `src/features/` (gallery, detail, preview, gen, enhance, settings, queue, models, workflows, prompts, names, shell), are the pages: data and wiring built from `src/ui`, never from Mantine's controls directly (`npm run lint` fails on that); a new kind of control goes into `src/ui` first. `src/lib/` holds formatting, compare-table values, seeds and which images a window acts on.

### Events

What happens is said once, by the code that makes it happen, and whatever reacts listens: nothing reaches into
another part to be told. On the server, `events.emit("job.ended", profile, id=..., state=...)` after the commit; the
listeners (`app/listeners/`) run on their own thread, so a slow or failing one never holds up or breaks the emitter.
The page gets the events of the space it shows as a stream (`/api/events`); `src/lib/events.ts` hands each to its
listeners, and marks the ones the page itself caused (it showed those already). When the stream drops and comes back,
`stream.back` is said, and the listeners read again what they show.

| Event | When |
|---|---|
| `image.arrived` | A new image is in the library |
| `image.moved` | Images' files are somewhere else (filed, or found moved) |
| `image.changed` | Images were given stars, a collection, tags or an attribute |
| `image.gone` | Images were trashed, deleted, went missing, or their file holds another picture |
| `image.restored` | Images came back from the trash |
| `job.queued`, `job.started`, `job.ended` | A job was added, handed to the engine, or ended (done, failed, cancelled) |
| `queue.empty` | The queue ran out of jobs (with how many were done and failed) |
| `download.ended` | A model download ended |
| `engine.stopped` | The engine stopped answering |

## Upgrades

A new version changes the database by itself when it starts. Before it does, it keeps a copy of the database beside
it, named `comfyshelf.sqlite.before-<version>-<date>` (the last three are kept). An upgrade that fails changes
nothing. To go back to an older version, put the copy back first: an older ComfyShelf refuses a database that a
newer one has changed.

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q
cd web && npm test && npm run typecheck && npm run lint
cd web && npx playwright install chromium && npm run e2e   # the page in a browser, against a demo library and a stand-in ComfyUI
python -m tests.samples demo_images   # a folder of fake ComfyUI PNGs to play with
```

The Python tests check every route's answer against what it declares, that every route says who may call it
(`app/may.py`), and that the generated frontend types are current (`npm run api` after an API change). Every run
uses its own temporary folders, and each test can run alone. The browser tests put the server back as it was before
each test (`web/e2e/fixtures.ts`): import `test` and `expect` from there. `ruff check .` lints the Python code;
`PW_BUNDLE=1 npx playwright test` runs the browser tests on the built page. The stand-in ComfyUI (`tests/fake_comfy.py`) serves node definitions from
`tests/fixtures/object_info.json`; after adding a recipe or a node the app builds, `python -m tests.make_object_info`.
