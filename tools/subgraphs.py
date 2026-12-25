"""Pack a built template into one subgraph, as ComfyUI's own templates are (dev tool, used by tools/templates.py).

The pictures and videos a template reads and the nodes that save or show results stay outside. Everything else goes
into one subgraph, and its box on the canvas shows only the settings people change often:

- the prompts (a text a prompt helper writes is left inside),
- the main models,
- the size: width, height, length, megapixels and outpaint borders,
- one seed for every pass that adds noise,
- how much a redraw changes (denoise below 1),
- a number the template itself makes a setting (a titled PrimitiveFloat or PrimitiveInt).

Settings with the same name and value on several nodes become one setting (the width of every part of a longer video).
Each rule below is one entry in EXPOSED; a new kind of setting is a new entry. The packed workflow runs exactly as the
unpacked one (tests/test_templates.py compares the jobs both make)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Callable

from app import canvas

SUB_IN, SUB_OUT = -10, -20
NS = uuid.UUID("6f1d3c52-7a0e-4f0b-9a57-2b8f0c4e9d11")  # fixed: the same template always gets the same ids

# nodes that stay outside the subgraph: what a template reads (picked by the user) and what it saves or shows
OUTSIDE = {"LoadImage", "LoadImageMask", "LoadVideo", "LoadAudio", "SaveImage", "SaveVideo", "SaveAnimatedWEBP",
           "SaveAudio", "PreviewImage", "MaskPreview", "PreviewAny", "ShelfArtifact"}


@dataclass
class Setting:
    """One kind of setting shown on the subgraph's box: the nodes and widget it is, its name, and its place (rank)."""
    rank: int
    types: tuple[str, ...]
    widget: str
    name: str | Callable[[dict], str]
    when: Callable[[dict, dict], bool] = lambda n, values: True
    shared: bool = False  # nodes with the same value share one setting


def _title(n: dict) -> str:
    return n.get("title") or n["type"]


def _feeds_prompt(n: dict, wf: dict) -> bool:
    """A text node whose words go into a prompt (not the instructions of a prompt helper)."""
    by = {m["id"]: m for m in wf["nodes"]}
    targets = [by[l[3]]["inputs"][l[4]]["name"] for l in wf["links"] if l[1] == n["id"]]
    return bool(targets) and all(t in ("prompt", "text", *_CHOSEN) for t in targets)


# (the sides of a switch between two texts: a text the box's switch may or may not send on is still the prompt's)
_CHOSEN = ("on_false", "on_true", "string_a")  # and the text a sentence is added to on one side


EXPOSED: list[Setting] = [
    Setting(0, ("CLIPTextEncode",), "text", _title, when=lambda n, v: "not used" not in _title(n)),
    Setting(0, ("TextEncodeQwenImageEditPlus",), "prompt", _title),
    Setting(0, ("PrimitiveStringMultiline",), "value", _title, when=lambda n, v: v["_prompt"]),
    Setting(0, ("ComfySwitchNode",), "switch", _title),  # a choice the template offers (Colourise)
    Setting(1, ("CheckpointLoaderSimple",), "ckpt_name", _title),
    Setting(1, ("UNETLoader",), "unet_name", _title),
    *[Setting(2, ("EmptyLatentImage", "EmptySD3LatentImage", "EmptyHunyuanLatentVideo", "Wan22ImageToVideoLatent",
                  "WanImageToVideo", "WanFirstLastFrameToVideo", "ImageScale", "EmptyHunyuanVideo15Latent", "HunyuanVideo15ImageToVideo",
                  "Kandinsky5ImageToVideo", "WanVaceToVideo"),
              w, w, shared=True) for w in ("width", "height", "length")],
    Setting(3, ("ImageScaleToTotalPixels",), "megapixels", "megapixels", shared=True),
    *[Setting(3, ("ImagePadForOutpaint",), w, w) for w in ("left", "top", "right", "bottom")],
    Setting(3, ("WanCameraEmbedding",), "camera_pose", "camera move"),
    Setting(3, ("WanCameraEmbedding",), "speed", "camera speed"),
    *[Setting(3, ("Canny",), w, w.replace("_", " ")) for w in ("low_threshold", "high_threshold")],
    *[Setting(3, ("ColorTransfer",), w, f"colour {w}", shared=True) for w in ("method", "strength")],
    Setting(3, ("ShelfKeepPhoto",), "strength", "restoration strength"),  # how much of the restored colours a photograph takes
    Setting(3, ("ShelfKeepPhoto",), "drawn", "redrawn detail"),
    Setting(3, ("ShelfKeepPhoto",), "softness", "redrawn softness"),
    Setting(3, ("ShelfKeepPhoto",), "detail", "detail strength"),
    Setting(3, ("ShelfContinueColours",), "strength", "colour strength", shared=True),  # a new part given the colours its video ends on
    Setting(4, ("KSampler", "FaceDetailer"), "seed", "seed", shared=True),
    Setting(4, ("KSamplerAdvanced",), "noise_seed", "seed", when=lambda n, v: v.get("add_noise") == "enable", shared=True),
    Setting(4, ("SamplerCustom",), "noise_seed", "seed", when=lambda n, v: v.get("add_noise") is True, shared=True),
    Setting(4, ("RandomNoise",), "noise_seed", "seed", shared=True),  # the noise of a SamplerCustomAdvanced
    Setting(0, ("PrimitiveString",), "value", _title),  # a text its template made a setting (where the person is)
    Setting(3, ("PrimitiveFloat", "PrimitiveInt"), "value", _title),  # a number its template made a setting
    Setting(5, ("KSampler",), "denoise", "denoise", when=lambda n, v: isinstance(v.get("denoise"), (int, float)) and v["denoise"] < 1),
]


def _within(n: dict, g: dict) -> bool:
    x, y, w, h = g["bounding"]
    return x <= n["pos"][0] < x + w and y <= n["pos"][1] < y + h


def _type(spec) -> str:
    return "COMBO" if isinstance(spec[0], list) or spec[0] == "COMBO" else spec[0]


def pack(wf: dict, defs, name: str, title: str, stage_of: dict[str, str]) -> dict:
    """The workflow as one subgraph instance between its inputs and outputs."""
    nodes = {n["id"]: n for n in wf["nodes"]}
    inside = {i for i, n in nodes.items() if n["type"] not in OUTSIDE}
    if not inside or len(inside) == len(nodes) and not wf["links"]:
        return wf
    links = [list(l) for l in wf["links"]]
    lid = iter(range(max([l[0] for l in links], default=0) + 1, 1 << 30))
    me = max(nodes) + 1
    sub_id = str(uuid.uuid5(NS, name))
    sub_inputs, sub_outputs, inner_links, top_links = [], [], [], []
    inst_in, inst_out = [], []

    def unique(base: str, taken: list[dict]) -> str:
        names, out, k = {x["name"] for x in taken}, base, 2
        while out in names:
            out, k = f"{base} {k}", k + 1
        return out

    # links across the edge: from outside in (one input per outside output), from inside out (one output per inside output)
    ins_by, outs_by = {}, {}
    for l in links:
        lk, o, os_, t, ts, ty = l
        if o in inside and t in inside:
            inner_links.append({"id": lk, "origin_id": o, "origin_slot": os_, "target_id": t, "target_slot": ts, "type": ty})
        elif o not in inside and t not in inside:
            top_links.append(l)
        elif t in inside:  # outside -> inside
            if (o, os_) not in ins_by:
                k = len(sub_inputs)
                # a loaded picture is its node's title; the picture's mask is "mask"
                nm = unique(nodes[o].get("title") if os_ == 0 and nodes[o].get("title") else nodes[o]["outputs"][os_]["name"].lower(), sub_inputs)
                sub_inputs.append({"name": nm, "type": ty, "linkIds": [], "label": nm})
                inst_in.append({"name": nm, "type": ty, "link": None})
                ins_by[(o, os_)] = k
                top = next(lid)
                top_links.append([top, o, os_, me, k, ty])
                inst_in[k]["link"] = top
                nodes[o]["outputs"][os_]["links"] = [top if x == lk else x for x in nodes[o]["outputs"][os_]["links"]]
            else:
                nodes[o]["outputs"][os_]["links"].remove(lk)
            k = ins_by[(o, os_)]
            inner_links.append({"id": lk, "origin_id": SUB_IN, "origin_slot": k, "target_id": t, "target_slot": ts, "type": ty})
            sub_inputs[k]["linkIds"].append(lk)
        else:  # inside -> outside
            if (o, os_) not in outs_by:
                k = len(sub_outputs)
                shown = (nodes[t].get("title") or nodes[o]["outputs"][os_]["name"].lower()).removeprefix("Keep: ")
                nm = unique(shown, sub_outputs)
                inner = next(lid)
                sub_outputs.append({"name": nm, "type": ty, "linkIds": [inner], "label": nm})
                inst_out.append({"name": nm, "type": ty, "links": []})
                inner_links.append({"id": inner, "origin_id": o, "origin_slot": os_, "target_id": SUB_OUT, "target_slot": k, "type": ty})
                nodes[o]["outputs"][os_]["links"] = [inner if x == lk else x for x in nodes[o]["outputs"][os_]["links"]]
                outs_by[(o, os_)] = k
            else:
                nodes[o]["outputs"][os_]["links"].remove(lk)
            k = outs_by[(o, os_)]
            top = next(lid)
            top_links.append([top, me, k, t, ts, ty])
            inst_out[k]["links"].append(top)
            nodes[t]["inputs"][ts]["link"] = top

    # the settings shown on the box, but those the template fixes (a spec's "fixed": a length its parts are built for)
    fixed = set(((wf.get("extra") or {}).get("shelf") or {}).get("fixed") or ())
    found: list[tuple[int, bool, int, str, str, object, str, int]] = []  # (rank, negative, rule, name, widget, value, type, node)
    for nid in sorted(inside, key=lambda i: (nodes[i]["order"], i)):
        n = nodes[nid]
        d = defs(n["type"]) or {}
        layout = canvas.widgets(d, n.get("widgets_values"))
        values = {w["input"]: v for w, v in zip(layout, n.get("widgets_values") or []) if w.get("input")}
        values["_prompt"] = n["type"] == "PrimitiveStringMultiline" and _feeds_prompt(n, wf)
        specs = dict(canvas.input_specs(d))
        linked = {i["name"] for i in n.get("inputs") or [] if i.get("link") is not None}
        for r, s in enumerate(EXPOSED):
            if n["type"] not in s.types or s.widget not in values or s.widget in linked or s.widget not in specs or not s.when(n, values):
                continue
            nm = s.name(n) if callable(s.name) else s.name
            if nm in fixed:
                continue
            found.append((s.rank, "negative" in nm.lower(), r, nm, s.widget, values[s.widget], _type(specs[s.widget]), nid))
    groups: list[dict] = []
    for _, _, r, nm, widget, value, ty, nid in sorted(found, key=lambda f: f[:3]):
        g = next((g for g in groups if EXPOSED[r].shared and g["shared"] and g["name"] == nm and g["value"] == value), None)
        if g:
            g["nodes"].append((nid, widget, ty))
        else:
            groups.append({"shared": EXPOSED[r].shared, "name": nm, "value": value, "type": ty, "nodes": [(nid, widget, ty)]})
    for g in groups:  # two settings of one name: each says where it is
        if sum(1 for x in groups if x["name"] == g["name"]) > 1:
            last = max(g["nodes"], key=lambda x: (nodes[x[0]]["order"], x[0]))[0]  # the stage the setting ends up in
            g["label"] = f"{stage_of.get(str(last)) or _title(nodes[last])} {g['name']}"
    values_out = []
    for g in groups:
        k = len(sub_inputs)
        nm = unique(g.get("label") or g["name"], sub_inputs)
        sub_inputs.append({"name": nm, "type": g["type"], "linkIds": [], "label": nm})
        inst_in.append({"name": nm, "type": g["type"], "widget": {"name": nm}, "link": None})
        values_out.append(g["value"])
        for nid, widget, ty in g["nodes"]:
            n, inner = nodes[nid], next(lid)
            n.setdefault("inputs", []).append({"name": widget, "type": ty, "widget": {"name": widget}, "link": inner})
            inner_links.append({"id": inner, "origin_id": SUB_IN, "origin_slot": k, "target_id": nid, "target_slot": len(n["inputs"]) - 1, "type": ty})
            sub_inputs[k]["linkIds"].append(inner)

    inner_nodes = [nodes[i] for i in sorted(inside, key=lambda i: (nodes[i]["order"], i))]
    x0 = min(n["pos"][0] for n in inner_nodes)
    x1 = max(n["pos"][0] + n["size"][0] for n in inner_nodes)
    for io in sub_inputs + sub_outputs:
        io["id"] = str(uuid.uuid5(NS, f"{name}/{'in' if io in sub_inputs else 'out'}/{io['name']}"))
    sub = {
        "id": sub_id, "version": 1, "revision": 0, "config": {}, "name": title,
        "state": {"lastGroupId": len(wf.get("groups") or []), "lastNodeId": max(inside), "lastLinkId": max([l["id"] for l in inner_links], default=0), "lastRerouteId": 0},
        "inputNode": {"id": SUB_IN, "bounding": [x0 - 260, 0, 120, 40 + 20 * len(sub_inputs)]},
        "outputNode": {"id": SUB_OUT, "bounding": [x1 + 140, 0, 120, 40 + 20 * len(sub_outputs)]},
        "inputs": sub_inputs, "outputs": sub_outputs, "widgets": [],
        "nodes": inner_nodes, "groups": [g for g in wf.get("groups") or [] if any(_within(n, g) for n in inner_nodes)],
        "links": inner_links, "extra": {},
    }

    # the box and what stays outside, left to right: what it reads, the box, what it saves or shows
    tall = sum(1 for g in groups if g["type"] == "STRING")
    size = [440 if tall else 340, 50 + 26 * max(len(inst_in) - len(groups), len(inst_out)) + 32 * len(groups) + 110 * tall]
    instance = {"id": me, "type": sub_id, "pos": [0, 0], "size": size, "flags": {}, "order": 1, "mode": 0, "title": title,
                "inputs": inst_in, "outputs": inst_out, "properties": {}, "widgets_values": values_out}
    left = [n for i, n in nodes.items() if i not in inside and any(l[1] == i for l in top_links)]
    right = [n for i, n in nodes.items() if i not in inside and n not in left]
    y = 0
    for n in left:
        n["pos"], y, n["order"] = [-n["size"][0] - 80, y], y + n["size"][1] + 60, 0
    y = 0
    for i, n in enumerate(right):
        n["pos"], y, n["order"] = [size[0] + 80, y], y + n["size"][1] + 60, 2 + i
    out = {k: v for k, v in wf.items() if k not in ("nodes", "links", "groups")}
    out.update({"nodes": [*left, instance, *right], "links": top_links, "groups": [],
                "last_node_id": me, "last_link_id": max([l[0] for l in top_links] + [l["id"] for l in inner_links], default=0),
                "definitions": {"subgraphs": [sub]}})
    return out
