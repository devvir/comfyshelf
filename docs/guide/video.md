---
title: Video
group: Making
order: 12
---

# Video

ComfyShelf turns pictures into videos, makes long videos in parts, and trims, extends and enhances the videos you
have.

## Converting pictures to video

A picture's menu has **Convert to video**, with the families of models that can do it: LTX, MiniMax H3, Wan and more.
Picking one opens New task on that family, for the picture or for every picture selected. Each picture becomes the first
frame of its own video. New task starts on a model of that family you have. When you have none, it offers the files to
download.

**Custom** holds the workflows you saved on the Canvas that make a video from an image.

A family can do more than its usual video. Wan also has a story told from your words, a version with more variety from
seed to seed, and a camera move. Choose them in New task, under **More settings** > **Workflow**. Those made for another
model are there once you pick that model.

The window works as New task always does. The prompt starts as the picture's own: say what moves and how the camera
moves. The negative prompt is the template's own, written for its video model. A negative written for the picture's
model rarely suits a video model. In a batch, a prompt typed once goes to every picture. Seeds, collection and tags are set as for any task, and
files the template needs are offered for download. A hundred pictures of one collection are a hundred videos from
one prompt, queued at once. Every picture uses the video model chosen, whatever model made the picture.

### One video from several pictures

Select two or more pictures and open the menu of one of them. **Convert to video** then starts with **One video from
all**:

| Entry | Pictures | What it makes |
|---|---|---|
| Characters in a new scene (MiniMax H3) | 2 to 9 | A new scene with the people, objects or places in the pictures, with sound |
| Characters in a new scene (MiniMax H3, 8 steps) | 2 to 9 | The same in less than half the time. The motion and the sound can be a little softer |
| First to last frame (Wan 2.2, MiniMax H3 or LTX) | 2 | A video that starts on one picture and ends on the other |
| Movie | Any | A story made into a movie of several scenes, with who is in the pictures. See [Movies](../../extensions/movies/docs/movies.md) |

The window shows the pictures in order. Drag one to change its place. For a new scene, the prompt calls each picture by
its number: "The man in picture 1 walks into the cafe in picture 2 and orders a coffee."

The pictures stay in the gallery, and the video's artifacts list them.

### Templates that take a sound file

Some templates take a sound you give as well as the picture: a voice to speak in, a recording to lip-sync, a song.
Convert to video lists them with the others. New task then has a **Sound** row: press **Choose a file...** and pick
the sound from your device. It takes MP3, WAV, FLAC, OGG, Opus, M4A and AAC.

The file is kept by ComfyShelf, so the same task can be queued again without choosing the file a second time. A sound
not used for 30 days is removed.

The video keeps the sound it was made to among its artifacts, in the side panel. Press it there to hear it.

The other LTX and MiniMax H3 templates make the sound themselves from the prompt, and need no file.

Some templates write their prompts for you. A story in 3 parts has one box, **Your words**: write the whole story
there, in any language. The prompt helper splits it into parts and writes a prompt for each part.

### How long the video is

New task has a **Length** in seconds for the videos made with Wan 2.2, LTX-2.5 and MiniMax H3 from a picture. A short
video is made **In one go**. A longer one is made **In parts**, each part going on from the one before. New task picks
the way that suits the length: Wan 2.2 makes up to 5 seconds in one go, LTX-2.5 up to 10, and MiniMax H3 up to 15.

Choose **In one go** or **In parts** yourself to decide otherwise. A video of more seconds in one go needs more memory
on the graphics card, and Wan 2.2 tends to repeat its motion.

A video in parts can be set by its seconds or by its number of parts. The length is rounded up to whole parts. What
you typed as the prompt goes to every part, and each part's prompt can then be changed.

### Long videos

These make one continuous shot. For a story in several scenes, see [Movies](../../extensions/movies/docs/movies.md).

| Template | Sound | Keeps the same person | Prompts | Each part |
|---|---|---|---|---|
| Long video, a prompt per part (Wan 2.2) | No | Best | One per part | About 5 seconds |
| Long story from your words (Wan 2.2) | No | Best | Your story, split for you | About 5 seconds |
| Long video with sound (LTX-2.5) | Yes | Less well over many parts | One per part | 8 seconds |
| Long video with sound (MiniMax H3) | Yes, stereo | Well | One, written in numbered parts | Blended, no seams |

**Long video, a prompt per part** and **Long story from your words** make a video of any length from a picture. The
video is made in parts of about five seconds. Each part continues the motion of the part before and keeps to the
picture, so faces and clothes stay the same even when they are out of view between parts. These templates use Wan 2.2
with the Stable Video Infinity 2.0 Pro LoRAs, which are offered for download like any missing file.

New task shows the number of parts beside the length for these templates. Four parts make 19 seconds, and
twelve make about a minute. The first template has a prompt for each part: describe what happens in that part. The
second splits your story into as many parts as chosen. Each part takes about as long as one Wan 2.2 video.

**Long video with sound (LTX-2.5)** makes the sound with the video: voices, the place, music. Its parts are 8 seconds
long, and each starts from the last frames of the part before, so the motion goes on without a cut. Each part has its
own prompt. A face that leaves the frame for long may come back a little different, so for the same person
throughout, use the Wan 2.2 long video.

**Long video with sound (MiniMax H3)** makes the whole video and its stereo sound as one, about five seconds at a
time, each stretch blended into the next, so there are no seams. Each stretch is made from its own part of the prompt.

Write the prompt in parts, one for each stretch, all in the same box. Each part starts on its own line with its
number:

```
#1 The woman looks up and smiles. Audio: a quiet room.

#2 The woman stands and walks to the window. The camera follows her.

#3 The woman opens the window. Audio: the street.
```

A part says what happens in about three and a half seconds. Name who acts in every part, because each part is read
alone. Eight parts make about 30 seconds, and seventeen about a minute.

To have the parts written for you, choose **Split a story into parts...** above the prompt and press **Apply**. Write
the story once, in any language, and the prompt helper answers it in as many parts as **Parts** says. Read the parts
and change what you like before using them.

New task checks the prompt before a job is made. When the parts written and **Parts** do not match, or a part is
missing or empty, New task says which and queues nothing.

LTX-2.5 and MiniMax H3 make their sound in short videos too.

To make an existing video longer while keeping who it shows, use **Extend** > **Wan** > **Extend, same person** in the video's menu.
The new part keeps to the video's first frame, so start the video on a frame that shows the person well.

Choose which families the menu shows in Tools > **Convert to video**. Drag one to move it, and switch off the ones you
do not use. Each user has their own menu.

## The preview while a video is made

The preview of a running video job shows frames from across the whole video, side by side: four for a clip, nine
for a long video, in order from the start to the end. It is rough and small, and gets clearer with each step.

Use it to stop a job early. A few steps in, the preview shows whether every stretch of a long video goes where the
prompt says. A long video that takes an hour can be cancelled after a few minutes when it does not.

## GGUF models

A template's model setting also lists GGUF files of the same family, when the GGUF nodes are installed. Pick one like
any other model: the job then uses the GGUF loader. A GGUF file is read through the system's file cache, so it takes
less of the machine's memory than a plain fp8 or fp16 file of the same model.

This works for MiniMax H3 too, the reference model included. The GGUF nodes alone refuse H3 files, and other
programs ask you to patch them. ComfyShelf's engine does that itself.

## Trimming a video

The Frames strip has a handle at each end, as a phone's video editor has. Use it to cut a video to the part you
want. It is the way to make a video end on its best frame before extending it.

1. Drag the handles. The player shows the frame each handle is on, and the part outside is dimmed.
2. For the exact frame, **‹** and **›** move the last handle you touched by one frame.
3. Click **Trim**. **Reset** puts the handles back at the ends.

The line beside the buttons says how long the kept part is.

The trimmed video takes the original's place in the gallery, with its stars, tags and prompt. The original is kept
as its artifact, **Before trimming**, so **Restore** in the artifact's menu brings it back.

The same strip is a step of **New task** when you start it from a video with the **+** in the top bar. It is useful
for a video you have just uploaded and only want a part of. **Skip** leaves the video whole.

## Merging videos

Select two or more videos in the gallery and choose **Merge these N...** in a video's menu, or **Merge N videos...** in the selection bar. The Merge window lists the
videos in the order they will play.

| To | Use |
|---|---|
| Change the order | Drag a row, or use its ▲ and ▼ buttons |
| Look at a video | Click its thumbnail or its panel button. The video plays beside the list |
| Use only a part of a video | Show the video, then drag the ends of its strip of frames. The two arrow buttons move the end you last touched by one frame |
| Leave a video out | × on its row |

**Merge** writes one new video beside the first one. The videos you merged stay in the gallery.

The new video takes the first video's size and frame rate. It also takes the first video's prompt, workflow, collection
and tags. A video of another size is scaled to the first one's size. **Other sizes** chooses how: **Crop** fills the
frame and cuts what sticks out, and **Bars** shows the whole picture with black bars. A video with another frame rate
keeps its speed. Sound is kept, with silence for a video that has none.

## Enhancing a video

A video's menu has two groups of templates that work on a video. **Extend** makes it longer, and **Enhance** changes
how it looks. The picture enhancements are not there, since they do not work on a video.

| Extend | What it does |
|---|---|
| LTX, MiniMax H3, Wan and the other families | The same workflows as **Convert to video**, starting from the video's last frame |
| Wan > Extend | Five more seconds after the end of the video, from a prompt |
| Wan > Extend, same person | Five more seconds that keep to the video's first frame, so the people in it stay the same |
| Custom | The workflows you saved on the Canvas that make a video from an image |
| Retry extension | The last extension made again, from the video before it |
| Undo extension | The last extension removed, and the video before it back in the gallery |

| Enhance | What it does |
|---|---|
| Fix colours | Colours that faded or drifted brought back to those of the first frame |
| Fix face | One face drawn again in every frame as it looks in the first frame; nothing else changes |
| Replace person | One person drawn again in every frame as they look in the first frame |
| Redraw | Sharper detail: the video redrawn at a low denoise, like a hires pass for a picture. Its size and frames stay |
| Smoother motion | Twice the frames, at twice the frame rate |
| Slower | Slow motion without stutter, up to four times slower |
| Upscale 2× | The video twice as large, nothing drawn again |
| Upscale 2×, more detail | The video twice as large, with its fine detail drawn by SeedVR2 |

**A video that looks good on a phone and soft on a desktop** is a small one stretched. An 832×480 video has about a fifth of
the pixels of a full HD screen. Three entries help, from the fastest to the slowest:

- **Upscale 2×** enlarges each frame on its own and sharpens its edges. It adds no detail.
- **Upscale 2×, more detail** reads the frames together and draws the detail a larger video would have, in one step.
  The people, the motion, the length and the sound stay. Start with this one. It takes a few minutes for each clip, and
  more for a long one.
- **Redraw** draws the video again with Wan 2.2 at its own size. It adds the most, and can change small things such as a
  face. For a larger video, upscale it first and redraw the larger one.

It is quicker to make several small videos, keep the best one, and upscale only that one.

**A long video is upscaled in pieces.** Upscale 2×, more detail holds every frame of the larger video in the machine's
memory, so a video longer than about 150 frames (nine seconds at 16 frames a second) is given to it a piece at a time.
The window says how many pieces. Each piece is a job in the Queue, named "piece 2 of 4", and makes no card in the
gallery. When the last piece is done, the pieces are joined into one video with its sound, and that video takes the
place of the one it was made from, which becomes its artifact. If a piece fails or is cancelled, the other pieces are
cancelled too and nothing is joined.

Redraw needs a low-noise Wan 2.2 model, the
kind that draws detail. For a video whose colours faded, use Fix colours before Redraw.

Each entry opens a window with the settings on the template's box. Change any of them, then **Queue**. The result is
a new video, and the video it came from stays as it is. A result of an entry with no prompt of its own, such as Fix
colours or Upscale 2×, shows the original's prompt, model and settings. **Open in canvas** shows the whole template with the video
in it. Ctrl+click in the menu queues at once with the template's settings; Shift+click queues at the top. With
several videos selected, the same settings go to each one.

Seeds work as in New task. **Random seeds** queues that many jobs, each with a new seed, to pick the best take. A
list such as `42` or `40-45` queues one job for each seed, to make a part again exactly. **Retry extension** starts on
the seed the extension was made with, so only what you change differs. Pick **Random seeds** for a new take.

**Extending with any model.** Every workflow that makes a video from an image can extend one. The family the video was
made with is at the top of the menu, because its look and its sound go on best. The new part starts from the video's
last frame. It is then brought to the video's size, frame rate and colours, and put after it. The video's own
frames are copied, never encoded again.

- **Sound.** The part of a model that makes sound, such as MiniMax H3 or LTX, is heard after the video's own sound. The
  model has not heard the video, so describe the voices, the place or the music again in the prompt.
- **Motion.** The model sees the last frame alone, so it does not know which way things were moving. Say it in the
  prompt. **Extend, same person** also takes the last moments of the video, and goes on with their motion.
- **Size.** The part is made at the size its model is made for, or at the video's own when that is smaller, and is then
  enlarged to the video's. **megapixels** sets another size. Twice the pixels takes about four times as long.
- **Speed.** The number of steps is in a workflow's name when it is far from the usual 20. Kandinsky 5 makes a video from
  a picture in 50 steps, each worked out twice, and is the slowest. Wan 2.2 takes 4 steps and FastH3 takes 8.
- **Frame rate.** A part made at another frame rate than the video gets frames in between, so its motion stays even.
  This uses the FILM model, which is offered for download when it is needed.

**Extend** starts its prompt from the latest prompt the video was made with. Extend a video, look at the new part,
and extend the result again. A long shot grows part by part this way.

- Each part starts from the last frame of the part before, so faces can drift over many parts.
- The new part goes on in the colours the video ends on. The model draws what it makes with a little more contrast
  and colour than what it is given. Inside one clip that is not seen, but at the start of a new part it would show
  as a jump. ComfyShelf measures that step on frames of the new part and of the video that show the same thing, and
  takes it out of every frame of the new part. What changes within the part, such as the light, stays.
- **Colour strength** sets how much of the step is taken out. It is 1 at first. 0 leaves the new part as the model
  made it.
- The video is never encoded again. Its picture and sound are copied into the longer video exactly as they are,
  the way an ffmpeg merge joins two files. Only the new part is encoded, the same way as the video.
- A video the new part cannot be encoded like, such as one recorded on a phone, cannot be extended. The job stops
  and says what differs, and the video is not changed.
- **Extend** and **Extend, same person** make the new part at 16 frames a second. Extend before smoothing or slowing a
  Wan video. For a video at another frame rate, use the family the video was made with.

When the longer video arrives, the video before it becomes its artifact (see [Artifacts](gallery.md#artifacts)). It leaves
the gallery, unless **Keep the original** was on in the Extend window. A video
made by extending another has two more entries in its Extend menu:

| Entry | What it does |
|---|---|
| Retry extension | Opens the workflow this extension was made with, for the video before it, with this extension's prompt, settings and seed. With **Keep the current video** off, the default, this extension goes to the trash once the new one is made |
| Undo extension | Puts the video before back in the gallery and moves this extension to the trash |

Takes of the same video sit side by side in the gallery, each with the earlier versions as its artifacts. Keep the
one that works and delete the others. Extending from the canvas does not keep the video before.
