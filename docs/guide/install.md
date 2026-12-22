---
title: Installing and running
group: Start
order: 2
---

# Installing and running

You need Docker: Docker Engine with its compose plugin on Linux, Docker Desktop on macOS and Windows. Then:

```bash
./shelf            # builds and starts everything, then shows what it does; Ctrl+C stops it
./shelf -d         # the same, left running in the background (./shelf stop stops it)
```

Open http://localhost:8865. Everything lives in this folder, laid out as in ComfyUI. There is nothing to
configure and nothing is written outside the folder.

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
`./shelf` installs it in `.shelf/native`, with every package at a fixed version, and starts and stops it with the
rest. Building it the first time takes a while. Macs with an Intel processor run the engine in Docker, on the CPU.
The Mac needs its developer tools once: `xcode-select --install`.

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

## Upgrades

A new version changes the database by itself when it starts. Before it does, it keeps a copy of the database beside
it, named `comfyshelf.sqlite.before-<version>-<date>` (the last three are kept). An upgrade that fails changes
nothing. To go back to an older version, put the copy back first: an older ComfyShelf refuses a database that a
newer one has changed.
