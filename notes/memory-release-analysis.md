# Engine memory: where it goes and what can release it (2026-12-23)

Analysis only, no code changed. Read from ComfyUI `v0.47.2` (fetched from the tag), comfy-aimdo 0.6.0 (the wheel in
`engine/locks/xpu.txt`), ComfyUI-Manager `main` and ComfyShelf at HEAD. Nothing here was run on a GPU. Sizes of the
model files could not be fetched (Hugging Face is not reachable from this workspace), so per-model figures are
estimated from parameter counts and are marked as such. `notes/wan-review.md` section 7 has the Wan timeline; this
note does not repeat it, and corrects it where noted.

ComfyUI paths below are relative to the ComfyUI tree at `v0.47.2`; ComfyShelf paths to this repo.

## The short answer

- **The 53 GB is the engine's own memory**: `RssAnon + RssShmem + VmSwap` (`engine/comfyshelf_live/state.py:53-76`),
  the most seen while the job ran (`app/jobqueue.py:814-816`, `_lost_text` `:695-704`). File pages of mapped models
  are not in it. The kernel cannot take any of it back except by swapping.
- **The job alone was the problem.** Each of the three runs began in a freshly restarted engine, so leftovers from
  earlier jobs cannot explain the 2nd and 3rd stops. 53 GB plus the other engines' 10 GB is more than 62 GB.
- **ComfyUI's release tools work only between jobs.** `/free` is a flag the worker reads after the running prompt
  ends (`main.py:419-438`). "Unload models" also *adds* to RAM: it copies the models from the card into memory.
- **ComfyUI does release unneeded things inside a job, but only when RAM is nearly gone.** Its default cache drops
  entries after a node only when available RAM falls below 10% of the total, at most 10 GB. Here that is 6.2 GB
  (`main.py:345`, `execution.py:832-844`). By then the other engine, or the next big allocation inside a node, has
  already pushed the machine over.
- **On Intel cards, ComfyUI's newer memory machinery is off.** Dynamic VRAM (comfy-aimdo) is turned on only for
  NVIDIA and ROCm ≥ 7.14 (`main.py:285-292`), and aimdo ships no XPU backend. So the XPU engine uses the legacy
  model patcher. It copies weights into anonymous memory where CUDA would keep them file-backed, and its "unload
  from RAM" hooks return 0 (`comfy/model_patcher.py:1311-1320`).
- **What we are missing** is releasing spent models *during* the job: the text encoder after encoding, the
  high-noise model after its pass, the diffusion model before the decode. ComfyUI keeps them in case the next job
  reuses them. That is a choice ComfyShelf can make per job, because it knows what comes next.

## 1. Where the RAM goes (XPU, legacy patcher, default cache)

### 1.1 Loading a file

`comfy/utils.py:192-225`: safetensors are opened with `safe_open`, which maps the file. Those pages are
file-backed, shared between processes and reclaimable. `--disable-mmap` copies instead (`:207-208`). This is the
same on every vendor.

What happens next depends on the patcher:

- **Quantized layers** (scaled fp8, `comfy_quant` int8/convrot, nvfp4) keep the mapped tensor as the parameter
  (`comfy/ops.py:1336-1380`, `weight.to(device=...)` with the factory device, a no-op on CPU). Zero anonymous bytes.
- **Everything else** is copied. Without aimdo, `load_state_dict(assign=False)` copies into parameters allocated at
  init: CLIP `comfy/sd.py:446-460`, VAE `:1188`, diffusion model `:2575` and `comfy/model_base.py:385`. The lazy,
  zero-copy init in `comfy/ops.py:579-640` runs only when `aimdo_enabled`.
- On XPU, nvfp4 and int8 are "emulated" (`comfy/ops.py:1953-1965`, `model_management.py:2183-2199`). The weight
  stays compact and is dequantized per layer at forward (`ops.py:1591-1592`). Unsupported formats do *not* blow
  weights up to 16 bit at load.

### 1.2 The card, and back

- `load_models_gpu` (`comfy/model_management.py:936-1036`) first frees `Σ size × 1.1 + inference memory` on the card
  (`:998`) by unloading other models (`free_memory`, `:890-934`).
- **A model that leaves the card comes back as a fresh anonymous copy.** `model_unload` → `detach` →
  `unpatch_model(offload_device)` → `self.model.to(cpu)` (`comfy/model_patcher.py:1157-1196`, the copy at `:1183`).
  This is true for quantized, file-mapped models too: on the way in, `.to(device)` dropped the mapped tensor
  (`:1110`). On the way out, new memory is allocated.
- **LoRA backups**: a patched weight's original is kept in `self.backup` (`model_patcher.py:934`, `copy=False`, so
  the same tensor) for as long as the model is patched. If the model was first loaded straight onto the card, the
  backup is a `.to(cpu)` copy. `unet_inital_load_device` (`model_management.py:1109-1128`) does that when the
  card has more free memory than RAM. That is exactly when RAM is short.
- **Pinned memory: none on XPU.** `MAX_PINNED_MEMORY` stays -1 unless NVIDIA or AMD (`model_management.py:1662-1700`),
  so `pin_memory` returns False (`:1719`). Copies are synchronous (`:1351`). Pinning is not a factor on this box.

### 1.3 The text encoder

`text_encoder_initial_device` (`model_management.py:1229-1244`) sizes the encoder at fp16 (`comfy/sd.py:264`). A 32B
encoder counts as 64 GB and is created on the CPU, mapped. A 12B one (24 GB at fp16) may be created on the card. Either
way it goes to the card to encode. When the diffusion model loads, it is evicted and becomes **anonymous RAM of its
full size**, kept for the rest of the job and after it. The `CLIPLoader` output in the cache holds it.

### 1.4 The node-output cache

Default is the RAM-pressure cache (`cli_args.py:139`, `main.py:340-360`, `comfy_execution/caching.py:523-620`).

- Every node's outputs stay in it, models included. During a job, an entry of the *current* prompt is dropped only
  when available RAM is below the active headroom: `min(10 GB, max(2 GB, 10% of RAM))`, which is 6.2 GB here
  (`main.py:345`, `execution.py:834-844`). Large intermediates (≥ 512 MB) go first, models last
  (`caching.py:551-620`: a current model scores 0.05).
- Entries of *earlier* prompts are dropped after the **first node** of the next prompt completes (inactive
  headroom = total RAM, `main.py:346`, `execution.py:833`). Old and new weights can overlap for one load.
- Dropping an entry the rest of the job still needs is safe. The execution list holds its own reference per pending
  consumer (`comfy_execution/graph.py:237-262`, released in `complete_node_execution` `:372-377`). So only what no
  pending node needs is freed.
- The checks run **between nodes only**. Nothing protects a single node that allocates tens of GB (a model unload to
  RAM, a decode).
- `virtual_memory_available()` is machine-wide here, since the engine containers have no memory limit
  (`comfy/system_memory.py:116-127`, `docker-compose.yml`). It does see the other engine's use.

### 1.5 Frames

Decoded video is float32 on the CPU (`model_management.py:1264-1274`). 121 frames at 1280×704 is 1.3 GB, and
`CreateVideo`/`SaveVideo` add a copy or two. That is 1 to 4 GB for ordinary lengths. Extend and the SVI parts are
the exceptions (see `wan-review.md`, section 1).

### 1.6 ComfyShelf's own decode patch adds the largest term

`engine/comfyshelf_live/video_decode.py:20-24` calls `free_memory(total, device, keep_loaded=[VAE])` before every
video decode. That unloads the diffusion model, and anything else on the card, **to RAM** through the `.to(cpu)` above.
For LTX 2.5 that is about 23 GB of new anonymous memory (estimated: 22B parameters, int8). It lands right before the
step that also allocates the decoded frames. The patch fixed a real card problem (the decode crawling for minutes),
but it turns card memory into RAM at the worst moment. `comfyshelf_inspect` does the same with
`unload_all_models()` (`engine/comfyshelf_inspect/__init__.py:116`).

### 1.7 What this adds up to (estimates, own memory at peak)

| Term | LTX 2.5 i2v | MiniMax H3 i2v | Wan 2.2 i2v (base scaled fp8) |
| --- | --- | --- | --- |
| Idle process (torch, Level Zero) | ~3 | ~3 | ~3 |
| Text encoder, back from the card | ~13 (Gemma 12B int8) | ~20 (Qwen3-VL 32B NVFP4) | 6.7 (umT5) |
| Diffusion model, moved off by the decode patch | ~23 | the model's file size (not known here) | small: LoRA backups restore the mapped originals |
| Non-quantized files copied (VAEs, upscaler, audio VAE fp32) | 2-4 | 1-3 | <1 |
| Frames and latents | 1-4 | 1-3 | 0.5-2 |
| **Total** | **~42-47** | **~25 + the model** | **~12** |

LTX and H3 land in the 45-55 GB range. Base Wan does not. Wan reaches it only with plain-fp8 or fp16 files
(`wan-review.md`, section 3), or with LoRA backups copied because the model loaded straight to the card.
`app/ram.py` counts text encoders as the engine's own, but it counts a quantized diffusion model as file-backed. On
LTX and H3 the decode patch makes that model anonymous, so the estimate before the first run is short by its size.

## 2. What ComfyUI offers, and what each one frees

| Tool | Card | RAM | When |
| --- | --- | --- | --- |
| `POST /free {"unload_models": true}` (`server.py:1294-1303`) | Freed | **Grows**: every model on the card is copied to RAM (`unload_all_models`, `model_management.py:2252-2254`) | After the running prompt ends. On an idle engine, at once: `set_flag` wakes the worker (`execution.py:1482-1485`) |
| `POST /free {"free_memory": true}` | Freed | Freed: `e.reset()` drops every cached output, then `gc.collect()` (`main.py:419-438`). It **always unloads first** (`flags.get("unload_models", free_memory)`, `:422`), so models pass through RAM on the way out | Same |
| ComfyUI-Manager "Unload Models" / "Free model and node cache" | `/free` with `{"unload_models": true}` / `{…, "free_memory": true}` (`js/common.js` `free_models`, `js/comfyui-manager.js:1594-1607`) | As the two rows above | Same |
| `unload_all_models`, `free_memory` (Python) | Freed | Grows (copies to RAM) | Any time, in-process |
| `soft_empty_cache` (`model_management.py:2234-2250`) | Returns the allocator's cached blocks | Nothing | Any time |
| `--cache-none` | Models die after each job | Each output freed once its last consumer ran: the leanest peak | Process-wide; every job reloads everything and re-encodes its text |
| `--cache-ram A [I]` | — | Raises the in-job release threshold from 6.2 GB to A | Process-wide; between nodes |
| `--cache-classic` | — | Keeps the whole last prompt. Old entries go at the next prompt's start (`caching.py:176-198`, `execution.py:778`), current ones never | Worse peak inside a job |
| `--cache-lru N` | — | Keeps N results; no pressure release | Worse peak |
| `--disable-smart-memory` | Unloads everything after each prompt (`execution.py:868-869`) | **Grows**: everything goes to RAM | Wrong tool here |
| `--reserve-vram`, `--vram-headroom` | Keeps card memory free | Nothing | — |
| `--disable-pinned-memory`, `--fast-disk` | Pins and disk-backed offload | Only with dynamic VRAM (CUDA, ROCm) | No effect on XPU |
| `--enable-dynamic-vram` | — | Would assign mapped weights and drop RAM under pressure | Not on XPU: aimdo 0.6.0 ships `aimdo.so` and `aimdo_rocm.so` only, so init falls back (`main.py:294-326`) |

Mid-job release is possible only from inside the process. The tools that do it are the RAM-pressure cache's per-node
check, or a plugin that runs on the worker thread. `/free` cannot act mid-job.

## 3. What ComfyShelf does today

- **Engine start** (`engine/start.sh:10-23`, `46-48`; `shelf:556` gives Intel no hardware options): on a GPU, ComfyUI's
  default RAM-pressure cache with its default headroom. On the CPU, `--cache-classic`. `ENGINE_CACHE` offers
  `auto|classic|ram|none|lru:N` but no way to set the headroom, except `--cache-ram` in `COMFY_ARGS`. No memory
  limit on the engine containers.
- **`/free` callers**: `app/speed.py:144-146, 167-172` (every card's engine, before a job runs on every card) and
  `app/routes/manager.py:334-341` (root's Free memory). Both send `unload_models` and `free_memory`. On a full
  machine, that **copies each card's models into RAM before dropping them**: up to ~30 GB per card for a moment.
  Speed mode is off by default.
- **Engine plugins**: `video_decode.py` (section 1.6). `tidy_after_a_stopped_job` (`comfyshelf_live/__init__.py:38-50`)
  runs `gc` and `soft_empty_cache` after a failed job; card memory only. `comfyshelf_inspect` unloads everything
  for its vision model.
- **Accounting**: `state.py` reports `own` (anonymous, shared, swapped) apart from `file`, which is right. `ram.py`
  estimates own memory before a first run (section 1.7 has its gap). `dispatch.fits_now` (`app/dispatch.py:96-104`)
  holds a job back while others run if `need − held > free − margin`. It always lets a job run when no other
  engine is busy, even one larger than the machine.

## 4. Options, with what each saves here

Savings are for one heavy job: LTX 2.5 or H3, about 45-53 GB of own memory. Reload costs assume the file is in the
page cache (a few GB/s) or on NVMe (3-7 GB/s), plus the copy to the card (PCIe x16, seconds for 20 GB).

### A. Release spent models during the job (the per-node headroom)

ComfyUI already has the mechanism. Only its threshold is too low for two engines on one machine. There are two
ways to use it.

- **Process-wide.** `start.sh` passes `--cache-ram A` to GPU engines, with A about 35-40% of RAM (22-25 GB here),
  and `ENGINE_CACHE=ram:A` lets the user set it. After every node, while available RAM is below A, ComfyUI drops
  every entry no pending node needs. That covers the text encoder after encoding, the high-noise model after its
  pass, the diffusion model before the decode, and the upscaler after the upscale. All of them are freed from the
  card and from RAM.
- **Per job.** A small plugin wraps `PromptExecutor.execute_async`; ComfyShelf already wraps it in
  `comfyshelf_live/__init__.py:53-62`. It sets `self.cache_args["ram"]` for that job from a hint in `extra_data`,
  then restores it. The value is read at `execution.py:765`. ComfyShelf sends "release as you go" for video jobs,
  or when the next waiting job uses other models, and nothing for image jobs.

| | |
| --- | --- |
| Saves | Text encoder 13-20 GB and the decode-patch copy ~23 GB: the peak goes from ~45-53 GB to ~15-25 GB. With the diffusion model already gone before the decode, the patch has nothing to copy. On Wan, H goes before L loads |
| Cost | Evicted models load again on the next job that uses them: ~5-20 s on a video job of several minutes. Image jobs are not affected while RAM is plentiful (process-wide) or at all (per job) |
| Risk | Low: it is ComfyUI's own code path. One caveat: `start.sh:10-13` records that on the CPU this cache once dropped a model a job was still using and loaded it again beside the old copy. That can happen when a consumer is linked late (lazy inputs, expanded subgraphs) and finds its input evicted. Run the template suite with A set before turning it on |
| Rules | No request waits; the hint travels with the job. CPU installs keep `--cache-classic` (the auto branch) |

### B. Fix the decode patch so it does not fill RAM

With A in place, the diffusion model is usually gone before the decode. Where it is not, the patch should not copy a
20 GB model into RAM that cannot hold it. Before freeing, it should compare the loaded models' size with
`virtual_memory_available()` minus a margin. If RAM cannot take them, it frees only as much of the card as a
multiple of ComfyUI's own decode estimate (2-3×). The same applies to `LTXVLatentUpsampler`, whose estimate is
`elements × 3000 bytes` (`comfy_extras/nodes_lt_upsampler.py:47-48`). That is the likely cause of the 9-minute
upscale on a card the 22B model still filled.

| | |
| --- | --- |
| Saves | Up to the diffusion model's size (~23 GB on LTX 2.5) whenever A has not already freed it |
| Cost | None in RAM. A decode on a full card may be slower in the rare case where RAM and the card are both short |
| Risk | Low: a plugin ComfyShelf already owns |

### C. Drop the previous job's unused entries at job start

Wrap `RAMPressureCache.set_prompt` (`caching.py:531-534`). After it marks the new prompt's keys, call
`self.ram_release(float("inf"))`, which with `free_active=False` drops only earlier prompts' entries. Then call
`gc.collect()` and `soft_empty_cache()` if anything went. This removes the old-plus-new overlap that lasts until the
first node completes (section 1.4), the way `--cache-classic` already does.

| | |
| --- | --- |
| Saves | The previous job's models when the new job uses others: 0 to ~40 GB at the moment of the first load. It did not cause this job's failure, which came from a fresh engine |
| Cost | Nothing a job would have reused: entries with the same inputs are kept |
| Risk | Very low. It is better than `/free` before a job, which races with `/prompt`: a prompt already queued runs before the flags are read (`main.py:372-419`) |

### D. Keep the "kept in RAM" copy file-backed (a mapped offload)

This is what aimdo does on NVIDIA. When a legacy-patched model goes to the card, a plugin keeps a reference to each
weight's mapped source tensor. When the model leaves the card, it puts those tensors back instead of
`self.model.to(cpu)` (`model_patcher.py:1183`). The kept models then cost reclaimable page cache, shared by both
engines, instead of anonymous memory.

| | |
| --- | --- |
| Saves | Every quantized model that leaves the card (13-23 GB each on LTX and H3). Models stay for reuse at no anonymous cost, which also makes A cheaper |
| Cost | Pages the kernel reclaimed are read from disk again (seconds) |
| Risk | Medium to high. It patches patcher internals (QuantizedTensor wrappers, `set_attr_param`, LoRA backups, partial loads) and needs a careful prototype on the box. It is no help for non-quantized files, whose RAM copy has a different dtype or layout |

### E. Put the text encoder on the other card

ComfyUI 0.47.2 has native, vendor-neutral placement nodes: Select Model Device, Select CLIP Device and Select VAE
Device (`comfy_extras/nodes_multigpu.py:160-343`). Their devices come from `get_all_torch_devices`, which lists
XPU cards (`model_management.py:196-225`). ComfyUI-MultiGPU's `device_utils.py` also lists `xpu:N`. Neither is
known to work on Arc.

ComfyShelf's card engines each see one card, so this works only on `engine-all` (Phase 4, `notes/multi-gpu.md`).
The other card's engine must be idle and freed first, as `speed.take` already does.

| | |
| --- | --- |
| Saves | The encoder never comes back to RAM (13-20 GB) and card 1 is left whole to the diffusion model, so no partial loads |
| Cost | The second card does nothing else during the job. Throughput for everything else halves while it runs |
| Risk | Medium to high: untested on Intel, two cards in one process, ComfyShelf scheduling. Worth a test after A and B |

### F. Swap as a safety net

The encoder's copy after encoding is cold. With enough swap (for example a 32 GB swap file on NVMe), the kernel pages
it out instead of killing the engine. This is outside the app. `./shelf hardware` could report a small swap and say
how to add one. The size of today's swap is not known here; `wan-review.md` assumed 8 GB.

| | |
| --- | --- |
| Saves | Turns kills into slowdowns for cold memory |
| Cost | Thrashing if hot memory (frames during a decode) is swapped |
| Risk | Low. It hides problems rather than fixing them, so it comes after A to C |

### G. `/free` between jobs (what the user asked about)

Not recommended as the mechanism. It acts only after the job, and it races with the next `/prompt`. On a full
machine it can itself trigger the kill, because it unloads to RAM before dropping. C does the useful part race-free.
ComfyShelf's two existing callers would be safer through an engine route on the worker side that drops the cache
first and unloads what remains. That is a minor issue while speed mode is off.

### H. Not useful here

- `--cache-none` for every job: the leanest peak, but every image job reloads its models. A's per-job form gives
  the same peak only to the jobs that need it.
- `--disable-smart-memory`: frees the card by filling RAM.
- `--reserve-vram`: card memory only.
- `--enable-dynamic-vram`: no XPU backend.
- A per-engine memory limit: ComfyUI would measure against it (`system_memory.py:116-127`), but the kernel already
  kills the largest process, the engine.

### Accounting, alongside

- `ram.py` should count a quantized diffusion model as the engine's own on video jobs while the decode patch moves it
  off the card. With A or B, the job's measured figure replaces the estimate anyway.
- A per-node RAM record would settle the attribution. `state.py` already wraps `send_sync`: on each `executing`
  event, it could keep the most `RssAnon` seen per node and report it with the job. That shows which node reached
  53 GB, and confirms or refutes the table in section 1.7. It costs one `/proc` read per node.

## 5. Ranked

1. **A, per-job "release as you go"** (or the process-wide `--cache-ram` as a first step). Largest saving (~20-35 GB
   per heavy job), ComfyUI's own code, no request waits. Test the template suite for late-linked inputs first.
2. **B, decode and upscale patch checks RAM before offloading.** Removes ComfyShelf's own biggest RAM term (~23 GB
   on LTX 2.5) where A has not. Small change in a plugin ComfyShelf owns.
3. **Per-node RAM record** (accounting). Cheap. Tells which of the above matters for which template, instead of
   estimates.
4. **C, drop the previous job's unused entries at prompt start.** Very low risk. Helps model switches beside a busy
   neighbour.
5. **F, swap.** A safety net outside the app; `./shelf` can report it.
6. **D, mapped offload.** High reward, real risk. A prototype after 1 to 3, measured on the box.
7. **E, text encoder on the second card.** Only through `engine-all`; untested on Intel; costs a card.
8. **G, `/free` between jobs.** Not as the mechanism. Make the existing callers drop the cache before unloading.

Not to do: `--disable-smart-memory`, `--cache-none` for every job, `--enable-dynamic-vram` on XPU.
