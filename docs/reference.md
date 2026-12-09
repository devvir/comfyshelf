# ComfyShelf reference

Everything the app does, in detail. For an overview, see the [README](../README.md).

## The gallery

ComfyUI writes the settings of every image into the image's file. ComfyShelf reads them when it scans the output
folder, so each image can be found by its model, LoRAs, seed, steps, CFG, sampler, scheduler and prompt.

### Two views

- **Gallery** shows every image the filters pick, or the images of one prompt. The images can be grouped by
  prompt, model, LoRA, CFG, steps, seed, sampler or scheduler.
- **Compare** lays the images out as a table, such as models down and seeds across. Rows and columns each take up
  to three fields. With two fields, every combination of their values is one row or column.

The navigator in the toolbar steps through the prompts. In Compare it lists only the prompts that have something to
compare. Beside it are buttons to go back to all images, to copy the prompt's hash and to filter by the prompt.
Each view remembers its own prompt, and Compare remembers the rows and columns chosen for each prompt.

### Filters

The sidebar filters by any attribute. Filters select like a file manager:

| Action | Result |
|---|---|
| Click | Picks that value alone |
| Ctrl+click | Adds or removes a value |
| Shift+click | Picks a range |

Long lists show the values used most recently. **Show all** opens the full list, with a search. Seeds take a box
for other seeds and ranges, such as `2-8,100,2300-2400`. **Generated** filters by day: today, the last 7 or 30
days, or between two days. The sidebar can be resized.

### Prompts

Every prompt has a short hash. The side panel shows the hash of the image's prompt. Click the hash to see that
prompt's images, or type a hash in the search box.

A prompt can be given a name. Double-click the prompt in the sidebar, or press F2 on it. Prompts without a name
are marked "unnamed" and counted at the top of the Prompt filter. In the Queue tab, a waiting job's prompt can be
named before its images exist.

### Collections and tags

A prompt has a collection and tags, and every image of the prompt has them too. The collection is `default` unless
another is given. A slash makes a folder, as in `outdoors/park`. An image can have values of its own, see
[Image attributes](#image-attributes).

Set them in the side panel, or with **Attributes...** in the image menu or the selection bar. The sidebar lists the
collections and the most recent tags. Picking a collection shows it and everything under it. With two or more tags
picked, the top bar offers All or Any. New task starts with the collection and tags that are picked.

### Selecting and the image menu

Images select like files: click, Ctrl+click and Shift+click. A right click opens the image menu:

| Entry | What it does |
|---|---|
| New task | Generates new images from the selected ones |
| Enhance | Face, Hands, People, Textures, Upscale or Everything |
| Show only | Filters by this image's prompt, model, LoRA, seed and so on |
| Prompt | Names or copies the prompt |
| Open, Copy path, Delete | Act on the file |

### Stacks

**Stack by** puts the variations of one picture on one card. Pick up to two fields, such as CFG and seed. Images
that differ only in those fields become one stack, with the first image on top.

- Hold the pointer on a stack for two seconds, or long-press it, to preview its images on a grid.
- Click the stack to pin the grid open. The grid then works like the gallery, limited to the stack's images. It has
  its own zoom. The pin in its header, Esc or a click outside closes it.
- **Layer** shows one value at a time in every stack, such as each CFG in turn.

### The side panel

Enter or a double click opens the side panel, over the right side of the page. It shows the image, its prompt and
its settings. The image zooms with the wheel or a pinch and pans with a drag. The −, + and Reset buttons appear in
its corner.

### Stars

Give an image one to five stars in the side panel or with the keys 1 to 5. The same number again removes them.
Stars belong to the file's content, in each space, so they survive moving and rescanning the file. Filter or sort
by them.

**Automatic scores** are off until switched on in Settings > Gallery. The first time downloads a model of about
1 GB from Hugging Face. Every image then gets predicted stars, drawn outlined until you give your own. Giving the
same number confirms them. The Stars filter can count all stars, only yours or only the predicted ones. The side
panel shows the score and how well the image matches its prompt.

### Deleting and the trash

Delete moves the files to the trash. Each image keeps its stars, tags and settings there. The **trash** view is in
the sidebar's Images filter. A right click on an image there offers **Restore** and **Delete permanently**.
**Empty trash** deletes everything in the trash.

### Opening an image in ComfyUI

Drag an image, a queue row or the live preview onto the canvas. The workflow opens in a new tab named after it.
Hold Alt while dropping an image to get a Load Image node instead.

### Keys

Every key has a control on screen as well.

| Key | Action |
|---|---|
| Arrows | Move the current card |
| Shift+arrows | Select |
| Enter | Open the side panel |
| Space | Open New task |
| Delete | Delete |
| 1 to 5 | Give stars |
| PageUp, PageDown | Next or previous layer of the stacks |
| Ctrl+Enter, Shift+Enter in New task | Queue at the end, or at the top |

### Where the files go

New images are moved into their space's folder (see [Users and spaces](#users-and-spaces)), then into a folder
named after their collection:

```
output/:root:/images/<collection>/<hash>.png
```

Videos and 3D files go to `videos/` and `3d/` the same way, and a shared space uses `output/<space>/`. The file
name comes from the file's content. The model and settings are not in the path, because the filters find them.
Changing a collection moves its images at once. A second copy of a file goes to `output/.trash/duplicates/`.

## Image attributes

Everything an image can be filtered by is an attribute. Some come from the image's file and never change: the model,
LoRAs, seed, steps, CFG, sampler, scheduler and prompt. Others are given by people: the collection, tags and stars.
The app also keeps a few of its own, such as when an image was generated.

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
override its prompt. Other attributes go with the job to the images it generates.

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

## Settings

The gear (top right) opens Settings, one page per part. Tools holds the settings of the tools (Enhance, Auto
enhance). Each change is saved at once. The Auto button beside a setting puts it back to its default.

| Page | Settings | Whose |
|---|---|---|
| ComfyUI | The engine's address; account keys for Civitai and Hugging Face (only needed for models that require an account) | System |
| Library | Rescan every N minutes (0 = never); leave files younger than N seconds alone; folders to skip | System |
| Gallery | How many values the sidebar lists; automatic scores on or off, threads, star thresholds | System |
| New task | How many random seeds, and the seed range, a new task starts with | Each user |
| Access | Reach, the guest, Tailscale, users and spaces | System |
| Notifications | Which events notify you, and on which devices | Each user |
| Enhance (Tools) | The defaults the Enhance window starts with: model, sampling, each step, upscaling | System |
| Auto enhance (Tools) | Mode, which images, a preset, minimums, the steps and their settings | System |

System settings are the same for everyone, and only root changes them. A user's own settings affect only that
user. Short names and notes for models and LoRAs are also each user's own.

`.env` says where the page answers and on which ports. `./shelf` writes it the first time:

| Variable | Default | |
|---|---|---|
| `WEB_HOST` | `127.0.0.1` | Where the page answers. `./shelf remote on` sets `0.0.0.0` (other devices) |
| `PORT` | `8865` | The page |
| `API_PORT`, `ENGINE_PORT`, `BUILDER_PORT` | `8864`, `8288`, `8866` | The API, the engine and the builder, on this machine only |
| `HARDWARE` | `auto` | `auto` looks at the machine at each start; or `cpu`, `intel`, `nvidia`, `amd` |
| `COMFY_ARGS` | preview and attention options | ComfyUI's own options |
| `PUID`, `PGID` | your user | The containers write files as this user |

## Limits

- PNG only (what ComfyUI's SaveImage writes).
- One sampler per workflow. With more, the lowest node id is used and a warning is stored.

## Upgrades

A new version changes the database by itself when it starts. Before it does, it keeps a copy of the database beside
it, named `comfyshelf.sqlite.before-<version>-<date>` (the last three are kept). An upgrade that fails changes
nothing. To go back to an older version, put the copy back first: an older ComfyShelf refuses a database that a
newer one has changed.
