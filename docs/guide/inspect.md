---
title: Inspect
group: Library
order: 22
---

# Inspect

Inspect looks for flaws in generated images: a hand with six fingers, a shadow on the wrong side, an object that
passes through another. Choose **Inspect...** in an image's menu. It works on one image, the selection, or every
image shown, and each image becomes a job in the queue.

## Checkers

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
two faces on one person, is flagged. It takes a fraction of a second, even without a GPU. It cannot see a twisted
wrist, and a hand hidden behind someone changes the count.

A face is counted once, even when the detector marks it twice, as it often does for a head turned to the side. A face
on nobody the people detector found is taken for a person it missed, not for an extra face.

Counts has these settings in the Inspect window:

| Setting | What it does |
|---|---|
| People confidence | How sure the detector must be before it counts a person. |
| Hand confidence | The same for hands. Raise it when things that are not hands are counted. |
| Face confidence | The same for faces. Raise it when faces are flagged that are fine. |
| Flag extra hands | Turn off to stop flagging hands. |
| Flag extra faces | Turn off to stop flagging faces. |

**HADM** draws a box around each malformed face, torso, arm, leg, hand or foot, and around people with a part missing
or one too many. It looks only at people. It runs in a container of its own, because it needs an older detection
stack than the engine. Root installs it in Tools > Inspect (or `./shelf hadm on`): it is built on your machine from
its authors' repository. It runs on the processor, which takes tens of seconds per image. It uses every core of the
processor. To leave some for other work, set `HADM_THREADS` to the number of threads it may use.

HADM's project has no licence. ComfyShelf does not host or copy it: your machine fetches the code and the weights
from its authors' own links, and uses them as their README describes.

## What is picked

ComfyShelf asks the engine what hardware it runs on. The best checkers that run there at full speed are ticked. The
others are listed with the reason they cannot run, and what you lose without them.

Checkers too big for the GPU, or meant for a GPU when there is none, can still run on the processor. That takes
minutes per image. Root allows it in Tools > Inspect, with **Allow slow checkers**.

A model a checker needs is downloaded from the window or from Tools > Inspect. It goes through the downloads list,
at a fixed version.

## Results

Each image gets two attributes, which work as gallery filters like any other:

- **Checked**: clean or flagged.
- **Flaws**: hands, feet, face, arms or legs, body, posture, anatomy, animals, objects, materials, details,
  proportions, colours, light and shadow, overlapping things, placement, or other.

The side panel's Inspection group shows what each checker said. A wrong flag can be corrected by hand, like any
attribute.

In the side panel, the **flaws** row names the checkers that raised each flaw, such as "hands (Counts), face (Counts,
Vision)". A flaw you set by hand is named alone. The Inspection group below has what each checker said.

In the Attributes window, **Flaws** takes several values. Pick more from its list, remove one with the × on it, or
clear them all with the × at the end of the field. **Checked** can be emptied the same way, which leaves the image
as if it had never been inspected.

With several checkers, **Flag when** decides. **Any checker flags it** catches the most, with more false alarms.
**All checkers flag it** flags fewer images, and misses more. A checker that did not look does not count.

Vision checkers have **Only images with people**. Counts' people detector decides, and images without people are
not looked at.

## An Inspect job in the Queue

An Inspect job has no model or prompt. Its details in the Queue tab show what the job looks at instead.

- **The files**: each one with its thumbnail, name and size. Click a thumbnail to open that file's own details.
- **The checkers**: each one with its model and the settings the job runs with.
- **How far each checker is**: Waiting, Running or Done. A checker that is done shows what it found, before the job ends.

A job that looks at many files lists the first 24.

## When a checker fails

A checker that cannot look at an image says so, and the others carry on. The side panel shows it as **Could not
look**, with the reason, beside what the other checkers found. The image's Checked and Flaws come from the checkers
that did look.

A checker that could not look has not checked the image. The next run with that checker tries it again, without
asking.

A job that stops part of the way, because its engine stopped or its card ran out of memory, keeps what its checkers
had found by then. Run Inspect on the same images again to finish it: only what is missing runs.

## Running again

Each checker remembers which images it has checked, and with which settings. A new run leaves out the checks already
done the same way, so adding a few images to a large collection and inspecting it again checks only the new ones.
Each checker counts on its own: ticking another checker runs that one on every image, and only that one.

When a checker already checked some of the images with other settings, Inspect asks once for the whole run.
**Check again** runs that checker again on those images and replaces its earlier results. **Keep results** leaves
them as they are.

## Defaults

The Inspect window starts as you left it in your last run: the same checkers ticked, with the same models, options
and rule. Each user has their own.

Tools > Inspect sets your defaults, for you alone. Each checker is **Auto** (ticked when it is among the best here),
**Always** or **Never**, with its model and options. The window starts from them before your first run, and again
after you save them.
