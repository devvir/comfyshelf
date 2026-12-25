"""Build ComfyShelf's family recipes from ComfyUI's official workflow templates (dev tool).

    python -m tools.recipes TEMPLATES_DIR [--comfy http://127.0.0.1:8188] [--check]

Each recipe in SPECS names a template from github.com/Comfy-Org/workflow_templates. The template
(editor format, with subgraphs) is flattened and turned into API format using ComfyUI's
/object_info for widget names; switches are settled (optional prompt upsamplers off), primitives
used once are folded into their consumer, a ResolutionSelector becomes width/height primitives,
everything not feeding the saved image is dropped, prompts are emptied and the denoiser's file
becomes "{model}". The result is written to app/recipes/<family>/<name>.json. --check queues each
recipe on that ComfyUI (with empty stand-in files for its models) so ComfyUI validates the graph.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.anatomy import Anatomy  # noqa: E402

VIRTUAL = {"Note", "MarkdownNote", "PrimitiveNode", "Reroute"}
PRIMITIVES = {"PrimitiveInt", "PrimitiveFloat", "PrimitiveString", "PrimitiveStringMultiline", "PrimitiveBoolean"}
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}
SAVES = {"SaveImage", "SaveImageAdvanced"}


def _links(raw) -> dict:
    out = {}
    for l in raw or []:
        if isinstance(l, dict):
            out[l["id"]] = (l["origin_id"], l["origin_slot"], l["target_id"], l["target_slot"])
        else:
            out[l[0]] = (l[1], l[2], l[3], l[4])
    return out


class Converter:
    def __init__(self, info: dict):
        self.info = info

    # ----- widget values -> named inputs
    def widgets(self, cls: str, values) -> dict:
        spec = self.info[cls]["input"]
        order = self.info[cls].get("input_order") or {k: list(v) for k, v in spec.items()}
        names, required = [], []
        for part in ("required", "optional"):
            for name in order.get(part, []):
                t, *opt = spec[part][name]
                opt = opt[0] if opt else {}
                if isinstance(t, list) or t in WIDGET_TYPES:
                    names.append(name)
                    if part == "required":
                        required.append(name)
                    if t == "INT" and (opt.get("control_after_generate") or name in ("seed", "noise_seed")):
                        names.append(None)  # the "randomize/fixed" control widget
        if isinstance(values, dict):
            return {k: v for k, v in values.items() if k in names}
        values = list(values or [])
        if len(values) == len([n for n in names if n]) < len(names):
            names = [n for n in names if n]  # an older template without the seed control value
        elif len(values) > len(names) or len(values) < len(required):
            raise ValueError(f"{cls}: {len(values)} widget values for widgets {names}")
        return {n: v for n, v in zip(names, values) if n}  # fewer: newer optional widgets keep their defaults

    # ----- flattening
    def flatten(self, wf: dict) -> dict:
        """Editor workflow -> {key: {"class_type", "inputs"}} with links as [key, slot]."""
        subs = {s["id"]: s for s in wf.get("definitions", {}).get("subgraphs", [])}
        nodes: dict = {}

        def scope(prefix, raw_nodes, raw_links, parent=None):
            links = _links(raw_links)
            by_id = {n["id"]: n for n in raw_nodes}
            return {"prefix": prefix, "nodes": by_id, "links": links, "parent": parent}

        def source(sc, link_id):
            """Follow a link to the real node output it comes from: (key, slot) or ("const", value)."""
            o_id, o_slot, _, _ = sc["links"][link_id]
            if o_id == -10:  # a subgraph input: continue outside
                inst, outer = sc["parent"]
                sub = subs[inst["type"]]
                name = sub["inputs"][o_slot]["name"]
                inp = next((i for i in inst.get("inputs", []) if i["name"] == name), None)
                if inp is None or inp.get("link") is None:  # not linked outside: the instance's value
                    vals = promoted(inst, sub)
                    return ("const", vals[name]) if name in vals else None
                return source(outer, inp["link"])
            n = sc["nodes"][o_id]
            if n["type"] == "Reroute":
                return source(sc, n["inputs"][0]["link"])
            if n.get("mode") == 4:  # bypassed: its input of the same type passes through
                t = n["outputs"][o_slot]["type"]
                i = next((i for i in n.get("inputs", []) if i.get("type") == t and i.get("link") is not None), None)
                return source(sc, i["link"]) if i else None
            if n["type"] == "PrimitiveNode":
                return ("const", n["widgets_values"][0])
            if n["type"] in subs:
                sub = subs[n["type"]]
                inner = scope(sc["prefix"] + f"{o_id}:", sub["nodes"], sub["links"], (n, sc))
                lid = sub["outputs"][o_slot]["linkIds"][0]
                return source(inner, lid)
            return (sc["prefix"] + str(o_id), o_slot)

        def promoted(inst, sub):
            """A subgraph instance's own widget values: one per widget-typed subgraph input."""
            names = [i["name"] for i in sub["inputs"] if i.get("type") in WIDGET_TYPES]
            vals = inst.get("widgets_values")
            return dict(zip(names, vals)) if isinstance(vals, list) and len(vals) == len(names) else {}

        def walk(sc):
            for n in sc["nodes"].values():
                if n["type"] in VIRTUAL or n.get("mode") in (2, 4):
                    continue
                if n["type"] in subs:
                    sub = subs[n["type"]]
                    walk(scope(sc["prefix"] + f"{n['id']}:", sub["nodes"], sub["links"], (n, sc)))
                    continue
                if n["type"] not in self.info:
                    raise ValueError(f"unknown node {n['type']}")
                try:
                    inputs = self.widgets(n["type"], n.get("widgets_values"))
                except ValueError as e:  # fine unless the node is kept (prompt upsamplers that end up off)
                    inputs = {"__error__": str(e)}
                for i in n.get("inputs", []):
                    if i.get("link") is None:
                        continue
                    src = source(sc, i["link"])
                    if src is None:
                        continue
                    inputs[i["name"]] = src[1] if src[0] == "const" else [src[0], src[1]]
                nodes[sc["prefix"] + str(n["id"])] = {"class_type": n["type"], "inputs": inputs}

        walk(scope("", wf["nodes"], wf.get("links")))
        return nodes


def _consumers(g: dict, key: str) -> list:
    return [(k, name) for k, n in g.items() for name, v in n["inputs"].items() if isinstance(v, list) and v[0] == key]


def _resolution(inp: dict) -> tuple[int, int]:
    a = inp.get("aspect_ratio", "1:1").split(" ")[0]
    w_r, h_r = (float(x) for x in a.split(":"))
    m = int(inp.get("multiple", 16)) or 16
    area = float(inp.get("megapixels", 1.0)) * 1024 * 1024
    w = math.sqrt(area * w_r / h_r)
    return int(round(w / m) * m), int(round(w * h_r / w_r / m) * m)


AVOID = ("TextGenerateV2", "LoadImage")  # prompt upsamplers and reference images: off in plain text-to-image


def _feeds(g: dict, link, cls: str) -> bool:
    todo, seen = [link], set()
    while todo:
        v = todo.pop()
        if not isinstance(v, list) or v[0] in seen or v[0] not in g:
            continue
        seen.add(v[0])
        if g[v[0]]["class_type"] == cls:
            return True
        todo += list(g[v[0]]["inputs"].values())
    return False


def _splice(g: dict, key: str, to) -> None:
    for ck, name in _consumers(g, key):
        g[ck]["inputs"][name] = to
    del g[key]


def simplify(g: dict, literals: dict | None = None) -> dict:
    # outputs replaced by a value (a layout prompt builder -> plain text)
    for k, n in list(g.items()):
        if n["class_type"] in (literals or {}):
            _splice(g, k, literals[n["class_type"]])
    # preview nodes pass their input through
    for k, n in list(g.items()):
        if n["class_type"] == "PreviewAny":
            _splice(g, k, n["inputs"].get("source"))
    # switches: as the template has them, except that upsamplers and reference images are off
    for k, n in list(g.items()):
        if n["class_type"] != "ComfySwitchNode":
            continue
        s = n["inputs"].get("switch")
        while isinstance(s, list):
            s = g[s[0]]["inputs"].get("value")
        t, f = n["inputs"].get("on_true"), n["inputs"].get("on_false")
        for cls in AVOID:
            if _feeds(g, t, cls) != _feeds(g, f, cls):
                s = not _feeds(g, t, cls)
        chosen = t if s else f
        _splice(g, k, chosen)
    # Flux's two-text encoder: one prompt (what CLIPTextEncode does for Flux) and its guidance
    for k, n in list(g.items()):
        if n["class_type"] == "CLIPTextEncodeFlux":
            i = n["inputs"]
            g[k + "g"] = {"class_type": "FluxGuidance", "inputs": {"guidance": i.get("guidance", 3.5), "conditioning": [k, 0]}}
            for ck, name in _consumers(g, k):
                if ck != k + "g":
                    g[ck]["inputs"][name] = [k + "g", 0]
            g[k] = {"class_type": "CLIPTextEncode", "inputs": {"text": i.get("t5xxl", ""), "clip": i["clip"]}}
    # a resolution selector: a width and a height primitive
    for k, n in list(g.items()):
        if n["class_type"] != "ResolutionSelector":
            continue
        w, h = _resolution(n["inputs"])
        g[k + "w"] = {"class_type": "PrimitiveInt", "inputs": {"value": w}}
        g[k + "h"] = {"class_type": "PrimitiveInt", "inputs": {"value": h}}
        for ck, name in _consumers(g, k):
            g[ck]["inputs"][name] = [k + "w", 0] if g[ck]["inputs"][name][1] == 0 else [k + "h", 0]
        del g[k]
    # saving: one plain SaveImage
    saves = [k for k, n in g.items() if n["class_type"] in SAVES]
    if len(saves) != 1:
        raise ValueError(f"{len(saves)} save nodes")
    g[saves[0]] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyShelf", "images": g[saves[0]]["inputs"]["images"]}}
    # keep what feeds the image
    keep, todo = set(), [saves[0]]
    while todo:
        k = todo.pop()
        if k in keep:
            continue
        keep.add(k)
        todo += [v[0] for v in g[k]["inputs"].values() if isinstance(v, list)]
    g = {k: v for k, v in g.items() if k in keep}
    bad = [n["inputs"]["__error__"] for n in g.values() if "__error__" in n["inputs"]]
    if bad:
        raise ValueError("; ".join(bad))
    # primitives used once: folded into their consumer (until none is left)
    folded = True
    while folded:
        folded = False
        for k, n in list(g.items()):
            if n["class_type"] in PRIMITIVES and "value" in n["inputs"] and not isinstance(n["inputs"]["value"], list):
                cons = _consumers(g, k)
                if len(cons) == 1:
                    ck, name = cons[0]
                    g[ck]["inputs"][name] = n["inputs"]["value"]
                    del g[k]
                    folded = True
    _share_size(g)
    return g


def _share_size(g: dict) -> None:
    """Nodes that repeat the image size (Flux2Scheduler, ModelSamplingFlux...) take it from the same
    width/height primitives as the latent, so that setting the size sets it everywhere."""
    lat = next((n for n in g.values() if "Latent" in n["class_type"] and isinstance(n["inputs"].get("width"), int)), None)
    if not lat:
        return
    w, h = lat["inputs"]["width"], lat["inputs"]["height"]
    same = [n for n in g.values() if n["inputs"].get("width") == w and n["inputs"].get("height") == h and "Primitive" not in n["class_type"]]
    if len(same) < 2:
        return
    g["size_w"] = {"class_type": "PrimitiveInt", "inputs": {"value": w}}
    g["size_h"] = {"class_type": "PrimitiveInt", "inputs": {"value": h}}
    for n in same:
        n["inputs"]["width"], n["inputs"]["height"] = ["size_w", 0], ["size_h", 0]


def renumber(g: dict) -> dict:
    ids = {k: str(i + 1) for i, k in enumerate(g)}
    out = {}
    for k, n in g.items():
        inputs = {name: ([ids[v[0]], v[1]] if isinstance(v, list) else v) for name, v in n["inputs"].items()}
        out[ids[k]] = {"class_type": n["class_type"], "inputs": inputs}
    return out


def finish(g: dict) -> tuple[dict, str]:
    """Empty prompts, "{model}" in the denoiser loader; returns the graph and the template's model file."""
    a = Anatomy(g)
    for role in ("positive", "negative"):
        for s in (a.text.get(role) or {}).values():
            if s:
                g[s.node]["inputs"][s.key] = ""
    model = g[a.loader.node]["inputs"][a.loader.key]
    g[a.loader.node]["inputs"][a.loader.key] = "{model}"
    return g, model


def template_files(wf: dict) -> dict:
    """The model files a template lists, with their folder and download link."""
    out = {}
    nodes = list(wf["nodes"]) + [n for sub in wf.get("definitions", {}).get("subgraphs", []) for n in sub["nodes"]]
    for n in nodes:
        for m in n.get("properties", {}).get("models", []) or []:
            if m.get("name") and m.get("url"):
                out[m["name"]] = {"folder": m.get("directory"), "url": m["url"]}
    return dict(sorted(out.items()))


def build(templates: Path, spec: dict, info: dict) -> tuple[dict, str, dict]:
    wf = json.loads((templates / f"{spec['template']}.json").read_text())
    g = Converter(info).flatten(wf)
    for (cls, name), v in spec.get("set", {}).items():
        for n in g.values():
            if n["class_type"] == cls:
                n["inputs"][name] = v
    g = simplify(g, spec.get("literals"))
    g, model = finish(renumber(g))
    return g, spec.get("model", model), template_files(wf)


T = lambda t, **kw: {"template": t, **kw}
DISTILLED = {("Flux2Scheduler", "steps"): 4, ("CFGGuider", "cfg"): 1.0}  # Klein distilled: BFL's 4 steps, no CFG
# family, recipe, template (and changes). Recipes without one here are written by hand (sd15/txt2img,
# sdxl/txt2img-gl, flux/txt2img-aio, zimage/txt2img-aio, auraflow/*): the tool leaves them alone.
SPECS = [(f, n, t if isinstance(t, dict) else T(t)) for f, n, t in [
    ("sdxl", "txt2img", "image_sdxl_simple"),
    ("sd35", "txt2img", "sd3.5_simple_example"),
    ("flux", "txt2img", "flux_dev_full_text_to_image"),
    ("flux", "txt2img-krea", "flux1_krea_dev"),
    ("flux", "txt2img-schnell", "flux_schnell_full_text_to_image"),
    ("flux2", "txt2img", "image_flux2_text_to_image"),
    ("flux2_klein4b", "txt2img", T("image_flux2_klein_text_to_image", set=DISTILLED, model="flux-2-klein-4b.safetensors")),
    ("flux2_klein4b", "txt2img-base", "image_flux2_klein_text_to_image"),
    ("flux2_klein9b", "txt2img", T("image_flux2_text_to_image_9b", set=DISTILLED)),
    ("flux2_klein9b", "txt2img-base", "image_flux2_text_to_image_9b"),
    ("flux3_klein", "txt2img", "image_flux3_klein_distilled_t2i"),
    ("flux3_klein", "txt2img-base", "image_flux3_klein_t2i"),
    ("chroma", "txt2img", "image_chroma_text_to_image"),
    ("chroma_radiance", "txt2img", "image_chroma1_radiance_text_to_image"),
    ("zimage", "txt2img", "image_z_image_turbo"),
    ("zimage", "txt2img-base", "image_z_image"),
    ("qwen_image", "txt2img", "image_qwen_image"),
    ("qwen_image", "txt2img-2512", "image_qwen_Image_2512"),
    ("qwen_image2", "txt2img", "image_qwen_image_2_1_t2i"),
    ("qwen_image2", "txt2img-turbo", "image_qwen_image_2_1_turbo_t2i"),
    ("krea2", "txt2img", "image_krea2_turbo_t2i"),
    ("hidream", "txt2img", "hidream_i1_full"),
    ("hidream", "txt2img-dev", "hidream_i1_dev"),
    ("hidream", "txt2img-fast", "hidream_i1_fast"),
    ("hidream_o1", "txt2img", "image_hidream_o1"),
    ("hidream_o1", "txt2img-dev", "image_hidream_o1_dev"),
    ("lumina2", "txt2img", "image_netayume_lumina_t2i"),
    ("newbie", "txt2img", T("image_newbieimage_exp0_1-t2i", literals={"StringReplace": ""})),  # plain prompts, not its XML template
    ("anima", "txt2img", "image_anima_base_v1"),
    ("ernie", "txt2img", "image_ernie_image"),
    ("ernie", "txt2img-turbo", "image_ernie_image_turbo"),
    ("ideogram4", "txt2img", T("image_ideogram4_t2i", set={  # the template's "Default" preset
        ("Ideogram4Scheduler", "steps"): 20, ("Ideogram4Scheduler", "mu"): 0.0, ("Ideogram4Scheduler", "std"): 1.75})),
    ("minimax_h3", "txt2img", T("image_minimax_h3_image_t2i", set={  # its default size, said
        ("MiniMaxH3ImageConditioning", "width"): 2048, ("MiniMaxH3ImageConditioning", "height"): 2048})),
    ("minimax_h3", "txt2img-p", "image_p_h3_t2i"),  # P-H3: a still picture from H3's video model
    ("moss", "txt2img", T("image_moss_image_t2i", literals={"MOSSImageLayoutPrompt": ""})),
    ("lens", "txt2img", "image_lens_t2i"),
    ("lens", "txt2img-turbo", "image_lens_turbo_t2i"),
    ("boogu", "txt2img", "image_boogu_image_0_1_turbo_t2i"),
    ("mage_flow", "txt2img", "image_mage_flow_t2i_int8"),
    ("mage_flow", "txt2img-turbo", "image_mage_flow_turbo_t2i_int8"),
    ("ming", "txt2img", "image_ming_image_01_design_t2i"),
    ("longcat", "txt2img", "image_longcat_text_to_image"),
    ("ovis", "txt2img", "image_ovis_text_to_image"),
    ("kandinsky5", "txt2img", "image_kandinsky5_t2i"),
    ("capybara", "txt2img", "Image_capybara_v0_1_text_to_image"),
    ("pixeldit", "txt2img", "image_pixeldit_t2i"),
    ("omnigen2", "txt2img", "image_omnigen2_t2i"),
]]

FOLDERS = {"ckpt_name": "checkpoints", "unet_name": "diffusion_models", "vae_name": "vae", "lora_name": "loras",
           "clip_name": "text_encoders", "clip_name1": "text_encoders", "clip_name2": "text_encoders",
           "clip_name3": "text_encoders", "clip_name4": "text_encoders"}


def check(comfy: str, models_dir: Path, g: dict, model: str) -> dict:
    g = json.loads(json.dumps(g).replace('"{model}"', json.dumps(model)))
    for n in g.values():
        for name, v in n["inputs"].items():
            if name in FOLDERS and isinstance(v, str):
                p = models_dir / FOLDERS[name] / v
                p.parent.mkdir(parents=True, exist_ok=True)
                p.touch()
    req = urllib.request.Request(f"{comfy}/prompt", json.dumps({"prompt": g}).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return {"ok": json.load(r).get("prompt_id")}
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


def _links_of(n: dict) -> dict:
    return {k: v for k, v in n["inputs"].items() if isinstance(v, list) and len(v) == 2}


def variant_of(main: dict, g: dict, of: str) -> dict | None:
    """g as its family's main recipe with a few inputs set, when that is all it is: {"of": the main one's name, "set":
    {"node.input": value}}. None when it is built another way: it keeps a workflow of its own. The nodes are told
    apart by what they are wired to, not by their numbers. A seed is no difference: every task has its own."""
    same: dict[str, str] = {}

    def walk(k: str, m: str) -> bool:
        if k in same:
            return same[k] == m
        a, b = main[m], g[k]
        if a["class_type"] != b["class_type"] or a["inputs"].keys() != b["inputs"].keys() or _links_of(a).keys() != _links_of(b).keys():
            return False
        same[k] = m
        return all(v[1] == _links_of(a)[i][1] and walk(v[0], _links_of(a)[i][0]) for i, v in _links_of(b).items())

    ends = [next(k for k, n in x.items() if n["class_type"] == "SaveImage") for x in (g, main)]
    if not walk(*ends) or len(same) != len(g) or len(set(same.values())) != len(main):
        return None
    return {"of": of, "set": {f"{m}.{i}": v for k, m in sorted(same.items(), key=lambda x: int(x[1])) for i, v in g[k]["inputs"].items()
                              if i not in _links_of(g[k]) and v != main[m]["inputs"][i] and i not in ("seed", "noise_seed")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("templates", type=Path)
    ap.add_argument("--comfy", default="http://127.0.0.1:8188")
    ap.add_argument("--check", type=Path, help="ComfyUI's models folder, for stand-in files")
    ap.add_argument("only", nargs="*", help="families or family/recipe to build")
    a = ap.parse_args()
    info = json.load(urllib.request.urlopen(f"{a.comfy}/object_info"))
    index_path = ROOT / "app" / "recipes" / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {"recipes": {}, "files": {}}
    for fam, name, spec in SPECS:
        if a.only and fam not in a.only and f"{fam}/{name}" not in a.only:
            continue
        try:
            g, model, files = build(a.templates, spec, info)
        except Exception as e:  # noqa: BLE001
            print(f"{fam}/{name}: FAILED {e}")
            continue
        out = ROOT / "app" / "recipes" / fam / f"{name}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        first = out.with_name("txt2img.json")
        short = variant_of(json.loads(first.read_text()), g, first.stem) if name != first.stem else None
        out.write_text(json.dumps(short or g, indent=1) + "\n")
        was = index["recipes"].get(f"{fam}/{name}", {})  # "for" (the models it is made for) is written by hand
        index["recipes"][f"{fam}/{name}"] = {"model": model, "template": spec["template"], **({"for": was["for"]} if "for" in was else {})}
        index["files"].update(files)
        res = check(a.comfy, a.check, g, model) if a.check else {}
        print(f"{fam}/{name}: {model}", "" if not a.check else ("ok" if "ok" in res else json.dumps(res)[:600]))
    index["recipes"] = dict(sorted(index["recipes"].items()))
    index["files"] = dict(sorted(index["files"].items(), key=lambda kv: kv[0].lower()))
    index_path.write_text(json.dumps(index, indent=1) + "\n")


if __name__ == "__main__":
    main()
