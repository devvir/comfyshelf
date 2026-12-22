# ComfyShelf reference

Everything the app does, in detail. For an overview, see the [README](../README.md).

## The gallery

ComfyUI writes the settings of every image into the image's file. ComfyShelf reads them when it scans the output
folder, so each image can be found by its model, LoRAs, seed, steps, CFG, sampler, scheduler and prompt.

### Grid and Matrix

- **Grid** shows every image the filters pick, or the images of one prompt. The images can be grouped by
  prompt, model, LoRA, CFG, steps, seed, sampler or scheduler.
- **Matrix** lays the images out in rows and columns, such as models down and seeds across. Rows and columns each
  take up to three fields. With two fields, every combination of their values is one row or column.

The navigator in the toolbar steps through the prompts. In the Matrix it lists only the prompts that have more than
one value to set side by side. Beside it are buttons to go back to all images, to copy the prompt's hash and to filter by the prompt.
Each view remembers its own prompt, and the Matrix remembers the rows and columns chosen for each prompt.

### Sorting

**Sort** picks the attribute the images are sorted by, and the arrow button beside it the direction. The solid arrow
is the direction in use. **Generated**, descending, shows the newest first. The list offers Generated, Dimensions,
Collection, Prompt, Model and LoRA, the sampling settings under **Sampling**, and your own attributes under
**Attributes**. Prompt sorts by the prompt's text, and Collection by its name. Numbers sort
by value. Text sorts in natural order, so `img2` comes before `img10` and `1.1` before `2`. Images without a value
come last either way, and images with the same value show the newest first. An attribute with several values per
image, such as LoRAs, sorts by its lowest value when ascending and its highest when descending.

**Rows.** A grouped Grid and the Matrix sort their rows too. Each row takes its place from one of its images: the
one at the edge the order starts from. With Generated descending, the row with the newest image comes first. With
Generated ascending, the row with the oldest image comes first. Inside a row, the images follow the same order.
When the sort is one of the row's own fields, such as Prompt for rows by prompt and steps, the rows with the same
value stay together. Among them, the other fields go in their own order, for example 8 steps before 10.
Columns keep the order of their values. An image still being generated counts as the newest, so its row moves to
the top as soon as the job starts. Rows that change places slide to their new place, and the one that rose glows
briefly.

**Custom.** A grouped Grid and the Matrix also offer **Custom** in the Sort list, to put rows in any order, for
example to see two rows next to each other. Each row's name then has a grip: drag it up or down, or focus it and
use the arrow keys. In the Matrix the columns have grips too, dragged left or right.
Hold a row near the top or bottom of the gallery, or past it, and the gallery scrolls to reach rows out of view.
The further past the edge, the faster it scrolls.

- The rows you have placed come first, in your order. Rows you have not placed follow, the newest first. New rows
  therefore appear after the ones you arranged.
- Inside a row, the images show the newest first.
- The order is kept on this device, separately for each choice of row fields and column fields. Picking another
  sort and then Custom again brings it back.
- Custom keeps up to 1,200 rows in order.

**Row names.** Each part of a row's name is on a line of its own: the prompt's hash, its name, the model, and each
LoRA. In the Matrix the names stay at the left edge while the table scrolls sideways, and the images pass under
them. Once the first column of images reaches the left edge, the names fold to a narrow strip: one line per row field,
written upwards. Point at the strip to see the whole name. Scrolling back unfolds them.

A page holds whole rows, never part of one. Rows are added until the page has at least 10 rows and at least 200
images. Both numbers are your own settings, under Settings > Gallery > Pages.

**Similar images.** Right-click an image and choose **Similar** to see the images that look like it, the closest
first. There are three ways to compare:

| Measure | Finds |
|---|---|
| Content | The same subject, style and mood, whatever the pose or framing |
| Composition | The same layout, pose and colours, such as one seed with other settings |
| Same picture | Re-runs, enhanced versions and copies of one image |

Similar is a view of its own over the gallery. It compares the image with every image of your space, whatever the
sidebar's filters say, and the filters wait as they were. The toolbar shows the image being compared, the measure,
and a slider for how close an image must be to stay in view: 100 is identical, 0 lets everything through. The ×
beside the slider, or the browser's Back, returns to the gallery as it was, on the page it was on.

The side panel has a **Similar** group for the image shown: how many images are close to it by each measure. Click
a number to open them.

The slider starts at your own setting for each measure, under Settings > Gallery > Similar images. ComfyShelf
prepares each image for comparing in the background, as it arrives. A percentage beside the slider means the library
is still being worked through. Content compares what automatic scores keep of each image, so it is offered only
once images have been scored.

**Similar prompts.** A prompt changed by a dot or a word is a different prompt, so it gets a row of its own. To keep
such variations together, set Settings > Gallery > Prompts > Similar prompts to the number of characters two prompts
may differ by. Prompts that close then share one row wherever the gallery arranges images by prompt: Group by prompt,
and the Matrix's rows and columns. The row carries the name of its oldest prompt, followed by how many similar
prompts it holds.

The setting is your own and starts at 0, which keeps every prompt apart. Filters, the prompt navigator and stacks
always work with exact prompts. With Stack by set to prompt, the variations of one image inside a row fold into one
card.

### Filters

The gallery filters, beside the images, filter by any attribute. Filters select like a file manager:

| Action | Result |
|---|---|
| Click | Picks that value alone |
| Ctrl+click | Adds or removes a value |
| Shift+click | Picks a range, in filters shown as a list. In a search's list, adds the value and keeps the list open to pick more |
| Enter | Picks the first match: the value typed, when it is in the list |

Long lists show the values used most recently. Type in a filter's search field to find any other value.

**Numbers and ranges.** Seed, Steps and CFG also take what you type, whether or not any image has it. Type a value,
a range such as `2-8`, or several separated by commas, such as `2-8,100,2300-2400`, then press Enter. Each becomes
a pill. A value or range no image has gives an empty gallery.

**Any or all.** An image can have several tags, several LoRAs, or several values of an attribute of your own that
takes several. Those filters have a switch at the right of their title: **||** shows images with any of the picked
values (the default), **&** images with all of them. A filter of something an image has one of, such as Steps,
always shows images with any of the picked values: no image has two.

**Generated** filters by day: today, the last 7 or 30 days, or between two days. The filters' column can be
resized.

### Typing to find

Every search box and filter list matches what you type the same way. Every word typed must appear, in any order
and any case. A word with a slash matches the parts of a name or folder in order, and each part can be the start or
any piece of its part. `out/dre` finds `outdoors/dresses`, and also `outdoors/summer/dresses`.

The filter lists also match letters typed in order, such as `odrs` for `outdoors`, after every closer match. The
closest match is listed first, and Enter takes it.

### Prompts

Every prompt has a short hash. The side panel shows the hash of the image's prompt. Click the hash to see that
prompt's images, or type a hash in the search box.

A prompt can be given a name. Double-click the prompt in the Prompt filter, or press F2 on it. Prompts without a name
are marked "unnamed" and counted at the top of the Prompt filter. In the Queue tab, a waiting job's prompt can be
named before its images exist.

### Collections and tags

A prompt has a collection and tags, and every image of the prompt has them too. The collection is `default` unless
another is given. A slash makes a folder, as in `outdoors/park`. An image can have values of its own, see
[Attributes](#attributes).

Set them in the side panel, or with **Attributes...** in the image menu or the selection bar. The gallery filters list the
collections and the most recent tags. Picking a collection shows it and everything under it. With two or more tags
picked, the gallery shows images with any of them; the switch in the filter's title (and the top bar) offers all of them instead. New task starts with the collection and tags that are picked.

### Selecting and the image menu

A click on an image opens its side panel. To select an image, move the pointer over it and click **Select**, which
appears in its bottom right corner. Click it again to take the image out of the selection.

Ctrl+click also adds or removes an image. While Ctrl or Shift is held, **Select** stays hidden and a click anywhere on the image selects. Shift+click selects the rectangle of the grid between the first image and
the one clicked: its rows and its columns, not everything in between.

A click on a stack opens it, to select among its images. **Select**, Ctrl+click or Shift+click on a stack selects
the stack whole. A click between the images, or Esc, clears the selection.

The bar that appears with a selection has
**Multi-select: Block or Rows**. Rows makes Shift+click select everything from the first image to the one clicked, in
reading order. Attributes, Collection and Delete are on the right click. A right click opens the image menu:

| Entry | What it does |
|---|---|
| New task | Generates new images from the selected ones |
| Enhance | Face, Hands, People, Textures, Upscale or Everything |
| Show only | Filters by this image's prompt, model, LoRA, seed and so on |
| Prompt | Copies the prompt, its hash or the seed |
| Open, Copy path, Delete | Act on the file |

### Stacks

**Stack by** puts the variations of one picture on one card. Pick up to two fields, such as CFG and seed. Images
that differ only in those fields become one stack, with the first image on top.

- Hold the pointer on a stack for two seconds, or long-press it, to preview its images on a grid.
- Click the stack to pin the grid open. The grid then works like the gallery, limited to the stack's images. It has
  its own zoom. The pin in its header, Esc or a click outside closes it. New images of the stack appear in the open grid as
  they are generated, including the image in progress.
- The arrow keys walk through a stack on their way. Reaching a stack opens its grid, each press moves to the next
  image, and moving past the last image closes the grid and goes on to the next card. A grid you pinned yourself
  keeps the arrows inside until you close it. The pin in the header pins a grid that the arrows opened.
- **Layer** shows one value at a time in every stack, such as each CFG in turn.

### The side panel

A click on an image, or Enter, opens the side panel, over the right side of the page. It shows the image and what is known about it.

The image zooms with the wheel or a pinch and pans with a drag. Its top right corner has the −, + and Reset
buttons, **Full screen** and **Open in a new tab** (the image file itself).

**Full screen** shows the image or video over the whole screen. Previous, Next and the other buttons stay, and so
do the keys, so you can go through many images or videos without leaving it. Esc or **Exit full screen** returns to
the panel. Full screen fills the monitor. To fill only the browser window, turn off **Full screen fills the
monitor** in Settings › Gallery › Viewer.

A video's card shows a frame from a third of the way in, so a video made from a picture shows its motion, not the
picture it started from. Its side panel has a **Frames** strip right under the player: frames spread evenly through the
video. A press on the strip takes the video there, paused.

A video plays at once, loops, and starts muted. Once you turn the sound on, the next video plays with sound too.
Settings › Gallery › Viewer can turn off playing at once and looping.

The details start with the stars and the **+** button, which opens New task for this image. Below them are these
groups, each of which you can fold:

| Group | What it shows |
| --- | --- |
| Attributes | The prompt's attributes, then the image's own |
| Model | Family, model and LoRAs |
| Sampling | Seed, steps, CFG, sampler. For a workflow with two passes, each pass's steps, sampler, CFG and model |
| Prompt | Hash, positive and negative text, filters by this prompt |
| Artifacts | What the image was made from, and the pictures kept on the way (see [Artifacts](#artifacts)) |
| Similar | How many images look like this one |
| File | Size, path and checksum |
| Full graph | The whole workflow |

Each tab has its own side panel. The Queue's opens from the button at the end of a job's row, and a job with no
picture yet shows only its details. Changing tabs puts the panel aside; it is there again when you come back.

### Stars

Give an image one to five stars in the side panel or with the keys 1 to 5. The same number again removes them.
Stars stay with the image when its file is moved or scanned again. Each space has its own stars. Filter by
them in the sidebar.

**Automatic scores** are off until switched on in Settings > Gallery. The first time downloads a model of about
1 GB from Hugging Face. Every image then gets predicted stars, drawn outlined until you give your own. Giving the
same number confirms them. The Stars filter can count all stars, only yours or only the predicted ones. The side
panel shows the score and how well the image matches its prompt.

### Deleting and the trash

**Move to trash** (or the Delete key) moves the files to the trash. Each image keeps its stars, tags and settings
there. To see the trash, turn on **Trashed** and turn off **Kept** in the Images filter. A right click on an image
there offers **Restore** and **Delete**. **Empty trash** deletes everything in the trash.

**Delete** removes the files for good, and it cannot be undone. To delete an image without sending it to the trash
first, hold a key while you right click, and **Delete** appears under **Move to trash**. Holding Shift while you
choose **Move to trash** deletes too, and so does Shift+Delete on the keyboard.

| | Key to hold with the right click |
|---|---|
| Windows, Linux | Shift, Ctrl or Alt |
| Mac | Shift or Option |

Firefox shows its own menu on Shift + right click. Use Ctrl or Alt there.

When the last image of a prompt is deleted and no job is queued with it, the prompt's collection, tags and other
values are deleted with it. When no image or queued job is left in a collection, ComfyShelf offers to delete the
collection.

The Images filter has three switches, and any of them can be on:

| Switch | Shows |
|---|---|
| Kept | The images in the library, and the image being generated. On by default. |
| Queued | The jobs waiting in the queue, as the images they will generate. |
| Trashed | The images in the trash, greyed out. |

With **Kept** and **Trashed** both on, the trash shows among the other images. Restore and Delete
work on them there too. An image in the trash is greyed in the side panel as well. Hover over it to see it in
colour.

### Queued jobs in the gallery

The image being generated is in the gallery while **Kept** is on, with its live preview. When it arrives, the image
takes the card's place. **Open in canvas** on its card opens its workflow and follows the job as it runs: the node
at work is outlined, the sampler shows its preview, and each output node shows what it made.

**Queued** in the Images filter also shows the jobs waiting in the queue, as the images they will generate. It is
off by default. These cards have their settings and their prompt's collection and tags, so the filters apply to
them, and each card sits where its image will: in its row and column, and in its place in the order. A right click
on one opens its job's menu, or the menu for every selected job when several queued cards are selected. Stars
given to a queued job go to its image. Delete on queued cards cancels their jobs, after asking.

Queued cards are added to the page you are looking at. They do not count as images, so the number of images and
the number of pages stay the same with **Queued** on or off.

The collections and tags lists include values that so far only queued jobs have. You can filter by a new
collection right after queueing jobs for it.

### Opening an image in ComfyUI

Drag an image, a queue row or the live preview onto the canvas. The workflow opens in a new tab named after it.
Hold Alt while dropping an image to get a Load Image node instead.

### Keys

Every key has a control on screen as well.

| Key | Action |
|---|---|
| Arrows | Move the current card |
| Shift+arrows | Select |
| Enter | Open the side panel |
| F | Full screen, or back to the panel |
| Space | Open New task. With a video in the side panel: play or pause |
| K | Play or pause a video |
| M | Turn a video's sound on or off |
| Shift+← and Shift+→ | With a video in the side panel: a second back or forward |
| Home | Back to the start of a video |
| Delete | Delete |
| 1 to 5 | Give stars |
| PageUp, PageDown | Next or previous layer of the stacks |
| Ctrl+Enter, Shift+Enter in New task | Queue at the end, or at the top |

### Where the files go

New images are moved into their space's folder (see [Users and spaces](#users-and-spaces)), then into a folder
named after their collection:

```
output/:root:/images/<collection>/<hash>.png
```

Videos and 3D files go to `videos/` and `3d/` the same way, and a shared space uses `output/<space>/`. The file
name comes from the file's content. The model and settings are not in the path, because the filters find them.
Changing a collection moves its images at once. A second copy of a file goes to `output/.trash/duplicates/`.

## Attributes

Everything an image can be filtered by is an attribute. Some come from the image's file and never change: the model,
LoRAs, seed, steps, CFG, sampler, scheduler and prompt. Others are given by people: the collection, tags and stars.
The app also keeps a few of its own, such as when an image was generated.

**Settings > Attributes** has three parts:

- **Modules** (root). Attributes come in modules. The built-in ones can be switched off, except those the app needs.
  A single attribute can also be switched off for everyone, while the rest of its module stays on. Its values are
  kept and come back when it is switched on again. The prompt, the collection and the Images filter always stay on.
  Root can install more modules, see below.
- **Your attributes** (root). Define an attribute of your own, such as a Style with the choices anime and photo. Give
  it a name and a type, and say whether it is set on the prompt, so that every image of the prompt has it unless the
  image has its own. A number or a rating takes a lowest and a highest value. Its name, its choices and whether it is
  set on the prompt can be changed later; its values stay. Deleting an attribute deletes every value given to it.
- **Where each shows** (each user, for themselves). Drag a row to change the order. The order is the same wherever
  attributes are listed. Each attribute can be switched on or off in these places:

  | Place | Meaning |
  |---|---|
  | Gallery filters | A filter beside the gallery |
  | Menu entry | An entry of its own in the image menu. The attribute is then not in the Attributes window |
  | New task, canvas | Given before generating. Only attributes set on the prompt can be |
  | Matrix, group | A row or column of the Matrix, and a field to group or stack by |
  | Cards | Shown on the gallery's cards |

  Every place an attribute can work in is a choice, even when it starts off. A card's caption shows the prompt,
  model, LoRAs, seed, steps, CFG, sampler and scheduler at first. Dimensions and LoRA strength can be added, and
  any of them taken away. Dimensions and LoRA strength can also be gallery filters. Dimensions lists the ten most
  used sizes and finds the others by searching. LoRA strength takes values and ranges, such as `0.2` or `0-0.3`,
  and shows the images with a LoRA at one of those strengths.

  The side panel shows every attribute. The Auto enhance filter cannot be moved or hidden. It appears last among the
  filters once Auto enhance has decided on at least one image.

Types to define an attribute with:

| Type | Filter | Given with |
| --- | --- | --- |
| Text | Pick values by searching | A text field with suggestions |
| Folder path | Pick a folder, with everything below it | A text field, `/` between folders |
| Labels | Pick values; images with all of them or any | Pills |
| Choice | A chip for each value | A list of the choices |
| Number | Pick values by searching, or type values and ranges (`2-8,100`) | A number field |
| Rating | A chip for each value | Stars |
| Yes or no | Two chips | A checkbox |

**Giving attributes.** Attributes... in the image menu or the selection bar opens one window with a field for each
attribute. When the selected images have different values, the field says Mixed. Only the fields you change are
saved.

**Overrides.** A collection and tags belong to the prompt. Setting them changes every image of that prompt. To give
some images different values, press Override beside the field. The field is then marked Override, and the prompt
keeps its own values. In the side panel an overridden value has a mark beside it. Hover over the mark to see the prompt's value. **Use prompt value** removes
the override. Other attributes belong to each image, so they have no overrides.

**Queued jobs.** Attributes... in the Queue tab gives a collection, tags and the other attributes set on the prompt
to the jobs' prompts. A job cannot override its prompt. An attribute that belongs to one image, such as a rating,
is given once the image exists.

A value in the side panel opens the same window for that attribute alone, and so does its own menu entry. The
filter icon beside a value, such as a collection or tags, adds it to the gallery filters, keeping the values
already picked. Attributes are also given at creation, in New task and on the canvas. Values belong to a space,
like the images.

**At creation.** A collection, tags and the other attributes set on the prompt are given to the prompt as soon as
the job is queued. The queue, the gallery filters and the images all show them at once. Overrides are given only to
finished images.

In New task, these fields show the values the new images will get. They are locked while the prompt is the source's,
because changing them would change every image of that prompt. Editing the prompt makes a new prompt and unlocks
them. If the edited prompt already exists with other values, New task asks before queueing, since queueing changes
them for its existing images. A value set in the canvas's output node changes the prompt's.

**Installing a module.** A module is a .zip file. Install it from a file or a link in Settings > Attributes. A
module runs its own code in ComfyShelf, on the server and in the page, so install only modules from people you trust.
Removing a module removes its attributes. Values already given to them stay, and come back if it is installed again.
Writing a module is in [modules.md](modules.md).

## On a phone

The page lays itself out for a narrow screen, and the tabs sit along the bottom.

| On a computer | On a phone |
|---|---|
| The gallery filters | **Filters** opens them as a sheet |
| Ctrl+click to select, in the gallery and the queue | **Select**, then tap |
| Right click | Long press, anywhere a right click shows a menu |
| Shift+click on Queue, to queue at the top | The arrow button beside **Queue** |
| Hold the pointer on a stack | Long press unfolds the stack, a tap pins it |
| Grid or Matrix, Group by, Stack by | **Arrange** shows them. The button counts the ones set |
| The card size slider | **−** and **+** set how many images go across |

Images show two across unless changed. The side panel and every window fill the screen. In the side panel, swipe left or right
across the picture for the next or previous image. Swipe up or down for the image below or above, as the arrow
keys do. In the Matrix that is the next row of the same column. Drag the bar under the picture to give the picture or its
details more room. A double tap on the picture, or a pinch in at its natural size, shows the picture alone on the
whole screen, without buttons or details. Swiping still moves between images. Another double tap brings the buttons
and details back.

Zoomed in, a finger moves the picture. Keep going past its edge and the next image comes in, at its whole size. The
**More actions** button beside Close holds everything a right click on the picture offers.

In the queue, tap a job for the bar that moves it, cancels it or starts a new task from it. In Tools, lists show
each entry as a block, so nothing is cut off at the side.

The canvas needs a large screen. Its tab says so and offers to open it anyway.

**Full screen** (the button beside Select, or a pinch out in the gallery) shows the images alone, one per screen.
Swipe up and down to move through them. A pinch in, or the × that a tap shows in the corner, goes back to the
gallery at the image you were on.

On a touch screen there is no Ctrl to add a filter value, so a tap adds it, and a tap on a picked value removes it.
In the Matrix, each row's name sits on a line above the row, so the images keep the screen's width.

The queue shows each job's place, prompt and start time. Open a job's details for its model, settings and seed.
Use Order to sort the list, and tap a job to move or cancel it.

Full screen and the side panel load a lighter picture of each image, sized for the screen. Zooming in loads the image file itself.

## New task

**New task** queues new images. Open it from an image (right click, Space on the selected image, or the side panel), from a
prompt in the filters, or from the live preview of the running job. The window starts with the settings of that
image, and every field can be changed:

| Field | What it offers |
|---|---|
| Model | Every checkpoint and diffusion model the engine has, GGUF files too, grouped by family |
| Workflow | The workflows that fit the model. "This image's" reuses the image's whole workflow |
| Prompt | The image's prompt. A negative prompt shows only where the workflow uses one |
| Size | The image's size. For a model of another family, the same shape at that family's usual size |
| Settings | Only the ones the workflow has: sampler, scheduler, CFG, guidance, steps, shift |
| LoRAs | The image's LoRAs. Add any LoRA the engine has, remove one, or change a strength |
| Seeds | The same seed, a number of random seeds, or a range such as `1-100, 250` |
| Collection, tags, other attributes | The source image's values, unless changed here |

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
speed LoRA merged in. With those, remove the workflow's lightx2v LoRAs in New task.

A Wan model starts either from text (T2V in its name) or from a picture (I2V). New task warns when the model and the
workflow start from different things.

**Families.** A model's family comes from its folder, such as `SDXL/`, `Pony/` or `Flux.2/`, then from its file
name. Set it by hand in Tools > Models when ComfyShelf guesses wrong.

**Family folders.** Models are kept in a folder per family, such as `checkpoints/SDXL/` or `loras/Pony/`. When
ComfyShelf starts, a model sitting directly in `checkpoints/`, `diffusion_models/` or `loras/` moves into its
family's folder, if its family is known. Files you keep in folders of your own are left where they are.

- A file whose family is unknown stays where it is. Set its family in Tools > Models and it moves at the next start.
- When the family's folder already holds the same file, the extra copy is removed.
- When it holds a different file with the same name, neither moves. Tools > Models lists these files.
- A file in `checkpoints/` that holds only a diffusion model, with no VAE and no text encoder, goes to
  `diffusion_models/` instead. Sites often label these files as checkpoints.

Workflows and images made before a move keep working. ComfyShelf finds the file under the same name in its new folder.

**Deleting a model.** Root can delete a model file in Tools > Models with the bin at the end of its row. The file is
removed from the models folder for good. Images made with it stay in the gallery. A model that queued jobs still
need cannot be deleted until those jobs are cancelled or done.

**Workflows.** The 📂 button opens any API-format workflow from ComfyUI's `user/default/workflows/` folder. A
workflow made for another family than the model's is refused. **Save to … workflows** keeps the workflow as one of the
family's own.

**LoRAs.** Each LoRA has a strength for the model. In a workflow that loads a checkpoint, a LoRA also has a
strength for the text encoder, shown as CLIP. A family's own speed and quality LoRAs, such as DMD2 for SDXL, are
offered as buttons beside **Add LoRA**.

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

### Model folders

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

**Setting up a folder.** In Tools > Models, Folders, set the folder and its role under **Folder 2** or **Folder 3**.
Use a folder on the machine, such as `/mnt/storage/models`. ComfyShelf creates the folder when it is on a drive of
its own. A folder on the system disk must exist already, because it could be where a drive that is not mounted
belongs. Your user must be able to write to the folder. Saving restarts ComfyShelf, which takes a moment.

To stop using a folder, clear the field. Its models stay in the folder. Changing the folder moves its models into
the new one. Between two drives this takes as long as copying them. A model the new folder already has is not copied
again.

| Setting (Tools > Models, Folders) | Default |
|---|---|
| Built-in folder: Max size | 0 GB (no limit) |
| Folder 2, Folder 3: Folder | empty (off) |
| Folder 2, Folder 3: Role | Main |
| Folder 2, Folder 3: Max size (mains only) | 0 GB (no limit) |
| Archive models unused for | 7 days |
| Downloads go to | First main with room |
| Verify stored files in the background | off |

**Where models load from.** ComfyUI lists every folder, mains first. A model in two folders loads from the main. A
model in the archive or backup is never missing while its drive is mounted. A job that needs one loads it from there,
which takes longer, and the window that queues it says so. Once the job is sent, the model is copied back to a main
in the background, so the next job loads it quickly.

**Downloads.** New downloads go to the first main that is under its max size, or to the main chosen in **Downloads
go to**. When the chosen folder cannot be reached, they go to the first main with room. A model that any main already
has is not downloaded again.

**Max size.** When a main grows past its max size, the models unused for longest are moved to the archive or backup
until the main is under it. A model's last use is the last image made with any file the job loaded. A model never
used counts from when ComfyShelf first found it, so a model downloaded or copied in is never pushed out before it
had the chance to be used, whatever the date on its file. Models used within **Archive models unused for** always stay. Only
checkpoints, diffusion models and LoRAs are moved this way. With no archive or backup folder, Tools > Models only
warns that the main is full.

**With a backup.** Every model in the mains gets a copy in the backup, made in the background. A model taken out of
a full main is only deleted from the main, once the backup holds the same file. Bringing it back is a copy.

**With an archive.** The space is divided. A model taken out of a main moves to the archive, and one brought back
leaves the archive.

**By hand.** Tools > Models shows each model's size, its folder and when it last made an image. Root sees a button
on each model's row to move it to the archive or backup. Models only there are listed under **In the archive** or
**In the backup**, with **Restore**. A model that a queued job needs is not moved.

**Always keep.** The pin in a model's row keeps it in its main, whatever the max size. Pinning a model that only the
archive or backup has copies it back to a main at once. When the models marked Always
keep alone take more than a main's max size, Tools > Models shows a warning.

**Model folders of node packs.** Every folder in the built-in folder is a model folder, including those node
packs make (such as `ipadapter`). Folders 2 and 3 use the same names. A models folder copied whole into the archive
or backup (`backup/models/loras/...`) is shown with **Move into place**.

**Checking files.** ComfyShelf reads the first few kilobytes of each stored file, where the file says how long it
should be. A file shorter than that was cut short while being copied, and is never brought back. Tools > Models lists
it with **Find in Explore** and **Delete**. Before deleting a
model from a main, ComfyShelf reads both copies whole to make sure they are the same file.

**Verify stored files in the background** reads every stored file whole once, when nothing else is waiting. This
takes hours for a large backup, so it is off by default. A file that cannot be read is shown in Tools > Models with
the reason.

**When a drive is not there.** Folders 2 and 3 hold a marker file named `.comfyshelf-folder`. Do not delete it.
ComfyShelf uses a folder only where it finds the marker, so a drive that is not mounted is never mistaken for an
empty folder. Moves wait until the drive is back, and Tools > Models says the folder cannot be reached. Root also
gets a notification, once each time this happens while moves are waiting. The drive can be mounted after ComfyShelf
has started.

On the command line, `./shelf folder 2 /mnt/storage/models backup` does the same as the setting.

### Enhance

Right-click an image (or the side panel's image) and choose **Enhance**. An enhancement is a light second pass over
the image itself. The result is a new image under the same prompt.

| Enhancement | What it does | Needs |
|---|---|---|
| Face | Finds each face and redraws it larger | Impact Pack, Impact Subpack, `face_yolov8m.pt` |
| Hands | The same for hands | `hand_yolov8s.pt` |
| People | The same for whole people, along their outline | `person_yolov8m-seg.pt` |
| Textures | A low-denoise pass over the whole image, at 1 to 2 times its size | nothing |
| Upscale | A larger image, through an upscale model or a plain resize | an upscale model, optional |
| Everything | Face, Hands, People and Textures, one after the other in one job | as above |

When something is missing, the window says what, with a link. Everything leaves out Hands or People when their
detector is not installed.

The window sets everything for that run:

- **Model**: each image's own, or one checkpoint for all.
- **Sampler, Scheduler, Steps, CFG**: each one set, or left empty for each image's own. A distilled model needs its
  own few steps and a low CFG: set them here, or as defaults.
- **Each step**: denoise, words added to the prompt, and the detector when there are several.
- **Upscale**: off unless you turn it on. Face, Hands, People, Textures and Everything can upscale the result, with
  the scale and the upscale model you pick.
- **Images**: this one, the selection, or everything shown, up to 1000. A batch keeps each image's seed. Finished
  images are skipped.

Tools > **Enhance** holds the defaults the window starts with. Ctrl+click in the menu queues at once with those
defaults; Shift+click queues at the top.

An enhanced image goes to the collection of its source and has the same tags. It also says how it was enhanced,
in **Enhanced**: `face`, `people`, `everything`, and with upscaling `face-upscaled`. The Enhanced filter in the
sidebar appears once an image has a value. Use it to compare the results of one way of enhancing. New task opened
from an enhanced image does not carry the value.

**An enhanced image is described as its original is.** When the original was generated from a prompt, the enhanced
image shows the original's prompt, model, LoRAs, seed, steps, CFG, sampler and size. The enhancement's own seed and
settings do not replace them. So the two images sit in the same row and column of the gallery and the Matrix, and
differ only in **Enhanced**. When originals stay in the gallery (**Keep the original**, see [Artifacts](#artifacts)), stack by
**Enhanced** to fold an original and its enhanced versions into one card.

The file carries the whole workflow: the generation, followed by each enhancement. **Full graph** in the side panel
shows it, and **Open in canvas** opens it. Run as it is, it makes the enhanced image again from nothing. The file's
real size, after any upscaling, is under **File** in the side panel.

This applies to images that began as a generation from a prompt. An image that began from another picture, or one
enhanced before this was added, is described by its own enhancement as before.

**Inpaint** draws part of an image again. Unlike the other enhancements, it queues nothing. It opens the canvas
with a workflow that loads the image and keeps the image's model, LoRAs, prompt and settings.

1. On the **Image to inpaint** node, click **Mask...** and paint over the part to draw again.
2. Change the prompt or the denoise if you like. Denoise starts at 0.8. Lower values stay closer to what was
   there.
3. Click **Run**. Only the painted part changes. The rest of the image stays exactly as it was.

Once the enhanced image arrives, the original is kept as its artifact (see [Artifacts](#artifacts)). It leaves the
gallery, unless **Keep the original** was on in the Enhance window.

### Converting pictures to video

A picture's menu has **Convert to video**, with a few ways to turn it into a video. Hover an entry to read what it
does. Picking one opens New task with that template, for the picture or for every picture selected. Each picture
becomes the first frame of its own video.

The window works as New task always does. The prompt starts as the picture's own: say what moves and how the camera
moves. In a batch, a prompt typed once goes to every picture. Seeds, collection and tags are set as for any task, and
files the template needs are offered for download. A hundred pictures of one collection are a hundred videos from
one prompt, queued at once. The template decides the model: every picture uses the template's, whatever model made
the picture.

Some templates write their prompts for you. A story in 3 parts has one box, **Your words**: write the whole story
there, in any language. The prompt helper splits it into parts and writes a prompt for each part.

#### Long videos

**Long video, a prompt per part** and **Long story from your words** make a video of any length from a picture. The
video is made in parts of about five seconds. Each part continues the motion of the part before and keeps to the
picture, so faces and clothes stay the same even when they are out of view between parts. These templates use Wan 2.2
with the Stable Video Infinity 2.0 Pro LoRAs, which are offered for download like any missing file.

New task shows **Parts** for these templates, with the length of the video beside it. Four parts make 19 seconds, and
twelve make about a minute. The first template has a prompt for each part: describe what happens in that part. The
second splits your story into as many parts as chosen. Each part takes about as long as one Wan 2.2 video.

**Long video with sound (LTX-2.5)** makes the sound with the video: voices, the place, music. Its parts are 8 seconds
long, and each starts from the last frames of the part before, so the motion goes on without a cut. Each part has its
own prompt. A face that leaves the frame for long may come back a little different, so for the same person
throughout, use the Wan 2.2 long video.

**Long video with sound (MiniMax H3)** makes the whole video and its stereo sound as one, about five seconds at a
time, each stretch blended into the next, so there are no seams. Describe the whole video in order in one prompt.
Eight parts make about 30 seconds, and seventeen about a minute.

The templates that make a few seconds with sound, **LTX-2.5, with sound** and **MiniMax H3, with sound**, show
**Seconds** in New task.

To make an existing video longer while keeping who it shows, use **Extend, same person** in the video's Enhance menu.
The new part keeps to the video's first frame, so start the video on a frame that shows the person well.

The entries are yours to change in Tools > **Convert to video**:

- Drag an entry to move it in the menu, and edit its name and the description shown on hover.
- **Add a template** lists every template that takes one picture and makes a video, ours and yours.
- An entry removed leaves the menu. With no entries, the menu has no Convert to video.

Each user has their own list. It starts with Wan 2.2 entries (4 steps, more variety, a story in 3 parts, and the two
long videos), and two entries each for LTX-2.5 and MiniMax H3, with sound.

### Trimming a video

The Frames strip has a handle at each end, as a phone's video editor has. Use it to cut a video to the part you
want. It is the way to make a video end on its best frame before extending it.

1. Drag the handles. The player shows the frame each handle is on, and the part outside is dimmed.
2. For the exact frame, **‹** and **›** move the last handle you touched by one frame.
3. Click **Trim**. **Reset** puts the handles back at the ends.

The line beside the buttons says how long the kept part is.

The trimmed video takes the original's place in the gallery, with its stars, tags and prompt. The original is kept
as its artifact, **Before trimming**, so **Restore** brings it back.

### Enhancing a video

A video's **Enhance** menu lists the templates that work on a video. The picture enhancements above are not there,
since they do not work on a video.

| Entry | What it does |
|---|---|
| Extend | Five more seconds after the end of the video, from a prompt |
| Fix colours | Colours that faded or drifted brought back to those of the first frame |
| Fix face | One face drawn again in every frame as it looks in the first frame; nothing else changes |
| Replace person | One person drawn again in every frame as they look in the first frame |
| Redraw | Sharper detail: the video redrawn at a low denoise, at up to 720p, like a hires pass for a picture |
| Smoother motion | Twice the frames, at twice the frame rate |
| Slower | Slow motion without stutter, up to four times slower |
| Upscale 2× | The video twice as large, nothing drawn again |

Upscale 2× makes the video larger but adds no detail. Redraw adds detail, and can make the video larger at the same
time. For a video whose colours faded, use Fix colours before Redraw.

Each entry opens a window with the settings on the template's box. Change any of them, then **Queue**. The result is
a new video, and the video it came from stays as it is. A result of an entry with no prompt of its own, such as Fix
colours or Upscale 2×, shows the original's prompt, model and settings. **Open in canvas** shows the whole template with the video
in it. Ctrl+click in the menu queues at once with the template's settings; Shift+click queues at the top. With
several videos selected, the same settings go to each one.

Seeds work as in New task. **Random seeds** queues that many jobs, each with a new seed, to pick the best take. A
list such as `42` or `40-45` queues one job for each seed, to make a part again exactly. **Retry extension** also
offers the seed the extension was made with.

**Extend** starts its prompt from the latest prompt the video was made with. Extend a video, look at the new part,
and extend the result again: a long shot grows part by part. Each part starts from the last frame of the part
before, so faces can drift over many parts. Colours do not: each new part is matched to the colours of the video's
first frame. The parts already made are copied into the longer video as they are, never encoded again, so a video
extended many times keeps their quality. **Colour strength** sets how far, and 0 turns the matching off. For a video made before its colours
were matched, use Fix colours first. Extend before smoothing or slowing a video, because the new
part is made at 16 frames a second.

When the longer video arrives, the video before it becomes its artifact (see [Artifacts](#artifacts)). It leaves
the gallery, unless **Keep the original** was on in the Extend window. A video
made by extending another has two more entries in its Enhance menu:

| Entry | What it does |
|---|---|
| Retry extension | Opens Extend for the video before, with this extension's prompt and settings and a new seed. This extension stays |
| Undo extension | Puts the video before back in the gallery and moves this extension to the trash |

Takes of the same video sit side by side in the gallery, each with the earlier versions as its artifacts. Keep the
one that works and delete the others. Extending from the canvas does not keep the video before.

### Fixing a face

Over several extensions a face slowly changes. A video's Enhance menu has two ways to fix that.

**Fix face** draws one face again in every frame, as it looks in the video's first frame, and keeps every other
pixel of the video: clothes, hands, what the person does and the background. Use it to keep a face the same.

**Replace person** draws the whole person again, face, body and clothes, from their pose in each frame. It follows
the motion, but not what happens to clothes: a jacket taken off is not kept. Use it to put someone else in a video.

1. Click the face (or, for Replace person, the person) on the first frame shown in the window. A ring marks the
   click, and a second click moves it. ComfyShelf then shows who was found: the person stays bright and the rest
   of the frame dims. If the wrong person is bright, click again somewhere else on them.
2. Check the prompt. It starts as the video's latest prompt.
3. Click **Queue**.

The result is a new video at the same size, frame rate and sound. A video of any length is done in one job, in parts
of 81 frames, each part continuing the one before. **Longest side** sets the size the face or person is drawn at;
the result is scaled back to the video's own size. With Fix face, only the face comes from that size: the rest of
each frame is the video's own.

| | Fix face | Replace person |
|---|---|---|
| What is drawn | The face only | Face, body and clothes |
| Kept as it was | Everything but the face | The background and the motion |
| Models | Wan 2.1 VACE (over 30 GB to download, held in half that), a speed LoRA, SAM3 | SCAIL-2 (about 16 GB), its quality LoRA, a speed LoRA, SAM3, CLIP vision |
| Longest side, by default | 832 pixels | 896 pixels |

A face turned away from the camera has nothing to draw, and Fix face leaves it as it is. Both follow the person with
SAM3, which comes with ComfyUI. The window offers the model files the engine lacks.

A template you make can be in these menus too. See "Templates that work on a picture or video" in
[development](development.md).

### Automatic enhancement

Tools > **Auto enhance** enhances the best new images without being asked. Each new image is judged once it has
a score (see Automatic scores, under Stars), and an image that passes gets its enhancement queued.

| Setting | Meaning |
|---|---|
| Mode | Off, On, or **Dry run**, which marks the images that would pass and queues nothing |
| Images | Only images from New task, or every new image |
| Preset | CPU only, Balanced, GPU fast or GPU quality. A preset sets every setting on the page |
| Stars, Aesthetic, Prompt match at least | The minimums an image must reach. 0 means any |
| Best of each batch, Top % of each batch | Only the best images of one New task pass, once all of them are done |
| Steps | Face, Hands, People, Textures and Upscale, each on or off, with its own settings |

Under the minimums, a line says how many of the last 200 images would pass, and why the others would not. Only
images that arrive after Auto enhance is switched on are judged. An enhanced image is never judged again.

Each decision is kept with its reason. The **Auto enhance** filter lists the images by decision:
enhanced, below the minimums, waiting, would pass, not queued or skipped. The side panel shows the decision and offers **Enhance anyway**.
Giving an image fewer stars than the minimum cancels its enhancement while the job is still waiting.

### Model families and the Workflows tab

ComfyShelf knows the open text-to-image families that ComfyUI has a template for. Among them are SD 1.5, SDXL
(with Pony V6, Illustrious and NoobAI), SD 3.5, Flux, Flux.2, Chroma, Z-Image, Qwen-Image, Krea 2, AuraFlow,
HiDream, Lumina 2, Anima and Kandinsky 5. The Workflows tab shows the full list.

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

**The live preview** opens at the bottom right the first time your jobs run. Minimised, it stays minimised until
you open it again, also after a reload. Minimised, it still says what the engine is doing: Loading model, Encoding
prompt, Sampling with its step (such as 4/20), VAE decode, Saving, or the name of any other node that is running.
Hold the pointer on the preview to see the
running job's settings. Click the preview to open the image in the side panel. Stars and attributes given there
are applied when the image arrives.

Right after you open the preview, or click it, the preview has the keyboard, and an outline shows it. Esc
minimises it, Enter opens the running job in the side panel, and Space starts a new task from it. A click or a key
anywhere else gives the keyboard back to the page.

## The machine's load

The top bar shows how busy the machine is: the share of its processors in use, the memory in use, and the swap in
use when the machine has swap. A figure turns red when it is high. The figures update by themselves every two seconds.

To hide them, turn off **Show CPU and memory** in Settings, ComfyUI, Machine. They are also hidden in a narrow window.
Each card's own memory is shown in the Queue tab.

## The Queue tab

ComfyShelf keeps the queue itself and hands the engine one job at a time (one for each card, on a machine with several GPUs). The queue survives a restart of the
engine or of ComfyShelf.

The tab shows the running job with its progress, then the waiting jobs, then the finished ones. A failed job shows
its error. Each row has the prompt, model, LoRAs, size, settings and seed. ▸ opens a job's details, and a double
click opens New task from the job.

| To | Use |
|---|---|
| Select jobs | Click, Ctrl+click, Shift+click, Ctrl+A, or a group's header |
| New task from jobs | Space, a double click, or **New task...** in the selection bar |
| Cancel jobs | Delete, or Cancel in the selection bar |
| Sort the list | Order, or a column header. Sorting changes the list, not the queue |
| Filter and group | By prompt, model, LoRA, family or seed |
| Remove duplicates | **Remove N duplicates**. A job that repeats a job ahead of it is marked *repeat* |
| Give a collection and tags | **Attributes...** |

The list shows 100 jobs per page. Selecting, filtering and grouping cover the whole queue.

The Prompt column shows a prompt's collection, or its text when it has none. Sorting by Prompt follows what the
column shows, then the prompt itself, as the gallery sorts prompts. The jobs of one prompt stay together.

**Root also runs the queue.** These controls are root's alone:

- ▶/⏸ pauses after the running job is done. ■ stops now, and the running job goes back to the top.
- Top, Up, Down, Bottom, a drag or Alt+↑/↓ move the selected jobs. The selection moves as one block.
- Each job shows how long it should take and when it should start. The estimates come from how long earlier jobs
  with the same model, size and steps took. A job with nothing to go by shows `?`.

**Other users** see only their own jobs, as waiting or running. They can add jobs and cancel their own.

**ComfyUI's own page** is on the engine's port, on this machine only. Run `./shelf comfyui` to get its link. The
link holds the engine's key, so do not share it. The browser keeps the key after the first visit.

**Jobs queued in ComfyUI's own page** show their settings and the time they have run. ComfyUI sends progress and
previews only to the page that queued a job. A preview for those jobs needs
[ComfyUI-bleh](https://github.com/blepping/ComfyUI-bleh), with `publish_last_preview: true` in its
`blehconfig.yaml`.

### A machine with several GPUs

On a machine with two or more graphics cards of the same maker, `./shelf` sets up one engine for each card. As many
jobs run at once as there are cards. Nothing has to be set, and workflows stay as they are.

ComfyShelf chooses which waiting job each free card takes. It aims to finish the queue sooner, so jobs do not always
run in the order shown:

- A card takes a job it already has the model for, so models are loaded less often.
- A job that needs more memory than a card has free goes to a card with room.
- A job that runs out of memory on one card is tried once on a card with more room.
- A job passed over many times is taken next.

A job taken ahead of others says why in the Queue, for example *Same model*.

Root sees each card above the queue, with what it is doing and how much of its memory is free. Root can also keep
waiting jobs for one card: right click the jobs, then **Run on**. **Any card** frees them again.

**Stopping one card.** The button beside a card above the queue stops that card's engine, for example to use the
card for something else for a while. The job running on the card goes back to the front of the queue, and the other
cards carry on. The same button starts the card again.

**Choosing the cards.** Tools > ComfyUI lists every card of the machine. Untick a card and press **Use these
cards** to run ComfyShelf without it. ComfyShelf restarts, and running jobs go back to the queue. The same list has
each card's engine log. From a terminal, `./shelf cards` lists the cards, `./shelf cards 1` uses only the first,
and `./shelf cards all` uses every card.

**Every card on one job (experimental).** Turn on **Every card on one job** in Settings, ComfyUI, Several cards. A
job that is alone in the queue, with nothing running, then uses every card at once, which can make it up to twice
as fast. The Queue shows **Every card** on such a job, with the reason *Alone in the queue*.

- It only helps a job with CFG above 1. A job with CFG 1 runs on one card as before.
- With two or more jobs waiting, each card takes its own job, which finishes the queue sooner.
- The cards must be of one kind.
- Short jobs stay on one card: see **Only for jobs longer than**.
- ComfyUI documents this for matching NVIDIA cards. On other cards it may not work. A job that fails this way runs
  again on one card, and ComfyShelf waits five minutes before it tries every card again.

While the setting is on, root sees **Every card** beside the cards above the queue: *Ready*, or *Not available*
with the reason when the pointer is on it.

| Setting (Settings, ComfyUI, Several cards) | Default |
|---|---|
| Prefer the loaded model | On |
| Look ahead | 20 jobs |
| Passed over at most | 10 times |
| Set a card aside after | 3 failures in a row |
| Try the card again after | 60 seconds |
| Every card on one job | Off |
| Only for jobs longer than | 20 seconds |

A card whose engine keeps failing is set aside and tried again later. Its jobs go to the other cards meanwhile.

To keep a card for other programs, write the numbers of the cards to use in `.shelf/engine/cards` (for example
`1`), then run `./shelf` again.

### Side engines

A side engine is a small second engine on a card, beside the card's main one. Side engines run Inspect jobs that use
Counts alone. Those jobs then never wait behind a long job, and a long job never waits behind them.

**Side engines per card** in Settings, ComfyUI, Inspect is **Auto** at first. Auto starts side engines when Counts
jobs are queued, and stops them five minutes after the last one. It adds them a few at a time, as long as the card
has memory to spare and the machine has RAM to spare. It measures what each one really takes from how the free
memory fell when it added the last ones, once each of them has finished a job, so another program using the card
is taken into account. A side engine holds about 2 to 3 GB of the machine's memory while it works. When the
machine or the card runs short of memory, Auto stops some at once. On a card that
also makes images, it keeps free what that card's last job needed.

Counts runs its detectors on the engine's card, and on the processor only where the card cannot run them. Reading
each picture and preparing it for the detectors still takes the processor, so each side engine uses one processor
thread, and Auto runs at most as many side engines as the machine has threads, less two for everything else.

With a card for Inspect (below), Auto runs side engines on that card only. Without one, it runs them on every card.
**Off** runs none, and a number runs that many on every card, whether jobs are queued or not.

While at least one side engine runs, the cards' main engines leave Counts jobs to the side engines. When none runs,
the main engines take those jobs as usual.

Inspect runs with Counts and another checker stay on the main engines. There, Counts decides which images the other
checker looks at.

**A card for Inspect.** On a machine with several cards, set **Card for Inspect** to a card's number. While Inspect
jobs wait, that card runs only Inspect jobs, and the other cards run everything else. When no Inspect job waits, the
card runs any job again. A job the card is running when Inspect jobs arrive finishes first.

With Auto, Counts then runs on as many side engines as that card has room for, and the other checkers on its main
engine at the same time.

| Setting (Settings, ComfyUI, Inspect) | Default |
|---|---|
| Side engines per card | Auto; or Off, or 1 to 16 on every card |
| Card for Inspect | 0 (none) |
| Images per Inspect job | 1, up to 64 |

**Images per Inspect job.** Each job has a fixed cost: handing it and its images to the engine, and reading the
results back. For a quick checker like Counts that cost can be most of the time. Checking several images per job
pays it once for all of them. If one image of a job fails, the whole job fails, and its images can be checked again.

`./shelf` sets up 16 side engines per card. To set up more, write `SIDE_MAX=24` in `.env`, then run `./shelf` again.

## The Canvas tab

The Canvas tab is ComfyShelf's own editor for ComfyUI workflows. It works like ComfyUI's page.

**Opening a workflow.** Open a saved workflow, a template, or a file. The file can be JSON, or a PNG that carries a
workflow. An image from the gallery opens from its menu, or by dropping it on the canvas.

**Editing.** Nodes can be wired, added, muted, bypassed, copied, pasted, grouped, coloured and resized. Add a node
with the search, or by dropping a link on the empty canvas. Every change can be undone. Selected nodes can become
a subgraph and back, and a subgraph opens on a canvas of its own. A node that loads an image takes an upload and a
painted mask.

**Running.** Run shows each node's progress, the sampler's preview and the images the nodes generated. The count
beside Run repeats the run, and the seeds move on each time. A job opened from the queue or from the card of the image being generated
shows the same while it runs.

**Missing nodes and models.** When the workflow needs something the engine lacks, a notice over the canvas lists
it. Missing node packs can be ticked and installed from there. Installing rebuilds and restarts the engine. For a
missing model, the notice offers a model you already have, the workflow's own link, a search in the model sources,
or a link you give.

**Templates.** The list has ComfyUI's templates that can run on this machine, ComfyShelf's own, and yours. Export >
Save as template adds the open workflow to yours.

A template opens on a page of its own first. The page says what the template is for and lists its stages, the model
files it uses, and any nodes that are not installed. Each model file is marked Here or Missing, with a download link.
**Open** puts the template on the canvas and offers the missing models for download.

ComfyShelf's own templates cover the everyday jobs, each ready to run, with the passes people usually combine by hand:

| Group | Templates |
|---|---|
| Basics | A simple image. Two passes with two models. Image to image |
| Image | SDXL or Z-Image: generate, hires pass, upscale. SDXL people with faces and hands repaired. Z-Image from your words, in any language |
| Edit | Fix faces and hands. Inpaint. Outpaint. Edit a picture with words (Qwen-Image-Edit). Remove the background |
| Upscale | A picture with an upscale model alone, or with an SDXL pass that adds detail. A video |
| Video: Wan 2.2 | Text to video. Image to video, fast or with more variety from seed to seed. First frame to last frame. A longer video in parts. A story in 3 or 10 parts from your words. Extend a video. Keep a person the same through a video (SCAIL-2). The 5B model at 720p |
| Video: Wan, specialised | A picture brought to life with a camera move you choose (Fun Camera). Restyle a video by its outlines (Fun Control). A picture that talks or sings along with a sound (S2V), or speaks a recording (InfiniteTalk). A picture that moves like a video (Animate 2). A video from a reference picture, and outpaint a video (VACE). Motion along paths you set (WanMove) |
| Video: LTX | Video with its sound, from text, from a picture, or from a first and a last frame (LTX-2.5 and LTX-2.3). A picture brought to life on a sound you give, or speaking in a voice you give (LTX-2.3). Fast text and image to video, and a video restyled by its outlines (LTX-2) |
| Video: HunyuanVideo 1.5 | Text to video and image to video at 720p, or at 1080p with its super-resolution model |
| Video: MiniMax H3 | Video with stereo sound from text or a picture, at 20 steps or 8 (FastH3). A new scene with the characters in your pictures. First frame to last frame (Pika H3 Flex) |
| Video: Kandinsky 5 | Text to video and image to video with a small 2B model, prompts in English or Russian |
| Video: any | Smoother motion. Slower motion. Fix colours that fade or drift, matched to the first frame. Redraw a video for sharper detail at up to 720p, like a hires pass (Wan 2.2) |
| Two models | Z-Image composition with an SDXL finish, also from your words. A Z-Image picture animated with Wan 2.2 |

Outside Basics, a template shows as one box, as ComfyUI's own templates do. The box holds the settings people change
most: the prompts, the models, the size and length, the seed, and how much a redraw changes the picture. One seed
drives every pass. The pictures a template reads sit to its left, and what it saves or keeps sits to its right.
**Open** on the box shows every node inside, each stage a named group. The Basics templates show every node, for
learning how a workflow is made.

Most templates keep the picture before each pass as an artifact.

**Where the images go.** A node that saves images has fields for the attributes chosen in Settings > Attributes, Collection and Tags unless changed. The fields are optional and replace ComfyUI's
filename prefix. ComfyShelf names and files the images itself. Leave both empty and the images follow their prompt's
collection and tags. A workflow opened from an image starts with that image's collection and tags.

**Menus.** A right click opens the menu of what is under the pointer: a node, a group, a link's middle dot, or
the empty canvas (Add node by category, Add group, Paste). Selected nodes also get a bar above them: delete,
color, align, group, convert to a subgraph, bypass, run the selected outputs, and the rest of the node's menu.
A node that shows a picture adds Open image, Copy image and Save image to its menu.

**Links.** Let a link go on a node and it joins the node's first matching input. Let it go on empty canvas and a
menu offers a search, a few fitting nodes, and a reroute. Dragged from an output, the nodes listed take it. Dragged
from an input, the nodes listed give it. With Shift held, the search opens at once.

A middle click on a socket adds a reroute beside it, already linked. Deleting a node in a chain keeps the chain
linked where the types match.

**Numbers.** Drag across a number to change it, or use − and +. Click it to type; a sum such as `512*2` is
worked out.

**Keys and gestures.** The canvas follows ComfyUI's. Each key also has a control: the toolbar, the Edit menu or a node's menu.

| Key or gesture | What it does |
| --- | --- |
| Ctrl + drag, Shift + drag | Select every node the box touches |
| Double click on a title | Rename a node or a group; elsewhere on a node's title bar, collapse it |
| Ctrl + click, Shift + click | Add a node to the selection |
| Alt + drag | Leave a copy where the nodes are dropped |
| Space + drag | Move the canvas |
| Double click on the canvas | Search for a node to add |
| Ctrl + Enter, Ctrl + Shift + Enter | Run, run first |
| Ctrl + Alt + Enter | Stop |
| Ctrl + Z, Ctrl + Y | Undo, redo |
| Ctrl + S, Ctrl + O | Save, open |
| Ctrl + C, Ctrl + V, Ctrl + Shift + V | Copy, paste, paste with inputs |
| Ctrl + A | Select all |
| Ctrl + M, Ctrl + B | Mute, bypass |
| Alt + C | Collapse a node to its title |
| P | Pin a node in place |
| Ctrl + G | Group |
| Alt + =, Alt + - | Zoom in, zoom out |
| . | Fit the view to the selection |
| R | Reload the node definitions |
| H, V | Hand (the canvas only pans), select |
| Alt + Shift + M | Show or hide the minimap |
| Middle click on a socket | Add a reroute, linked |
| Ctrl + Up, Ctrl + Down in a prompt | Give the selected words more or less weight |
| Delete | Delete |

**View.** The buttons at the bottom left zoom, fit the view, switch between select and hand, and show or hide the
minimap and the links. Hidden links still work; they are only not drawn.

**Resizing.** Drag any side or corner of a node, selected or not. A node is never shorter than what it shows.

**Seeds.** The button beside a seed sets what the seed does after each run: fixed, increment, decrement or randomize.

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

**In New task**, click **Rewrite...** beside the prompt. Type your words, check the style, and click **Rewrite**.
Edit the result if you like, then click **Use** to put it in the prompt.

**For many prompts**, select them in Tools > Prompts and click **Rewrite...**. Each result can be corrected. **Keep
all** keeps them, and **Copy all** copies them, one per line.

**It learns from you.** Every prompt you use or keep is remembered with what you asked for. The next rewrites in
the same style are shown your closest past corrections as examples. A correction you make once is followed from then
on.

**In workflows**, ComfyShelf's templates "from your words" write each model's prompt with the prompt helper. The
written prompts show on the canvas. A style node there may contain `{learned:tags}` (or another style's name): when
the job is queued, ComfyShelf puts your past corrections there.

To add a style of your own, put a file in the data folder's `prompt_styles/`, written like the files in
`app/prompting/styles/`. A file with the same name as one of ComfyShelf's replaces it.

## Artifacts

An image's artifacts are what it was made from, and the pictures kept on the way to it. They are listed in its side
panel, under **Artifacts**, and a click on one compares it with the image.

| Artifact | Label |
|---|---|
| The picture a job was given, such as the first frame of a video made from a picture | Started from |
| A picture a workflow kept on the way, such as the one before a hires pass | The node's label |
| The original an enhancement started from | Original |
| The video an extension continued | Before extending |

A workflow keeps a picture on the way with a **Keep as artifact** node: wire an image into it and give it a label,
such as "Before hires pass". The pictures are listed in the order the job made them.

**An artifact is a copy with a life of its own.** Being an artifact does not take a picture out of the gallery. A
picture a video started from stays in the gallery, and so does its artifact copy. Deleting the video for good deletes
its artifacts, and the picture in the gallery stays. Deleting the picture leaves the video's artifact. The copy takes
no extra space when the two are on the same drive.

**Nothing is kept for nothing.** An artifact is kept only while its image is in the library or the trash, or its
job is still waiting or running. The artifacts of a job that failed or was cancelled are deleted once the job has
ended and they are an hour old. So are those of an image that was deleted without ComfyShelf knowing. Files in the artifacts folder
that belong to no artifact are deleted too.

**Originals and earlier videos.** An enhanced image takes over the artifacts of its original, so the list runs from the
first step to the last. An extended video does the same with the video before it, and every earlier version is kept.
Each original's label says what was done to it next, such as **Before face** or **Before smoother motion**.

Every window that changes a file, such as Enhance, Extend, Smoother motion or Trim, has **Keep the original**. It is
off by default: the original leaves the gallery and stays as the result's artifact. Turned on, the original stays in
the gallery too. Auto enhance has the same choice in Tools > Auto enhance, **Keep the originals**.

An original or an earlier video has **Restore** under it, which puts it back in the gallery where it was. A video
before an extension also has **Extend from here**, which extends that version again with a new prompt.

A picture kept outside ComfyShelf, on ComfyUI's own page, is saved like any image.

## Comparing two images

Select two images and press Compare in the selection bar or the image menu. Or choose **Compare with...** on one
image and pick the other.

| View | Shows |
|---|---|
| Side by side | Both images. Zooming or panning one moves the other too |
| Slider | One image over the other, with a divider to drag |
| Difference | Black where the images are the same |

The settings that differ, such as the seed, steps or model, are listed. The bar has Swap, Another B, zoom and Fit.

## Inspect

Inspect looks for flaws in generated images: a hand with six fingers, a shadow on the wrong side, an object that
passes through another. Choose **Inspect...** in an image's menu. It works on one image, the selection, or every
image shown, and each image becomes a job in the queue.

### Checkers

Each checker is a different way of looking. You can run one or several.

| Checker | Finds | Needs | Download |
|---|---|---|---|
| MagicAssessor | Every kind of flaw, with its reasoning | A GPU with 20 GB | 15.5 GB |
| Vision model | Whatever you ask about, in words | A GPU with 20 GB (8B) or 11 GB (4B) | 16.3 GB or 8.3 GB |
| Counts | Extra hands and faces | Nothing special | 123 MB |
| HADM | Where body parts are malformed, missing or extra | Installing first; runs on the processor | 2 weight files |

**MagicAssessor** is a vision model trained on 340,000 generated images that people labelled. It reads the image's
prompt too, so a six-armed goddess you asked for is not a flaw. It says what is wrong, but not where. MIT licence.

**Vision model** is Qwen3-VL, asked whether the image has flaws. Its question can be changed in its options, so it
can check things no other checker knows about, such as whether an outfit matches. It is less reliable: such models
tend to notice that something is off, then point to the wrong place or describe a flaw that is not there. Treat its
answers as suggestions. Apache 2.0 licence.

**Counts** finds people, hands and faces with the small detectors Enhance uses. More than two hands per person, or
more faces than people, is flagged. It takes a fraction of a second, even without a GPU. It cannot see a twisted
wrist, and a hand hidden behind someone changes the count.

**HADM** draws a box around each malformed face, torso, arm, leg, hand or foot, and around people with a part missing
or one too many. It looks only at people. It runs in a container of its own, because it needs an older detection
stack than the engine. Root installs it in Tools > Inspect (or `./shelf hadm on`): it is built on your machine from
its authors' repository. It runs on the processor, which takes tens of seconds per image. It uses every core of the
processor. To leave some for other work, set `HADM_THREADS` to the number of threads it may use.

HADM's project has no licence. ComfyShelf does not host or copy it: your machine fetches the code and the weights
from its authors' own links, and uses them as their README describes.

### What is picked

ComfyShelf asks the engine what hardware it runs on. The best checkers that run there at full speed are ticked. The
others are listed with the reason they cannot run, and what you lose without them.

Checkers too big for the GPU, or meant for a GPU when there is none, can still run on the processor. That takes
minutes per image. Root allows it in Tools > Inspect, with **Allow slow checkers**.

A model a checker needs is downloaded from the window or from Tools > Inspect. It goes through the downloads list,
at a fixed version.

### Results

Each image gets two attributes, which work as gallery filters like any other:

- **Checked**: clean or flagged.
- **Flaws**: hands, feet, face, arms or legs, body, posture, anatomy, animals, objects, materials, details,
  proportions, colours, light and shadow, overlapping things, placement, or other.

The side panel's Inspection group shows what each checker said. A wrong flag can be corrected by hand, like any
attribute.

With several checkers, **Flag when** decides. **Any checker flags it** catches the most, with more false alarms.
**All checkers flag it** flags fewer images, and misses more. A checker that did not look does not count.

Vision checkers have **Only images with people**. Counts' people detector decides, and images without people are
not looked at.

### Running again

Each checker remembers which images it has checked, and with which settings. A new run leaves out the checks already
done the same way, so adding a few images to a large collection and inspecting it again checks only the new ones.
Each checker counts on its own: ticking another checker runs that one on every image, and only that one.

When a checker already checked some of the images with other settings, Inspect asks once for the whole run.
**Check again** runs that checker again on those images and replaces its earlier results. **Keep results** leaves
them as they are.

### Defaults

The Inspect window starts as you left it in your last run: the same checkers ticked, with the same models, options
and rule. Each user has their own.

Tools > Inspect sets your defaults, for you alone. Each checker is **Auto** (ticked when it is among the best here),
**Always** or **Never**, with its model and options. The window starts from them before your first run, and again
after you save them.

## The Tools tab

Tools work on your own models, workflows, prompts and engine. Preferences are in Settings, behind the gear.

| Group | Tools |
|---|---|
| Your library | Models, Workflows, Prompts, Clean up |
| Image tools | Enhance, Auto enhance, Convert to video, Inspect |
| The engine | Node packs, Model downloads, ComfyUI (Start, Stop, Restart), Import |

The search above the tools narrows the open tool's list: models, workflows, prompts, node packs, downloads, or the
settings of Enhance and Auto enhance. Every word typed must appear, as in every search (see
[Typing to find](#typing-to-find)). The search stays as you move between tools.

The engine's tools share a bar. It shows the state of the build and its log, and has the Apply button.

### Clean up

Over months of work, a space keeps things no image uses any more: prompts whose images were all deleted, the
collections and tags they had, and the stars and other values of deleted images. **Clean up** lists them by kind,
with how many there are and the first names.

An image keeps what it uses while it is in the space at all: kept, in the trash, missing its file, being made, or
waiting in the queue. A collection whose images are all in the trash still shows 0 in the sidebar, but Clean up keeps
it, because restoring them puts them back there. Empty the trash first to have it cleaned up.

A prompt's collection is also cleaned up when every image of that prompt was moved to another collection. The prompt
then takes the collection its images are in, so its next images go there too. A prompt's tags are cleaned up when
every image of that prompt has tags of its own.

Each kind has its own Delete button, and **Delete all unused** deletes every kind at once.
ComfyShelf asks before deleting. Clean up works on the space you are in.

Root also sees **Unfinished downloads**: model downloads that stopped and were never finished. Their files stay in
the models folder for a retry and can be several GB each. One button deletes them all.

## Access

### Signing in

You are root, the owner. On the first visit the page asks for a password. A password is optional while only this
machine can reach the page.

- Settings > Access sets, changes or removes root's password. Changing or removing a password asks for the current
  password first.
- With a password set, the page asks you to sign in. A session lasts 30 days.
- A new password signs that user out on every device.
- A password has at least 8 characters.
- After five wrong passwords in a row, signing in waits before the next try, and waits longer each time.
- If you forget root's password, run `./shelf password` on the machine. The command removes the password.

### Who gets in, and how they get there

Two separate settings decide whether a device can open ComfyShelf:

- **Reach** decides who may use this machine's own address: the machine itself, your home network, or anyone.
- **Tailscale** is a private route of its own, for your own devices only. While it is on, your Tailscale devices
  get in from anywhere, whatever Reach says.

**Reach** (Settings > Access, root):

| Reach | Who can open the page at this machine's address |
|---|---|
| This machine only | Browsers on the machine ComfyShelf runs on |
| The local network | Devices on your home network too. Requests from public addresses are refused |
| Everywhere | Any address. Root needs a password |

**The ways to reach the page:**

| Way | Address | Who can use it | Works with Reach |
|---|---|---|---|
| On this machine | `http://localhost:8865` | You, at the machine | Any |
| Your home network | `http://192.168.x.x:8865` (shown in Settings > Access) | Devices on your network | The local network or Everywhere |
| Tailscale | `https://comfyshelf.<your tailnet>.ts.net` | Only your own devices, signed in to your Tailscale account, from anywhere | Any, This machine only included |
| A tunnel such as ngrok, or a port forwarded on your router | A public address | Anyone who has the address | Everywhere only |

Only the HTTPS addresses allow installing the app and sending notifications: Tailscale's, or a tunnel's. See
"Install and notifications" below.

**Which to choose:**

- Only you, at the machine: This machine only, Tailscale off.
- You, from any device at home: The local network.
- You, from your own devices anywhere, with the app installed: Tailscale. Reach can stay as it is.
- Other people outside your home: Everywhere, a root password, and a tunnel. The guest (below) lets visitors in
  without a password, with limits.

**Tunnels.** ComfyShelf does not open your router. With [ngrok](https://ngrok.com) installed, running
`ngrok http 8865` on this machine gives the page a public HTTPS address. ComfyShelf shows it under From outside.
Anyone with that address can reach the page, so visitors through a tunnel count as coming from outside: they get
in only when Reach is Everywhere, and then only with a password or as the guest. A free ngrok address changes
each time ngrok starts.

**ComfyShelf's own services** (the engine, the builder and HADM) answer only on this machine, and only to
ComfyShelf. Each request must carry a key that `./shelf` creates at the first start and keeps in `.env`. Only the
owner of `.env` can read that file. Other users and programs on the machine cannot use the engine or the builder.

## Install and notifications

ComfyShelf can be installed as an app, with its own window and icon, and it can send notifications to your
devices, even while it is closed. Browsers allow both only on a secure address (HTTPS), or at `localhost` on the
machine ComfyShelf runs on. The address on your home network (`http://...:8865`) is not secure, so a phone cannot
install the app from it. Use Tailscale.

**Setting up Tailscale.** Tailscale is free for personal use. It needs a root password.

1. Turn it on in Settings > Access, Tailscale, or run `./shelf tailscale on`.
2. The first time, sign this machine in to Tailscale with the button, or with the link the command prints.
3. If Tailscale says HTTPS certificates are off, turn on HTTPS Certificates on the DNS page of Tailscale's admin
   console, at login.tailscale.com/admin/dns.
4. Install the Tailscale app on your phone or laptop and sign in to the same account.
5. Open the address shown in Settings > Access, like `https://comfyshelf.your-tailnet.ts.net`.

`./shelf tailscale status` says how it is. `./shelf tailscale off` turns it off, and your Tailscale devices can no
longer reach ComfyShelf; the sign-in is kept for next time. Tailscale runs as a container of its own, beside any
Tailscale this machine already runs.

**Installing.** Open the Tailscale address on the device, then Settings > App and notifications, This device,
Install. In Chrome, the menu's Install app does the same. On an iPhone or iPad, use Safari's Share button, then
Add to Home Screen.

**Notifications.** In the same place, turn on Notifications on this device. The browser asks for permission first.
Send a test checks that one arrives. On an iPhone or iPad, install the app first: Apple allows notifications only
in installed apps. While ComfyShelf is open on screen, a notification shows inside the page instead.

Notifications of the same kind add up. A second finished job turns "Job done" into "2 jobs done", with the latest
jobs listed, instead of a second notification. Once dismissed, the count starts again.

Choose what you are told about. Each user chooses for themselves:

| Event | Off unless chosen |
| --- | --- |
| Each job done | yes |
| The queue is done | no |
| Job failed | no |
| Download finished | no |
| Engine stopped | no |

You hear about jobs in your own space and in the shared spaces you are given; root also hears about shared spaces.
Downloads are told to whoever started them. Your devices are listed, and any of them can be removed.

Notifications travel through the push service of each device's browser: Google's for Chrome, Apple's for Safari,
Mozilla's for Firefox. They are encrypted for that device, so the push service cannot read them. Root can turn
this off for everyone: For everyone, Push services.

## Staying in the app

While you work, the browser's own keys and gestures should not take you out of ComfyShelf. Settings > App and
notifications, **Keep browser shortcuts inside ComfyShelf**, is on unless you turn it off. It is kept per browser.

- **Ctrl+F** (Cmd+F on a Mac) goes to the open tab's own search: the gallery's search, the queue's filter, the canvas's
  node search, Explore's search, or the Tools search. On the Start tab it is the browser's search.
- **Back and forward** move through what you opened, in order: the browser's buttons, a phone's back button or
  gesture, the mouse's side buttons and Alt+Left or Alt+Right. Back first closes what is open (a window, the
  filters sheet, the side panel, a pinned stack, the full-screen view), then returns to the tab before. Back stops
  at the first tab you opened; only the browser's own Back button can still leave from there.
- **The address names the tab** (`#tab=gallery`), so a reload, a bookmark or a link opens there.
- **A sideways swipe** on a trackpad does not go back a page.
- **Alt+1 to Alt+9** opens the first to ninth tab.
- **On the canvas**, Alt+T opens a new workflow and Alt+W closes the current one. A workflow with unsaved changes
  asks first.

Some keys only reach the page in the installed app, in its own window. There, Ctrl+W and Ctrl+T do what Alt+W and
Alt+T do, Ctrl+Tab and Ctrl+Shift+Tab move between tabs, and Ctrl+N does nothing. In a browser tab these keys stay
the browser's. Alt+Tab and your system's own keys are never the page's.

## Users and spaces

Isolation between spaces is not complete yet: what is done, the known gaps and the open questions are in
[spaces.md](spaces.md). Read it before sharing ComfyShelf with anyone.

A space is a folder in `output/`. Each user has a space of their own, and root can add shared spaces.

| Space | Folder | Who sees it |
|---|---|---|
| A user's own | `output/:name:/` | That user and root |
| Root's own | `output/:root:/` | Root |
| A shared space | `output/<name>/` | Root and the users it is given to |

Images, filters, counts and jobs belong to the space you are in. The engine, the models, the workflow templates and
the system settings belong to the machine.

**Users** (Settings > Users, root). Add a user by name. The user gets a one-time password, shown once, and sets a
password of their own at the first sign-in. From the same page root can reset a user's password or disable the
user.

**Shared spaces.** Add a shared space and give it to any users. Those users all see the same images there.

**Switching.** A user with more than one space switches between them from the header. Root can switch to any
space. In another user's own space root can look at the images and delete them, and can change nothing else: no
stars, labels, names, uploads or new jobs. Root keeps deletion because root answers for what is stored on the
machine.

**The guest** (Settings > Access, root) exists only while the reach is Everywhere. Anyone who opens the page can
continue as guest without a password. The guest has a space of its own and two limits, both settings: how many
jobs can wait at once, and how many jobs can be queued per day. Turning the guest off, or lowering the reach, ends
every guest session.

## The Manager (engine tools)

The engine is ComfyUI, in a release you choose, with its node packs. Root manages both in Tools.

**Node packs.** Find a pack in ComfyUI-Manager's list, or add one by its git URL. Packs can be updated and
removed, and another ComfyUI release can be picked. The changes are listed until you press Apply. Applying
rebuilds the engine with the changes and restarts it. Any running job is cancelled. A build that fails leaves the
engine as it was, and its log is shown.

**Model downloads.** One search covers the sources chosen in Settings: ComfyUI-Manager's list, Hugging Face and
Civitai. A URL works too. The files download into your models folder.

**Import** copies a ComfyUI install into ComfyShelf from the install's folder, adds another ComfyShelf to this one, or brings in a ComfyUI's queue. See [Run it](#run-it).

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
in Tools > Models.

Some files need an account at the site. Put the site's token in Settings > ComfyUI; both sites give one for free.

Adult content is hidden. Root can allow it in Settings > ComfyUI > Explore. The Explore toolbar then has an NSFW
switch, off until you turn it on, and the browser remembers it. With the switch on, Civitai's models come from
civitai.red, adult ones included. While the setting is off, the switch is not there and everyone sees SFW content only.

## The Start tab

The Start tab is the first page a new user sees. It generates an image from a prompt, a model and a size, without
any setup. **How it's generated** opens the workflow behind it on the canvas.

When no model is installed, the tab offers to download SDXL, to find another model, or to import a ComfyUI
install. Below are popular templates that run on this machine and a short tour of the tabs. The engine's log and the button
that frees the engine's memory are in Tools > ComfyUI.

## Run it

You need Docker: Docker Engine with its compose plugin on Linux, Docker Desktop on macOS and Windows. Then:

```bash
./shelf            # builds and starts everything, then shows what it does; Ctrl+C stops it
./shelf -d         # the same, left running in the background (./shelf stop stops it)
```

Open http://localhost:8865. Everything lives in this folder, laid out as in ComfyUI. There is nothing to
configure and nothing is written outside the folder.

| Folder | Holds |
|---|---|
| `models/` | `checkpoints/`, `loras/`, `vae/` and the rest |
| `custom_nodes/` | Node packs of your own. A pack copied here is built into the engine at the next start |
| `output/`, `input/` | The images, and the files workflows load |
| `user/` | Workflows, and your templates in `user/templates/` |
| `.shelf/` | ComfyShelf's own files: the database, thumbnails and the engine's list of packs |

### macOS and Windows

ComfyShelf works the same on every system. A few things differ because of what Docker can do on each one.

| | Linux | macOS | Windows |
|---|---|---|---|
| Where to run `./shelf` | A terminal | Terminal | WSL (Ubuntu), or `shelf.cmd` |
| GPUs used | NVIDIA, Intel Arc, AMD | Apple silicon | NVIDIA, Intel Arc |
| The engine runs | In Docker | As a program on the Mac | In Docker |

**macOS.** Docker on a Mac cannot reach the GPU, so the engine runs as a program on the Mac itself, on Apple's GPU.
`./shelf` installs it in `.shelf/native`, with every package at a fixed version, and starts and stops it with the
rest. Building it the first time takes a while. Macs with an Intel processor run the engine in Docker, on the CPU.
The Mac needs its developer tools once: `xcode-select --install`.

**Windows.** Install Docker Desktop and turn on its WSL integration for your Linux, or install Docker Engine inside
WSL. Keep the ComfyShelf folder in WSL's own files, not on `C:`, so Docker reads them quickly. `shelf.cmd` runs
`./shelf` in WSL from Windows. Each Intel Arc card gets its own engine, as on Linux. AMD cards are not reached
through WSL, so the engine uses the CPU.

**Docker Desktop and access.** With Docker Desktop, ComfyShelf cannot see which device a request comes from. With
**This machine only**, the page's port is open on this computer alone, and everything works as on Linux. With other
devices let in, this computer counts as one more device: root signs in with a password, and the Local network
setting cannot tell your network from a tunnel to the internet.

**The helper.** With Docker Desktop, a small helper runs on the computer while ComfyShelf runs. It lets the page
change things only the computer can do, such as remote access, Tailscale and the Mac's engine. It answers only
ComfyShelf, on this computer.

### Importing a ComfyUI install

The first visit offers to import an install that ComfyShelf finds. Later, use Tools > Import with the install's
folder, or `./shelf import [FOLDER]`.

- Models and images on the same disk are hard-linked. They use no extra space, and deleting the ComfyUI folder
  later removes nothing from ComfyShelf.
- On another disk the files are copied, after a check that there is room.
- Workflows and input images are copied too.
- The install's node packs are added to the list in Tools > Node packs, to apply when you choose.

Nothing in the ComfyUI folder changes.

### Importing another ComfyShelf

Another ComfyShelf can be added to this one: a laptop's library brought to a new machine, or a friend's images and
models. An import only adds. Nothing in this install is replaced, and nothing in the other one changes.

Both installs must be running, and this machine must reach the other one's page. Open Tools > Import, enter the
other install's page address and root's password there, then press Check.

An address on your own network or on Tailscale is reached with http. Any other address is reached with https,
because root's password and the library cross the internet. A plain `http://` address outside your network is
refused for the same reason.

Check counts what each kind would bring, and what is here already. Each kind has a box. **All**, above them, ticks
every kind that has something to bring, or clears them all:

| Kind | Ticked at first | What comes |
| --- | --- | --- |
| Images and videos | Yes | Each into the space it was in there. A picture already in that space is not added again |
| Artifacts | Yes | The pictures kept on the way to each image, and the originals that Enhance replaced |
| Their details | Yes | Collections, tags, stars, your attributes, prompt names and notes |
| Prompt helper corrections | Yes | Your corrections to the prompt helper's prompts, which later prompts learn from |
| Inspect results and scores | Yes | So the checks do not run again |
| Users and their spaces | Yes | With their passwords. Without them, every image goes into one space you choose |
| Models | Yes | Into the same folders |
| Workflows and templates | Yes | |
| Uploads | Yes | The pictures uploaded to the engine |
| Node packs | Yes | Added to the engine's list. Apply in Tools > Node packs builds them in |
| Generation times | Yes | They make the queue's time estimates better |
| Queued jobs | No | Added at the end of this queue |
| Images and videos in the trash | No | They stay in the trash here |

Where both installs have something different under the same name, a question is shown with a suggested answer:

- A user with the same name: the same person, or two people. The second becomes "Ana (2)".
- A different star rating, collection or other value on the same image: keep this install's, or take the other's.
  Tags and other lists are combined.
- An attribute defined differently: keep this install's, or import the other as a second attribute.
- A model, workflow, template or upload with the same name and other content: keep both, or skip the other's. Kept
  files get "-imported" at the end of their name.
- A node pack at another version: keep this install's, or take the other's.

Import downloads what this install lacks, then adds everything ticked. ComfyShelf keeps working meanwhile. A
stopped import goes on from where it stopped: the files fetched so far are kept.

When ComfyShelf restarts during an import, such as after an update, the import goes on by itself once ComfyShelf is
back. Nothing is added twice. A restart while the other ComfyShelf is still being checked is the exception: check it
again, since its password is not kept.

From the terminal, the same import is:

```bash
./shelf import http://laptop:8865
./shelf import laptop:8865 --only images,details
./shelf import laptop:8865 --also queue,trash
```

It asks for root's password there and asks each question, with the suggested answer as the default. The kinds are
images, details, inspections, users, models, workflows, uploads, packs, times, queue and trash.

Settings, sessions and notification devices are not imported: they belong to each machine.

### Your data in another folder

ComfyShelf keeps everything in its own folder unless you choose otherwise. Your data can live in a folder of its
own instead: on another disk, or in a folder with its own lock that you open only when you want to.

Your data is what you and your users make: the images, videos and 3D files, the uploads, the workflows and
templates, and ComfyShelf's database. The database holds every prompt, tag, star and collection, and the users and
their passwords. Everything else stays in ComfyShelf's folder: the app, the engine, the models and the checkers'
downloads.

The first start asks for this folder. Press Enter there to keep your data in ComfyShelf's folder. To choose or
change it later:

```bash
./shelf data /path/to/folder
```

The command stops ComfyShelf, moves your data into the folder, and starts it again. The folder must be empty, or a
data folder ComfyShelf used before. Run `./shelf data` to see where your data is, and `./shelf data .` to bring it
back into ComfyShelf's folder.

ComfyShelf starts only when the folder is there. If it is locked or on a disk that is not connected, `./shelf` says
so and starts nothing, so no image is ever saved outside it.

| Way to lock it | What it does |
|---|---|
| A folder encrypted with fscrypt (Linux, ext4) | The folder has its own passphrase. It stays locked until you unlock it, even while the computer runs. |
| An encrypted disk or partition | The disk is unlocked separately from the computer's own disk. |

Lock the folder only while ComfyShelf is stopped (`./shelf stop`).

### Commands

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
| `import [FOLDER]` | Imports a ComfyUI install |
| `import ADDRESS` | Adds another ComfyShelf to this one, by its page address. See [Importing another ComfyShelf](#importing-another-comfyshelf) |
| `data [FOLDER]` | Says where your data is, or moves it to FOLDER. See [Your data in another folder](#your-data-in-another-folder) |
| `scan` | Rescans the library now |
| `move --dry-run`, `move`, `undo BATCH` | Files the images into their folders, and undoes one batch of moves |
| `reparse` | Reads the images' settings again after an update |

### The GPU

`./shelf` looks at the machine at each start: Intel Arc, NVIDIA, AMD, Apple silicon, or no GPU. When the hardware changes, the
engine is built again for it. Set `HARDWARE` in `.env` to choose yourself.

NVIDIA cards get one of two PyTorch builds:

| Build | Needs | Chosen when |
|---|---|---|
| Newer (`cu132`) | Driver 580 or later, and an RTX 20 series, GTX 16 series or later card | The driver is 590 or later, or the card's name says so |
| Older (`cu128`) | Any supported card | The driver is older than 580, or the card is a GTX 10 series or earlier |

When `./shelf` cannot tell, it asks once on the first run and keeps the answer in `NVIDIA_BUILD` in `.env`. The
older build runs on every card. `./shelf hardware` says which build is in use.

### New images

A new image shows in the gallery about a second after the engine saves it. The whole library is also rescanned
every 10 minutes, for files changed outside the app. The rescan button at the top right does that at once.

## Settings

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

## Limits

- The gallery shows PNG images, the format ComfyUI's Save Image node writes.
- One sampler per workflow is read. With more, the settings shown are those of the first sampler.
- Videos and 3D files are filed into their folders but are not shown in the gallery.

## Upgrades

A new version changes the database by itself when it starts. Before it does, it keeps a copy of the database beside
it, named `comfyshelf.sqlite.before-<version>-<date>` (the last three are kept). An upgrade that fails changes
nothing. To go back to an older version, put the copy back first: an older ComfyShelf refuses a database that a
newer one has changed.
