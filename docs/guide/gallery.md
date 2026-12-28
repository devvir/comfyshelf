---
title: The gallery
group: Library
order: 20
---

# The gallery

ComfyUI writes the settings of every image into the image's file. ComfyShelf reads them when it scans the output
folder, so each image can be found by its model, LoRAs, seed, steps, CFG, sampler, scheduler and prompt.

![The gallery, with its filters on the left](../images/gallery.webp)

## Tabs

The gallery has tabs, above the images. Each tab is its own look at the library: its own filters, search, sorting,
grouping, view and card size. Use one tab for the videos you are working on and another for a collection, and switch
between them without setting anything again.

| To | Do this |
|---|---|
| Make a tab | Click **+** at the end of the tabs, or press Alt+N |
| Open a tab | Click it |
| Close a tab | Click its **×**, or middle-click it. The last tab cannot be closed |
| Rename a tab | Double-click it, or right-click it and choose **Rename...** |
| Move a tab | Drag it, or right-click it and choose **Move left** or **Move right**. On a phone, hold it for a moment and then drag |
| Close every other tab | Right-click a tab and choose **Close the other tabs** |

A new tab starts as a copy of the tab you were on, and opens at once. It shows the same images, so the tab itself
lights up for a moment to show where it is.

A tab is named by what it shows: its search, or the first filter picked, or "All images". A name you give stays
until you choose **Name by what it shows**.

- A tab you return to shows what it last showed at once, at the page and place you left it, and then reads the
  library again for changes.
- The selection is not kept. Opening or making a tab starts with nothing selected.
- The browser's Back returns to the tab you were on before.
- Tabs are remembered by this browser, for each user, like the rest of the gallery's view.
- Any number of tabs can be open. A tab that is not shown reads nothing and uses no memory beyond its settings.

## Grid and Matrix

- **Grid** shows every image the filters pick, or the images of one prompt. The images can be grouped by
  prompt, model, LoRA, CFG, steps, seed, sampler or scheduler.
- **Matrix** lays the images out in rows and columns, such as models down and seeds across. Rows and columns each
  take up to three fields. With two fields, every combination of their values is one row or column.

The navigator in the toolbar steps through the prompts. In the Matrix it lists only the prompts that have more than
one value to set side by side. Beside it are buttons to go back to all images, to copy the prompt's hash and to filter by the prompt.
Each view remembers its own prompt, and the Matrix remembers the rows and columns chosen for each prompt.

![The Matrix: one prompt, a row for each model and a column for each seed](../images/matrix.webp)

## Sorting

**Sort** picks what the images are sorted by, and the arrow button beside it picks the direction. The solid arrow
is the direction in use. **Generated**, descending, shows the newest first.

The list offers Generated, Dimensions, Collection, Prompt, Model and LoRA, the sampling settings under **Sampling**,
and your own attributes under **Attributes**.

- Prompt sorts by the prompt's text, and Collection by the collection's name.
- Numbers sort by value. Text sorts in natural order, so `img2` comes before `img10` and `1.1` before `2`.
- Images without a value come last in either direction. Images with the same value show the newest first.
- An attribute with several values per image, such as LoRAs, sorts by its lowest value when ascending and its
  highest when descending.

**Rows.** A grouped Grid and the Matrix sort their rows too. A row's place comes from its first image in the
chosen order. With Generated descending, the row with the newest image comes first. With Generated ascending, the
row with the oldest image comes first. Inside a row, the images follow the same order.

When the sort is one of the row's own fields, such as Prompt for rows by prompt and steps, the rows with the same
prompt stay together. Among them, the other fields go in their own order, for example 8 steps before 10. Columns
keep the order of their values.

An image still being generated counts as the newest, so its row moves to the top as soon as the job starts. Rows that
change places slide to their new place, and the row that rose glows briefly.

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

## Filters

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

**Images without a value.** Filters such as Tags, Enhanced, Checked, Flaws and your own attributes start with an entry
for the images that have no value: **no tags**, **not enhanced**, **not checked**. Enhanced and Flaws also have one
for the images with any value. Both can be picked together with other values.

**Generated** filters by day: today, the last 7 or 30 days, or between two days. The filters' column can be
resized.

**Filters for one kind of file.** **Type** lists images, videos or all files. Some filters are only about images,
such as **Checked** and **Flaws**, because Inspect checks pictures only. While videos are listed, those filters are
greyed out and do not narrow anything. What you picked in them stays, and applies again when you list images.

## Typing to find

Every search box and filter list matches what you type the same way. Every word typed must appear, in any order
and any case. A word with a slash matches the parts of a name or folder in order, and each part can be the start or
any piece of its part. `out/dre` finds `outdoors/dresses`, and also `outdoors/summer/dresses`.

The filter lists also match letters typed in order, such as `odrs` for `outdoors`, after every closer match. The
closest match is listed first, and Enter takes it.

## Names

An image or a video can have a name of its own. **Name** is the first row under **Attributes** in the side panel. It shows
the file's hash until you give it one: double-click it, or click the pencil beside it. Empty the name to take it away.

A name is only yours to read. Several files can have the same one, and the hash is still what tells them apart. The file
on the disk is not renamed. To name several files at once, select them and choose **Attributes...**.

The search box finds a file by any part of its name, and lists every file with that name. **Name** is also in the **Sort**
list.

## Prompts

Every prompt has a short hash. The side panel shows the hash of the image's prompt. Click the hash to see that
prompt's images, or type a hash in the search box.

The search box also takes the hash of a file. The side panel lists it as **sha256**, under **File**, and
as the name of a file that has none. Type or
paste all of it, or six characters or more from its start, and the image or video is found whatever its name. The
results that keep that file as an artifact are listed too.

A prompt can be given a name. Double-click the prompt in the Prompt filter, or press F2 on it. Prompts without a name
are marked "unnamed" and counted at the top of the Prompt filter. In the Queue tab, a waiting job's prompt can be
named before its images exist.

## Collections and tags

A prompt has a collection and tags, and every image of the prompt has them too. The collection is `default` unless
another is given. A slash makes a folder, as in `outdoors/park`. An image can have values of its own, see
[Attributes](attributes.md).

Set them in the side panel, or with **Attributes...** in the image menu or the selection bar. The gallery filters list the
collections and the most recent tags. Picking a collection shows it and everything under it. With two or more tags
picked, the gallery shows images with any of them; the switch in the filter's title (and the top bar) offers all of them instead. New task starts with the collection and tags that are picked.

## Selecting and the image menu

A click on an image opens its side panel. To select an image, move the pointer over it and click **Select**, which
appears in its bottom right corner. Click it again to take the image out of the selection.

Ctrl+click also adds or removes an image. While Ctrl or Shift is held, **Select** stays hidden and a click anywhere on the image selects. Shift+click selects the rectangle of the grid between the first image and
the one clicked: its rows and its columns, not everything in between.

A click on a stack opens it, to select among its images. **Select**, Ctrl+click or Shift+click on a stack selects
the stack whole. A click between the images, or Esc, clears the selection.

**Select all**, in the bar or with Ctrl+A, selects the images on this page. When more images are listed, a message
above the bar offers to select all of them, on every page. They are read from the server only when you do something
with them, such as Delete or New task. **Select this page only** goes back to the page's images.

With all of them selected, Ctrl+click an image, or use its Select button, to leave that image out. The rest stay
selected, and the message says how many are. The images of the other pages stay selected as you move between pages,
and so do images that arrive while you work.

The bar that appears with a selection holds what is used most: **New task...**, **Move to trash...**, **Select all**
and **Clear selection**. **More...** opens the image menu for the selection, with everything else. A right click on a
selected image opens the same menu.

The bar also has **Multi-select: Block or Rows**. Rows makes Shift+click select everything from the first image to the
one clicked, in reading order.

The image menu:

| Entry | What it does |
|---|---|
| New task | Generates new images from the selected ones |
| Enhance | Face, Hands, People, Textures, Upscale or Everything |
| Show only | Filters by this image's prompt, model, LoRA, seed and so on |
| Prompt | Copies the prompt, its hash or the seed |
| Open, Copy path, Delete | Act on the file |

## Stacks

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

## The side panel

A click on an image, or Enter, opens the side panel, over the right side of the page. It shows the image and what is known about it.

The prompt is text you can select and copy. Beside **Positive** and **Negative** is a button that copies the whole text.

The image zooms with the wheel or a pinch and pans with a drag. Its top right corner has the −, + and Reset
buttons, **Full screen** and **Open in a new tab** (the image file itself).

The number beside the arrows, such as **100/1000**, is the image's place in the list: its number, and how many images
the gallery lists with your filters. The list counts every page. When you have to stop halfway through a long list,
note the number. A click on it asks for a number and takes you to that image. New images go to the top of a list
sorted newest first, so they move the others down. Sort oldest first to keep the numbers as they are.

**Full screen** shows the image or video over the whole screen. Previous, Next and the other buttons are there, and
so are the keys, so you can go through many images or videos without leaving it. After a moment with nothing done,
the buttons fade away and leave the picture alone. Move the pointer, tap or press a key to bring them back. Esc or **Exit full screen** returns to
the panel. A double click on the image or video does the same, both ways.

A double click on a card in the gallery opens the image or video in full screen at once. Esc or a double click
there returns to the gallery.

A paused video is paused to be looked at. The player's large play button goes away after two seconds, and zooming or
dragging the picture does not bring it back. A tap, a click or a key does.

A video starts as soon as its first half second has loaded. A video made with this version or later starts from
the first bytes that arrive. An older one needs a little longer over a slow connection, because the browser has to
read the end of its file first.

While a video plays, press and hold its right half to play it twice as fast, or its left half to play it at half
speed. It plays as before when you let go.

Zooming a video enlarges its picture inside the player. The player's controls stay where they are. In Firefox and
Safari the whole player is enlarged.

Full screen fills the monitor. To fill only the browser window, turn off **Full screen fills the
monitor** in Settings › Gallery › Viewer.

A video's card shows a frame from a third of the way in, so a video made from a picture shows its motion, not the
picture it started from. Its length is at the top left of the card, such as `5 s` or `1:05`.

A video's side panel has a **Frames** strip right under the player: frames spread evenly through the
video. A press on the strip takes the video there, paused.

A video plays at once, loops, and starts muted. Once you turn the sound on, the next video plays with sound too.
Settings › Gallery › Viewer can turn off playing at once and looping.

The details start with the stars and the **+** button, which opens New task for this image. Below them are these
groups, each of which you can fold:

| Group | What it shows |
| --- | --- |
| Attributes | The prompt's attributes, then the image's own |
| Model | What it does (such as Image to video), its workflow, family, model and LoRAs, and the text encoder, VAE and other files it used |
| Sampling | Seed, steps, CFG, sampler. For a workflow with two passes, each pass's steps, sampler, CFG, model and LoRAs |
| Video | A video's length, frames and frame rate, whether it was made in one go or in parts, and where its sound is from |
| Settings | The other settings of its workflow, such as the megapixels a video was made at |
| Enhancement | What was done to it since, such as Slower or Upscale, with its settings |
| Prompt | Hash, positive and negative text, filters by this prompt |
| Artifacts | What the image was made from, and the pictures kept on the way (see [Artifacts](#artifacts)) |
| Similar | How many images look like this one |
| File | Size, path and checksum |
| Full graph | The whole workflow |

Each tab has its own side panel. The Queue's opens from the button at the end of a job's row, and a job with no
picture yet shows only its details. Changing tabs puts the panel aside; it is there again when you come back.

![The side panel, open on an image](../images/image.webp)

## Stars

Give an image one to five stars in the side panel or with the keys 1 to 5. The same number again removes them.
Stars stay with the image when its file is moved or scanned again. Each space has its own stars. Filter by
them in the sidebar.

**Automatic scores** are off until switched on in Settings > Gallery. The first time downloads a model of about
1 GB from Hugging Face. Every image then gets predicted stars, drawn outlined until you give your own. Giving the
same number confirms them. The Stars filter can count all stars, only yours or only the predicted ones. The side
panel shows the score and how well the image matches its prompt.

## Deleting and the trash

**Move to trash** (or the Delete key) moves the files to the trash. Each image keeps its stars, tags and settings
there. To see the trash, turn on **Trashed** and turn off **Kept** in the Files filter. A right click on an image
there offers **Restore** and **Delete**. **Empty trash** deletes everything in the trash.

**Delete** removes the files for good, and it cannot be undone. To delete an image without sending it to the trash
first, hold a key while you right click, and **Delete** appears under **Move to trash**. Holding Shift while you
choose **Move to trash** deletes too, and so does Shift+Delete on the keyboard.

| | Key to hold with the right click |
|---|---|
| Windows, Linux | Shift, Ctrl or Alt |
| Mac | Shift or Option |

Firefox shows its own menu on Shift + right click. Use Ctrl or Alt there. On a touch screen, **Delete** is always in
the menu.

When the last image of a prompt is deleted and no job is queued with it, the prompt's collection, tags and other
values are deleted with it. When no image or queued job is left in a collection, ComfyShelf offers to delete the
collection.

A collection or tag that no image has any more is not offered in lists and filters, so they never fill up with
names nothing uses. One given to prompts whose jobs are still in the queue stays offered, as does one given in the
last hour.

The Images filter has three switches, and any of them can be on:

| Switch | Shows |
|---|---|
| Kept | The images in the library, and the image being generated. On by default. |
| Queued | The jobs waiting in the queue, as the images they will generate. |
| Trashed | The images in the trash, greyed out. |

With **Kept** and **Trashed** both on, the trash shows among the other images. Restore and Delete
work on them there too. An image in the trash is greyed in the side panel as well. Hover over it to see it in
colour.

## Queued jobs in the gallery

The image being generated is in the gallery while **Kept** is on, with its live preview. When it arrives, the image
takes the card's place. **Open in canvas** on its card opens its workflow and follows the job as it runs: the node
at work is outlined, the sampler shows its preview, and each output node shows what it made.

**Queued** in the Files filter also shows the jobs waiting in the queue, as the images they will generate. It is
off by default. These cards have their settings and their prompt's collection and tags, so the filters apply to
them, and each card sits where its image will: in its row and column, and in its place in the order. A right click
on one opens its job's menu, or the menu for every selected job when several queued cards are selected. Its
**Queue** submenu moves the jobs to the top or the bottom of the queue, in the order the gallery shows them, or sets
the card they run on. Stars
given to a queued job go to its image. Delete on queued cards cancels their jobs, after asking.

Queued cards are added to the page you are looking at. They do not count as images, so the number of images and
the number of pages stay the same with **Queued** on or off.

The collections and tags lists include values that so far only queued jobs have. You can filter by a new
collection right after queueing jobs for it.

## Opening an image in ComfyUI

Drag an image, a queue row or the live preview onto the canvas. The workflow opens in a new tab named after it.
Hold Alt while dropping an image to get a Load Image node instead.

## Keys

The arrows move through the cards, Enter opens the side panel and Space opens New task. Every key can be changed, and
most actions of the menus can be given one: see [Shortcuts](shortcuts.md).

## Where the files go

New images are moved into their space's folder (see [Users and spaces](access.md#users-and-spaces)), then into a folder
named after their collection:

```
output/:root:/images/<collection>/<hash>.png
```

Videos and 3D files go to `videos/` and `3d/` the same way, and a shared space uses `output/<space>/`. The file
name comes from the file's content. The model and settings are not in the path, because the filters find them.
Changing a collection moves its images at once. A second copy of a file goes to `output/.trash/duplicates/`.

## Comparing two images

Select two images and press Compare in the selection bar or the image menu. Or choose **Compare with...** on one
image and pick the other. Comparing is for pictures. Videos are merged instead: see [Merging videos](video.md#merging-videos).

| View | Shows |
|---|---|
| Side by side | Both images. Zooming or panning one moves the other too |
| Slider | One image over the other, with a divider to drag |
| Difference | Black where the images are the same |

The settings that differ, such as the seed, steps or model, are listed. The bar has Swap, Another B, zoom and Fit.

![Two images side by side, with what differs between them at the top](../images/compare.webp)

## Adding your own files

The **+** button in the gallery's toolbar adds pictures and videos from your device: a scanned photograph, or
something made elsewhere. Dropping files on the gallery does the same.

- ComfyShelf asks which collection they go in. Leave it empty for none.
- Pictures are kept as PNG. A JPEG from a phone or a scanner is converted, upright, with every pixel as it was.
- A PNG made with ComfyUI elsewhere keeps its workflow.
- Videos are kept as they are (MP4, WebM, MOV, MKV).

A photograph has no workflow, so the gallery's **Files** filter must include files without metadata to show it.
Adding files switches the filter to **all** when it was hiding them.

Every window that asks you to choose pictures or videos from the gallery has a **From your device...** button too. It
adds the file to the gallery and chooses it.

An added file is filed like a result. You can give it a collection, tags and stars afterwards, and it moves to the
folder of the collection you give it.

An added picture can then be restored: see [Restoring an old photograph](enhance.md#restoring-an-old-photograph).

## Artifacts

An image's artifacts are what it was made from, and the pictures kept on the way to it. They are listed in its side
panel, under **Artifacts**, and a click on one compares it with the image.

| Artifact | Label |
|---|---|
| A file a job was given: the first frame of a video made from a picture, or a picture or video you uploaded to a Load Image node on the canvas | Started from |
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

**Movies.** The scenes of a finished movie are its artifacts, in their order. See
[Movies](../../extensions/movies/docs/movies.md#where-the-scenes-are).

**Originals and earlier videos.** An enhanced image takes over the artifacts of its original, so the list runs from the
first step to the last. An extended video does the same with the video before it, and every earlier version is kept.
Each original's label says what was done to it next, such as **Before face** or **Before smoother motion**.

**The whole history comes along.** A picture a job is given brings its own artifacts, listed before it. A video
made from an enhanced picture therefore also lists the picture's original. A job made again in New task from an
extended video loads the video before the extension, so the new video gets that video and everything it came from.
**Undo extension** and **Extend from here** then work on the new video too. The file New task was opened from is
not an artifact, because the job does not use it.

**Before the result is made.** A job in the queue lists what it is made from, in its side panel, under the same
**Artifacts**. A click on one that is in the gallery shows its details. Any other opens in a new tab. Compare, Restore
and Delete come with the result.

Every window that changes a file, such as Enhance, Extend, Smoother motion or Trim, has **Keep the original**. It is
off by default: the original leaves the gallery and stays as the result's artifact. Turned on, the original stays in
the gallery too. Auto enhance has the same choice in Tools > Auto enhance, **Keep the originals**.

When several jobs are queued from the same file, the file stays in the gallery until the last of them finishes. It leaves then only if none of them had **Keep the original** on.

Right-click an artifact, hold a finger on it, or use the **⋯** under it, for what it can do:

| Entry | What it does |
|---|---|
| Compare with the image | Opens Compare with the artifact beside the image. A click on the artifact does the same. Only for a picture beside a picture, or a video beside a video. |
| Show details | Shows the artifact's size, hash, model, settings and prompt. When the gallery has the same file, that image opens in the side panel. A click does the same where there is nothing to compare, such as the picture a video was made from. |
| Open in a new tab | Opens the artifact's own file in a new browser tab. |
| Copy hash | Copies the hash of the artifact's file. Typed in the gallery's search, it finds that file and everything made from it. |
| Copy image | Copies the picture to the clipboard, to paste in another app. Not for videos. |
| Add to gallery | For a file the gallery does not have: adds it as an image of its own, to use like any other. The artifact stays. |
| Retry | For the original a template started from: applies the template again, with other settings. |
| Extend from here | For a video before an extension: extends that version again with a new prompt. |
| Restore | For an original or an earlier video: puts it back in the gallery, where it was. |
| Delete | Deletes the artifact for good. The image and its other artifacts stay. |
| Delete all artifacts | Deletes every artifact of the image for good, to keep only the result. |

A deleted artifact's file goes too, unless another image's artifacts still use it.

A picture kept outside ComfyShelf, on ComfyUI's own page, is saved like any image.
