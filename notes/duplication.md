# Rules implemented more than once

A note between agents. Each entry is one rule that several places work out for themselves. A fix made in one of them
does not reach the others, which is how the same bug kept coming back in "ten other places". The way out is the
same for each: one owner (a function or a module) that states the rule, every caller asks it, and a test pins the
rule itself.

Status: open, in progress (owner chosen, callers moving), done (one owner, no copies left, test in place).

## 1. Which loader a model file needs, and how a workflow takes another file

The rule: a model file goes into a loader node of the class its kind needs (checkpoint, diffusion model, GGUF
diffusion model, text encoder and its GGUF loader, VAE), with the inputs that class has. A checkpoint can take a
diffusion model's loader's place.

Places that each work this out:

- `app/anatomy.py` `Anatomy.set_model`: GGUF and back, checkpoint in a diffusion loader (added today).
- `app/generate.py` `_companions`: a two-pass workflow's other pass, GGUF and back, by hand.
- `app/shelf.py` `create`: text encoders, a GGUF one through its GGUF loader, via `families.GGUF_OF`.
- `app/canvas.py` `gguf_loaders` and its own `GGUF_LOADERS` (the same table as `families.GGUF_OF`).
- `app/follow.py`: a model setting's files, its GGUF loader's too, via `canvas.GGUF_LOADERS`.
- `app/generate.py` `choose`: which workflows can take a file of a kind (the error "for diffusion models"), which
  disagreed with `set_model` and sent a video's New task to txt2img.

Status: done. Owner: `app/loading.py` (the loader classes per file kind, `put`, `can_load`, `ggufs`); every place
above calls it; `tests/test_loading.py` pins the rule.

## 2. What kind of file a path is (picture, video, audio, model)

- Video by extension: `app/media.py` `VIDEO_EXT`, `app/naming.py` `KINDS["videos"]` (with .gif, which media.py does
  not have), `web/src/lib/format.ts` `isVideo`, `web/src/features/canvas/Nodes.tsx` `VIDEO`, migration 0042.
- Model file by extension: `app/model_folders.py` `MODEL`, `app/follow.py` `MODEL_FILE`, `app/explore/mine.py`
  `SUFFIXES`, `web/src/lib/format.ts` `shortName`, `web/src/ui/molecules/Pickers.tsx` `EXT`,
  `web/src/features/queue/Cards.tsx` `short`, `web/src/features/canvas/Missing.tsx`. Each list differs (.bin, .sft,
  .onnx, .pth come and go).

Status: done for the server (`app/media.py` `MODEL_EXT`, `VIDEO_EXT`; the others read them; naming.py files a GIF
with the videos on purpose). The page has one copy of its own, `lib/format.ts` (`MODEL_FILE`, `VIDEO_FILE`,
`AUDIO_FILE`), which every view reads. Still two lists (server and page): to close, the server could send its lists
with the page's start-up settings.

## 3. What a workflow makes from what (t2i, i2i, t2v, i2v, v2v), and which nodes load and save pictures

- `app/converting.py` `kind_of`, `IMAGE_IN`, `VIDEO_OUT`; `app/made.py` `from_text`; `app/media.py`;
  `app/routes/applying.py`, `app/pipeline.py`, `app/inspection/jobs.py`, `app/enhance.py`, `app/inpaint.py`,
  `app/prompting`: each names LoadImage, SaveImage, SaveVideo... for itself.

Status: done. The tables of the nodes that load and save each kind of file are `app/media.py`'s
(`IMAGE_IN`, `VIDEO_IN`, `IMAGE_OUT`, `VIDEO_OUT`, `node_types`); `converting.kind_of` and `media.kind_of_graph`
read them (the second had its own, shorter list). `converting.kind_of` is now the one answer to what a workflow makes from
what: a job's picture made from noise is text to image whatever picture guides it (`made.from_text`), which only
the Queue's task names said before, so New task saw a ControlNet picture as image to image.

## 4. Which family a model file belongs to

- `families.of_file`, `shelf.family_source` (with the Library's corrections), `generate.Offer.family_of`,
  `anatomy._family`, `follow._family`, and the callers in `routes/models.py`, `makes.py`, `defaults.py`,
  `pipeline.py`, `model_folders.py`, `routes/applying.py`. Some read the user's corrections in Tools > Models and
  some do not.

Status: done. `families.guess` is the one guess by path (folder, name, then Wan's patterns, which three callers
added by hand and two forgot); `shelf.family_source` adds what the user set and what the images say, and
`shelf.family_of(c, file)` asks it. Callers with the database use the second (New task's defaults now follow a
family the user set); the rest use the guess. `tests/test_family_guess.py` pins it.

## 5. Counting and naming things in sentences, on the page

- `lib/format.ts` has `plural` and `things` (images, videos, files), yet 37 sentences in 19 files count by hand
  (`n === 1 ? '' : 's'`).

Status: done. Owner: `lib/format.ts` (`plural`, `counted` for a count shown apart, `things` for files); none made by
hand is left. (Several said "0 job", from `n > 1 ? 's' : ''`.)

## 6. A file's SHA-256, and whether a node input is a link

- Seven readings of a file to hash it: `manager`, `export`, `artifacts`, `scanner`, `model_check` (with progress),
  `importing/fetching`, `explore/mine`. Four tests of a link: `graph.is_link`, `comfymeta`, `canvas_template` (which
  took only string node ids), `workflow` (which also checks the node exists).

Status: done. `app/hashes.py` `of_file` (with an optional progress callback) is the one; `archive.py` copies and hashes
in one read, on purpose. `graph.is_link` is the one link test; `workflow._is_link` is it plus "to one of these
nodes".

## 7. Seeds

- One parser already (`generate.parse_seed_spec`, used by New task, Apply and Settings). But the ceiling of random
  seeds was set twice (`generate.SEED_MAX`, `applying.SEEDS`), random seeds were drawn three ways (one could repeat
  a seed), and the page set its ceiling twice (`canvas/doc.ts`, `start/simple.ts`).

Status: done. `generate.random_seeds` and `SEED_MAX` on the server; `features/task/seeds.ts` (`SEED_MAX`,
`randomSeed`) on the page.

## 8. Copied code (a copy-paste detector, jscpd 4.0.5, over app/ and web/src/)

Copied code is low: 24 clones, about 2% of the lines, and all but one are recipes (below). The one in code was the
canvas's rename-in-place, written twice (node titles, group titles) beside the shared `InlineEdit`.

Status: done for the code: `TitleEdit` (ui/molecules/Actions.tsx) is the one; nodes and groups use it.

## 9. Recipes copied whole to change a few settings

`app/recipes/<family>/*.json`: a turbo or distilled variant is the base recipe copied whole with other steps, CFG or a
LoRA (flux2 klein 4b and 9b, lens, mage_flow, qwen_image2, ernie, hidream, zimage nf1, nf2 and nf2-lora). A fix to
the shared part has to be made in each copy. They should be one graph plus the settings each variant changes, which is
what the New task redesign's single template contract is for (one configuration shape, ours and the user's).

Status: open, with the New task redesign.

## 10. A field drawn from a declared input, three times on the page

- `ui/molecules/Fields.tsx` `ValueField` (an input as ComfyUI declares it, as the server sends it: template windows),
  `features/canvas/Widget.tsx` `SpecField` (the same from ComfyUI's raw spec, with fields that keep the typing when
  the workflow changes around them), and `features/inspect/Checker.tsx` (a checker's options: toggle, choice, text).
- Not the same input shape, and the canvas's field keeps what is typed while the workflow updates, which the others
  lacked.

Status: mostly done. The canvas's text field is now the shared `TextOf` (ui/molecules/TextOf.tsx: the browser's own
undo, outside changes only while not typing, Ctrl+Up/Down to weigh), and `ValueField` (template windows) uses it.
Inspect's options are drawn by `ValueField`. Left: the canvas's numbers and lists (`SpecField`: ScrubNumber, its own
combo) beside `ValueField`'s; and New task's prompt boxes, which are not `TextOf` yet.

## 11. New task's "the prompt is not the source's any more"

`form.ts` `promptChanged`, and the same expression written out again inside `NewTask.tsx`.

Status: done (NewTask uses `promptChanged`).

## 12. Counting in the server's sentences

Five sentences counted by hand. `app/words.py` (`plural`, `counted`), the same rule as the page's, is the one. The
server's messages about files were reworded earlier the same day ("file" where it can be a video).

Status: done.
