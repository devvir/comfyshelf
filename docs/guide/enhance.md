---
title: Enhancing images
group: Making
order: 11
---

# Enhancing images

Enhancing makes a good image better without changing what it shows: sharper faces and hands, finer textures, a
larger size. You can enhance one image, a selection, or every new image as it arrives.

## Enhance

Right-click an image (or the side panel's image) and choose **Enhance**. An enhancement is a light second pass over
the image itself. The result is a new image under the same prompt. A side panel left open on the image shows the
enhanced image as soon as it is made. The same goes for a video that is extended or changed by a template.

![The Enhance menu of an image](../images/enhance.webp)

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
  The sampler and scheduler are under **More settings**, unless you choose to show them in the window (see
  [New task](new-task.md)).
- **Each step**: denoise, words added to the prompt, and the detector when there are several.
- **Upscale**: off until you turn it on. Face, Hands, People, Textures and Everything can upscale the result, with
  the scale and the upscale model you pick. The window opens with Upscale, and with **Keep the original**, as you
  last left them.
- **Apply to**: this one, the selection, or everything shown, up to 1000. A batch keeps each image's seed. Finished
  images are skipped.

Tools > **Enhance** holds the defaults the window starts with. Ctrl+click in the menu queues at once with those
defaults; Shift+click queues at the top.

An enhanced image goes to the collection of its source and has the same tags. It also says how it was enhanced,
in **Enhanced**: `face`, `people`, `everything`, and with upscaling `face-upscaled`. The Enhanced filter in the
sidebar appears once an image has a value. Pick **not enhanced** there to list what is still to be enhanced,
**enhanced, any way** for everything enhanced, or one value to compare the results of one way of enhancing. New task
opened from an enhanced image does not carry the value.

**An enhanced image is described as its original is.** When the original was generated from a prompt, the enhanced
image shows the original's prompt, model, LoRAs, seed, steps, CFG, sampler and size. The enhancement's own seed and
settings do not replace them. So the two images sit in the same row and column of the gallery and the Matrix, and
differ only in **Enhanced**. When originals stay in the gallery (**Keep the original**, see [Artifacts](gallery.md#artifacts)), stack by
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

Once the enhanced image arrives, the original is kept as its artifact (see [Artifacts](gallery.md#artifacts)). It leaves the
gallery, unless **Keep the original** was on in the Enhance window.

## Fixing a face

Over several extensions a face slowly changes. A video's Enhance menu has two ways to fix that.

**Fix face** draws one face again in every frame, as it looks in the video's first frame, and keeps every other
pixel of the video: clothes, hands, what the person does and the background. Use it to keep a face the same.

**Replace person** draws the whole person again, face, body and clothes, from their pose in each frame. It follows
the motion, but not what happens to clothes: a jacket taken off is not kept. Use it to put someone else in a video.

1. Click the face (or, for Replace person, the person) on the first frame shown in the window. A ring marks the
   click, and a second click moves it. ComfyShelf then shows who was found: the person stays bright and the rest
   of the frame dims. If the wrong person is bright, click again somewhere else on them.
2. Check the prompt. It starts as the video's latest prompt.
3. Click **Queue**. Until the face is clicked, Queue is disabled and says so.

With Fix face, **Part to redraw** says what is drawn again, in a few words. It is `face` at first. Write
`face and hair`, or `head`, to redraw more. SAM3 finds that part on the person you clicked.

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
[development](../dev/development.md).

## Restoring an old photograph

Right-click a picture and choose **Enhance > Restore photograph**. It works on any picture in the library, including
a scanned photograph that was not made here. A model restores the colours and contrast, and the window sets how much
of the model's drawing ends up in the result.

| Setting | What it does |
|---|---|
| Keep the photograph | On: the result is your photograph with the restored colours and tones. Off: the model's picture as it is, which also removes scratches and stains. |
| Redrawn detail | How much of what the model drew replaces the photograph's own shapes. At 0 every face is the photograph's. At 1 the faces are the model's. |
| Redrawn softness | How soft the model's detail is made before it is taken. Raise it when faces look cleaner than the rest. |
| Detail strength | How much the photograph's own detail and grain are strengthened to suit the restored contrast. |
| Colourise | Colours a black and white photograph. |
| Enlarge 2× | Doubles the size with an upscale model. It suits a sharp photograph. |

The photograph you started from is kept as an artifact of the result. To try other settings, right-click the result
and choose **Enhance > Retry: Restore photograph**. The window opens with the settings of that try and works from the
original again. The try you retried goes to the trash unless you choose to keep it.

## Changing a picture with words

Right-click a picture and choose **Enhance > Edit with words**. Write the change as a sentence, such as "make the
jacket red" or "make it night, with the street lights on". The model redraws the picture with that change and keeps
the rest.

- Say what must stay the same, such as the face, the clothes and the background.
- Ask for one change at a time. For a second change, edit the result.
- The result is about one megapixel. Enlarge it afterwards from the same menu.

The picture you started from is kept as an artifact of the result, and **Enhance > Retry: Edit with words** opens
the window again with the words of that try.

## Automatic enhancement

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
