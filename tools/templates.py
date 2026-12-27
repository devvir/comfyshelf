"""Build ComfyShelf's shipped templates (templates/<Group>/<name>.json) from their specs (dev tool).

    python -m tools.templates [--comfy http://127.0.0.1:8188] [NAME...]

Each spec is one module in tools/template_specs/<group>/<name>.py (a new template is a new file): a SPEC dict
(title, purpose, description, tags, vram) and build(b), which adds the nodes stage by stage with the Builder below.
A spec can also have MODELS (file name -> folder, download link) for the model files MODELS below does not know;
a family's module (tools/template_specs/_<family>.py) usually has them for all its templates.
The graph is laid out for the canvas (app/canvas.to_workflow), its stages framed as groups left to right, and every
model file named in it given its download link (properties.models, as ComfyUI's own templates carry them). Each
gets a card picture beside it (<name>.webp): its title, stages and model families.

An extension of ours has its specs in extensions/<id>/template_specs/<Group>/<name>.py, named "<id>:<Group>/<name>"
here, and built into its own templates/ folder.

Node definitions come from the engine's (--comfy) or, without one, from the fixture tests read
(tests/fixtures/engine_object_info.json.gz), so a template can be built without an engine running.
tests/test_templates.py checks every template against those definitions."""
from __future__ import annotations

import argparse
import gzip
import importlib
import json
import sys
import urllib.request
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import canvas, workflow  # noqa: E402
from tools import subgraphs  # noqa: E402
from app.graph import Graph, Node, Out  # noqa: E402

SPECS = Path(__file__).resolve().parent / "template_specs"
OUT = ROOT / "templates"
EXTENSIONS = ROOT / "extensions"
FIXTURE = ROOT / "tests" / "fixtures" / "engine_object_info.json.gz"
HF = "https://huggingface.co"

# every model file a template may name: folder (under ComfyUI's models/) and where to download it
MODELS: dict[str, tuple[str, str]] = {
    "sd_xl_base_1.0.safetensors": ("checkpoints", f"{HF}/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors"),
    "z_image_turbo_bf16.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_bf16.safetensors"),
    "qwen_3_4b.safetensors": ("text_encoders", f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors"),
    "ae.safetensors": ("vae", f"{HF}/Comfy-Org/Lumina_Image_2.0_Repackaged/resolve/main/split_files/vae/ae.safetensors"),
    "4x-UltraSharp.safetensors": ("upscale_models", f"{HF}/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.safetensors"),
    "face_yolov8m.pt": ("ultralytics/bbox", f"{HF}/Bingsu/adetailer/resolve/main/face_yolov8m.pt"),
    "hand_yolov8s.pt": ("ultralytics/bbox", f"{HF}/Bingsu/adetailer/resolve/main/hand_yolov8s.pt"),
    "dino_v3_L_naf_fp32.safetensors": ("clip_vision", f"{HF}/Comfy-Org/Pixal3D/resolve/main/clip_vision/dino_v3_L_naf_fp32.safetensors"),
    "moge_2_vitl_normal_fp16.safetensors": ("geometry_estimation", f"{HF}/Comfy-Org/MoGe/resolve/main/geometry_estimation/moge_2_vitl_normal_fp16.safetensors"),
    "birefnet.safetensors": ("background_removal", f"{HF}/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors"),
    "qwen_image_edit_2511_fp8mixed.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/Qwen-Image-Edit_ComfyUI/resolve/main/split_files/diffusion_models/qwen_image_edit_2511_fp8mixed.safetensors"),
    "qwen_2.5_vl_7b_fp8_scaled.safetensors": ("text_encoders", f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"),
    "qwen_image_vae.safetensors": ("vae", f"{HF}/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors"),
    "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors": ("loras", f"{HF}/lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"),
    "film_net_fp16.safetensors": ("frame_interpolation", f"{HF}/Comfy-Org/frame_interpolation/resolve/main/frame_interpolation/film_net_fp16.safetensors"),
    "umt5_xxl_fp8_e4m3fn_scaled.safetensors": ("text_encoders", f"{HF}/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    "wan_2.1_vae.safetensors": ("vae", f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan_2.1_vae.safetensors"),
    "wan2.2_vae.safetensors": ("vae", f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors"),
    "wan2.2_ti2v_5B_fp16.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors"),
    "wan2.1_14B_SCAIL_2_int8_convrot.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/SCAIL-2/resolve/main/diffusion_models/wan2.1_14B_SCAIL_2_int8_convrot.safetensors"),
    "wan2.1_14B_SCAIL_2_fp16.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/SCAIL-2/resolve/main/diffusion_models/wan2.1_14B_SCAIL_2_fp16.safetensors"),
    "wan2.1_SCAIL_2_DPO_lora_bf16.safetensors": ("loras", f"{HF}/Comfy-Org/SCAIL-2/resolve/main/loras/wan2.1_SCAIL_2_DPO_lora_bf16.safetensors"),
    "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors": ("loras", f"{HF}/Kijai/WanVideo_comfy/resolve/main/Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"),
    "clip_vision_h.safetensors": ("clip_vision", f"{HF}/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors"),
    "sam3.1_multiplex_fp16.safetensors": ("checkpoints", f"{HF}/Comfy-Org/sam3.1/resolve/main/checkpoints/sam3.1_multiplex_fp16.safetensors"),
    **{f"wan2.2_{k}_{n}_noise_14B_fp8_scaled.safetensors": ("diffusion_models", f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/diffusion_models/wan2.2_{k}_{n}_noise_14B_fp8_scaled.safetensors")
       for k in ("t2v", "i2v") for n in ("high", "low")},
    **{f"wan2.2_{k}_lightx2v_4steps_lora_{v}_{n}_noise.safetensors": ("loras", f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/loras/wan2.2_{k}_lightx2v_4steps_lora_{v}_{n}_noise.safetensors")
       for k, v in (("t2v", "v1.1"), ("i2v", "v1")) for n in ("high", "low")},
}


class Builder:
    """A template's graph, built stage by stage: every node added inside `with b.stage("Name"):` is framed in
    that stage's group on the canvas."""

    def __init__(self):
        self.g = Graph()
        self.stages: list[str] = []
        self.stage_of: dict[str, str] = {}
        self._now = "Models"

    @contextmanager
    def stage(self, name: str):
        before, self._now = self._now, name
        try:
            yield
        finally:
            self._now = before

    def add(self, class_type: str, title: str | None = None, **inputs) -> Node:
        n = self.g.add(class_type, **inputs)
        if title:
            self.g.nodes[n.id]["_meta"] = {"title": title}
        if self._now not in self.stages:
            self.stages.append(self._now)
        self.stage_of[n.id] = self._now
        return n

    def text(self, clip: Out, text: str | Out, title: str) -> Out:
        return self.add("CLIPTextEncode", title=title, text=text, clip=clip)[0]


def defs_from(comfy: str | None):
    if comfy:
        with urllib.request.urlopen(f"{comfy}/object_info", timeout=60) as r:  # noqa: S310 - a dev's own engine
            info = json.load(r)
    else:
        info = json.loads(gzip.decompress(FIXTURE.read_bytes()))
    return info.get


def _layout(wf: dict, b: Builder, defs) -> None:
    """Stages left to right, each a group; inside a stage, nodes in the order they run, column by column."""
    by_id = {str(n["id"]): n for n in wf["nodes"]}
    groups, x = [], 0
    for stage in b.stages:
        ids = [k for k, s in b.stage_of.items() if s == stage]
        cols: dict[int, list] = {}
        for k in ids:
            cols.setdefault(by_id[k]["order"], []).append(by_id[k])
        left = x
        for col in [cols[c] for c in sorted(cols)]:
            y, width = 0, 0
            for n in col:
                n["pos"] = [x, y]
                y += n["size"][1] + 50
                width = max(width, n["size"][0])
            x += width + 60
        bottom = max((n["pos"][1] + n["size"][1] for k in ids for n in [by_id[k]]), default=0)
        groups.append({"title": stage, "bounding": [left - 30, -70, x - left, bottom + 110], "color": "#3f789e", "font_size": 24, "flags": {}})
        x += 80
    wf["groups"] = groups


def _finish(wf: dict, defs, links: dict[str, tuple[str, str]]) -> None:
    """Seeds random on each run, but for a pass that adds no noise (its seed is never used: 0, fixed, as ComfyUI's
    own templates have it); every model file named gets its download link (links: file name -> folder, link)."""
    for n in wf["nodes"]:
        d = defs(n["type"]) or {}
        values = n.get("widgets_values") or []
        for i, w in enumerate(canvas.widgets(d)):
            if w["name"] == "control_after_generate" and i < len(values):
                values[i] = w["default"]  # (a width or a length is a number too: only a seed is another each time)
        named = [v.split("/")[-1] for v in values if isinstance(v, str)]
        models = [{"name": m, "url": links[m][1], "directory": links[m][0]} for m in named if m in links]
        if models:
            n["properties"]["models"] = models
        shown = [w for w in canvas.widgets(d) if w["name"] not in ("control_after_generate", "control_filter_list", "upload")]
        tall = sum(1 for w in shown if isinstance(w.get("spec"), list) and len(w["spec"]) > 1 and isinstance(w["spec"][1], dict) and w["spec"][1].get("multiline"))
        sockets = max(len(n.get("inputs") or []) - sum(1 for i in n.get("inputs") or [] if i.get("widget")), len(n.get("outputs") or []))
        n["size"] = [max(n["size"][0], 340), max(n["size"][1], 50 + 26 * sockets + 32 * len(shown) + 120 * tall)]  # every field counted: frames fit
        if n["type"] == "CLIPTextEncode":  # a prompt: room to read it
            n["size"] = [420, max(n["size"][1], 200)]
    workflow.quiet_idle_seeds(wf)


def build(name: str, defs, **options) -> tuple[Path, dict]:
    """options: what the spec's build takes besides the builder (parts: how many parts a video is made in)."""
    theirs, _, rest = name.rpartition(":")  # "<extension>:<Group>/<name>": an extension's own
    mod = _their_spec(theirs, rest) if theirs else importlib.import_module(f"tools.template_specs.{name.replace('/', '.')}")
    b = Builder()
    mod.build(b, **options)
    wf = canvas.to_workflow(b.g.api(), defs)
    _finish(wf, defs, {**MODELS, **getattr(mod, "MODELS", {})})  # a spec (or its family's module) can name its own models
    _layout(wf, b, defs)
    spec = dict(mod.SPEC)
    kept = [n["inputs"]["label"] for n in b.g.nodes.values() if n["class_type"] == "ShelfArtifact"]
    wf["extra"] = {"ds": {"scale": 0.6, "offset": [60, 120]}, "shelf": {**spec, "stages": b.stages, **({"artifacts": kept} if kept else {}),
                                                                   **({"spec": name} if spec.get("parts") or spec.get("choose_parts") or spec.get("together") else {})}}  # built again for each file, or for the parts chosen
    group = rest.split("/")[0] if theirs else name.split("/")[0].capitalize()  # the folder; the Templates window shows "_" as a space
    if group not in PLAIN:
        wf = subgraphs.pack(wf, defs, name, spec["title"], b.stage_of)
    return (EXTENSIONS / theirs / "templates" if theirs else OUT) / group / f"{rest.split('/')[1]}.json", wf


def _their_spec(extension: str, rest: str):
    """A spec kept in an extension: a module read from its file (the extension's folders are not packages of the app)."""
    import importlib.util
    path = EXTENSIONS / extension / "template_specs" / f"{rest}.py"
    spec = importlib.util.spec_from_file_location(f"template_specs_{extension}_{rest.replace('/', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PLAIN = {"Basics"}  # left unpacked: every node in sight, for learning how a workflow is made (and the Start page reads them)

FAMILIES = ("SDXL", "Z-Image", "Wan 2.2", "Wan 2.1", "Qwen-Image", "Flux", "LTX-2", "LTX-2.3", "LTX-2.5", "HunyuanVideo 1.5",
            "MiniMax H3", "Kandinsky 5")  # the tags drawn on a card's picture
ACCENT, INK, DIM, CARD, PILL = (255, 176, 46), (230, 234, 240), (140, 150, 165), (17, 22, 29), (34, 41, 52)


def picture(path: Path, shelf: dict) -> None:
    """The template's card picture: its kind, title, the stages it runs (loaders, prompt and save left out) and the
    model families it uses. Drawn with Pillow's own font, so every machine draws the same picture."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda n: ImageFont.load_default(size=n)  # noqa: E731
    im = Image.new("RGB", (640, 480), CARD)
    d = ImageDraw.Draw(im)
    d.text((36, 30), path.parent.name.replace("_", " ").upper(), font=font(20), fill=ACCENT)
    words, lines, line = shelf["title"].split(), [], ""
    for w in words:
        if d.textlength(f"{line} {w}".strip(), font=font(38)) > 568:
            lines.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    lines.append(line)
    y = 64
    for ln in lines[:3]:
        d.text((36, y), ln, font=font(38), fill=INK)
        y += 46
    x, y = 36, max(y + 28, 220)
    steps = [s for s in shelf.get("stages") or [] if s not in ("Models", "Prompt", "Save")]
    for i, st in enumerate(steps):
        w, arrow = d.textlength(st, font=font(22)) + 28, 26 if i else 0  # an arrow leads every stage but the first
        if x + arrow + w > 604:
            x, y = 36, y + 52
        if arrow:
            d.text((x + 6, y + 6), "›", font=font(26), fill=ACCENT)
            x += arrow
        d.rounded_rectangle((x, y, x + w, y + 38), radius=19, fill=PILL, outline=(70, 82, 100))
        d.text((x + 14, y + 8), st, font=font(22), fill=INK)
        x += w + 4
    x = 36
    for fam in [t for t in shelf.get("tags") or [] if t in FAMILIES]:
        w = d.textlength(fam, font=font(20)) + 24
        d.rounded_rectangle((x, 412, x + w, 446), radius=8, outline=ACCENT, width=2)
        d.text((x + 12, 418), fam, font=font(20), fill=ACCENT)
        x += w + 10
    if shelf.get("vram"):
        txt = f"~{shelf['vram']} GB"
        d.text((604 - d.textlength(txt, font=font(20)), 418), txt, font=font(20), fill=DIM)
    im.save(path.with_suffix(".webp"), quality=88)


def names() -> list[str]:
    ours = sorted(f"{p.parent.name}/{p.stem}" for p in SPECS.glob("*/*.py") if not p.name.startswith("_"))
    theirs = sorted(f"{p.parents[2].name}:{p.parent.name}/{p.stem}" for p in EXTENSIONS.glob("*/template_specs/*/*.py") if not p.name.startswith("_"))
    return ours + theirs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--comfy", help="an engine to read node definitions from (default: the tests' fixture)")
    ap.add_argument("only", nargs="*", help="group/name of the templates to build (default: all)")
    a = ap.parse_args()
    defs = defs_from(a.comfy)
    for name in a.only or names():
        path, wf = build(name, defs)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(wf, indent=1, ensure_ascii=False) + "\n")
        picture(path, wf["extra"]["shelf"])
        print(f"{path.relative_to(ROOT)}: {len(wf['nodes'])} nodes, stages {', '.join(wf['extra']['shelf']['stages'])}")


if __name__ == "__main__":
    main()
