---
title: Installing and running
group: Start
order: 2
---

# Installing and running

ComfyShelf runs on Linux, macOS and Windows. One command builds and starts everything, including ComfyUI for your
graphics card.

## What you need

- Docker. On Linux, Docker Engine with its Compose plugin. On macOS and Windows, Docker Desktop.
- Git, to fetch ComfyShelf and its updates.
- Room for models. One image model takes 2 to 25 GB, and a video model 15 to 40 GB.

A graphics card is not required, but without one an image takes minutes instead of seconds. See [The GPU](#the-gpu)
for the cards ComfyShelf uses.

## Install

```bash
git clone https://github.com/devvir/comfyshelf && cd comfyshelf
./shelf
```

The first start builds ComfyUI for your graphics card, which takes a few minutes. It then asks three questions.
Press Enter to keep the default for each one:

1. **Where to keep your data**: your images, uploads, workflows and ComfyShelf's database. By default, the
   ComfyShelf folder. See [Your data in another folder](#your-data-in-another-folder).
2. **Whether other devices may open the page**. By default, only this computer. See
   [Access and users](access.md).
3. **A password for root**, the owner account. Other devices can sign in only once root has a password.

Then open http://localhost:8865.

## Starting and stopping

| Command | What it does |
|---|---|
| `./shelf` | Starts ComfyShelf and shows what it is doing. Ctrl+C stops it. |
| `./shelf -d` | Starts ComfyShelf in the background. |
| `./shelf stop` | Stops ComfyShelf. |
| `./shelf update` | Fetches the latest version and starts it. |

`./shelf help` lists every command, and [Command line](command-line.md) explains them.

## The ComfyShelf folder

Everything lives in the ComfyShelf folder, laid out as in ComfyUI. Nothing is written outside it, unless you choose
a data folder elsewhere.

| Folder | Holds |
|---|---|
| `models/` | `checkpoints/`, `loras/`, `vae/` and the rest |
| `custom_nodes/` | Node packs of your own. A pack copied here is built into the engine at the next start |
| `output/`, `input/` | The images, and the files workflows load |
| `user/` | Workflows, and your templates in `user/templates/` |
| `.shelf/` | ComfyShelf's own files: the database, thumbnails and the engine's list of packs |

## macOS and Windows

ComfyShelf works the same on every system. A few things differ because of what Docker can do on each one.

| | Linux | macOS | Windows |
|---|---|---|---|
| Where to run `./shelf` | A terminal | Terminal | WSL (Ubuntu), or `shelf.cmd` |
| GPUs used | NVIDIA, Intel Arc, AMD | Apple silicon | NVIDIA, Intel Arc |
| The engine runs | In Docker | As a program on the Mac | In Docker |

**macOS.** Docker on a Mac cannot reach the GPU, so the engine runs as a program on the Mac itself, on Apple's GPU.
`./shelf` installs it inside the ComfyShelf folder and starts and stops it with the rest. Building it the first time
takes a while. Macs with an Intel processor run the engine in Docker, on the CPU.

Before the first start, install the Mac's developer tools once:

```bash
xcode-select --install
```

**Windows.** Install Docker Desktop and turn on its WSL integration for your Linux, or install Docker Engine inside
WSL. Keep the ComfyShelf folder in WSL's own files, not on `C:`, so Docker reads them quickly. `shelf.cmd` runs
`./shelf` in WSL from Windows. Each Intel Arc card gets its own engine, as on Linux. AMD cards are not reached
through WSL, so the engine uses the CPU.

**Docker Desktop and access.** With Docker Desktop, ComfyShelf cannot see which device a request comes from. With
**This machine only**, the page's port is open on this computer alone, and everything works as on Linux. With other
devices let in, this computer counts as one more device: root signs in with a password, and the Local network
setting cannot tell your network from a tunnel to the internet.

**The helper.** With Docker Desktop, a small helper runs on the computer while ComfyShelf runs. It lets the page
change things only the computer can do, such as remote access, Tailscale and the Mac's engine. It answers only
ComfyShelf, on this computer.

## The GPU

`./shelf` looks at the machine at each start: Intel Arc, NVIDIA, AMD, Apple silicon, or no GPU. When the hardware changes, the
engine is built again for it. Set `HARDWARE` in `.env` to choose yourself.

NVIDIA cards get one of two PyTorch builds:

| Build | Needs | Chosen when |
|---|---|---|
| Newer (`cu132`) | Driver 580 or later, and an RTX 20 series, GTX 16 series or later card | The driver is 590 or later, or the card's name says so |
| Older (`cu128`) | Any supported card | The driver is older than 580, or the card is a GTX 10 series or earlier |

When `./shelf` cannot tell, it asks once on the first run and keeps the answer in `NVIDIA_BUILD` in `.env`. The
older build runs on every card. `./shelf hardware` says which build is in use.

## Your data in another folder

ComfyShelf keeps everything in its own folder unless you choose otherwise. Your data can live in a folder of its
own instead: on another disk, or in a folder with its own lock that you open only when you want to.

Your data is what you and your users make: the images, videos and 3D files, the uploads, the workflows and
templates, and ComfyShelf's database. The database holds every prompt, tag, star and collection, and the users and
their passwords. Everything else stays in ComfyShelf's folder: the app, the engine, the models and the checkers'
downloads.

The first start asks for this folder. Press Enter there to keep your data in ComfyShelf's folder. To choose or
change it later:

```bash
./shelf data /path/to/folder
```

The command stops ComfyShelf, moves your data into the folder, and starts it again. The folder must be empty, or a
data folder ComfyShelf used before. Run `./shelf data` to see where your data is, and `./shelf data .` to bring it
back into ComfyShelf's folder.

ComfyShelf starts only when the folder is there. If it is locked or on a disk that is not connected, `./shelf` says
so and starts nothing, so no image is ever saved outside it.

| Way to lock it | What it does |
|---|---|
| A folder encrypted with fscrypt (Linux, ext4) | The folder has its own passphrase. It stays locked until you unlock it, even while the computer runs. |
| An encrypted disk or partition | The disk is unlocked separately from the computer's own disk. |

Lock the folder only while ComfyShelf is stopped (`./shelf stop`).

## The output folder on another drive

The generated images and videos are by far the largest part of your data, and the part you open least. They can
live on a drive of their own, such as a large hard disk, while the rest of your data stays on a fast one. The
database, the thumbnails and the uploads stay in your data folder, so the gallery stays fast.

Set it in Settings, Library, **Output folder**, or from a terminal:

```bash
./shelf output /path/to/folder
```

ComfyShelf moves the images, the videos and the trash there, and restarts. `./shelf output` says where the folder
is, and `./shelf output off` moves the files back into your data folder.

The output folder can be locked, or on a drive that is not always connected. While ComfyShelf cannot reach it, the
status bar says so. New images and videos wait in your data folder, where they show in the gallery as usual. They
are filed into the output folder once it is back. Nothing on it is taken for deleted meanwhile, and deleting or
restoring images waits until it is back.

If the output folder holds private images, lock it too. The thumbnails are in your data folder, so they are only as
protected as that folder is.

## The engine's input folder

ComfyUI keeps every picture it is given in its input folder, and never removes any. ComfyShelf cleans it up for
you. A picture handed to the engine for a job is removed when the job ends, unless a job still waiting needs it. The
picture itself is safe in the gallery, or among the artifacts of the image it made. When a job needs it again, such
as a workflow left open on the canvas, ComfyShelf puts it back first.

A file uploaded on the canvas from your computer is kept until no job has needed it for a day. Turn this off, or
change how long, in Settings, Library, Engine input folder.

## Updates

`./shelf update` fetches the latest version and starts it. A new version may change the database when it starts.
Before it does, it saves a copy of the database beside it, named `comfyshelf.sqlite.before-<version>-<date>`. The
last three copies are kept.

An update that fails leaves the database as it was. To go back to an older version, put the copy back first. An
older ComfyShelf refuses a database that a newer one has changed.
