---
title: Attributes
group: Library
order: 21
---

# Attributes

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
Writing a module is in [modules.md](../dev/modules.md).
