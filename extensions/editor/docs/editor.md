---
title: Video editor
group: Making
order: 14
---

# Video editor

The video editor cuts and assembles videos from your gallery. Use it to join clips into one video and to trim, split,
speed up, slow down or reverse them. You can also blend one clip into the next and change their colour and sound.
When the video is ready, export it and it appears in your gallery.

Your videos are never changed. A project only records what to do with them, and every step can be undone.

![The video editor, with three clips on the timeline](images/editor.webp)

## Starting a project

There are two ways to start:

- In the gallery, select the videos, right-click one of them and choose **Edit these 2...** (with the number you
  selected), or **Edit...** for a single video. The editor opens with the videos one after another.
- Open the editor with the film icon at the top right, beside Settings, choose **New project** and pick the videos
  from your gallery. They are placed in the order you pick them.

The project takes its picture size and frame rate from the first video. You can change both later. Projects are
saved as you work.

**Each open project has a tab of its own**, beside the tabs of ComfyShelf. It stays there while you go to the gallery or
the queue, and it is still there after a reload. Its cross closes the tab, and the project is kept. The film icon goes
back to the project you used last. With none open, it shows the list of all projects, newest first. On a phone, the open
projects are behind the last button of the tab bar.

## The editor

- **Viewer**, at the top: the frame under the playhead. Press Play to watch the project. The first time a part is
  played it is prepared, which takes a moment.
- **Settings**, on the right: the settings of what you selected. With nothing selected, it shows the project's size
  and frame rate.
- **Timeline**, at the bottom: one row per track, with pictures of each clip along it. The red line is
  the playhead. Click anywhere to put it there, or drag it from any point along the line. Click a clip to select it.
  Drag a clip to move it, or drag its edges to trim it.

Video tracks higher in the list are drawn over the ones below. A video clip plays its own sound; audio tracks hold
sound alone. **Add** has new tracks, and the dots beside a track's name move it up or down or remove it.

Zoom with the buttons over the timeline, or with the wheel while holding Ctrl. The place under the pointer stays where it
is.

## Cutting and arranging

| To | Do |
|---|---|
| Split a clip in two | Put the playhead where it should be cut and press **Split** (S) |
| Remove a clip | Select it and press **Delete** (Del) |
| Shorten or lengthen a clip | Drag its left or right edge |
| Move a clip | Drag it along its track, or to another track of the same kind |
| Copy, paste or duplicate clips | Right-click a clip, or use Ctrl+C, Ctrl+V and Ctrl+D. A copy keeps its speed and effects, and what is in the way moves later |
| Select several clips | Click them with Ctrl held, or choose **Select what follows** in a clip's menu. They then move together |
| Close an empty space | Right-click it and choose **Close the gap** |
| Mute a clip | Right-click it and choose **Mute** |
| Edit a video's sound on its own | Right-click it and choose **Separate the sound**. The sound goes on an audio track, and the video is muted |
| Join two parts back together | Select both and press **Join** |
| Add more videos or pictures | **Add** > **Videos or pictures**: they are placed at the playhead |
| Cut in several places | Press the scissors (X) and click each place. Press them again to go back to selecting |
| Go to a time | Click the time under the viewer and type it: *12*, *1:05*, or *1:05.12* with frames |
| Split a clip at every change of shot | Select it and press **Split at shots**. Raise **Shot sensitivity** to find subtler changes |
| Hold a frame | Put the playhead on it and press **Freeze frame** (F). The frame is held for two seconds, then the video plays on |

A held frame is a clip of its own, and is silent. Drag its end to hold it for longer. Later clips on the same track
move along when a frame is held; clips on other tracks stay where they are.

With **Ripple** on, trimming or deleting a clip moves everything after it on the track, so no gap opens. With it off,
nothing else moves. With **Snap** on, a dragged clip or edge lines up with nearby clip edges and the playhead.

## Speed and direction

Select a clip and set its **Speed**: 2 plays it twice as fast and makes it half as long, and 0.5 is slow motion.
Voices keep their pitch. **Reverse** plays the clip backwards.

## Transitions

Select two clips that touch on a track and press **Transition** (T). The second clip moves back to overlap the
first by half a second, and everything after it moves with it. Select the transition on the timeline to change its
kind or length:

| Kind | What it does |
|---|---|
| Dissolve | The first clip fades into the second |
| Wipe | The second clip is revealed from left to right |
| Dip to black | The first clip fades to black, then the second fades in |

The sound always crossfades.

## Music and sounds

**Add** > **Music or a sound** opens the sounds you have brought to the editor. Press **From this computer** to bring one, or
drop files on the window. Listen to a sound with its play button, and click its name to use it.

The sound starts at the playhead and ends with the video. Drag its end to change that. It goes on an audio track with
room, or on a new one. The sound of a video file can be brought too. A file can be up to 200 MB.

To make the music quieter under the voices, select it and add **Volume**.

## Fades

Select a clip and drag the round handle at its top left corner to make it appear slowly, or the one at the right to make it
go slowly. The dark corner shows how long the fade is. The picture and the sound fade together.

## Effects

Select a clip and choose an effect under **Add effect**. Each setting shows what it does when you point at it.
Effects are applied in the order listed; use the arrows to change the order.

| Effect | What it changes |
|---|---|
| Colour | Brightness, contrast, saturation, gamma and hue |
| Colour balance | The tint of shadows, mid tones and highlights |
| Fade | A fade in from black and silence at the start, or out to them at the end |
| Volume | How loud the clip's sound is |
| Bass and treble | The low and the high sounds, louder or softer |
| Sharpen | Crisper edges and fine detail |
| Denoise | Less grain and noise |
| Blur | A softer picture |
| Vignette | Darker corners, drawing the eye to the middle |
| Mirror and flip | The picture turned left to right, or upside down |
| Transform | The picture's size, place, turn and opacity, and a crop. With **Move** on, it moves from one setting to another over the clip |
| Text | A title or a caption over the picture, with an outline, a background and fades |
| Stabilise | A steadier picture from a shaky camera |

### Picture in picture

Put the main video on one track and the smaller one on a track above it. Add **Transform** to the upper clip and
lower its **Size**. Then set **Across** and **Up and down** to place it. The video underneath shows around it.

To zoom slowly into a still picture, add **Transform**, switch on **Move**, and set **End size** above 100.

### Steadying a shaky video

Add **Stabilise** to the clip. The editor first measures how the camera moves through the whole video, once. The
bottom of the editor shows how far it has got. The preview shows the clip unsteady until the measuring is done,
then steady. An export waits for the measuring, so it is always steady.

Steadying moves the picture, which uncovers its edges. **Edges** chooses what fills them: a zoom for the whole clip,
a zoom that changes with each moment, or black. Raise **Smoothness** for a steadier picture. Switch on **Tripod**
for a shot meant to stay still.

### Titles and captions

**Add** > **Title** puts a title over the video at the playhead, on a track of its own. Type its words in the settings on the
right. Drag the title or its edges to choose when it is seen. **Background**, over the effects, fills the picture with a
colour instead, for an opening or closing card.

Text can also be part of a clip. Add **Text** to a clip and type what it should say. The text is shown for the whole clip. To show it over part of
a clip only, split the clip first and add the text to one part. Choose where it sits with **Place** and **Align**.
Switch on **Background** when the text is hard to read over the picture.

## Exporting

Press **Export**. The video is rendered at the project's size and frame rate, and appears in your gallery when it
is done. You can keep editing meanwhile; the export renders the project as it was when you pressed it.

## Saving a frame

Press the camera under the viewer to keep the frame under the playhead as a picture in your gallery, at the
project's full size. Use it to start a new video from the last frame of this one, or to keep a still you like.

## Undo and history

**Undo** (Ctrl+Z) and **Redo** (Ctrl+Shift+Z) step through everything you did. Each project keeps its own history,
so you can undo after reopening it.

## Keys

| Key | Does |
|---|---|
| Space | Play or pause |
| S | Split at the playhead |
| Delete | Delete the selected clips or transition |
| T | Put a transition between the two selected clips |
| X | Cut where you click, or back to selecting |
| F | Hold the frame under the playhead |
| Ctrl+C, Ctrl+X, Ctrl+V | Copy, cut, paste at the playhead |
| Ctrl+D | Duplicate |
| ↑ ↓ | To the cut before, or the next one |
| Home, End | To the start, or the end |
| ← → | One frame back or on (with Shift: ten) |
| + − | Zoom the timeline in or out |
| Ctrl+Z, Ctrl+Shift+Z | Undo, redo |

Every key has a button too.

## Who sees what

Each user's projects are their own, as their gallery is. A project uses videos of your gallery only, and your exports
go to your gallery.
