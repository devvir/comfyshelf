---
title: Settings
group: Setup
order: 42
---

# Settings

The gear (top right) opens Settings, one page per part. Tools holds the settings of the tools (Enhance, Auto
enhance). Each change is saved at once. The Auto button beside a setting puts it back to its default.

| Page | Settings | Whose |
|---|---|---|
| ComfyUI | The engine's address; where model searches look; account keys for Civitai and Hugging Face, needed only for models that require an account; adult content in Explore | System |
| Library | Rescan every N minutes (0 = never); leave files younger than N seconds alone; folders to skip | System |
| Gallery | Automatic scores on or off, threads, star thresholds | System |
| New task | How many random seeds, and the seed range, New task starts with | Each user |
| Access | Reach, root's password, the guest, Tailscale | System |
| Users | Users and shared spaces | System |
| Attributes | Modules and your own attributes (system); where each attribute shows and in which order (each user) | Both |
| App and notifications | Installing the app; which events notify you, and on which devices | Each user |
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
| `NVIDIA_BUILD` | empty | NVIDIA's PyTorch build: empty lets `./shelf` pick; or `cu132`, `cu128` |
| `ENGINE_CACHE` | `auto` | What the engine keeps between jobs. See below |
| `CPU_PRECISION` | `auto` | On the CPU, models stay at the precision their files store, often half: half the memory. `full` widens them, as ComfyUI does |
| `COMFY_ARGS` | preview and attention options | ComfyUI's own options |
| `SHELF_TOKEN` | made by `./shelf` | The key the engine, the builder and HADM ask for. Keep it secret |
| `PUID`, `PGID` | your user | The containers write files as this user |

`ENGINE_CACHE` decides what the engine keeps from one job for the next:

| Value | Keeps |
|---|---|
| `auto` | `classic` when the engine runs on the CPU, `ram` on a GPU |
| `classic` | The last job's results. A model stays loaded while jobs use it |
| `ram` | ComfyUI's default: results of earlier jobs too, until memory runs short |
| `lru:N` | The last N results |
| `none` | Nothing. Every job loads its models again |

On the CPU, models live in the computer's memory. There, `ram` can load a model a second time next to the first copy,
and the computer starts swapping. A `--cache-...` option in `COMFY_ARGS` takes the place of this setting.
