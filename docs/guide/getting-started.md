---
title: Getting started
group: Start
order: 1
---

# Getting started

ComfyShelf is a web app around [ComfyUI](https://github.com/comfyanonymous/ComfyUI), the most capable tool for
generating images and videos with open models. ComfyShelf installs ComfyUI for your graphics card, gives you simple
forms for the common jobs, and keeps every image in a searchable gallery. ComfyUI's own workflow editor is still
there, in the Canvas tab, for when you want it.

This page takes you from an empty install to your first images.

## Install and open the app

You need Docker. On Linux, macOS or Windows (in WSL), run:

```bash
git clone https://github.com/devvir/comfyshelf && cd comfyshelf
./shelf
```

Then open http://localhost:8865 in your browser. The first start takes a few minutes, because it builds ComfyUI for
your graphics card. [Installing and running](install.md) has the details for each system.

## Your first image

The app opens on the **Start** tab.

![The Start tab, with a prompt written](../images/start.webp)

1. If you have no model yet, press **Download SDXL**. SDXL is a good general model, and its file is 6.9 GB. You
   can also pick another model, or bring in the models of a ComfyUI you already have (see
   [Bringing in what you have](importing.md)).
2. Describe the image in the **Prompt** box, in English. For example: *a lighthouse on a cliff at sunset, oil
   painting*.
3. Pick a shape: **Square**, **Portrait** or **Landscape**.
4. Press **Create**, or Ctrl+Enter in the prompt.

A bar shows the progress, and the image appears below it. **To the gallery** opens it in the gallery.
**How it's generated** opens the same job on the canvas, as a ComfyUI workflow.

## Making more

Most work starts from an image you already have. In the **Gallery**, right click an image and choose **New task**.
The window starts with everything that made that image: the model, the prompt, the size and the settings. Change
what you want and press **Queue**.

A few things worth knowing on the first day:

- **Seeds** decide the variation. Ask for 8 random seeds to get 8 different takes on the same prompt.
- **Workflow** picks how the image is made. Each model offers the workflows that suit it.
- Missing files are offered for download in the window. Nothing is downloaded without your OK.

[New task](new-task.md) covers every field.

## Starting from a template

A template is a ready-made workflow for one kind of job: an image from text, an edit, a picture turned into a video.
The Start tab shows popular templates that run on this machine. **All templates** lists every one.

## Where things are

| Tab | What it is for |
|---|---|
| Start | Your first images, and templates to start from |
| Canvas | ComfyUI's workflow editor |
| Gallery | Every image and video, with filters, collections, tags and stars |
| Queue | The jobs that are running and waiting |
| Explore | Models from Civitai and Hugging Face, to browse and download |

The **+** at the top left makes something new. The round button at the top right is the menu: **Library** has your
models, workflows and prompts, **Tools** has node packs, downloads and the engine, and **Settings** and this
documentation are there too. **Show me around** on the Start tab points these out.

## Next steps

- [The gallery](gallery.md): find, sort and organize what you make.
- [Video](video.md): turn a picture into a video, or make a long one in parts.
- [Phone and desktop app](phone.md): install the app, and get a notice when the queue is done.
