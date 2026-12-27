---
title: The canvas
group: Engine
order: 32
---

# The canvas

The Canvas tab is ComfyShelf's own editor for ComfyUI workflows. It works like ComfyUI's page.

![An image's workflow, open on the canvas](../images/canvas.webp)

**Opening a workflow.** Open a saved workflow, a template, or a file. The file can be JSON, or a PNG that carries a
workflow. An image from the gallery opens from its menu, or by dropping it on the canvas.

**Editing.** Nodes can be wired, added, muted, bypassed, copied, pasted, grouped, coloured and resized. Add a node
with the search, or by dropping a link on the empty canvas. Every change can be undone. Selected nodes can become
a subgraph and back, and a subgraph opens on a canvas of its own. A node that loads an image takes an upload and a
painted mask.

**Fields of a node pack's own.** Some packs draw fields that only their own code understands. Such a field is shown with
its value and kept as it is, and the workflow runs with it. Open the workflow in ComfyUI to change it.

**A job made from a template** opens as that template, with the job's own values in it: a box for each part of a
long video, not every node of every part. Open a box to see its nodes. A job that no template makes any more, such
as one with a LoRA added in New task, opens with every node laid out.

**Large workflows.** A workflow with more than about a hundred nodes opens at once and fills in. Every node is
there from the first moment as a plain box with its title, and the nodes are drawn a few at a time, starting in the
middle of the view. A small counter at the bottom says how many are drawn. The canvas can be moved and zoomed
meanwhile.

**Running.** Run shows each node's progress, the sampler's preview and the images the nodes generated. The count
beside Run repeats the run, and the seeds move on each time. A job opened from the queue or from the card of the image being generated
shows the same while it runs.

**Missing nodes and models.** When the workflow needs something the engine lacks, a notice over the canvas lists
it. Missing node packs can be ticked and installed from there. Installing rebuilds and restarts the engine. For a
missing model, the notice offers a model you already have, the workflow's own link, a search in the model sources,
or a link you give.

**Templates.** The list has ComfyUI's templates that can run on this machine, ComfyShelf's own, and yours. Export >
Save as template adds the open workflow to yours. A saved workflow is also offered
in New task, under [Custom](new-task.md).

A template opens on a page of its own first. The page says what the template is for and lists its stages, the model
files it uses, and any nodes that are not installed. Each model file is marked Here or Missing, with a download link.
**Open** puts the template on the canvas and offers the missing models for download.

ComfyShelf's own templates cover the everyday jobs, each ready to run, with the passes people usually combine by hand:

| Group | Templates |
|---|---|
| Basics | A simple image. Two passes with two models. Image to image |
| Image | SDXL or Z-Image: generate, hires pass, upscale. SDXL people with faces and hands repaired. Z-Image from your words, in any language |
| Edit | Fix faces and hands. Inpaint. Outpaint. Edit a picture with words (Qwen-Image-Edit). Remove the background |
| Upscale | A picture with an upscale model alone, or with an SDXL pass that adds detail. A video |
| Video: Wan 2.2 | Text to video. Image to video, fast or with more variety from seed to seed. First frame to last frame. A longer video in parts. A story in 3 or 10 parts from your words. Extend a video. Keep a person the same through a video (SCAIL-2). The 5B model at 720p |
| Video: Wan, specialised | A picture brought to life with a camera move you choose (Fun Camera). Restyle a video by its outlines (Fun Control). A picture that talks or sings along with a sound (S2V), or speaks a recording (InfiniteTalk). A picture that moves like a video (Animate 2). A video from a reference picture, and outpaint a video (VACE). Motion along paths you set (WanMove) |
| Video: LTX | Video with its sound, from text, from a picture, or from a first and a last frame (LTX-2.5 and LTX-2.3). A picture brought to life on a sound you give, or speaking in a voice you give (LTX-2.3). Fast text and image to video, and a video restyled by its outlines (LTX-2) |
| Video: HunyuanVideo 1.5 | Text to video and image to video at 720p, or at 1080p with its super-resolution model |
| Video: MiniMax H3 | Video with stereo sound from text or a picture, at 20 steps or 8 (FastH3). A new scene with the characters in your pictures, at 20 steps or 8. First frame to last frame (Pika H3 Flex) |
| Video: Kandinsky 5 | Text to video and image to video with a small 2B model, prompts in English or Russian |
| Video: any | Smoother motion. Slower motion. Fix colours that fade or drift, matched to the first frame. Redraw a video for sharper detail at up to 720p, like a hires pass (Wan 2.2) |
| Two models | Z-Image composition with an SDXL finish, also from your words. A Z-Image picture animated with Wan 2.2 |

Outside Basics, a template shows as one box, as ComfyUI's own templates do. The box holds the settings people change
most: the prompts, the models, the size and length, the seed, and how much a redraw changes the picture. One seed
drives every pass. The pictures a template reads sit to its left, and what it saves or keeps sits to its right.
**Open** on the box shows every node inside, each stage a named group. The Basics templates show every node, for
learning how a workflow is made.

Most templates keep the picture before each pass as an artifact.

**Where the images go.** A node that saves images has fields for the attributes chosen in Settings > Attributes, Collection and Tags unless changed. The fields are optional and replace ComfyUI's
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
minimap and the links. Hidden links still work; they are only not drawn. A phone has no minimap: the screen is too
small for it.

On a phone, tapping a field to type in it zooms the canvas to that node, so the text is large enough to read.

**Resizing.** Drag any side or corner of a node, selected or not. A node is never shorter than what it shows.

**Seeds.** The button beside a seed sets what the seed does after each run: fixed, increment, decrement or randomize.
