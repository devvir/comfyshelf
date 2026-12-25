# New task, redesigned: one shape for every workflow

A design plan (2026-12-25). What the user sees and the "Decided" section come from the owner, who gave the go-ahead for
the rest. All seven steps are built; the "Done so far" section says how it came out. What it is for: choose whatever model you want, and it
just works; and a fix is made once, not in ten templates.

## What is wrong today

- **Three kinds of workflow, three code paths.** Recipes (`app/recipes/<family>/*.json`, 57 files), templates
  (`templates/`, 72 files, written from `tools/template_specs/`) and an image's own workflow each reach New task
  their own way (`generate.choose`, `_from_template`, `_for_kind`).
- **Variants are copies.** A turbo, distilled or base model of a family has its own whole recipe. flux2_klein4b,
  flux2_klein9b and lens share 13 of 15 nodes between two files, flux3_klein 8 of 9, mage_flow 6 of 7. Others differ
  only in how their nodes are numbered, so the real repetition is higher than comparing files shows.
- **The workflow decides, not the model.** The user picks a workflow by name ("Wan 2.2 + SVI, 4 steps") and the model
  has to fit it. The list grows with every variant, and its names ask the user to know what SVI is.
- **What a model needs is known in several places**: `families.py` (`fits`, `loras`), `makes.py`, `defaults.py`, the
  recipe index and the template's own notes.

## What the user sees

1. **Family**, then **Model**. The family narrows the list; "Any" shows every model that makes the kind asked for.
2. **The form is what the model can do.** Nothing about a workflow has to be chosen. Steps, CFG, the size and the LoRAs
   start at what suits that model.
3. **Length**, for a video: a number of seconds. What fits in one pass is made in one pass. A longer one is made in
   parts, when the family has a way to. The choice, where there is one, is **In one go** or **In parts**; it is hidden
   where the recipe has only one way. In parts offers a prompt per part.
4. **Required LoRAs are locked.** A LoRA the recipe cannot work without is listed with a lock, its strength shown and
   not removable. Every other LoRA is the user's.
5. **Custom** entries, the user's own workflows, are offered below ours in the same form. They belong to the user's
   own space.
6. **Trying another model loses nothing.** While a task is open, what was edited is kept for each model: going to
   another model and back brings the edits back. Closing the window forgets them. A value the user typed that means the
   same for both models (the prompt, the seed, the picture) follows along.

## The parts

Each is one file per thing, found by its place, as everywhere else in ComfyShelf.

### Traits: what a model is

One answer per model file: family, kinds it makes, precision, guidance (CFG, distilled guidance, none), speed (full,
or distilled to N steps), its pair (high and low noise), LoRAs already merged in.

Asked in this order, the first that knows wins:

1. what the user set in Library > Models;
2. the file: its header and its tensors;
3. Civitai or Hugging Face, by the file's hash, where it was looked up;
4. the file's name.

`app/traits/` holds one reader per source and `traits.of(c, file)` is the only thing the rest calls. It absorbs
`shelf.family_of`, `makes.of` and the regexes in `Family.fits`. The Library shows each trait with where it came from,
and lets the user correct it. Only what is very unlikely to change is written in code; the rest is data.

### Recipes: how a family makes a kind

One graph, and the variants as settings over it:

```json
{
  "kind": "i2v",
  "family": "wan22",
  "graph": "graph.json",
  "inputs": {"picture": {"node": "12", "input": "image"}, "length": {"node": "20", "input": "length", "step": 4}},
  "length": {"one_go": {"max": 81, "fps": 16}, "parts": {"recipe": "wan22/i2v-parts", "each": 77}},
  "variants": [
    {"when": {"steps": "distilled"}, "set": {"steps": 4, "cfg": 1}},
    {"when": {"steps": "full"}, "set": {"steps": 4, "cfg": 1}, "loras": [{"key": "lightx2v", "locked": true}]}
  ]
}
```

- `when` is matched against the model's traits. The most specific match wins; a tie is an error a test finds.
- `inputs` names what the form can set. The form is drawn from it with the shared fields (`ValueField`), so a recipe
  with a new input needs no page code.
- The example shows the shape. Its numbers are to be taken from today's templates, not from here.

### The contract: ours and the user's are the same thing

A recipe, a template and a user's workflow answer the same questions: what kind, from what inputs, which files, which
settings, which outputs. `app/contract.py` reads that from any of them:

- **ours**: from the recipe file;
- **the user's**: worked out from the graph (`anatomy.py`, `converting.kind_of`), with the user's corrections kept in
  the workflow's `extra.shelf`.

The rest (New task, Enhance, Extend, Convert to video, the + button, the Queue's names) asks the contract and never
the graph. A user's workflow saved with the same shape is as good as one of ours.

### Compatibility, one way only

Everything that runs in ComfyUI must run in ComfyShelf. A recipe need not run in ComfyUI as it is: what is sent to the
engine, or opened in the canvas, is always an ordinary workflow, filled in from the recipe in memory.

## How to get there

Each step ships on its own and leaves nothing half moved.

| Step | What | Done when |
| --- | --- | --- |
| 1 | `traits.of` with today's sources behind it | No caller reads `makes`, `fits` or a family regex by itself |
| 2 | The contract, read from today's recipes and templates | `generate` has one path; `_from_template` and `_for_kind` are gone |
| 3 | Variants: recipes that differ in settings merged into one graph each | Each merged recipe plans, for each of its models, the same job as before |
| 4 | The form: Family, Model, edits kept per model, locked LoRAs | The Workflow field is under More settings |
| 5 | Length, In one go or In parts | The long video templates are recipes and not separate entries |
| 6 | Traits from the file's header and from Civitai or Hugging Face | A model with a meaningless name gets its right recipe |
| 7 | Custom entries in the user's space | A user's saved workflow opens in the same form |

Step 3 needs a net first: for every recipe and every model it is for, the graph that is queued today, kept as a file
and compared node by node (by what each node is wired to, not by its number). A difference is a decision, never an
accident.

## Done so far

**Step 1, traits.** `app/traits/`: sources `user`, `path`, `workflows` (what the templates and names say a model makes)
and `images`. Precision, speed and merged LoRAs are not traits yet: nothing asks for them until the variants (step 3)
do.

Every known model name (468) was asked before and after. The only answers that changed are names whose words run
together (`smoothMixWan2214B_t2vV40High`, `wan22RemixT2VI2V`), now read. What the user set in the Library also counts now
where a template follows a file's model, in its window's model list, in the warning about text and picture models, and
in Enhance with another model. Those went by the file's name alone.

**Step 2, one path.** `app/choosing/` in place of `generate`'s three. An origin (`template.py`; `family.py` for the
image's own workflow, the recipes and a file of yours) says which workflows there are and which to use, as `Way`s; what
follows (the other passes' files, encoders, what is missing) is done once, and the answer is a `Choice`. It took the
place of the `app/contract.py` this plan named: what a workflow is made of was already read in one place, `Anatomy`.
2,438 choices (every recipe, template and kind, with models of every family) give the same workflow as before.

**Step 3, variants.** Of 19 recipes beside a family's main one, 10 were the same workflow with other settings. They are
now `{"of": "txt2img", "set": {"3.steps": 20, ...}}`. The other nine are built another way (an all-in-one file, two
passes, another sampler) and keep a workflow of their own, as this plan's rule says. Which models a recipe is for is
data beside it (`for` in `recipes/index.json`), no longer `Family.fits`. `tools/recipes.py` writes both, and a test fails
when a recipe is a copy of another with other settings. The 56 recipes give the same jobs as before. The templates
needed nothing: `tools/template_specs/` already builds them from shared parts.

A template with two families' models (Z-Image, then Wan) now counts for its first model as what that model does in it, a
picture. Library no longer says that Z-Image makes videos.

## What stays as it is

- Convert to video as a tool. Its rework is pinned, and comes after this: with the contract it is New task from a
  picture to a video.
- The canvas, and an image's own workflow: "This image's" still reuses all of it.
- Files on disk that users have: their saved workflows are never rewritten.

## Decided

- Edits per model last while the task is open, and no longer.
- "In one go" and "In parts" are the words, and the recipe decides which are offered.
- Custom entries are in the user's own space for now. Sharing them between spaces is a later question.
- Every family is supported, whatever hardware the owner or a user has today.

## Risks

- **Wrong traits are worse than none**: they pick a wrong recipe in silence. So each trait shows its source, and a
  model with none keeps today's behaviour (its family's usual recipe).
- **One graph with too many switches** is as hard to read as ten copies. Two models whose graphs really differ in
  shape keep two recipes; only settings and LoRAs are variants.

**Step 4, the form.** Family and Model come first, and a model brings its own workflow. Edits are kept per model while
the task is open, so going back to a model finds it as it was left. A LoRA the workflow needs is locked. The Workflow
field is under More settings, and comes up to the form only when there is a problem with it or a file was opened.

**Step 5, length.** A template says it in its own data: `"length": {"one_go": 5, "parts": "wan22_long_video_svi"}` is
"good for 5 seconds in one go, longer with that one". `converting.length_of` reads the pair from either end, and
`Anatomy.length` turns seconds into frames. Wan 2.2, LTX-2.5 and MiniMax H3 from a picture have a pair; a family gets
one by adding that line. LTX-2.5's 10 seconds is our pick and has not been measured. The long templates are still
entries of their own in Convert to video, until that menu is redone.

**Step 6, what a file is.** `signatures.py` has a line per family: the tensors only it has and the size of a few, taken
from ComfyUI's own `model_detection.py`. `model_header.py` reads them from a .safetensors or GGUF file's header, and
`told.py` keeps the answer in the database until the file changes. In a Wan model, the size of its first layer says
whether it starts from text, a picture or either. Traits gained the sources `file` (after the user, before the path)
and `civitai` (the base model of the files Identify asked about). Library shows which source told.

- Not told from the file: Hunyuan Video 1.5 and Capybara, which are built the same way, and which SDXL line (Pony,
  Illustrious) a file is of. The name still says those.
- Hugging Face has no lookup of a file by its content that we know of, so nothing asks it. Its files say what they are.
- The lines were checked against ComfyUI's code and made-up headers, not against the real files.

**Step 7, Custom.** `saved.py` lists the workflows a user saved from the Canvas. One is asked for as a template is
(`template:saved:<path>`), so the form, the checks and the queue treat it like any other. They are listed under
Custom, below ours, where the family and the kind suit. ComfyShelf never picks one by itself, unless it has no
workflow of its own for the model. What it makes is told from the job it lays out, so a picture that only guides it (a
ControlNet's) does not make it "image to image".

Not done here: sharing them between spaces.

**Convert to video** followed: its menu lists families and Custom, not templates, and opens New task for image to video
on that family. The long versions are the Length. Tools only says which families are shown and in what order. The lists
of templates users had made were dropped (migration 0082).
