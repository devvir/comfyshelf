---
title: Writing a template
group: Developers
order: 91
---

# Writing a template

A template is a ComfyUI workflow in a file. Nothing is installed and no code is written: put the file in place and
ComfyShelf lists it. Delete the file and it is gone. Neither needs a restart.

## Where it goes

Save it from the canvas with Export > Save as template, or put the `.json` file in the `templates/` folder of
ComfyShelf's data folder. A subfolder is a group. A picture with the same name (`.webp`, `.png` or `.jpg`) is the
template's thumbnail.

The file is the workflow as ComfyUI saves it. A file exported in the API format is not a template.

## The settings people see

Put the workflow in one subgraph and expose the values people should change. New task, Enhance and Convert to video
show those values as fields, under the names you gave them. A few names have a meaning of their own:

| Name | What it does |
|---|---|
| `Prompt` | Filled from the picture's or video's own prompt |
| `Seconds` | The length of a video. Movies needs it |
| `seed` | Shown as the seed choice, random unless one is typed |

## The template's card

Everything else ComfyShelf knows about a template is in the workflow's `extra.shelf`. Every entry is optional.

```json
"extra": {
  "shelf": {
    "title": "Remove grain",
    "description": "Takes the grain out of a photograph and keeps the edges sharp.",
    "tags": ["Photo"],
    "applies_to": "images",
    "menu": "Remove grain",
    "tips": { "Strength": "Higher values remove more grain and more fine detail." }
  }
}
```

| Entry | What it says |
|---|---|
| `title`, `description`, `tags` | What the Templates window shows. The title is the file's name when it is missing |
| `purpose` | What the template is for, in one line |
| `stages` | Its steps in order, a list of names |
| `vram` | The video memory it needs, in GB |
| `tips` | A sentence for each setting, by the setting's name |
| `applies_to` | `"images"` or `"videos"`: the template works on a file of the library, and is listed in that file's menu |
| `menu` | Its name in that menu |
| `keeps_source` | `true`: the file it started from becomes an artifact of the result and leaves the gallery |
| `together` | It makes one result from several pictures (below) |
| `scenes` | `true`: it can make the scenes of a movie. It needs `together`, a `Prompt` and `Seconds` |
| `own_model` | `true`: its model is not replaced by your default model of the same family |

Saving a changed template from the canvas keeps these entries.

## Links to the models

ComfyUI keeps the download links of a workflow's models in each loader's `properties.models`. ComfyShelf reads the
same entry and offers the files that are missing.

```json
"properties": { "models": [{ "name": "file.safetensors", "url": "https://...", "directory": "diffusion_models" }] }
```

## A template that works on a file

With `applies_to`, ComfyShelf puts the chosen file in the first Load Image node (`"images"`) or Load Video node
(`"videos"`) outside the subgraph. A template that turns a picture into a video is listed under Convert to video. Any
other is listed under Enhance.

## Several pictures in one result

```json
"together": { "min": 2, "max": 4, "names": ["First frame", "Last frame"], "tag": "<Picture {n}>" }
```

Draw the template with one Load Image node for each of the `max` pictures, outside the subgraph. The pictures are given
to them in the order the nodes were added. When fewer are picked, the unused Load Image nodes are left out of the job,
with any node that needs one of them.

`names` says what each picture is. `tag` is how the model is told of a picture: people write "picture 1" in the
prompt, and the model gets `<Picture 1>`.

## Templates in a node pack

Workflows in a pack's `example_workflows` folder are listed in the Templates window, as in ComfyUI. The entries above
are read from ComfyShelf's own folder and from yours.
