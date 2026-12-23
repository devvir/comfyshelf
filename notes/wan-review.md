# Wan 2.2 failures: independent review (2026-12-23)

ComfyUI checkout: `v0.47.2` (`git describe`, `comfyui_version.py`), same as the owner's. No torch/GPU here: everything about ComfyUI's torch paths is **read**, not run. **Executed**: template rebuild and API-graph diff, tile arithmetic, ComfyUI's real video code (`video_types.py`) under a torch stub with PyAV 19.1.0 (engine lock pins 19.0.2). Scripts in `/tmp/review-wan/` (`flat.py`, `api.py`, `vt/harness.py`, `vt/t1..t4.py`).

Headline, before the six points:
- **None of the template changes can make a base-model i2v job fail.** The only difference in `wan22_image_to_video` is `temporal_size 64 -> 4096`, which costs about +0.1 GB of card memory and nothing in RAM.
- **The memory difference is the model files, not the templates.** ComfyUI keeps a *scaled* fp8 model in RAM as file-backed mmap pages (shared by both engines, reclaimable). A *plain* fp8 model is copied into anonymous memory: 13.6 GB per model, per engine, and it stays there while the model is on the card because the LoRA backup holds it. Two Remix experts = 27 GB anonymous per engine; as fp16 = 54 GB. That is the 26 to 48 GB.
- **"Invalid argument: '<none>' returned 22" is reproduced** and is unrelated to memory: Extend's save step, on a video that was already extended several times.

## 1. Each change: RAM, card memory, time, can it fail

**`70294ca` temporal_size 64 -> 4096** (`tools/template_specs/_parts.py:294`). Read: `nodes.py:362-383`, `comfy/sd.py:1486-1516`, `1302-1304`, `comfy/utils.py:1180-1293`, `comfy/ldm/wan/vae.py:363-398, 491-511`.
- `temporal_size//4` gives `tile_t` 16 (old) or 1024 (new); `overlap_t` is 2 in both. 21 latent frames: old = 2 time tiles (16 and 7), new = 1.
- Executed tile plan (480x832): old 4 tiles, new 2; 720x1280: old 12, new 6. New decodes ~9% fewer latent voxels, so it is slightly **faster**.
- Card: the Wan VAE decodes at most 2 latent frames per decoder call whatever the tile length (`vae.py:491-511`, `run_up` splits further at `:383-394`). Only the list of finished chunks grows with length: largest tile's pixels 86 MB -> 114 MB (bf16), about 0.5 GB transient with the `torch.cat` and the float32 cast. The reservation is identical: `memory_used_decode` = 7000*64*64*64*dtype = 3.4 GB bf16 / 6.8 GB fp32 for both (`sd.py:892`, `_tile_bounded_shape` `:1463`).
- RAM: output lives on CPU (`sd.py:1180`, `model_management.py:1264`) as float32: 370 MB (480p) / 854 MB (720p), plus `out_div` 123 / 285 MB. Same for both settings.
- Cannot exhaust a 32 GB card or 64 GB RAM at 81 frames. Would need thousands of frames in one latent.
- The author's stated reason is consistent with the code: an old second tile starts at latent 14 with a cold cache and its frames are placed at `14*4=56` (`upscale_index_formula`, `sd.py:880`), a seam near 3.5 s. Not verified on hardware.

**`af344b7` `app/fp8.py`** (called at `app/jobqueue.py:831`). Only touches `UNETLoader` nodes left at `default` whose file is >90% `F8_E4M3` with no `scaled_fp8`/`scale_weight`/`scale_input` key (`fp8.py:22-44`). Base scaled files are untouched (inferred from the published old-layout files; check on the box, section 6).
- Without it (read `model_management.py:1151-1161`, `2109-2134`): XPU has no fp8 compute; `params*2` (27.2e9) is below `0.88*card - 1.2 GB`, so the weights are widened to 16 bit: 27 GB per model. Matches what he saw.
- With it: `unet_dtype = fp8`, ops = `manual_cast` (`comfy/ops.py:2007-2010`). Weights sit on the card as fp8 (13.6 GB); each layer is cast to fp16/bf16 on the card per forward (`ops.py:482-487`), a transient of at most ~0.3 GB.
- **Copies in RAM**: non-quantized layers load with `load_state_dict(assign=False)` (`comfy/sd.py:2573`, `comfy/model_base.py:385`; `assign` is true only for the dynamic patcher, which is NVIDIA/AMD only, `main.py:281-288`). That copies the mmap'd file into anonymous tensors: **13.6 GB anonymous per model**. With a LoRA, `patch_weight_to_device` keeps the original CPU tensor as backup (`comfy/model_patcher.py:933-934`, `copy=False`, so it is the same tensor, not a second copy) for as long as the model is patched on the card. So the 13.6 GB never leaves RAM.
- LoRA math per key on the card: fp16 temp + stochastic rounding back to fp8 (`model_patcher.py:936-948`, `comfy/float.py:64-80`). Small, per layer.
- "At least twice as slow": not explained by anything I can prove from source. Candidates, all inferred: partial ("lowvram") load with LoRA recomputed every step (`model_patcher.py:1042-1061`, `LowVramPatch` `:204-206`); models reloaded each job after the RAM-pressure cache evicted them (`execution.py:832-844`); swapping of the anonymous copies.

**`72015ba` ColorTransfer `target_frame`** (`comfy_extras/nodes_post_processing.py:807-829, 898-908`). One transform computed once instead of an `eigh` per frame: less work. One frame on the card at a time. RAM: one extra float32 copy of the part (370 MB at 480p), as before. Cannot fail a job that the `per_frame` version ran. Not in `wan22_image_to_video` at all.

**`82ec11f`, `42b82df`** (12-20): Extend joins by stream copy (`ConcatenateVideo`). No memory effect; it is where errno 22 comes from (section 4). Extend also decodes the **whole source video** to float32 only to take its last frame (`GetVideoComponents`, `video_types.py:192-231`): 4.8 MB per frame at 480p, 11 MB at 720p. A 60 s 720p source is 10.6 GB of RAM. Present since 12-19.

**`7694b1a` SVI** (`tools/template_specs/_svi.py`, `engine/comfyshelf_video/__init__.py`): separate templates, no effect on the others. `ShelfJoinVideo` (`:72-80`) and `ImageBatch` in `_parts.py:172` re-concatenate the growing video per part, and every intermediate stays in the output cache during the job: about n²/2 part-sizes. 10 parts at 480p is ~20 GB of frames, 24 parts ~110 GB, unless the RAM-pressure cache evicts them.

**Queue changes** (`app/dispatch.py:74-84`, `app/jobqueue.py:565-603, 780-784`): rule 3 holds a job back while another engine works when the learned RAM figure exceeds free + own. The figure is `/proc/self/statm` resident (`engine/comfyshelf_live/state.py:53-60`), which **includes file-backed mmap pages**. For base scaled models that counts ~28 GB of shared, reclaimable page cache as if it were the engine's own. So two base Wan jobs that ran together before can now be kept apart, on a wrong number. No failure, but starvation. (The other reviewer has the ordering.)

**Not on the coordinator's list: side engines** (`a1e598a`..`fe078fd`, 12-20 19:21 to 22:50). `comfy.side.per_card` defaults to `auto` (`app/prefs.py:185`). While Counts jobs wait, up to `cpu_count-2` extra ComfyUI processes start per card, sized from `MemAvailable` and the card's free memory at that moment (`app/side.py:118-150`), guessed at 3 GB RAM and 2 GB card each. ComfyUI's XPU free-memory figure is `total - this process's reserved` (`model_management.py:1925-1931`): the card's own engine does not see what side engines hold.

## 2. Template diffs, 12-20 (`e36a900`) vs HEAD

Executed: rebuilt all 27 Wan/two-model specs in memory with `tools.templates.build`; every one equals the committed JSON. Converted base and HEAD templates to API graphs with each tree's own `app/canvas.to_api`; the differences below are the complete list.

| Template | Difference |
|---|---|
| `wan22_image_to_video`, `_varied`, `wan22_first_last_frame` | `VAEDecodeTiled.temporal_size` 64 -> 4096. Nothing else. |
| `wan22_extend_video` | Same, plus: node `ImageFromBatch "First frame"` (index 0) removed; `ColorTransfer` `source_stats` `per_frame` -> `target_frame`, new `source_stats.target_index=0`, `image_ref` first frame -> last frame, title changed; node ids renumbered; description text; new `tips` (two still say "first frame", stale). |
| `wan22_longer_video`, `wan22_story_3_parts` (and `_10_parts`) | `temporal_size` on each part; `ColorTransfer` as above; parts 2+ take `image_ref` from the previous part's last frame instead of the first picture; titles. |

Unchanged: models, LoRAs, shift 5, 4 steps, euler/simple, CFG 1, `megapixels` 0.38, `length` 81, `tile_size` 512, `overlap` 64, `temporal_overlap` 8, `CreateVideo`, `SaveVideo`.

## 3. The 26 to 48 GB of anonymous memory

Read: `comfy/utils.py:203-209` (safetensors mmap), `comfy/ops.py:1336-1470` (`_load_quantized_module`: the quantized weight is `weight.to(device, storage dtype)`, a no-op that keeps the mmap tensor), `model_base.py:385`, `model_patcher.py:933-934, 1157-1183`.

Per engine, one i2v job:

| Term | Base (scaled fp8) | Remix as fp8 (`fp8.py`) | Remix as fp16 (before `fp8.py`) |
|---|---|---|---|
| High-noise weights in RAM | ~14 GB **file-backed** | 13.6 GB anon | 27 GB anon |
| Low-noise weights in RAM | ~14 GB **file-backed** | 13.6 GB anon | 27 GB anon |
| umT5 after it leaves the card | 6.7 GB anon (copied back, no backup) | same | same |
| VAE, biases, norms | <1 GB anon | same | same |
| Frames (decode out, masks) | 0.5 to 2 GB | same | same |
| Python, torch, Level Zero runtime | ~3 GB (inferred) | same | same |
| **Anonymous total** | **~11 GB** | **~38 GB** | **~65 GB** |

- 26 to 28 GB = two Remix experts as fp8. Up to 48 GB = fp16 loads killed part-way, or fp8 plus T5 plus frames. The observed range falls out of the table.
- Two engines on Remix: ~76 GB anonymous against 64 + 8 GB. Two engines on base: ~22 GB anonymous plus ~35 GB of shared page cache. That is why "two at a time, dozens of times" worked and why he does not need 70 GB.
- Both experts are in RAM at once because only one fits on the card with its working memory: sampling 480x832x81 asks for 11.8 GB (`sampler_helpers.py:177`, `model_base.py:449-450`, factor 5120/2222 `supported_models.py:1386`), so loading the second expert asks `14*1.1 + 12.2 = 28 GB` free and evicts the first (`model_management.py:994-998`).
- Minimum possible: one expert's weights on the card, none in RAM, ~5 GB anonymous. ComfyUI's legacy patcher cannot do it with a LoRA (the backup).
- What ComfyShelf adds over a plain ComfyUI workflow: **nothing in the base template** (it is the stock two-expert, two-LoRA graph). The excess comes from (a) plain-fp8 files, (b) a second engine process holding its own anonymous copies, (c) side engines, (d) in Extend, the whole source video in RAM.

## 4. "Invalid argument: '<none>' returned 22"

Executed, reproduced with the exact text and class (`av.error.ArgumentError`):
```
at video_types.py:1101 encode_video_frame < :1298 _save_transcoded < :1771 VideoFromList.save_to
```
- `'<none>'` is PyAV's name for a container opened on a `BytesIO`. `ConcatenateVideo` builds `VideoFromList`, which encodes the tensor part into a `BytesIO` MKV (`video_types.py:1568-1571`). `SaveVideo` then calls `save_to` (`nodes_video.py:199`). If the chunks' signatures differ (codec, **extradata**, size, depth, colour, audio; `:1722-1755`) every chunk is re-encoded into a scratch `BytesIO` (`:1769-1789`) with `preserve_source_timestamps=False`. Muxing there fails with EINVAL (the muxer rejects a non-increasing DTS; I confirmed that separately with a bare PyAV mux).
- **Failing node: `SaveVideo` of an Extend job** (only templates with `ConcatenateVideo`).
- Trigger found (`vt/t4.py`, 52 ComfyUI-made sources, up to 6 extensions each): 30 fps fails at the 3rd extension, 12 fps at the 4th; 16, 24, 25, 32, 50, 60, 23.976, 29.97 fps survived 6. Cause: every stream-copy join shifts the file's average rate (30 -> `1981440/66043`; 16 -> `329728/20609` after one extension). The template feeds that rate back into `CreateVideo`, which rounds it to 3 decimals (`:1464`), so the new part's H.264 header stops matching and the re-encode path runs.
- Did **not** produce errno 22: odd sizes (different error, `avcodec_open2`), zero frames, audio layouts mono/stereo/5.1/2.1 at 8 to 48 kHz.
- Separate real bug found: Extend on any video **not** made by ComfyUI (ffmpeg, phone, HEVC, VP9, yuv444, VFR, untagged colour) fails with `ValueError: Video chunk 1 could not be encoded compatibly` (`:1800`). 14 of 14 such sources.
- Present since `82ec11f` (12-20). Caveat: PyAV 19.1.0 here, 19.0.2 in the engine; which extension number fails may differ.

## 5. Ranking

1. **Plain-fp8 Remix experts held as anonymous RAM by each engine (27 to 38 GB), two engines at once.** For: source (section 3), the numbers match the OOM reports, dates match (12-21). Against: I do not know that today's failing jobs name Remix files. If they name the base files, see 2 and 3.
2. **Side engines on `auto`** taking RAM and card memory the card's engine cannot see. For: default on since 12-20 evening; 70K Inspect images ran through the failure window; explains `UR_RESULT_ERROR_OUT_OF_DEVICE_MEMORY` (2 jobs), which cause 1 does not; the kernel kills the largest process, the Wan engine. Against: no proof they were running.
3. **A neighbour engine on Remix starving a base-model job** (same mechanism as 1, different victim), with the 3-strikes rule (`jobqueue.py:742-748`) turning any kill into "The engine stopped 3 times".
4. **Extend save bug** (section 4): certain for the 5 errno-22 jobs, independent of memory.
5. **RSS miscounted as RAM need** (`state.py:53-60`): starvation and wrong "cannot run two", not failures.
6. `temporal_size=4096`: ruled out by arithmetic. 7. ColorTransfer change: ruled out. 8. SVI: only if those templates were queued.

**Smallest change back to the 12-20 templates** (not a fix for 1 to 5):
- `tools/template_specs/_parts.py:294`: `temporal_size=64` (keep `tile_size=512, overlap=64, temporal_overlap=8`), then `python -m tools.templates`.
- Extend and parts only: `ColorTransfer(method="mkl_lab", source_stats="per_frame", strength=1.0)` without `source_stats.target_index`, `image_ref` = the video's first frame (`ImageFromBatch batch_index=0, length=1`) / the first picture.
- Do **not** revert `fp8.py`: without it Remix loads at 27 GB per model.
I do not recommend the revert; it changes nothing that fails.

**Improvements, separately**: count `RssAnon` instead of resident; treat a plain-fp8 or fp16 diffusion file as "anonymous, per engine" when deciding what runs side by side; side engines `Off` or sized against the card engine's known peak while a video job waits; Extend takes the last frame without decoding the whole video, and passes the first chunk's exact rate (or 16) to `CreateVideo`.

## 6. What decides it

1. On the box: `sudo dmesg -T | grep -B2 -A45 'invoked oom-killer' | tail -150`. The task table lists every process at the kill: how many side engines existed and their RSS, and the killed engine's `anon-rss` / `file-rss` / `shmem-rss`. Mostly anon near 27 or 38 GB = cause 1. Many `python` rows = cause 2.
2. From Failed jobs, for three of today's failures: the message, the failing node, the traceback's last 5 lines, and the two `unet_name` values of the job. Remix names = cause 1; base names + "engine stopped" = cause 2 or 3; `SaveVideo` + `_save_transcoded` = cause 4.
Optional, while two Wan jobs run: `for p in $(pgrep -f 'main.py --listen'); do grep -E 'RssAnon|RssFile' /proc/$p/status; done`.

## 7. How models move through RAM and the card (for an estimator)

Applies to this machine's path: legacy `ModelPatcher`, `NORMAL_VRAM`, XPU. NVIDIA/AMD use the dynamic patcher (`main.py:281-322`) and behave differently; the estimator must branch on that.

### (a) Life of a model file
1. **Read**: `safetensors.safe_open` returns tensors over an mmap of the file (`utils.py:203-209`; `--disable-mmap` copies instead). File-backed, counted in `RssFile`, shared between processes, reclaimable.
2. **Into the model**, two cases:
   - *Quantized/scaled* (file has `scaled_fp8`/`comfy_quant`; `utils.py:1474-1522`, `ops.py:1984-1988`): the parameter **is** the mmap tensor (`ops.py:1336-1470`). 0 anonymous bytes for the big weights.
   - *Everything else* (plain fp8, fp16, bf16, fp32, checkpoints): `load_state_dict(assign=False)` copies into anonymous memory at the load dtype (`sd.py:2573`, `model_base.py:385`). Load dtype: `unet_dtype` (`model_management.py:1133-1183`); VAE `sd.py:1176-1178`; text encoders fp16 unless quantized (`:1246-1261`).
3. **To the card**: `load_models_gpu` (`model_management.py:936-1038`) first frees `Σ model*1.1 + max(0.8 GB + 0.4 GB, job memory + 0.4 GB)` (`:994-998`) by unloading other models, least-loaded and least-referenced first (`:899-917`). Then it loads fully if `free - minimum_required` covers the model, else partially (`:1019-1027`, `model_patcher.py:1009-1100`). XPU specifics: free = `total - own reserved + own cached` (`:1925-1931`), no pinned memory (`:1688-1695`), no async offload stream.
4. **Does the RAM copy stay?** A module with no LoRA: `.to(device)` drops the CPU tensor (`model_patcher.py:1101-1102`). A LoRA-patched weight: the original stays in `self.backup` (`:933-934`) until unpatch. Same tensor, no doubling.
5. **Leaving the card**: `model_unload` -> `unpatch_model` restores backups (free) and `.to(cpu)` the rest (`:1173-1187`), which creates **new anonymous** tensors, even for a file that was mmap'd on the way in. Partial unload: `:1198-1281`.
6. **Release**: `current_loaded_models` holds weak references (`model_management.py:778`); the node-output cache holds the strong ones. Default cache is RAM-pressure (`cli_args.py:139`, `main.py:342-346`, `caching.py:523-618`): after every node, entries **not used by the running prompt** are evicted while available RAM is below `min(128 GB, total RAM)`, i.e. always on this box (`execution.py:832-833`); below 10% of RAM (6.4 GB) large intermediates and then entries of the running prompt go too (`:834-844`). `--cache-classic` keeps the last prompt's outputs regardless; `--cache-lru N` keeps N; `--cache-none` keeps nothing. `/free` -> `unload_all_models` (`model_management.py:2252-2254`) empties the card into RAM; RAM is freed only when the cache entry dies.

### (b) Timelines (480x832, 81 frames, 32 GB card; H = high, L = low)

Wan 2.2 i2v, base scaled files. Card / anonymous RAM / file-backed RAM:

| Step | Card | Anon RAM | File RAM |
|---|---|---|---|
| Engine idle | 0 | ~3 | 0 |
| CLIPLoader + encode (T5 to card) | 6.7 | 3 | 6.7 |
| VAE encode of first frame | 7 + ~1 | 3.3 | 7 |
| Load H + LoRA: wants 28 free, T5 leaves | 14.3 | 10 (T5 back as anon) | 21 (H backup) |
| Sample H, 2 steps | 14.3 + 6 to 12 | 10 | 21 |
| Load L: H leaves (restored from backup) | 14.3 | 10 | 35 |
| Sample L | 14.3 + 6 to 12 | 10 | 35 |
| VAEDecodeTiled (reserves 3.4 to 6.8) | 14.3 + 0.25 + ~4 | 11 | 35 |
| CreateVideo / SaveVideo (encode from tensors) | same | 11 to 12 | 35 |

Peaks: card ~26 GB; anonymous ~12 GB; file-backed 35 GB, shared with the other engine.
Remix as fp8: same card figures; "File RAM" for H and L becomes anonymous: peak anonymous ~38 GB. As fp16: card 27 GB per expert (partial loads at 480p), anonymous ~65 GB.
Never together on the card: H and L (each needs 14.3 + ~6 minimum), nor T5 with an expert plus working memory. Always together in RAM: H and L, from the moment L is loaded to the end, and after.
No CLIP vision in this graph (`WanImageToVideo` has no `clip_vision_output` wired).
Sampling memory: `2*T*h*w*dtype*0.01*2.304 MB` requested (11.8 GB), half as minimum (5.9 GB); 720x1280: 27.9 / 13.9 GB, so 720p forces a partial load of the expert on a 32 GB card.

SDXL checkpoint, 1024x1024, 6.9 GB fp16 file (inferred from the same paths; I did not trace `load_checkpoint_guess_config` line by line): UNet 5.1 GB + CLIP 1.6 GB + VAE 0.3 GB copied to anonymous RAM (~7 GB), then moved to the card and dropped from RAM. Everything fits on the card together (7 GB weights + ~1.2 GB sampling + ~4.6 GB VAE decode reservation). With a LoRA, the patched UNet/CLIP originals stay in RAM (~5 to 6.5 GB anonymous). Peaks: card ~12 GB, anonymous ~10 GB during load, ~4 GB (no LoRA) or ~10 GB (LoRA) after.

### (c) After the job, engine idle
- Card: the last-used models stay (L and the VAE here). Nothing is unloaded at the end of a prompt.
- RAM: every model object of the last prompt stays in the output cache: H (in RAM), L's backup, T5, conditioning, the latents and the decoded frames (0.4 to 2 GB). File-backed pages may be reclaimed by the kernel at any time; anonymous ones cannot (only swapped).
- Next job, same models and same loader inputs: loaders are cache hits; no disk read; only the samplers and after re-run. Same prompt text: T5 is not needed at all.
- Next job, different models: the old entries are evicted **after the first node of the new prompt completes** (`execution.py:832-833`), and a loader can be that first node. So old and new weights can overlap in RAM for one load: budget `old anonymous + new first model`. The old model on the card is evicted on demand by `free_memory`, back to RAM first (anonymous for unpatched parts), then freed when its cache entry dies.

### (d) Smallest estimator over an API graph

Known without running: each model file's size, tensor dtypes and whether it is quantized (safetensors header, as `fp8.py` already reads); loader class and `weight_dtype`; whether a LoRA follows a loader; sampler `cfg` (>1 doubles the batch); latent `T,h,w` from width/height/length/megapixels and the input picture; card total; whether the backend has fp8 compute and uses the dynamic patcher; the order (topological, loaders are lazy per sampler).

Per model `m`:
- `S(m)` = bytes at load dtype = file size, except a plain-fp8 or fp32 diffusion file at `default`: `params*2` when `params*2 <= 0.88*card - 1.2 GB` and the device lacks fp8 compute, else file size.
- `A(m)` = anonymous RAM = 0 if quantized, else `S(m)`.
- `F(m)` = file-backed RAM = file size if quantized, else 0 (the mmap of a copied file is released with the state dict).
- `R(m)` = anonymous RAM when it comes back from the card = `S(m)` if it has no LoRA and must leave the card during the job, else 0 (already counted or restored from backup).
- `W(k)` = working memory of sampler `k` = `b * T*h*w * dtype_bytes * 0.01 * factor` MB, `b` = 2 if cfg > 1 else 1, `factor` per family (`supported_models.py`: SDXL 0.8, Wan 14B 2.304); use half as the floor.
- `D` = VAE decode reservation (`sd.py` per VAE; Wan 2.1: `7000*th*tw*64*dtype`, tiled: th=tw=64).

Formulas:
- `card_peak = max( max_k [ S(model_k) + W(k) ], S(vae) + D ) + 0.4 GB`. A max, not a sum: models displace each other. Sum only the models one node needs together (a checkpoint's UNet with its ControlNets).
- `fits_fully = S(model_k) + W_min(k) + 1.2 GB <= card_total`; if not, the job still runs, partially loaded and slower.
- `ram_anon_peak = P0 + Σ_m A(m) + Σ_m R(m) + I + overlap`, `P0` = idle process (measure; ~3 GB guess), `I` = image tensors alive = `frames*H*W*3*4` per IMAGE output on the path (decode, colour, joins, a loaded source video), `overlap` = anonymous bytes the engine already holds for *other* models (evicted only after the first node).
- `ram_file = Σ F(m)`: counts once for the machine, however many engines; never a reason to refuse, only to expect disk reads.
- Machine check for running beside a neighbour: `Σ_engines ram_anon_peak + max_file_working_set <= MemTotal + a fraction of swap`.

Cannot know, take from measurement: `P0`; the true working memory (the 0.01 factor is ComfyUI's own guess, expect ±30%); allocator caching on XPU; custom nodes; what side engines and other programs hold; whether the kernel has dropped the file pages. Expected error: anonymous RAM ±3 GB once `P0` is measured; card ±20 to 30% of `W`, small next to `S`.

Engine-side numbers to report separately, instead of one RSS:
- `/proc/self/status`: `RssAnon`, `RssFile`, `RssShmem`, `VmSwap` (today `state.py:53-60` sends resident = all three summed).
- `torch.xpu.memory_stats(dev)`: `active_bytes.all.current`, `reserved_bytes.all.current`, peak; and the card-wide free (`mem_get_info`, already used at `state.py:20`) so `card_wide_used - own_reserved` = the neighbours on that card.
- Per entry of `current_loaded_models`: `model_memory()`, `model_loaded_memory()`, and `sum(t.weight.nbytes for t in patcher.backup.values())` = RAM pinned by LoRA backups.
- `/proc/meminfo` `MemAvailable`, `SwapFree` at job start and at each node (the progress hook), with the node id: a kill is then attributed to the node, and to RAM versus card.
- Kill attribution: container exit 137 / `OOMKilled` from Docker = system RAM; a Python `OUT_OF_DEVICE_MEMORY` in history = card. With the neighbour's `RssAnon` at the same moment, "this job", "what the engine already held" and "the neighbour" separate.
