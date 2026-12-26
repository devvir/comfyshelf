---
title: Movies
group: Making
order: 13
---

# Movies

**Movies** turns a story in your own words into a movie. You say who is in it and give each a picture. The story becomes
scenes, each scene is made as a video with its sound, and the scenes are joined.

![A movie: its cast, its story and its scenes side by side](images/movies.webp)

## Make a movie

1. Open **Movies** with its icon at the top right, and press **New movie**. You can also select pictures in the gallery
   and choose **Convert to video** > **Movie...** in the menu of one of them.
2. Add the **cast**: a picture, a name and one word for what it is, such as *Paula, woman* or *the cafe, place*.
3. Write the **story**, in any language, and press **Write the scenes**. You can also write the scenes yourself.
4. Read the scenes, change what you like, and press **Queue**.

The story has the page until there are scenes, then the two share it. Drag the line between them to give either more room.
What you write is saved as you type. Each movie has a tab of its own beside ComfyShelf's, and **All movies** lists them.

## The cast

Use names. "Paula looks at George, and George pretends not to notice" is all you write. The video model has never heard
of Paula, so ComfyShelf tells it "the woman in picture 1" wherever you say her name, and gives it her picture.

| In the cast | What it is |
|---|---|
| Picture | What they look like. Press it to cut somebody out of it, or to choose another |
| Name | What the story calls them. A new name is changed in the whole script |
| The word beside it | What they are: woman, man, dog, place, car |
| Other names | What else the story calls them, such as *the waitress* |
| Look | For somebody without a picture: *a tall man in a grey suit* |
| Voice | How they sound: *low, a little hoarse* |

### Several people in one picture

When a picture has more than one person in it, drag a box around each in the window that opens as you choose it. Each box
is somebody of the cast, and the model is given only that part. With no box, the whole picture is used. The picture in
the gallery is not changed.

Places and things can be in the cast too. A place with a picture looks the same in every scene.

Names are found as you write them, with their capitals. A name inside quotes is somebody being talked about, so "Where is
Paula?" does not bring Paula into the scene.

Every scene needs somebody or some place that has a picture. One scene can have up to nine.

## Scenes and shots

A **shot** is one continuous take of the camera, between two cuts. A **scene** is one or more shots in one place and at
one time. The shots of a scene are made together, so the place, the light and the voices go on from one to the next.

| | Between the shots of a scene | Between two scenes |
|---|---|---|
| Characters | Kept | Kept, from their pictures |
| Place and light | Kept | As far as a picture or **In every scene** describes them |
| Voices | Kept | Can change |
| Music | Goes on | Starts anew |

Keep a conversation in one scene. Start a new scene when the place or the time changes.

Start each shot with its kind (wide shot, medium shot, close-up, over the shoulder), then say who does what. Put spoken
words in quotes, with who says them: *Paula says: "You came."*

**In every scene** holds what is true of all of them, such as *35mm film, warm light*.

### Lengths

Leave the length of a shot empty and it is worked out from its words: how much happens, how much is said, and what you
say of time, such as "for a few seconds". The length it will have is shown in grey. Type a length to set it yourself.

A scene lasts from 5 to 15 seconds. Lengths that are worked out are adjusted to fit. When a scene is still too long,
**Divide it** makes two of it.

MiniMax H3 was made for scenes of up to 15 seconds, and can often go further. **Settings...** > **Longest scene** lets the
scenes of a movie last up to 60 seconds. A longer scene keeps its people, place and voices together for longer, and needs
more memory.

### What the model reads

The button with this name on a scene shows the text the video model is given, with the names replaced and the time of each
cut. Look there first when a scene does not come out as you wrote it.

## Written by a language model

**Write the scenes** gives the story and the cast to a language model that runs on your own machine. It divides the story
into scenes and shots, gives each a length, and fills in what a movie has to show and the story does not say. People
in the story who are not in the cast are added to it, without a picture.

The model is chosen beside the button. With none installed, a **Download** button is there instead.

The list also has the models of a language model server, such as Ollama, when one is running. They write outside the queue,
and are the better choice on an Intel or AMD card, where MiniMax H3's own language model is very slow. See
[the ComfyUI settings](../../../docs/guide/settings.md#comfyui) for the address of the server.

The words appear below the story as they are written. **Stop** ends the writing and keeps the scenes as they were.

**Write again...**, on a scene, writes that scene alone again. Say what should change, such as "make it tense" or "George
should answer".

## While it is made

Each scene is a job of its own in the queue. With several graphics cards, several scenes are made at the same time. You
can watch each as soon as it is done. When the last one is there they are joined, and the movie is in the gallery.

A movie can take long. **MiniMax H3, 8 steps** under **Settings...** > **Made with** needs less than half the time of the
20-step one, and its motion and sound can be a little softer. A good way to work is to write and correct with 8 steps,
then choose the other and queue the movie again.

## Change it

Open the movie again from its tab, from **All movies**, or with **Open its movie** in the menu of the movie or of any of
its scenes in the gallery.

- **Change a scene** and press **Queue**. Only the scenes you changed are made again.
- **Make again** makes a scene again with another seed, for another take of the same words.
- **Move or remove scenes** and press **Queue**. The movie is joined again from the videos it has.

The new movie takes the place of the old one, which goes to the trash. **Keep earlier versions** in the settings leaves it
in the gallery. Deleting a movie in **All movies** deletes its script, and never its videos.

## Music

Music would start anew with every scene, so scenes are made without it unless you turn **Music** on in the settings. For
one track over the whole movie, open the movie in the [video editor](../../editor/docs/editor.md) and add the track
there.

## Another way

For one continuous shot with no cuts, use a [long video](../../../docs/guide/video.md#long-videos). To join videos you
already have, use [Merge](../../../docs/guide/video.md#merging-videos).
