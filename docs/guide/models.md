---
title: Models
group: Engine
order: 30
---

# Models

Models are the large files that generate images and videos. This page covers where ComfyShelf keeps them, how it
sorts them into families, and how to find and download new ones.

## Model folders

Models take a lot of space. ComfyShelf can keep them in up to three folders, each with a role. The built-in folder
(`models/` in the ComfyShelf folder) is always there. Folders 2 and 3 are optional, usually on other drives.

| Role | What it does |
|---|---|
| Main | ComfyUI loads models from it. It can have a max size. |
| Archive | It takes models out of a full main, those unused for longest first. |
| Backup | It keeps a copy of every model, and takes models out of a full main like an archive. |

The built-in folder is always a main. Only one folder can be an archive or a backup.

Some common setups:

- One fast drive and one large slow drive: the built-in folder as a main, and folder 2 on the slow drive as a backup.
- Two fast drives: the built-in folder and folder 2, both mains.
- No room to spare: a main with a max size, and an archive on another drive.

**Setting up a folder.** In Library > Models, Folders, set the folder and its role under **Folder 2** or **Folder 3**.
Use a folder on the machine, such as `/mnt/storage/models`. ComfyShelf creates the folder when it is on a drive of
its own. A folder on the system disk must exist already, because it could be where a drive that is not mounted
belongs. Your user must be able to write to the folder. Saving restarts ComfyShelf, which takes a moment.

To stop using a folder, clear the field. Its models stay in the folder. Changing the folder moves its models into
the new one. Between two drives this takes as long as copying them. A model the new folder already has is not copied
again.

| Setting (Library > Models, Folders) | Default |
|---|---|
| Built-in folder: Max size | 0 GB (no limit) |
| Folder 2, Folder 3: Folder | empty (off) |
| Folder 2, Folder 3: Role | Main |
| Folder 2, Folder 3: Max size (mains only) | 0 GB (no limit) |
| Downloads go to | First main with room |
| Verify stored files in the background | off |

**Where models load from.** ComfyUI lists every folder, mains first. A model in two folders loads from the main. A
model in the archive or backup is never missing while its drive is mounted. A job that needs one loads it from there,
which takes longer, and the window that queues it says so. Once the job has loaded the model, the model is copied
back to a main in the background, so the next job loads it quickly. The copy waits for the job, so the drive is
never read twice at once.

**Downloads.** New downloads go to the first main that is under its max size, or to the main chosen in **Downloads
go to**. When the chosen folder cannot be reached, they go to the first main with room. A model that any main already
has is not downloaded again.

**Max size.** When a main grows past its max size, the models unused for longest move to the archive or backup
until the main is under it again. The size alone decides: however recently a model was used, the least recently used
ones go first until the main fits. Every kind whose use the images tell can move: checkpoints, diffusion models,
LoRAs, text encoders, VAEs, upscalers, CLIP vision models, ControlNets and model patches. Of two models unused as
long, the larger moves first.

- A model's last use is the last image made with any workflow that loaded it.
- A model never used counts as used when ComfyShelf first found it, whatever the date on its file. A model you just
  downloaded is therefore among the last to move. The models that were already there when ComfyShelf first looked,
  on an install or an import, count as there long before.
- Two kinds of model stay: those marked **Always keep**, and those a job in the queue needs, which move once the job
  has run. When these alone keep a main over its max size, Library > Models says so.
- With no archive or backup folder, Library > Models only warns that the main is full.

**With a backup.** Every model in the mains gets a copy in the backup, made in the background. A model taken out of
a full main is only deleted from the main, once the backup holds the same file. Bringing it back is a copy.
A model moved to another folder of a main is moved in the backup too. When the backup has the same file twice, the copy
in the old place is removed, after every byte of both was compared.

**With an archive.** The space is divided. A model taken out of a main moves to the archive, and one brought back
leaves the archive.

**By hand.** Library > Models lists every model in its family, wherever its file is. Each row shows the model's size,
when it last made an image, and where it is: a main folder, also the archive or backup, or only the archive or
backup. Root sees the moves that apply on each row: **Archive** (or **To backup**) for a model in a main folder, and
**Restore** for one only in the archive or backup. A model that a queued job needs is not moved.

**Always keep.** The pin in a model's row keeps it in its main, whatever the max size. Pinning a model that only the
archive or backup has copies it back to a main at once. When the models marked Always
keep alone take more than a main's max size, Library > Models shows a warning.

**Model folders of node packs.** Every folder in the built-in folder is a model folder, including those node
packs make (such as `ipadapter`). Folders 2 and 3 use the same names. A models folder copied whole into the archive
or backup (`backup/models/loras/...`) is shown with **Move into place**.

**Checking files.** ComfyShelf reads the first few kilobytes of each stored file, where the file says how long it
should be. A file shorter than that was cut short while being copied, and is never brought back. Library > Models lists
it with **Find in Explore** and **Delete**. Before deleting a
model from a main, ComfyShelf reads both copies whole to make sure they are the same file.

**Verify stored files in the background** reads every stored file whole once, when nothing else is waiting. This
takes hours for a large backup, so it is off by default. A file that cannot be read is shown in Library > Models with
the reason.

**When a drive is not there.** Folders 2 and 3 hold a marker file named `.comfyshelf-folder`. Do not delete it.
ComfyShelf uses a folder only where it finds the marker, so a drive that is not mounted is never mistaken for an
empty folder. Moves wait until the drive is back, and Library > Models says the folder cannot be reached. Root also
gets a notification, once each time this happens while moves are waiting. The drive can be mounted after ComfyShelf
has started.

On the command line, `./shelf folder 2 /mnt/storage/models backup` does the same as the setting.

## Model families and the Workflows tab

ComfyShelf knows the open text-to-image families that ComfyUI has a template for. Among them are SD 1.5, SDXL
(with Pony V6, Illustrious and NoobAI), SD 3.5, Flux, Flux.2, Chroma, Z-Image, Qwen-Image, Krea 2, AuraFlow,
HiDream, Lumina 2, Anima and Kandinsky 5. The Workflows tab shows the full list.

### A model's family, and what it makes

ComfyShelf reads what each model file is from the start of the file itself, so a model with a meaningless name, or one
in the wrong folder, is still recognised. It reads `.safetensors` and GGUF files. A LoRA is recognised when the
program that trained it noted the model it was trained on.

For a file that does not say, ComfyShelf goes by what Civitai says of it, then its folder, its name, and the images made
with it. Civitai is only asked when you press **Identify** in Explore > Installed.

The family in a model's row in Library > Models says how it was told, such as "from the file". If it is wrong, choose
another there. Your choice always wins.

Some families make more than one kind of thing. Wan, for example, has models for text to video and others for image
to video. For a model of such a family, the row also says what the model makes: from the templates made for it, from
its name (`i2v`, `t2v`, `ti2v`...), from the file itself, or else everything its family makes. Root can correct it there, and pick more
than one kind. New task offers only the models that make what its window makes.

### Text encoders and VAEs

Many text encoders and VAEs come in several versions: the same file in another precision (bf16, int8, NVFP4, a GGUF),
or a remix of it. A workflow that names one version uses another one you have, without asking you to download
anything.

When you have more than one version, Library > Models, under Others, shows **Use by default** on each of them. Press it
on the one you want. Every workflow ComfyShelf builds then uses it in place of its other versions: New task, Convert
to video, Enhance and the templates' windows. A workflow you open on the canvas is left as it is. New task also shows
**Text encoder** and **VAE** settings, to pick another version for one job.

### A default model for a family

A template names the model it was made with, such as Wan 2.2's own image to video files. To use another model
instead, such as a finetune or a GGUF, press **Use by default** on its row in Library > Models. Every template of that
family that makes the same kind of thing then starts on your model: Convert to video, Extend, Enhance and the
templates' windows, and New task with a template. The template itself is not changed, and its list still offers every
model, so you can pick another one for a single job.

- A model is the default for each kind it makes, such as image to video or text to video. Its row says which kinds
  it makes, and you can change them there.
- For Wan 2.2, press it on the high-noise file. Its low-noise file comes with it.
- Extending or redrawing a video starts on the model the video was made with, before your default.

### The Workflows tab

**Workflows** (Tools) shows each family you have models for:

- its workflows, and how many of your models each one can load;
- the files a workflow needs that the engine lacks, each with a download link;
- the family's optional LoRAs.

A ⚠ marks what needs attention. Families without models are listed under Not installed, with a link to their main
model. They are not offered in New task.

A family with models gets a `txt2img` workflow, built from ComfyUI's official template with your own model, text
encoders and VAE. Some families get variants, such as `-schnell` or `-turbo`. The files are in
`user/default/workflows/shelf/<Family>/` and are yours to change. Open a job from the queue on the canvas, edit
the workflow and export it over the same file. Any other `.json` file in the folder is one more workflow for that
family.

**Prompts** (Tools) lists the named prompts in their groups, and the unnamed ones. **Models** (Tools) lists the
models and LoRAs by family, then the VAEs and text encoders. A model's family and short name are set there. Both
tabs take a short note for each prompt or file.

**The live preview** opens at the bottom right the first time your jobs run (on a phone, only from its button). Once minimised, it stays minimised
until you open it again, also after a reload. Minimised, it still says what the engine is doing, such as Loading
model, Sampling 4/20, or Saving.

Hold the pointer on the preview to see the running job's settings. Click the preview to open the image in the side
panel. Stars and attributes you give it there are applied when the image arrives.

Right after you open the preview, or click it, the preview has the keyboard, and an outline shows it. Esc
minimises it, Enter opens the running job in the side panel, and Space starts a new task from it. A click or a key
anywhere else gives the keyboard back to the page.

## The Explore tab

Models at Civitai and Hugging Face, browsed without leaving ComfyShelf. Pick a site, search, and narrow by kind,
base model, order and period. Browsing needs no account at either site. More models load as you scroll, and on a
large screen they load until the screen is full.

A card opens the model. Its window shows the versions, the trigger words (click one to copy it) and the files. Below
them are the pictures: those the author published, and at Civitai those other people generated with the model.

A picture opens large. Step through the pictures with the arrows beside it or the arrow keys. A picture with a dot
may say how it was generated. Its prompt and settings show beside it. Civitai keeps them beside the picture, and
ComfyShelf asks for them when the picture opens. Copy them, or press New task to start a job with that prompt,
sampler, scheduler, steps, CFG, size and seed already filled in. The model the picture names is chosen too when a
model with that name is installed. A second pass at a larger size ("hires") is shown but not applied.

Open in canvas puts the picture's workflow on the canvas. When the site kept the whole ComfyUI workflow, or the
picture's file carries it, that workflow opens as it was. Otherwise ComfyShelf builds a plain text-to-image workflow
from the prompt and settings, with this model in it. A message says when the workflow is only that partial one.

Each file has a folder, already chosen from the kind of model, and a Download button. A file that is in your models
folder is marked Installed. The Downloads button in the toolbar lists what is on its way and what arrived.

Downloads go into the family's folder that the site's base model names, such as `loras/SDXL` for an SDXL LoRA.

Sites often call a file a checkpoint when it holds only the diffusion model, without the VAE and text encoder. Most
Wan, Flux and other newer models come this way. ComfyUI loads those from `diffusion_models`, so a file like that
meant for `checkpoints` goes to `diffusion_models` once it has arrived. The Downloads list shows the folder it went to.

A download that stops part way, such as a dropped connection or a restart, keeps what it had. Retry, or ComfyShelf
started again, goes on from there, unless the file changed on the site meanwhile. Then it starts over. A file whose
site gives its checksum, as Hugging Face does, is checked once it arrives. Removing a failed download from the list
deletes what it had fetched.

**Pause** stops a download where it is and keeps what it fetched, so the network is free for something else, such
as an update. A paused download stays paused when ComfyShelf restarts. **Resume** goes on from where it stopped.
**Pause all** and **Resume all** do the same for every download in the list. Removing a paused download deletes
what it had fetched.

| Who | May download |
| --- | --- |
| Root | Always |
| A user | When root turned on Downloads for them (Settings > Users) |
| The guest | Never |

**Installed** lists the models in your models folder. Root can press Identify: ComfyShelf reads each file and asks
Civitai which model has that fingerprint. Only the fingerprint is sent. An identified model shows its picture, its
version and an Update mark when Civitai has a newer version. Its card opens the model, where the newer file can be
downloaded. A file Civitai does not know stays listed by its name. Identified LoRAs also show their trigger words
in Library > Models.

Some files need an account at the site. Put the site's token in Settings > ComfyUI; both sites give one for free.

Adult content is hidden. Root can allow it in Settings > ComfyUI > Explore. The Explore toolbar then has an NSFW
switch, off until you turn it on, and the browser remembers it. With the switch on, Civitai's models come from
civitai.red, adult ones included. While the setting is off, the switch is not there and everyone sees SFW content only.

## The Manager (engine tools)

The engine is ComfyUI, in a release you choose, with its node packs. Root manages both in Tools.

**Node packs.** Find a pack in ComfyUI-Manager's list, or add one by its git URL. Packs can be updated and
removed, and another ComfyUI release can be picked. The changes are listed until you press Apply. Applying
rebuilds the engine with the changes and restarts it. Any running job is cancelled. A build that fails leaves the
engine as it was, and its log is shown.

**Model downloads.** One search covers the sources chosen in Settings: ComfyUI-Manager's list, Hugging Face and
Civitai. A URL works too. The files download into your models folder.

**Import** copies a ComfyUI install into ComfyShelf from the install's folder, adds another ComfyShelf to this one, or brings in a ComfyUI's queue. See [Run it](install.md).
