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

Status: open. Owner: one module (`app/loading.py`) with the table of loader classes per file kind and one function
that sets a file on a loader node; `set_model`, `_companions`, `shelf.create`, `canvas.gguf_loaders`, `follow` and
`choose` call it.

## 2. What kind of file a path is (picture, video, audio, model)

- Video by extension: `app/media.py` `VIDEO_EXT`, `app/naming.py` `KINDS["videos"]` (with .gif, which media.py does
  not have), `web/src/lib/format.ts` `isVideo`, `web/src/features/canvas/Nodes.tsx` `VIDEO`, migration 0042.
- Model file by extension: `app/model_folders.py` `MODEL`, `app/follow.py` `MODEL_FILE`, `app/explore/mine.py`
  `SUFFIXES`, `web/src/lib/format.ts` `shortName`, `web/src/ui/molecules/Pickers.tsx` `EXT`,
  `web/src/features/queue/Cards.tsx` `short`, `web/src/features/canvas/Missing.tsx`. Each list differs (.bin, .sft,
  .onnx, .pth come and go).

Status: open. Owner: `app/media.py` for the server, one list each, sent to the page with the settings it reads at
start, so the page does not keep its own copy; `lib/format.ts` on the page reads them.

## 3. What a workflow makes from what (t2i, i2i, t2v, i2v, v2v), and which nodes load and save pictures

- `app/converting.py` `kind_of`, `IMAGE_IN`, `VIDEO_OUT`; `app/made.py` `from_text`; `app/media.py`;
  `app/routes/applying.py`, `app/pipeline.py`, `app/inspection/jobs.py`, `app/enhance.py`, `app/inpaint.py`,
  `app/prompting`: each names LoadImage, SaveImage, SaveVideo... for itself.

Status: open. Owner: one table of the node classes that load and save each kind of file; `kind_of` and `from_text`
read it.

## 4. Which family a model file belongs to

- `families.of_file`, `shelf.family_source` (with the Library's corrections), `generate.Offer.family_of`,
  `anatomy._family`, `follow._family`, and the callers in `routes/models.py`, `makes.py`, `defaults.py`,
  `pipeline.py`, `model_folders.py`, `routes/applying.py`. Some read the user's corrections in Tools > Models and
  some do not.

Status: open. Owner: `shelf.family_source` (it is the one that knows the corrections); the others ask it.

## 5. Counting and naming things in sentences, on the page

- `lib/format.ts` has `plural` and `things` (images, videos, files), yet 37 sentences in 19 files count by hand
  (`n === 1 ? '' : 's'`).

Status: open. Owner: `plural` and `things`; every hand-made plural goes through them.

## Found but not yet looked into

- The "images" a server message counts are worked out in each route; the page's `things()` covers only the page.
- Seeds: "this same seed / random / range" is parsed on the page and in `generate`, `routes/applying.py` and
  `enhance` (to check).
