---
title: Settings
group: Setup
order: 42
---

# Settings

**Settings** in the menu behind the avatar, at the top right, opens Settings. The settings of a tool, such as
Enhance or Convert to video, are on that tool's own page, in Tools.

## How settings work

- A change is saved as soon as you make it. There is no Save button.
- **Auto**, beside a changed setting, puts it back to its default.
- Point at a setting's name, which is underlined with dots, to read what it does.
- On a tool's page in Tools, the search narrows the settings to those whose name or description has the
  words.

Most settings are the same for everyone, and only root can change them. A few are each user's own, such as the
seeds New task starts with, the notifications you get, and where attributes show. Short names and notes for models
and LoRAs are also each user's own.

## Every setting

These tables list every setting with its default.

<!-- settings: written by tools/docs_settings.py -->

### ComfyUI

In Settings, ComfyUI.

| Setting | Default | What it does |
|---|---|---|
| Address | http://127.0.0.1:8188 | Where ComfyShelf reaches ComfyUI. Change it only to use a ComfyUI that runs elsewhere. |

**Machine**

| Setting | Default | What it does |
|---|---|---|
| Show CPU and memory | On | Shows how busy the processor and memory are, in the status bar along the bottom. |

**Disk space**

| Setting | Default | What it does |
|---|---|---|
| Keep free on the disk | 2 GB | No job starts while the disk with the output folder or ComfyShelf's data has less than this free. The queue goes on by itself once there is room. Raise it for long videos, whose files are large. |

**Failed jobs**

| Setting | Default | What it does |
|---|---|---|
| Failed jobs kept | 5000 jobs | A job that fails is kept with its workflow and its error, so it can be queued again or opened as a new task. When more than this many are kept, the oldest are removed. |

**Several cards**

| Setting | Default | What it does |
|---|---|---|
| Prefer the loaded model | On | A free card takes a waiting job whose model it already has loaded, even if other jobs are ahead of it. Loading a model can take longer than the job. Wait for a card with room is a separate setting. |
| Wait for a card with room | On | A job that needs more memory than a free card has waits for a card it fits, and the free card takes a smaller job behind it. When this is off, the free card takes the job anyway. The job then runs slower, or fails when the card runs out of memory. |
| Memory kept free | 6 | A job starts beside another only when the machine's memory has room for both with this much to spare. Raise it if engines are still stopped for lack of memory. Lower it if a card waits while memory is free. |
| Room needed on a first try | 85 | A job starts beside another when this share of the memory it was seen to take is free. The figure is a peak the job holds only for a moment, so less is often enough. A job that ran out of memory is tried again with all of it free. 100 never takes the chance. |
| Free memory during video jobs | Off | A video job lets go of models it no longer needs, such as its text encoder, when free memory falls below this share. 40 suits two engines on one machine. A model let go loads again when next needed. 0 is ComfyUI's own behaviour. |
| Look ahead | 20 jobs | How far down the queue a free card looks for a job with its model loaded. |
| Passed over at most | 10 times | How many times a job can be passed over by jobs behind it. After that, the next free card takes it whatever model it needs. |
| Set a card aside after | 3 failures in a row | A card whose jobs fail this many times in a row stops taking jobs for a while, so one broken card does not fail the whole queue. |
| Try the card again after | 60 seconds | How long a card that was set aside waits before it takes jobs again. |
| Take a job back after | 30 | A running job whose engine reports no step, no preview and no log line for this long goes back in line, and that engine is restarted. A failed graphics driver leaves a job like that. Raise it if your longest jobs have silent stretches longer than this. |
| Every card on one job | Off | A job alone in the queue runs on every card at once, each card working part of every step. Only jobs with CFG above 1 gain from it. Experimental. |
| Only for jobs longer than | 20 seconds | Every card on one job is used only for jobs expected to take longer than this. Shorter jobs lose more time moving models than they gain. |

**Inspect**

| Setting | Default | What it does |
|---|---|---|
| Side engines per card | Auto | Small extra engines on each card for quick jobs, such as Inspect's counts, so they never wait behind a long job. Auto starts them only while such jobs wait, and only while the card has memory to spare. |
| Card for Inspect | None | Keeps one card for Inspect while Inspect jobs wait. The card takes other jobs again when none waits. Another card with nothing of its own to run takes Inspect jobs too. 0 keeps no card. |
| Images per Inspect job | 1 image | How many images one Inspect job checks. More images per job means fewer jobs and less waiting between them, but each job takes longer. |

**Language models**

| Setting | Default | What it does |
|---|---|---|
| Language model server | http://127.0.0.1:11434 | The address of a language model server, such as Ollama, llama.cpp, LM Studio or vLLM. Its models are offered wherever a language model writes. The address shown at first is where Ollama answers on this machine. What is written is sent to that server. |
| Server key | None | The key the language model server asks for. A server on your own machine rarely needs one. |
| Cloud language models | Off | Offers a service's models wherever a language model writes. No card is waited for. Whoever chooses one sends the prompt or the story to that service, and nothing else. The models of this machine stay offered. |
| Cloud address | None | The address of the service, as the service gives it for OpenAI's API. Most end in /v1. |
| Cloud key | None | The key the service gave you. Only ComfyShelf's server reads the key. The pages of other users never get it. |
| Cloud models | None | Which of the service's models are offered, by the names the service uses. With none named, every model the service lists is offered, which can be hundreds. |
| Temperature | 0.4 | How freely a language model chooses its words. Low values keep to the instructions. High values surprise more, and break the form of an answer more often. |
| Top P | 0.9 | Only the likeliest words are chosen from, until they add up to this share. Lower is safer and plainer. |
| Top K | 40 | How many of the likeliest words each word is chosen from. OpenAI's API has no such setting, so servers that use it ignore this. |
| Repetition penalty | 1.05 | Keeps a language model from saying the same words again and again. High values make it avoid names it needs. Servers that use OpenAI's API ignore this. |
| Think first | Off | Lets a language model that can reason do so before it answers. Answers follow long instructions better, and take several times longer. |
| Length of answers | 100 | How long an answer may get. Raise it when answers stop before the end, such as a long script. |
| Context | As needed | How much text the language model holds at once, asked of Ollama. As needed is worked out from the length of what is asked. A larger one takes more memory. |

**Downloads**

| Setting | Default | What it does |
|---|---|---|
| Search models in | ComfyUI-Manager's list, Hugging Face, Civitai | The sites Explore searches for models, and New task looks on for a missing file. |
| Hugging Face token | None | Your Hugging Face access token. Some models download only with it, after you accept their license on the model's page. |
| Civitai API key | None | Your Civitai API key. Many Civitai models download only with it. The same key works on civitai.com and civitai.red. |

**Explore**

| Setting | Default | What it does |
|---|---|---|
| Adult content | Off | Shows models and pictures marked as adult in Explore. Off hides them, and the prompt helper writes nothing sexual. |

### Models

In Tools, Models.

**Built-in folder**

| Setting | Default | What it does |
|---|---|---|
| Max size | No limit | When the models here take more than this, the models unused longest move to the archive or backup folder. 0 means no limit. |

**Folder 2**

| Setting | Default | What it does |
|---|---|---|
| Folder | Off | A folder on the machine for models, usually on another drive. Empty turns this folder off. Saving restarts ComfyShelf. |
| Role | Main | Main: ComfyUI loads models from it. Archive: it takes models pushed out of a full main. Backup: it keeps a copy of every model, and takes models pushed out of a full main. |
| Max size | No limit | When the models in this main folder take more than this, the models unused longest move to the archive or backup folder. 0 means no limit. |

**Folder 3**

| Setting | Default | What it does |
|---|---|---|
| Folder | Off | A folder on the machine for models, usually on another drive. Empty turns this folder off. Saving restarts ComfyShelf. |
| Role | Main | Main: ComfyUI loads models from it. Archive: it takes models pushed out of a full main. Backup: it keeps a copy of every model, and takes models pushed out of a full main. |
| Max size | No limit | When the models in this main folder take more than this, the models unused longest move to the archive or backup folder. 0 means no limit. |

**Archiving**

| Setting | Default | What it does |
|---|---|---|
| Verify stored files in the background | Off | Reads every file in the archive or backup folder in full once, to check it. This takes hours for a large folder, and is not needed to keep models safe. |
| Downloads go to | First main with room | The main folder new downloads go to. First main with room picks the first main folder under its max size. |

### Library

In Settings, Library.

**Output folder**

| Setting | Default | What it does |
|---|---|---|
| Output folder | Inside ComfyShelf's data | Where generated images and videos are kept, such as a large drive. Thumbnails and the library stay in ComfyShelf's data folder. Changing it moves the files there and restarts ComfyShelf. |

**Engine input folder**

| Setting | Default | What it does |
|---|---|---|
| Clean up the engine's input folder | On | Pictures handed to the engine for a job are removed once no job needs them. ComfyShelf puts them back from the library when a job needs one again. |
| Keep other files for | 24 hours | Files ComfyShelf cannot put back, such as a file uploaded on the canvas, are removed once no job has needed them for this long. |

**Scan**

| Setting | Default | What it does |
|---|---|---|
| Rescan everything every | 10 minutes | ComfyShelf sees new files at once. A full rescan also catches files changed while it was not running. 0 never rescans. |
| Leave files younger than | 1 second | A file is added only once it is this old, so a file still being written is not read half done. |
| Folders to skip | None | Folders inside the output folder that are never added to the gallery, such as temp. |

**Import**

| Setting | Default | What it does |
|---|---|---|
| Files at once | 4 | How many files are copied at the same time when importing another ComfyShelf. More is faster over a slow network with many small files. |

### Gallery

In Settings, Gallery.

**Viewer**

| Setting | Default | What it does |
|---|---|---|
| Full screen fills the monitor | On | Full screen fills the whole monitor. Off fills only the browser window. |
| Play videos at once | On | Videos start playing when they are opened. |
| Loop videos | On | Videos start again when they end. |

**Scores**

| Setting | Default | What it does |
|---|---|---|
| Automatic scores | Off | Gives every image predicted stars, from a model that judges how good a picture looks. Your own stars always come first. |
| Threads | 4 | Processor threads used for scoring. More is faster but leaves less for everything else. |
| Star cuts | 4.5, 5.2, 5.8, 6.4 | The predicted score an image needs for 2, 3, 4 and 5 stars. Raise them to give fewer stars. |

**Pages**

| Setting | Default | What it does |
|---|---|---|
| Rows per page, at least | 10 | When the gallery is grouped or in a Matrix, a page holds at least this many rows. |
| Cards per page, at least | 200 | When the gallery is grouped or in a Matrix, a page holds at least this many cards, adding rows until it does. |

**Prompts**

| Setting | Default | What it does |
|---|---|---|
| Similar prompts | Off | Prompts that differ by at most this many characters are shown as one prompt. 0 keeps every prompt apart. |

**Similar images**

| Setting | Default | What it does |
|---|---|---|
| Content | 75 | How close an image must be in what it shows to appear under Similar content. Higher shows fewer, closer images. |
| Composition | 70 | How close an image must be in its layout and shapes to appear under Similar composition. Higher shows fewer, closer images. |
| Same picture | 80 | How close an image must be to count as the same picture, such as an upscale or a small edit. Higher shows fewer, closer images. |

### New task

In Settings, New task.

**Seeds**

| Setting | Default | What it does |
|---|---|---|
| Random seeds | 10 | How many random seeds New task offers to start with. |
| Seed range | 1-100 | The seeds New task offers to start with when seeds are typed as a list, such as 1-100. |

**Window**

| Setting | Default | What it does |
|---|---|---|
| In More settings | Workflow, Sampler, Scheduler, Shift, Second pass from step, Text encoders, VAE, Colour matching | The settings New task, Enhance and the template windows keep in their More settings window, to keep those windows short. The others are always shown, in the same place for every model. |

### Enhance

In Tools, Enhance.

**Model**

| Setting | Default | What it does |
|---|---|---|
| Default | Automatic | The model used to redraw parts of an image. Empty uses each image's own model. |

**Sampling**

| Setting | Default | What it does |
|---|---|---|
| LoRAs | None | LoRAs added when redrawing. Each image's own LoRAs are used when this is empty. |
| Sampler | Automatic | The sampler used to redraw. Empty uses each image's own. |
| Scheduler | Automatic | The scheduler used to redraw. Empty uses each image's own. |
| Steps | Automatic | The steps used to redraw. Empty uses each image's own. A fast model needs its own few steps. |
| CFG | Automatic | The CFG used to redraw. Empty uses each image's own. A fast model needs CFG 1. |

**Face**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.3 | How much of each face is drawn again. Low keeps the face and adds detail. High can change who it is. |
| Add to prompt | detailed eyes | Words added to the image's prompt while faces are redrawn. |

**Hands**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.4 | How much of each hand is drawn again. Hands often need more than faces to fix their fingers. |
| Add to prompt | None | Words added to the image's prompt while hands are redrawn. |

**People**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.3 | How much of each person is drawn again. Low adds detail. High can change their pose and clothes. |
| Add to prompt | None | Words added to the image's prompt while people are redrawn. |

**Textures**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.35 | How much of the whole picture is drawn again. Low adds fine detail. High changes what it shows. |
| Add to prompt | None | Words added to the image's prompt while textures are redrawn. |
| Scale | 1.5 | The picture is redrawn this many times larger, then brought back to its size. Larger adds finer detail and takes longer. |

**Upscale**

| Setting | Default | What it does |
|---|---|---|
| Model | Automatic | The upscale model. Empty uses the best one installed. A plain resize uses none. |
| Scale | 2.0 | How many times larger the result is. |

### Auto enhance

In Tools, Auto enhance.

**When**

| Setting | Default | What it does |
|---|---|---|
| Mode | Off | Off: nothing happens. Dry run: shows what would be enhanced, without doing it. On: enhances new images that pass Quality. |
| Images | From New task | Which new images are enhanced: only those made from New task, or every new image, including those made in ComfyUI. |
| Preset | None | Sets the steps and checks below for a kind of machine. Each can still be changed afterwards. |

**Quality**

| Setting | Default | What it does |
|---|---|---|
| Stars at least | 3 | Only images with at least these stars are enhanced: yours, else the predicted ones. 0 enhances any image. |
| Aesthetic at least | Any | Only images whose aesthetic score is at least this are enhanced. 0 enhances any image. |
| Prompt match at least | Any | Only images that match their prompt at least this much are enhanced. 0 enhances any image. |
| Best of each batch | All that pass | Only this many of the best images of each batch are enhanced. 0 enhances all that pass. |
| Top % of each batch | All that pass | Only this share of the best images of each batch is enhanced. 0 enhances all that pass. |

**Steps**

| Setting | Default | What it does |
|---|---|---|
| Face | On | Redraws faces. |
| Hands | Off | Redraws hands. |
| People | Off | Redraws each person. |
| Textures | On | Redraws the whole picture larger for finer detail. |
| Upscale | Off | Makes the result larger with an upscale model. |
| Queue at the top | Off | Enhancement jobs go to the top of the queue instead of the end. |
| Keep the originals | Off | The image before enhancement stays in the gallery. Off keeps it only as an artifact of the enhanced one. |

**Model**

| Setting | Default | What it does |
|---|---|---|
| Default | Automatic | The model used to redraw parts of an image. Empty uses each image's own model. |

**Sampling**

| Setting | Default | What it does |
|---|---|---|
| LoRAs | None | LoRAs added when redrawing. Each image's own LoRAs are used when this is empty. |
| Sampler | Automatic | The sampler used to redraw. Empty uses each image's own. |
| Scheduler | Automatic | The scheduler used to redraw. Empty uses each image's own. |
| Steps | Automatic | The steps used to redraw. Empty uses each image's own. A fast model needs its own few steps. |
| CFG | Automatic | The CFG used to redraw. Empty uses each image's own. A fast model needs CFG 1. |

**Face**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.3 | How much of each face is drawn again. Low keeps the face and adds detail. High can change who it is. |
| Add to prompt | detailed eyes | Words added to the image's prompt while faces are redrawn. |

**Hands**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.4 | How much of each hand is drawn again. Hands often need more than faces to fix their fingers. |
| Add to prompt | None | Words added to the image's prompt while hands are redrawn. |

**People**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.3 | How much of each person is drawn again. Low adds detail. High can change their pose and clothes. |
| Add to prompt | None | Words added to the image's prompt while people are redrawn. |

**Textures**

| Setting | Default | What it does |
|---|---|---|
| Denoise | 0.35 | How much of the whole picture is drawn again. Low adds fine detail. High changes what it shows. |
| Add to prompt | None | Words added to the image's prompt while textures are redrawn. |
| Scale | 1.5 | The picture is redrawn this many times larger, then brought back to its size. Larger adds finer detail and takes longer. |

**Upscale**

| Setting | Default | What it does |
|---|---|---|
| Model | Automatic | The upscale model. Empty uses the best one installed. A plain resize uses none. |
| Scale | 2.0 | How many times larger the result is. |

### Convert to video

In Tools, Convert to video.

| Setting | Default | What it does |
|---|---|---|
| Menu | Every family, then Custom | The model families a picture's Convert to video menu offers, in order. Custom holds the workflows you saved that start from an image. A new family is added at the end. |

### Inspect

In Tools, Inspect.

**Engine**

| Setting | Default | What it does |
|---|---|---|
| Allow slow checkers | Off | Lets Inspect use checkers that do not fit in the card's memory or run on the processor. They take minutes per image. |

<!-- settings: end -->

## The .env file

Some choices are made before ComfyShelf starts, so they live in the `.env` file in the ComfyShelf folder instead.
`./shelf` writes this file the first time it runs, and `./shelf` commands change it for you. Edit it by hand only
for the rarer options below, then run `./shelf` again.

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
