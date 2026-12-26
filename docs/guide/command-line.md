---
title: Command line
group: Setup
order: 43
---

# Command line

`./shelf`, in the ComfyShelf folder, starts ComfyShelf and does everything that has to happen outside the app.
Most of it can also be done in the app.

## Commands

`./shelf help` lists every command:

| Command | Does |
|---|---|
| `update` | Fetches the latest version and starts it |
| `stop`, `restart`, `status`, `logs` | Control the app and show its state |
| `password` | Removes a forgotten root password |
| `remote on`, `remote off` | Lets other devices reach the page, or not |
| `tailscale on`, `off`, `status` | A secure address for your own devices |
| `hadm on`, `off`, `status` | Installs HADM, a checker of Inspect, or stops it |
| `hardware` | Says which GPUs were found and what the engine uses |
| `comfyui` | Prints the link to ComfyUI's own page |
| `extensions` | Sets up the containers of the extensions again, and shows what their setup says |
| `import [FOLDER]` | Imports a ComfyUI install |
| `import ADDRESS` | Adds another ComfyShelf to this one, by its page address. See [Importing another ComfyShelf](importing.md#importing-another-comfyshelf) |
| `data [FOLDER]` | Says where your data is, or moves it to FOLDER. See [Your data in another folder](install.md#your-data-in-another-folder) |
| `scan` | Rescans the library now |
| `move --dry-run`, `move`, `undo BATCH` | Files the images into their folders, and undoes one batch of moves |
| `reparse` | Reads the images' settings again after an update |
