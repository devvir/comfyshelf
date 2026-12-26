# ComfyShelf

A friendlier way to run [ComfyUI](https://github.com/comfyanonymous/ComfyUI).

ComfyUI is the most capable tool for generating images with open models, and the hardest to get started with. ComfyShelf
wraps it in a web app that handles the setup, generates images from a simple form, and keeps your library organized.
The ComfyUI canvas stays one click away for when you want it.

![The gallery, with its filters on the left](docs/images/gallery.webp)

## What you get

- **One command to install and run.** `./shelf` detects your GPU (NVIDIA, AMD, Intel Arc, or none), builds ComfyUI
  for it, and starts everything. No Python environments, no driver guesswork.
- **Generate from a form.** Pick a model, write a prompt, choose how many images. Templates cover common workflows,
  and the app offers to fetch any node pack or model a workflow needs. Nothing is downloaded without your OK.
- **Make videos, and films.** Bring a picture to life with Wan, LTX or MiniMax H3, extend it, enlarge it, and cut it in
  the built-in editor. Write a story in your own words, and get a movie with the same characters in every
  scene.
- **A real gallery.** Every image is indexed by its generation settings, so you can filter by prompt, model, LoRA,
  seed, or anything else. Organize with collections and tags, rate with stars, compare images side by side.
- **Find flawed images.** Inspect looks for extra fingers, bad anatomy and other flaws, with the best checkers your
  hardware can run, and marks the images so you can filter them out.
- **Queue control.** See every job waiting in ComfyUI, reorder them by dragging, pause, stop, or cancel.
- **The full canvas when you want it.** Open any image's workflow in the ComfyUI editor, built into the app.
- **An app on your phone and desktop.** Install it from the browser, and get notified when the queue is done, a job
  fails or a download finishes.
- **Bring your existing ComfyUI with you.** Models, images, workflows, and queued jobs are imported without
  duplicating files on disk. Another ComfyShelf, on this machine or another, can be added to this one too.

## Install

ComfyShelf runs on Linux, macOS and Windows. You need Docker: Docker Engine with the Compose plugin on Linux,
Docker Desktop on macOS and Windows. Then:

```bash
git clone https://github.com/devvir/comfyshelf && cd comfyshelf
./shelf
```

On Windows, run these in WSL (Ubuntu), or start it with `shelf.cmd`. On a Mac, the developer tools are needed
once: `xcode-select --install`.

Open http://localhost:8865. The first start builds the ComfyUI engine, which takes a few minutes. It uses the GPU it
finds: NVIDIA, Intel Arc or AMD on Linux, NVIDIA or Intel Arc on Windows, and Apple silicon on a Mac.

The first start asks three questions, each with a default you keep by pressing Enter:

- Where to keep your data: your images, uploads, workflows and ComfyShelf's database. By default, this folder.
- Whether other devices on your network may open the page. By default, only this machine.
- A password for root, the owner account. Other devices can sign in only once root has one.

`./shelf help` lists the other commands, including how to change these answers later.

## Learn more

The [documentation](docs/README.md) covers every feature and setting. The same pages are in the app, under Documentation in the menu.

- [Getting started](docs/guide/getting-started.md)
- [Installing and running](docs/guide/install.md), on Linux, macOS and Windows
- [Using ComfyShelf from your phone](docs/guide/phone.md)
- [Developing ComfyShelf](docs/dev/development.md)

## License

MIT
