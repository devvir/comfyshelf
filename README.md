# ComfyShelf

A friendlier way to run [ComfyUI](https://github.com/comfyanonymous/ComfyUI).

ComfyUI is the most capable tool for generating images with open models, and the hardest to get started with. ComfyShelf
wraps it in a web app that handles the setup, generates images from a simple form, and keeps your library organized.
The ComfyUI canvas stays one click away for when you want it.

## What you get

- **One command to install and run.** `./shelf` detects your GPU (NVIDIA, AMD, Intel Arc, or none), builds ComfyUI
  for it, and starts everything. No Python environments, no driver guesswork.
- **Generate from a form.** Pick a model, write a prompt, choose how many images. Templates cover common workflows,
  and the app offers to fetch any node pack or model a workflow needs. Nothing is downloaded without your OK.
- **A real gallery.** Every image is indexed by its generation settings, so you can filter by prompt, model, LoRA,
  seed, or anything else. Organize with collections and tags, rate with stars, compare images side by side.
- **Queue control.** See every job waiting in ComfyUI, reorder them by dragging, pause, stop, or cancel.
- **The full canvas when you want it.** Open any image's workflow in the ComfyUI editor, built into the app.
- **An app on your phone and desktop.** Install it from the browser, and get notified when the queue is done, a job
  fails or a download finishes.
- **Bring your existing ComfyUI with you.** Models, images, workflows, and queued jobs are imported without
  duplicating files on disk.

## Install

You need Docker with the Compose plugin. Then:

```bash
git clone https://github.com/devvir/comfyshelf && cd comfyshelf
./shelf
```

Open http://localhost:8865. The first start builds the ComfyUI engine, which takes a few minutes.

Everything lives in this folder, laid out like ComfyUI: `models/`, `custom_nodes/`, `output/`, `input/`, `user/`.

## Day to day

```bash
./shelf           # start (Ctrl+C stops it)
./shelf -d        # start in the background
./shelf stop
./shelf update    # pull the latest version and restart
./shelf help      # everything else
```

The page is private to your machine by default. To use it from other devices on your network, turn on remote access
in Settings > Access (or `./shelf remote on`) and set a password. To install it as an app on your phone and get
notifications there, turn on Tailscale in the same place: see [Install and notifications](docs/reference.md#install-and-notifications).

## Learn more

- [Reference](docs/reference.md): every feature in detail, settings, the command line, and how the code is organized.

## License

MIT
