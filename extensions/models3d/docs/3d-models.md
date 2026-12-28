---
title: 3D models
group: Making
order: 14
---

# 3D models

ComfyShelf makes a 3D model of what a picture shows, and keeps 3D models in the gallery beside pictures and videos.
A model is one file with the ending `.glb`. Games, 3D programs and most web pages that show 3D open that kind of file.

This is the **3D models** extension. It is switched on and off under **Settings > Extensions**.

## Making a model from a picture

1. Start in one of two ways. **New task** opens either way.
   - A picture that is not in the gallery: press the **+** beside ComfyShelf's name, choose **From: Image or video**
     and **To: 3D model**, upload the picture, and press **Continue**. The picture does not go to the gallery. The
     model keeps it.
   - A picture in the gallery: right-click it and choose **Make a 3D model...**.
2. If the window lists missing files, press **Download all** and wait for the downloads to end.
3. Press **Queue**.

The model appears in the gallery when its job is done. A model takes a few minutes.

The picture should show one thing, whole and in plain sight: an object, a piece of furniture, a character from head
to foot. What is behind it is removed before the model is made. The sides the picture does not show are made up.

There is no prompt to write. The picture says what to make.

### The two models

| Model | What it is good at |
|---|---|
| Pixal3D | Follows the picture closely. This is the one New task starts on |
| TRELLIS.2 | Makes up more of what the picture does not show |

Choose between them under **Model** in New task. Each downloads its own files the first time.

### Settings

| Setting | What it does |
|---|---|
| Seed | Another number gives another model of the same picture |
| Triangles | How many triangles the surface is made of. Fewer make a smaller file that opens faster, with less fine detail |
| Texture size | The side of the model's textures, in pixels. 2048 makes a smaller file. 4096 keeps the most detail |

**Triangles** and **Texture size** are under **More settings**.

## Looking at a model

In the gallery, choose **3D models** under **Type**. Each model has a card with a picture of it and the sign **3D**.

Click a card to open the model in the side panel. There the model can be turned:

| To do this | Do this |
|---|---|
| Turn the model | Drag it |
| Come closer or go farther | Turn the mouse wheel, or pinch with two fingers |
| Move the model aside | Drag with the right button, or with two fingers |

Under the model:

- **Textured**, **Plain** and **Wireframe** choose how the surface is drawn: with its colours, as plain grey to judge
  the shape, or as the lines of its triangles.
- **Turn** turns the model slowly by itself. Press it again to stop.
- **Reset view** shows the model as it was first shown.

The side panel also says how many triangles and points the model has, and how large its textures are.

A model made here keeps its workflow, as a picture does. **New task...** in its menu makes another one with the same
settings, and **Open in canvas** shows the workflow.

## Models from elsewhere

A `.glb` file from another program can be added with the **+** of the gallery, or put in a folder the library reads.
It is shown and turned like any other. It carries no workflow, so the gallery lists it only when **Files** is set to
**all** or **without**.

A model packed with Draco or Meshopt compression is shown in the side panel, but its card has no picture.

## What it needs

The models that make a 3D model need a graphics card with about 24 GB of memory. Showing a model needs none on the
server: the browser draws it.
