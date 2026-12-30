---
title: New task
group: Making
order: 10
---

# New task

**New task** queues new images and videos. The **+** beside ComfyShelf's name starts one from nothing, in a few steps:

1. Choose what it starts **From** and what it goes **To**. **Text** needs only a prompt. For **Image or video**, press
   **Choose from the gallery...** for a file you already have, or **Upload...** for one on your device. ComfyShelf
   sees which of the two it is. A video can only become another video. An extension can add to
   **To**: with the 3D models extension, an image can become a **3D model**.
2. For a video, trim it first if you only want a part of it. Drag the handles on the strip of frames, then press
   **Trim and continue**. **Skip** goes on with the whole video. The Trim extension adds this step, and
   [Videos](video.md) describes the strip.
3. For a file, choose what to do with it, such as change it with a prompt, enhance it, or extend a video. This step is
   skipped when there is only one choice.

A file chosen from the gallery stays in the gallery. An image you upload here is for this task. It does not go to your gallery. What is made from it keeps it, under
**Started from** in the side panel. The image does go to the gallery in three cases:

- You tick **Also keep the image in the gallery**.
- You choose to enhance the image itself. The enhanced image is then in the gallery, with the original kept behind it.
- The file is a video. A video is always added to the gallery, and the box says so. What is made from the video
  (a longer one, an upscaled one) takes its place there, and the original is kept behind it.

An uploaded image that no task was started from is deleted after a week.

New task then opens for that kind of job. It offers every model that can do it, whatever its family, and picking a
model brings the workflow that suits it. It starts on a model you have. When you have none, it offers the files to
download.

![New task, opened from an image](../images/new-task.webp)

You can also open New task from an image (right click, Space on the selected image, or the side panel), from a
prompt in the filters, or from the live preview of the running job. The window starts with the settings of that
image, and every field can be changed:

| Field | What it offers |
|---|---|
| Family | Narrows the models to one family, and starts on one of its models. **Any** lists them all |
| Model | Every checkpoint and diffusion model the engine has, GGUF files too, grouped by family |
| Workflow | The workflows that fit the model, in **More settings**. It follows the model, so it rarely needs changing. "This image's" reuses the image's whole workflow |
| Prompt | The image's prompt. A negative prompt shows only where the workflow uses one. A workflow for another family keeps its own negative prompt |
| Size | The image's size. For a model of another family, the same shape at that family's usual size. A workflow that sets sizes in more than one place, such as an upscale or a resize, changes them all in step |
| Settings | Only the ones the workflow has: steps, CFG, guidance, a video's length |
| More settings | A small window for the settings changed less often: sampler, scheduler, shift, text encoders, VAE |
| LoRAs | The image's LoRAs. Add any LoRA the engine has, remove one, or change a strength |
| Seeds | The same seed, a number of random seeds, or a range such as `1-100, 250` |
| Collection, tags, other attributes | The source image's values, unless changed here |

**More settings.** Settings that rarely change from one job to the next wait in their own window, so New task stays
short and looks the same for every model. Enhance and the template windows, such as Extend, do the same. The button
says how many of them you changed.

You choose which settings go there in Settings > New task > Window, under **In More settings**. A setting left out
is always shown in the window itself.

**Then enhance.** New task can enhance each new image after it is generated, with the steps of Enhance, such as
Face or Upscale. Pick the steps under **Then enhance**. The size line beside the field says the size the image will
have once enhanced, so a larger result is never a surprise. Leave every step off to keep the image as generated.

**Images that were enhanced.** An image that was enhanced is reproduced from its generation, not from the whole
workflow that enhanced it. The size field shows the generated size. Click **As the image was** to pick the same
enhance steps again.

**Choices in a prompt.** Text in braces with options split by `|`, such as `a {red|blue|green} car`, picks one
option for each job, as ComfyUI's own page does. Each job makes its own picks, and the same job always makes the
same ones. Choices can be nested. The picks apply where the workflow types the prompt into a text encoder; the
finished images keep the prompt as it was picked.

**Workflows with more than one prompt.** Some workflows have a prompt for each pass, for each part of a video, or
for a face fix. New task shows the main prompt first. The arrows above it go to the others, each named after its
node. A change to one prompt applies to that prompt only. The side panel shows them the same way.

**Workflows with two passes.** Some workflows sample in two passes, each with its own model, such as Wan 2.2's high
noise and low noise models. For these, Settings shows the total steps and the step where the second pass starts.
Below them, **Passes** shows the settings of both passes together, or of one pass alone. With **Both**, a field shows
the value the passes share, or Varies, and a change applies to both passes. The seed applies to the first pass. A
second pass that adds no new noise does not use a seed.

**Wan 2.2 models in pairs.** A Wan 2.2 model comes as two files, one for high noise and one for low noise. Pick the
high noise file as the model, and the second pass uses its low noise file. The two files must have the same name
except for the word that tells them apart, such as `High` and `Low`, `H` and `L`, or `high_noise` and `low_noise`.
Without a low noise file of that name, the second pass keeps the workflow's own. Some finetunes have the 4-step
speed LoRA merged in. With those, unlock and remove the workflow's lightx2v LoRAs in New task.

A Wan model starts either from text (T2V in its name) or from a picture (I2V). New task warns when the model and the
workflow start from different things.

**Families.** A model's family comes from its folder, such as `SDXL/`, `Pony/` or `Flux.2/`, then from its file
name. Set it by hand in Library > Models when ComfyShelf guesses wrong.

**Family folders.** Models are kept in a folder per family, such as `checkpoints/SDXL/` or `loras/Pony/`. When
ComfyShelf starts, a model sitting directly in `checkpoints/`, `diffusion_models/` or `loras/` moves into its
family's folder, if its family is known. Files you keep in folders of your own are left where they are.

- A file whose family is unknown stays where it is. Set its family in Library > Models and it moves at the next start.
- When the family's folder already holds the same file, the extra copy is removed.
- When it holds a different file with the same name, neither moves. Library > Models lists these files.
- A file in `checkpoints/` that holds only a diffusion model, with no VAE and no text encoder, goes to
  `diffusion_models/` instead. Sites often label these files as checkpoints.

Workflows and images made before a move keep working. ComfyShelf finds the file under the same name in its new folder.

**Deleting a model.** Root can delete a model file in Library > Models with the bin at the end of its row. The file is
removed from the models folder for good. Images made with it stay in the gallery. A model that queued jobs still
need cannot be deleted until those jobs are cancelled or done.

**Put aside.** The **–** button in the window's header puts a task aside, and a pill at the bottom left brings it back.
Tasks stay as you left them when the browser reloads the page, as it does with a tab left in the background. They are
gone once you close them, or the browser's tab.

**Your own workflows.** A workflow saved on the Canvas is offered in New task, under **Custom** in the Workflow list. It
opens in the same form as ComfyShelf's own: the prompt, the size, the settings, the LoRAs and the seeds. The list shows
the ones that suit the model's family and the kind of task, such as text to video. They are yours alone. Other users
see their own.

A saved workflow is not listed when it needs something New task has no place for. That is a video, more than one
sound file, more than one picture, or a mask. Nor is one that uses the models of two families, or a model whose family ComfyShelf does
not know. Open those on the Canvas.

**Workflow files.** The 📂 button opens any API-format workflow from ComfyUI's `user/default/workflows/` folder. A
workflow made for another family than the model's is refused. **Save to … workflows** keeps the workflow as one of the
family's own.

**LoRAs.** Each LoRA has a strength for the model. In a workflow that loads a checkpoint, a LoRA also has a
strength for the text encoder, shown as CLIP. A family's own speed and quality LoRAs, such as DMD2 for SDXL, are
offered as buttons beside **Add LoRA**. A LoRA with a lock is one the workflow is built on, such as the speed LoRA of
a 4-step video. Click the lock to be able to change or remove it.

**Trying other models.** Each model starts with the steps, CFG and LoRAs that suit it. Your prompt, size and seeds go
along. What you changed for a model is kept while the window is open: pick the model again and your changes are back.

**Nothing is generated twice.** A job that would generate an image that already exists is skipped, whether the
image is in the library or in the trash. So is a job that is already queued. The line beside **Queue** counts each
of these. Random seeds keep going until the asked number of new seeds is found.

New task opened without an image starts with the collection and tags picked in the gallery filters.

**Several images at once.** Select images, then choose New task from the right-click menu, the selection bar, or
the Space key. You can also pick Images: Selected or All shown inside the window. In the Queue tab, the same works
for selected jobs. The result is the same as opening each image alone and making the same changes.

- A field shows the value all the images share. Where they differ, it shows Varies.
- Only the fields you change apply to every image. Everything else stays as each image has it: its prompt, size,
  model, settings and LoRAs.
- LoRAs offer three choices: each image's own, the listed LoRAs added to each image's own, or the same list for
  all. With a template for all of them, such as Convert to video, the images' own LoRAs do not apply: the task uses
  only the LoRAs listed.
- Collection, tags and other attributes are locked until a prompt field is changed. Then a value given here goes
  to every new prompt. Emptying a field that shows Varies goes back to each source's own.
- A prompt field that varies has Prepend and Append. The text goes before or after each image's own prompt.
  Typing in the field instead gives every image that prompt in place of its own. Emptying it goes back to each
  image's own.
- The seed options work per image. This same seed keeps each image's own seed. A range like 1-10 gives every image
  those seeds. Seeds already generated or queued are skipped, as for one image.
- A job that several images would queue is counted once.
- With another model for all, a different family's images get that family's native size.

Images that cannot be generated again are counted, with the reason.

## The prompt helper

The prompt helper writes prompts for you. Describe what you want in any language, as plainly as you like. A small
language model in the engine writes the English prompt the model family reads best.

| Style | For | How it writes |
|---|---|---|
| Sentences | Z-Image, Flux, Qwen-Image, Chroma and others with a language model as text encoder | Detailed plain sentences: subject, setting, light, kind of picture |
| Tags | SDXL and SD 1.5 | Short comma-separated phrases, the most important first |
| Video | Wan 2.2 | The scene, then the motion in order, then the camera |

The language model is Qwen3-4B, from the file `qwen_3_4b.safetensors` in `text_encoders`. Z-Image uses the same
file. When it is missing, the prompt helper offers to download it.

When root offers other language models, the prompt helper has a second list, **Written by**. *On this machine*
waits for a card to be free. A language model server answers without that wait. A cloud model answers at once, and
sends your words to a service on the internet. See [Who writes](instructions.md#who-writes).

**In New task**, pick **Rewrite...** in **Start from**, beside the prompt, and click **Apply**. Type your words,
check the style, and click **Rewrite**. Edit the result if you like, then click **Use** to put it in the prompt.

## Where the prompt starts

**Start from**, beside the prompt, sets the prompt in one step. Pick an option and click **Apply**.

| Option | What the prompt becomes |
|---|---|
| The image's prompt | The prompt of the image New task opened from |
| Empty | Nothing, to write your own |
| Rewrite... | The prompt helper's rewrite of your words, for the chosen model |
| Describe the picture... | A description of the picture, written by a language model that can see it |

An image made with SDXL or SD 1.5 has a prompt of tags. A model that reads sentences, such as a video model or Flux,
follows tags poorly. So when New task opens such an image with a model that reads sentences, the prompt starts empty.
The image's tags show in the empty field until you type.

**Describing a picture** takes a language model that can see. ComfyShelf uses LTX-2's text encoder,
`gemma_3_12B_it_fp4_mixed.safetensors`, or MiniMax H3's, when the engine has one. When neither is there, the window
offers the first to download. A description takes a few seconds and says what is visible: the subject, the
setting, the light and the style. For a video that starts from the picture, add what moves and how the camera moves.

**For many prompts**, select them in Library > Prompts and click **Rewrite...**. Each result can be corrected. **Keep
all** keeps them, and **Copy all** copies them, one per line.

**It learns from you.** Every prompt you use or keep is remembered with what you asked for. The next rewrites in
the same style are shown your closest past corrections as examples. A correction you make once is followed from then
on.

**In workflows**, ComfyShelf's templates "from your words" write each model's prompt with the prompt helper. The
written prompts show on the canvas. A style node there may contain `{learned:tags}` (or another style's name): when
the job is queued, ComfyShelf puts your past corrections there.

**Instructions...** shows what the language model is told for the chosen style, and lets you change it or add a style of your
own. See [Instructions](instructions.md).

## Putting a task aside

The **–** button at the top right of New task, Enhance or a template's window puts the task aside. The window closes
and a pill at the bottom left of the page stands for it. Click the pill to open the window again, as you left it.
The **×** on the pill closes the task, and asks first when your changes would be lost.

You can open other windows while tasks wait aside, and put several aside. Opening a pill while another task's
window is open puts that task aside in its place.

A prompt the prompt helper is writing goes on while its task is aside. The pill says **Writing the prompt…**, then
**Prompt ready**. Closing the helper's window before it answers cancels its job.
