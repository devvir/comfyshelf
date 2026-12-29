"""A template applied to a picture or video of the library (the Enhance menu): the template on the canvas with the
file in its loader, or queued for each file chosen, with the settings on its box as they are or changed (the Enhance
menu's window). Which templates apply, and to what: their extra.shelf (applies_to, menu: app/templates.py).

A setting named Prompt starts as the file's latest prompt, when it has one: Extend a video continues from the part
before. A seed is random for each job queued, unless one is given."""
from __future__ import annotations

import copy
import functools
import json
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import anatomy, canvas, comfy, nodes_needed, comfymeta, context, converting, cutting, db, encoders, engine_files, extending, families, inpaint, jobqueue, kinds, loading, made, may, media, orders, segments, sending, templates, traits, users, workflow
from .. import graph as graph_mod
from .. import schemas as S
from ..states import IMG
from ..generate import MAX_JOBS, GenError, parse_seed_spec, random_seeds
from .canvas import _as_workflow, _defs

router = APIRouter(dependencies=[may.anyone, may.adds])

LOADERS: dict[str, str] = {}  # where a template reads the file it applies to, by the file's kind (the kind says it)


def _loaders_now() -> None:
    LOADERS.clear()
    LOADERS.update({k.id: k.load for k in kinds.all() if k.load})


kinds.on_change(_loaders_now)


def _template(path: str, any_: bool = False) -> tuple[dict, str]:
    """The template's workflow and what it applies to. "extend:<path>": a workflow that starts from a picture, extending a video.
    any_: one that is in no menu too: it makes something of words, or of a picture given to it."""
    if path.startswith(extending.PREFIX):
        try:
            return extending.template(path, _defs().get), "videos"
        except extending.NotThis as e:
            raise HTTPException(422, str(e)) from None
        except comfy.ComfyError as e:
            raise HTTPException(503, str(e)) from None
    f = templates.file(path)
    if f is None or not f.is_file():
        raise HTTPException(404, "That template no longer exists.")
    wf = json.loads(f.read_text())
    kind = ((wf.get("extra") or {}).get("shelf") or {}).get("applies_to")
    if kind not in LOADERS and any_:
        return wf, "images"
    if kind not in LOADERS:
        raise HTTPException(422, "This template does not work on a file of the gallery.")
    return wf, kind


def _artifact(c, iid: int, aid: int):
    """An artifact of this image (an earlier version of a video), as a file to start from."""
    a = c.execute(f"""SELECT a.path, a.sha256, a.graph_json FROM artifacts a JOIN images i ON i.job = a.job
                      WHERE a.id = ? AND i.id = ? AND i.profile = {users.profile_id()}""", (aid, iid)).fetchone()
    if not a:
        raise HTTPException(404, "That earlier version no longer exists.")
    return a


def _path_of(c, iid: int, artifact: int | None = None) -> Path | None:
    """Where the file (or the artifact of it) is."""
    r = _artifact(c, iid, artifact) if artifact is not None else c.execute(
        f"SELECT path FROM images WHERE id = ? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}", (iid,)).fetchone()
    return Path(r["path"]) if r else None


def _points(v) -> list:
    """Points picked on a first frame: [{"x", "y"}], from their JSON."""
    try:
        got = json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return []
    return [p for p in got if isinstance(p, dict) and "x" in p and "y" in p] if isinstance(got, list) else []


@router.get("/api/apply/{iid}/first-frame", responses={200: {"content": {"image/webp": {}}}})
def first_frame(iid: int, artifact: int | None = None):
    """The video's first frame at its own size, for picking points on (where a person is)."""
    import io

    from fastapi.responses import Response
    c = db.connect()
    path = _path_of(c, iid, artifact)
    if path is None or not path.exists():
        raise HTTPException(404, "That file no longer exists.")
    try:
        with media.picture(path, 0) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "WEBP", quality=90)
    except OSError:
        raise HTTPException(422, "The first frame could not be read.") from None
    return Response(buf.getvalue(), media_type="image/webp", headers={"Cache-Control": "private, max-age=3600"})


class PickIn(BaseModel):
    points: str                 # [{"x", "y"}] on the first frame, in its pixels
    artifact: int | None = None


SAM3 = "sam3.1_multiplex_fp16.safetensors"


@router.post("/api/apply/{iid}/picked", response_model=S.PickPreview, dependencies=[may.adds])
def picked(iid: int, body: PickIn):
    """Who the points pick on the first frame, as SAM3 finds them: a job at the front of the queue that shows the
    frame with everything else dimmed (a preview, nothing kept: no card). Its picture: /api/canvas/run/{prompt_id}."""
    import io
    if not _points(body.points):
        raise HTTPException(422, "Click a point on the first frame.")
    c = db.connect()
    path = _path_of(c, iid, body.artifact)
    if path is None or not path.exists():
        raise HTTPException(404, "That file no longer exists.")
    r = c.execute("SELECT sha256 FROM images WHERE id = ?", (iid,)).fetchone()
    try:
        with media.picture(path, 0) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "PNG")
        name = context.comfy_client.upload(buf.getvalue(), f"shelf-frame-{(r['sha256'] if r else str(iid))[:16]}.png")
    except OSError:
        raise HTTPException(422, "The first frame could not be read.") from None
    except comfy.ComfyError as e:
        raise HTTPException(503, str(e)) from None
    engine_files.record(c, "input", [name], users.profile_id())
    job = {
        "1": {"class_type": "LoadImage", "inputs": {"image": name}},
        "2": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SAM3}},
        "3": {"class_type": "SAM3_Detect", "inputs": {"model": ["2", 0], "image": ["1", 0], "positive_coords": body.points, "threshold": 0.5,
                                                       "refine_iterations": 2, "individual_masks": False}},
        "4": {"class_type": "GetImageSize", "inputs": {"image": ["1", 0]}},
        "5": {"class_type": "EmptyImage", "inputs": {"width": ["4", 0], "height": ["4", 1], "batch_size": 1, "color": 0}},
        "6": {"class_type": "ImageBlend", "inputs": {"image1": ["1", 0], "image2": ["5", 0], "blend_factor": 0.7, "blend_mode": "normal"}},
        "7": {"class_type": "ImageCompositeMasked", "inputs": {"destination": ["6", 0], "source": ["1", 0], "x": 0, "y": 0, "resize_source": False,
                                                                "mask": ["3", 0]}},
        "8": {"class_type": "PreviewImage", "inputs": {"images": ["7", 0]}},
    }
    pid = jobqueue.add(c, job, front=True, source=jobqueue.PREVIEW)
    c.commit()
    jobqueue.queued(c)
    return {"prompt_id": pid}


def parts_for(frames: int | None, part: dict) -> int:
    """How many parts a video of this many frames is made in: each part has part["frames"], and starts part["step"]
    frames after the one before (the rest is the part before's end, continued from)."""
    if not frames or frames <= part["frames"]:
        return 1
    return 1 + -(-(frames - part["frames"]) // part["step"])


def _together(wf: dict) -> dict | None:
    """A template that makes one result from several pictures: how many it takes ({min, max, names})."""
    return templates.together(wf)


def _groups(wf: dict, ids: list[int]) -> list[list[int]]:
    """The files of each job: every file its own, or all of them in one (a template for several pictures together)."""
    both = _together(wf)
    if not both:
        return [[i] for i in ids]
    if not both["min"] <= len(ids) <= both["max"]:
        many = str(both["min"]) if both["min"] == both["max"] else f"{both['min']} to {both['max']}"
        raise HTTPException(422, f"This template works on {many} pictures.")
    return [ids]


def _for_file(c, wf: dict, iid: int, artifact: int | None = None, pictures: int = 1, alone: tuple[int, ...] = ()) -> dict:
    """The template as this file needs it: one made in parts of a video (its shelf says how long a part is, and the
    spec it is built from) is built again with as many parts as the video needs, so any length is done whole.
    alone: the pictures whose people are cut out of them first, for a template that can (its shelf: cuts_out)."""
    meta = (wf.get("extra") or {}).get("shelf") or {}
    if meta.get("extends"):
        return extending.for_video(wf, _path_of(c, iid, artifact))
    part, spec, both = meta.get("parts"), meta.get("spec"), _together(wf)
    if both and spec and both["max"] > both["min"]:  # a loader for each picture
        from tools import templates as builder
        return builder.build(spec, _defs().get, pictures=max(1, min(both["max"], pictures)), **({"alone": alone} if alone and meta.get("cuts_out") else {}))[1]
    if both and not spec:  # drawn with a loader for the most it takes
        loaders = sorted(n["id"] for n in wf["nodes"] if n["type"] == LOADERS["images"])
        return converting.without(wf, set(loaders[max(1, pictures):]), _defs().get) if len(loaders) > pictures else wf
    if not part or not spec:
        return wf
    path = _path_of(c, iid, artifact)
    k = parts_for(media.timing(path)[1] if path and path.exists() else None, part)
    from tools import templates as builder  # the shipped template's own spec (the image carries it): a few milliseconds
    return builder.build(spec, _defs().get, parts=k)[1]


def _with_files(c, wf: dict, kind: str, ids: list[int], artifact: int | None = None, upload: bool = True, cuts: list[Path | None] | None = None) -> tuple[dict, list[tuple[str, str]]]:
    """The workflow with each file in a loader of its own, in order, and what the engine is given ((path, name) each).
    cuts: for each, the part of it to give instead (app/cutting.py), or None."""
    return wf, [_with_file(c, wf, kind, iid, artifact, upload, n, cuts[n] if cuts else None)[1] for n, iid in enumerate(ids)]


def _with_file(c, wf: dict, kind: str, iid: int, artifact: int | None = None, upload: bool = True, at_loader: int = 0, cut: Path | None = None) -> tuple[dict, tuple[str, str]]:
    """The workflow with the file set in its first loader (the top level's), and (its path, its name on the engine).
    upload: put on the engine now (the canvas opens it); a queued job's is handed in with it (jobqueue.hand_in).
    artifact: one of the image's artifacts instead (an earlier version of a video)."""
    for wait in (0.05, 0.2, 0):  # being filed into its folder this very moment: where it is now
        r = c.execute(f"SELECT path, sha256, kind FROM images WHERE id = ? AND missing != {IMG.QUEUED} AND profile = {users.profile_id()}",
                      (iid,)).fetchone()
        if not r:
            raise HTTPException(404, "That file no longer exists.")
        if Path(r["path"]).exists():
            break
        time.sleep(wait)
    if r["kind"] != kind:
        raise HTTPException(422, "This template works on pictures." if kind == kinds.DEFAULT else f"This template works on {kinds.get(kind).label.lower()}.")
    if artifact is not None:
        r = _artifact(c, iid, artifact)
    path = Path(r["path"])
    if not path.exists():
        raise HTTPException(404, "The file was not found. Rescan the library.")
    loaders = sorted((n for n in wf["nodes"] if n["type"] == LOADERS[kind]), key=lambda n: n["id"])
    loader = loaders[at_loader] if at_loader < len(loaders) else None
    if loader is None:
        raise HTTPException(422, f"This template has no {LOADERS[kind]} node.")
    uploaded = inpaint.upload_name(r["sha256"], path)
    if cut:
        path, uploaded = cut, f"shelf-{cut.name}"
    if upload:
        try:
            uploaded = context.comfy_client.upload_image(path, uploaded)
        except comfy.ComfyError as e:
            raise HTTPException(503, str(e)) from None
        engine_files.record(c, "input", [uploaded], users.profile_id(), source=str(path))
    at = next((i for i, w in enumerate(canvas.widgets(_defs().get(loader["type"]) or {})) if w.get("input") in ("file", "image", "video", kinds.get(kind).load_input)), 0)
    loader["widgets_values"][at] = uploaded
    return wf, (str(path), uploaded)


@router.get("/api/apply", response_model=list[S.Applicable])
def applicable():
    """The templates that work on a picture or a video, for the Enhance and Extend menus."""
    ours = [{"path": t["path"], "menu": t["menu"], "applies_to": t["applies_to"], "keeps_source": bool(t.get("keeps_source")), "together": t.get("together"),
             "scenes": bool(t.get("scenes"))}
            for g in templates.index() for t in g["templates"] if t.get("applies_to") in LOADERS]
    from .. import converting
    for t in ours:  # one that extends a video: in the Extend menu under its family, as any other way to
        if t["keeps_source"] and (family := converting.family_of(t["path"], db.connect())):
            t |= {"label": t["menu"], "family": family, "family_label": families.label(family)}
    # and every workflow that starts from a picture, starting from a video's last frame (app/extending.py)
    return ours + [{"path": extending.PREFIX + t["path"], "menu": f"Extend: {t['title']}", "label": t["title"], "applies_to": "videos", "keeps_source": True,
                    "family": t["family"], "family_label": families.label(t["family"])} for t in extending.offered(db.connect())]


def _box(wf: dict) -> tuple[dict, dict] | None:
    """The subgraph's box at the top level, and its definition (a packed template: tools/subgraphs.py)."""
    subs = {s["id"]: s for s in (wf.get("definitions") or {}).get("subgraphs") or []}
    box = next((n for n in wf["nodes"] if n["type"] in subs), None)
    return (box, subs[box["type"]]) if box else None


# what a setting is, from the input it sets: the field More settings groups it by (web/src/features/task/more.ts)
_FIELDS = {"sampler_name": "sampler", "scheduler": "scheduler", "steps": "steps", "cfg": "cfg", "guidance": "guidance", "shift": "shift"}


def _field(node: dict | None, name: str) -> str:
    if not node:
        return ""
    if node["type"] in anatomy.ENCODER_LOADERS:
        return "encoders"
    if re.search(r"colou?r(transfer|match)|continuecolours", node["type"], re.I):  # matching a part's colours to the first's, or to its video's
        return "colour"
    return "vae" if node["type"] in anatomy.VAE_LOADERS else _FIELDS.get(name, "")


def _settings(wf: dict, defs, template: dict | None = None, book: traits.Book | None = None) -> list[dict]:
    """The settings on the box: each one's name, kind and value, with what its widget inside allows. template: the
    template as written, when wf has other models in it (the file's own, app/follow.py): a model setting offers the
    files of the kind the template's own model is (text or picture to video), whatever the value now is."""
    found, book = _box(wf), book or traits.Book(None)
    if not found:
        return []
    box, sub = found
    own = _box(template) if template else None
    written = {i["name"]: v for i, v in zip([i for i in own[0]["inputs"] if i.get("widget")], own[0].get("widgets_values") or [])} if own else {}
    out, shown = [], [i for i in box["inputs"] if i.get("widget")]
    for i, value in zip(shown, box.get("widgets_values") or []):
        k = next(n for n, io in enumerate(sub["inputs"]) if io["name"] == i["name"])
        link = next((l for l in sub["links"] if l["origin_id"] == -10 and l["origin_slot"] == k), None)
        node = link and next((n for n in sub["nodes"] if n["id"] == link["target_id"]), None)
        spec = dict(canvas.input_specs(defs(node["type"]) or {})).get(node["inputs"][link["target_slot"]]["name"]) if node else None
        o = canvas._spec_options(spec) if spec else {}
        kind = canvas._spec_type(spec) if spec else i["type"]
        options = (spec[0] if isinstance(spec[0], list) else o.get("options") or []) if kind == "COMBO" else None
        gguf = loading.gguf_of(node["type"]) if node and options is not None else None
        if gguf and defs(gguf):  # a loader's file: the GGUF files of its kind too (the job then uses the GGUF loader, canvas.gguf_loaders)
            more = dict(canvas.input_specs(defs(gguf))).get(node["inputs"][link["target_slot"]]["name"])
            more = (more[0] if more and isinstance(more[0], list) else canvas._spec_options(more).get("options") or []) if more else []
            options = [*options, *(x for x in more if x not in options)]
        role = book.of(value).half if options is not None and node and node["type"] in ("UNETLoader", "UnetLoaderGGUF") else None
        if role:  # one of a Wan 2.2 pair: only the files of that role (a low-noise step draws detail; a high-noise model cannot),
            # and of the same kind when the name says it (an image-to-video model takes a picture a text-to-video step has not)
            # (a file for both kinds, such as a T2V_I2V finetune, says nothing: the template's own file does)
            starts = book.of(value).starts_from or book.of(written.get(i["name"])).starts_from
            options = [x for x in options if x == value or (book.of(str(x)).half == role and (starts is None or book.of(str(x)).starts_from in (starts, None)))]
        out.append({"name": i["name"], "kind": kind, "value": value, "options": options, "multiline": bool(o.get("multiline")),
                    "min": o.get("min"), "max": o.get("max"), "step": o.get("step"),
                    "field": _field(node, node["inputs"][link["target_slot"]]["name"] if node else ""),
                    "_model": bool(node) and any(node["type"] == cls for cls, _, _ in families.MODEL_LOADERS)})
    join = _join(wf)  # an extension by a workflow of another kind: how its part joins the video, outside its box
    if join:
        out.insert(max(0, len(out) - 1), {"name": COLOURS, "kind": "FLOAT", "value": join["widgets_values"][0], "options": None, "multiline": False,
                                          "min": 0.0, "max": 1.0, "step": 0.05, "field": "colour", "_model": False})
    return out


COLOURS = "colour strength"  # as the Extend templates name it


def _join(wf: dict) -> dict | None:
    """The node an extension's part joins the video in (app/extending.py), when the workflow has one."""
    return next((n for n in wf["nodes"] if n["type"] == "ShelfExtendVideo"), None) if ((wf.get("extra") or {}).get("shelf") or {}).get("extends") else None


def _set(wf: dict, values: dict, defs) -> None:
    """The box's settings changed to these (by name). A setting not given whose widget inside is randomized after
    each run (a seed) gets a new random value, as each run on the canvas would: a job queued again is a new try."""
    found = _box(wf)
    if not found:
        return
    box, sub = found
    for j, i in enumerate([i for i in box["inputs"] if i.get("widget")]):
        if i["name"] in values:
            box["widgets_values"][j] = _tagged(wf, values[i["name"]]) if i["name"] == "Prompt" else values[i["name"]]
        elif _randomized(sub, i["name"], defs):
            box["widgets_values"][j] = random_seeds(1)[0]
    join = _join(wf)
    if join and COLOURS in values:
        join["widgets_values"][0] = values[COLOURS]


_CALLED = re.compile(r"<?\b(?:picture|image|photo|imagen|foto)\s*#?(\d+)\b>?", re.I)


def _tagged(wf: dict, prompt):
    """A prompt that calls the pictures by their numbers ("the man in picture 1"), as the template's model is told of
    them (together's tag: <Picture 1>). A number no picture has is left as written."""
    tag, n = (_together(wf) or {}).get("tag"), sum(x["type"] == LOADERS["images"] for x in wf["nodes"])
    return _CALLED.sub(lambda m: tag.format(n=m[1]) if 1 <= int(m[1]) <= n else m[0], prompt) if tag and isinstance(prompt, str) else prompt


def _randomized(sub: dict, name: str, defs) -> bool:
    """Whether the widget a box's setting sets inside is a seed, another after each run. A plain number (a width, a length)
    can be marked so too by whoever made the template: it is one only when it is called a seed."""
    k = next((n for n, io in enumerate(sub["inputs"]) if io["name"] == name), None)
    link = next((l for l in sub["links"] if l["origin_id"] == -10 and l["origin_slot"] == k), None)
    node = link and next((n for n in sub["nodes"] if n["id"] == link["target_id"]), None)
    if not node:
        return False
    widget = node["inputs"][link["target_slot"]]["name"]
    layout = canvas.laid(node, defs(node["type"]) or {})
    return any(w["name"] == "control_after_generate" and w.get("control_of") == widget and v == "randomize" and (w["default"] != "fixed" or "seed" in name.lower())
               for w, v in zip(layout, node.get("widgets_values") or []))


def _missing(wf: dict, defs) -> list[dict]:
    """The model files the job would use that the engine does not have, with where to get them (the nodes'
    properties.models, as ComfyUI's templates carry them). An unknown node's files cannot be checked."""
    links = {m["name"]: m for n in [*wf["nodes"], *(m for s in (wf.get("definitions") or {}).get("subgraphs") or [] for m in s["nodes"])]
             for m in (n.get("properties") or {}).get("models") or [] if m.get("name")}
    try:
        job = canvas.to_api(wf, defs)
    except canvas.CanvasError:
        return []
    out, seen = [], set()
    for n in job.values():
        specs = dict(canvas.input_specs(defs(n["class_type"]) or {}))
        for key, v in n["inputs"].items():
            spec = specs.get(key)
            if not isinstance(v, str) or v in seen or v not in links or not spec or canvas._spec_type(spec) != "COMBO":
                continue
            have = spec[0] if isinstance(spec[0], list) else canvas._spec_options(spec).get("options") or []
            if not families.present(v, [str(x) for x in have]):
                seen.add(v)
                m = links[v]
                out.append({"name": v, "url": m.get("url") or "", "where": f"models/{m.get('directory') or ''}".rstrip("/")})
    return out


def _here(m: dict) -> bool:
    """A file said missing is in its folder all the same: downloaded, and the engine's list of that folder is from
    before (an engine at work is slow to say its lists again, and the one kept is given meanwhile)."""
    from .. import folders
    where = m.get("where") or ""
    return where.startswith("models/") and folders.has_model(m["name"], where[len("models/"):])


def _refused(job: dict, defs: dict) -> list[str]:
    """What the engine would refuse in a job. A file it is said not to have is looked for again before that is said:
    in the engine's lists as they are now, then in the model folders themselves. The window's Missing files and this
    must agree: a file the window counted as there was refused here, by a list of the engine from before."""
    from .. import folders
    problems = graph_mod.check(job, defs.get)
    if any(p.endswith(graph_mod.NOT_THERE) for p in problems):
        problems = graph_mod.check(job, _defs(fresh=True).get, has=folders.has_model)
    return problems


def _lacking(wf: dict, defs) -> list[dict]:
    """_missing, without the files that are in their folders whatever the engine's list says."""
    return [m for m in _missing(wf, defs) if not _here(m)]


def lacks(path: str, values: dict) -> list[dict]:
    """What a template's jobs use that is not here, with these settings (by name), whatever picture they are for."""
    wf, _kind = _template(path, any_=True)
    for fresh in (False, True):  # the engine's lists may be older than a file moved or downloaded since
        defs, mine = _defs(fresh=fresh).get, copy.deepcopy(wf)
        _set(mine, values, defs)
        got = _lacking(mine, defs)
        if not got:
            break
    return got + nodes_needed.needs(nodes_needed.unknown(mine, defs))


def _box_values(c, iid: int, sub_id: str) -> dict:
    """The settings an image was made with, when the same template made it: its file's workflow, the box's values by
    name (an extension tried again starts as the try was)."""
    r = c.execute(f"SELECT path FROM images WHERE id = ? AND profile = {users.profile_id()}", (iid,)).fetchone()
    try:
        from .. import media
        wf = json.loads(media.info(r["path"])[0].get("workflow") or "null") if r else None
    except (OSError, ValueError, TypeError):
        return {}
    box = next((n for n in (wf or {}).get("nodes") or [] if n.get("type") == sub_id), None)
    if not box:
        return {}
    shown = [i["name"] for i in box.get("inputs") or [] if i.get("widget")]
    return dict(zip(shown, box.get("widgets_values") or []))


def _latest_prompt(c, iid: int, artifact: int | None = None) -> str | None:
    r = (_artifact(c, iid, artifact) if artifact is not None else
         c.execute(f"SELECT positive, graph_json FROM images WHERE id = ? AND profile = {users.profile_id()}", (iid,)).fetchone())
    if not r or not r["graph_json"]:
        return (r["positive"] if r and "positive" in r.keys() else None)
    try:
        m = comfymeta.parse_graph(json.loads(r["graph_json"]))
    except Exception:  # noqa: BLE001 - a workflow it cannot read: no prompt to start from
        return r["positive"]
    return m["prompts"][-1]["positive"] if m.get("prompts") else m.get("positive")


def _starting(c, wf: dict, defs, iid: int, artifact: int | None, retry: bool, template: dict | None = None) -> tuple[list[dict], int | None]:
    """The settings as they start for this file, and the seed of the try made again (Retry: This same seed). The
    window shows these; queueing uses them for every setting the window did not change, so what was shown is what
    runs: the file's latest prompt (each file's own, for several), a try's own values when it is made again."""
    out = _settings(wf, defs, template, traits.Book(c))
    found = _box(wf)
    was = _box_values(c, iid, found[0]["type"]) if retry and found else {}
    picked = ((wf.get("extra") or {}).get("shelf") or {}).get("points") or []
    tips = ((wf.get("extra") or {}).get("shelf") or {}).get("tips") or {}
    for s in out:
        s["tip"] = tips.get(s["name"], "")
        if s["name"] in picked:  # picked on this file's own first frame: none yet (the template's are its sample's)
            s["points"], s["value"] = True, was.get(s["name"], "")
    same = None
    for s in out:
        if s["name"] in was:
            s["value"] = was[s["name"]]
        if found and _randomized(found[1], s["name"], defs):  # a seed: the window's seed choice (New task's), not a field
            same = was.get(s["name"]) if retry else None
            s["value"], s["random"] = None, True
    prompt = next((s for s in out if s["name"] == "Prompt"), None)
    if prompt and _together(wf):  # a scene of its own: no picture's prompt describes it. The template's is an example
        prompt["placeholder"], prompt["value"] = re.sub(r"<(picture) (\d+)>", r"picture \2", prompt["value"], flags=re.I), ""
    elif prompt and "Prompt" not in was:
        prompt["value"] = _latest_prompt(c, iid, None if retry else artifact) or prompt["value"]
    return out, same


def _named(c, settings: list[dict]) -> None:
    """The names the user gave models and LoRAs (aliases), for the files a setting offers: shown in their place, as
    everywhere else."""
    al = db.aliases(c)
    by = {comfymeta.strip_ext(str(name)).replace("\\", "/").rsplit("/", 1)[-1]: alias for (_kind, name), alias in al.items() if alias}
    book = traits.Book(c)
    for s in settings:
        model = s.pop("_model", False)
        if s["kind"] != "COMBO":
            continue
        if model and isinstance(s.get("value"), str):
            # a model's setting offers the models of the family the template is for (and those whose family cannot
            # be told): a Wan template does not list every diffusion model the engine has
            fam = book.family(s["value"])[0]
            if fam:
                s["options"] = [o for o in s.get("options") or [] if o == s["value"] or book.family(str(o))[0] in (fam, "")]
        labels = {str(o): by[k] for o in s.get("options") or [] if (k := comfymeta.strip_ext(str(o)).replace("\\", "/").rsplit("/", 1)[-1]) in by}
        if labels:
            s["labels"] = labels


def _paired(settings: list[dict]) -> None:
    """A Wan 2.2 low-noise model's setting follows the high-noise one's (as New task has it): for each high-noise
    file offered that has its low-noise file, which one. The window then asks for the high-noise model alone, and
    for both only where the chosen one has no low-noise file of its name."""
    files = [s for s in settings if s["kind"] == "COMBO" and isinstance(s.get("value"), str)]
    for low in files:
        high = next((h for h in files if h is not low and families.low_partner(h["value"], [low["value"]]) == low["value"]), None)
        if not high:
            continue
        have = [str(o) for o in low.get("options") or []]
        pairs = {str(o): p for o in high.get("options") or [] if (p := families.low_partner(str(o), have))}
        if pairs:
            low["follows"] = {"setting": high["name"], "pairs": pairs}


@router.get("/api/apply/{iid}/settings", response_model=S.ApplySettings)
def settings(iid: int, path: str, artifact: int | None = None, retry: bool = False):
    """The settings on the template's box, to change before it is queued for this file. artifact: for one of its
    artifacts instead (an earlier version). retry: the image is a try to make again from that artifact, so the
    settings start as the try's. iid 0: for no file, a template that works from words."""
    wf, _kind = _template(path, any_=not iid)
    meta = (wf.get("extra") or {}).get("shelf") or {}
    defs, c = _defs().get, db.connect()
    if meta.get("extends"):
        wf = _for_file(c, wf, iid, artifact)  # its size and rate are the video's: settings of the window
    mine = _followed(c, copy.deepcopy(wf), iid, artifact, defs)  # the models this file calls for
    missing = _missing(mine, defs)
    if missing:  # the engine's lists may be older than a file moved or downloaded since: asked again before saying so
        defs = _defs(fresh=True).get
        mine = _followed(c, copy.deepcopy(wf), iid, artifact, defs)
        missing = _lacking(mine, defs)
    missing += nodes_needed.needs(nodes_needed.unknown(mine, defs))  # nodes the engine lacks: its update, or a pack to install
    out, same = _starting(c, mine, defs, iid, artifact, retry, wf)
    _named(c, out)
    _paired(out)
    for m in missing:  # a file a setting names: missing only while that setting still names it (the window's choice)
        m["setting"] = next((s["name"] for s in out if s.get("value") == m["name"]), None)
    try:  # the models it would load from the archive: slower this time, restored after
        from .. import archive
        archived = [{"name": r.rsplit("/", 1)[-1], "setting": next((s["name"] for s in out if isinstance(s.get("value"), str)
                                                                    and s["value"].replace("\\", "/").rsplit("/", 1)[-1] == r.rsplit("/", 1)[-1]), None)}
                    for r in archive.from_archive(c, canvas.to_api(mine, defs))]
    except canvas.CanvasError:
        archived = []
    return {"title": meta.get("title") or "", "menu": meta.get("menu") or "", "settings": out, "missing": missing, "seed": same,
            "archived": archived}


@router.get("/api/apply/{iid}", response_model=S.Json)
def on_canvas(iid: int, path: str, artifact: int | None = None, others: str = ""):
    """The template, for the canvas, with this picture or video (or one of its artifacts) in its loader. others: the
    rest of the pictures, for a template that takes several together (their ids, by commas)."""
    wf, kind = _template(path)
    c = db.connect()
    ids = _groups(wf, [iid, *(int(x) for x in others.split(",") if x.isdigit())])[0]
    out = _as_workflow(_with_files(c, _for_file(c, wf, iid, artifact, len(ids)), kind, ids, artifact)[0])
    c.commit()
    return out


class Seeds(BaseModel):
    """New task's choice of seeds: the one in values (same), this many random ones, or a list such as 1-100, 250."""
    mode: Literal["same", "random", "list"] = "random"
    count: int = Field(1, ge=1, le=MAX_JOBS)
    spec: str = ""


class ApplyIn(BaseModel):
    path: str
    image_ids: list[int]
    artifact: int | None = None  # one of the (single) image's artifacts instead: an earlier version of a video
    front: bool = False
    values: dict[str, Any] = {}  # settings on the box changed, by name (the rest as the window showed them: _starting)
    retry: bool = False  # the image is a try made again from the artifact: the settings start as the try's
    seeds: Seeds = Seeds()  # the seeds each file gets a job for (New task's choice)
    keep_original: bool = False  # the file it is applied to stays in the gallery too (an artifact of the result either way);
    # a retry: the video tried again stays in the gallery (else it goes to the trash once the new one is made)


def _followed(c, wf: dict, iid: int, artifact: int | None, defs) -> dict:
    """The template with the models this file calls for (app/follow.py): the source's own finetune, else ones the
    engine has."""
    from .. import defaults, follow
    fixed = ((wf.get("extra") or {}).get("shelf") or {}).get("own_model")  # its model is no version of the family's others
    picks = defaults.chosen(c) if c is not None and not fixed else {}
    default = (lambda f, have: defaults.for_slot(c, f, have, picks)) if picks else None
    return follow.apply(wf, follow.choose(wf, defs, _source_of(c, iid, artifact), default, traits.Book(c)))


def _source_of(c, iid: int, artifact: int | None) -> dict | None:
    """The workflow the file (or the artifact) was made with, when it has one."""
    try:
        r = _artifact(c, iid, artifact) if artifact is not None else None
    except HTTPException:  # gone: queueing says so; the window starts from the file's own workflow
        r = None
    if r is None or not r["graph_json"]:
        return _source_graph(c, iid)
    try:
        return json.loads(r["graph_json"])
    except ValueError:
        return None


def _source_graph(c, iid: int) -> dict | None:
    """The workflow a library file is described by (its generation), when it has one."""
    r = c.execute("SELECT graph_json FROM images WHERE id = ? AND has_meta = 1", (iid,)).fetchone()
    try:
        return json.loads(r["graph_json"]) if r and r["graph_json"] else None
    except ValueError:
        return None


def _start(c, base: dict, defs, iid: int, body: ApplyIn) -> tuple[list[dict], dict]:
    """The settings on the box for this file, with the models it calls for, and their values by name."""
    starting = _starting(c, base, defs, iid, body.artifact, body.retry)[0]
    return starting, {s["name"]: s["value"] for s in starting if not s.get("random")}


def _job(c, wf: dict, defs) -> dict:
    """The job a filled-in template makes."""
    try:
        job = graph_mod.used(canvas.to_api(wf, defs), defs, None)
    except canvas.CanvasError as e:
        raise HTTPException(422, str(e)) from None
    encoders.apply(c, context.comfy_client, job)  # the text encoders and VAEs you chose, in place of their other versions
    return job


@router.post("/api/apply/plan", response_model=S.Planned)
def plan(body: ApplyIn):
    """What the first file's job asks of the machine, with the settings as they are in the window."""
    from .. import forecast, shelf
    defs, c = _defs().get, db.connect()
    template, kind = _template(body.path, any_=not body.image_ids)
    try:
        ids = _groups(template, body.image_ids)[0] if body.image_ids else []  # (none: a template that works from words)
        iid = ids[0] if ids else None
        wf, _given = _with_files(c, _followed(c, copy.deepcopy(_for_file(c, template, iid, body.artifact, len(ids))), iid, body.artifact, defs), kind, ids, body.artifact, upload=False)
        _set(wf, {**_start(c, wf, defs, iid, body)[1], **body.values}, defs)
        job = _job(c, wf, defs)
    except (HTTPException, IndexError):  # it cannot be queued as it is: the window says why
        return {"memory": None}
    cut = _in_pieces(c, (template.get("extra") or {}).get("shelf") or {}, kind, job, iid, body)
    return {"memory": forecast.of(c, job, context.comfy_client.models_dir, shelf.model_files(context.comfy_client)), "pieces": len(cut[0]) if cut else None}


def _seeds(body: ApplyIn) -> list[int | None]:
    return (random_seeds(body.seeds.count) if body.seeds.mode == "random" else
            parse_seed_spec(body.seeds.spec) if body.seeds.mode == "list" else [None])


def seeds_each(body: ApplyIn) -> int:
    """The most jobs one file gets."""
    return max(1, len(_seeds(body)))


def shaped(values: dict, shape: float | None) -> dict:
    """The width and height among a template's values (whatever their case), in this shape and of about the same area."""
    at = {k.lower(): k for k in values if k.lower() in ("width", "height")}
    if not shape or len(at) < 2 or not all(isinstance(values[k], int | float) and values[k] for k in at.values()):
        return {}
    area = values[at["width"]] * values[at["height"]]
    side = lambda x: max(64, round(x / 32) * 32)  # noqa: E731 - what every video model takes
    return {at["width"]: side((area * shape) ** 0.5), at["height"]: side((area / shape) ** 0.5)}


def takes_scenes(path: str) -> int:
    """The most pictures of a template the scenes of a movie can be made with: it takes several, and has a prompt and a length."""
    template, _kind = _template(path)
    both, names = _together(template), {s["name"] for s in _settings(template, _defs().get)}
    if not both or not template["extra"]["shelf"].get("scenes") or not {"Prompt", "Seconds"} <= names:
        raise GenError("This template does not make scenes.")
    return both["max"]


def described(video: str, text: str) -> dict[str, str]:
    """What a file says it was made with (its job and its workflow), with this as the prompt."""
    meta, out = media.info(video)[0], {}
    for key in ("prompt", "workflow"):
        try:
            wf = json.loads(meta.get(key) or "null")
        except ValueError:
            continue
        if not wf:
            continue
        if key == "prompt":
            for n in wf.values():
                if isinstance(n, dict) and (n.get("_meta") or {}).get("title") == "Prompt" and "value" in (n.get("inputs") or {}):
                    n["inputs"]["value"] = text
        else:
            _set(wf, {"Prompt": text}, lambda _t: None)
        out[key] = json.dumps(wf)
    return out


def _in_pieces(c, shelf_: dict, kind: str, job: dict, iid: int | None, body: ApplyIn):
    """For a template that says how long a piece it takes at a time ("segments": frames, overlap) and a video of the
    gallery longer than that: (its pieces, its frame rate, the node that loads it, where it is). None: worked whole."""
    seg = shelf_.get("segments")
    if not seg or kind != "videos" or iid is None or body.artifact:
        return None
    path = _path_of(c, iid)
    rate, frames = media.timing(path) if path else (None, None)
    loader = next((k for k, n in sorted(job.items()) if n.get("class_type") == LOADERS.get("videos")), None)
    if not rate or not frames or loader is None:
        return None
    pcs = segments.pieces(frames, int(seg.get("frames") or 0), int(seg.get("overlap") or 0))
    return (pcs, float(rate), loader, path) if len(pcs) > 1 else None


def jobs_of(c, body: ApplyIn, groups: list[list[int]] | None = None, cuts: list[Path | None] | None = None,
            shape: float | None = None, alone: tuple[int, ...] = ()) -> tuple[list[sending.Job], int, dict[str, int]]:
    """The template's jobs for these files: (jobs, files skipped (of another kind, or gone), why others cannot be
    queued and how many). Each job remembers the file it started from: an extension keeps that video as an artifact
    (listeners/artifacts.py), and every result goes where its source is, with its tags.
    groups: the files of each job, when it is not the template's to say (a movie's scene, of who is in it; none at all for one
    that works from words). cuts: for each file of a job, the part of it to give instead. shape: how wide for how high it is
    made (tall: 9/16), for a template with a width and a height; its area stays.
    alone: the pictures (0, 1...) whose people are cut out of them first, where the template can."""
    from ..attributes import creation
    defs, profile = _defs(), users.profile_id()
    out, skipped, wrong = [], 0, Counter()
    template, kind = _template(body.path, any_=groups is not None)
    shelf_ = (template.get("extra") or {}).get("shelf") or {}
    found, both = _box(template), _together(template)
    seeded = [s["name"] for s in _settings(template, defs.get) if found and _randomized(found[1], s["name"], defs.get)]
    # a retry: the try made again is the source too, kept or sent to the trash once the new one is made (keep_source)
    # task: several pictures it is made from, which stay in the gallery, and not a new version of one
    how = "extend" if shelf_.get("keeps_source") else "task" if both or groups is not None else "apply"
    for ids in groups or _groups(template, body.image_ids):
        iid = ids[0] if ids else None
        try:
            # the file goes to the engine with each job (jobqueue.hand_in): queueing asks the engine nothing
            base, given = _with_files(c, _followed(c, copy.deepcopy(_for_file(c, template, iid, body.artifact, len(ids), alone)), iid, body.artifact, defs.get),
                                      kind, ids, body.artifact, upload=False, cuts=cuts)
        except HTTPException:
            if both or groups is not None:  # one result from all of them: none without one
                raise
            skipped += 1
            continue
        starting, start = _start(c, base, defs.get, iid, body)
        start |= shaped(start | body.values, shape)
        unpicked = [s["name"] for s in starting if s.get("points") and not _points({**start, **body.values}.get(s["name"]))]
        if unpicked:
            raise HTTPException(422, f"Click where the {unpicked[0].lower()} is on the first frame.")
        for seed in _seeds(body) if seeded else [None]:
            wf = copy.deepcopy(base)
            _set(wf, {**start, **{k: v for k, v in body.values.items() if not (shape and k.lower() in ("width", "height"))}, **({n: seed for n in seeded} if seed is not None else {})}, defs.get)
            try:
                job = _job(c, wf, defs.get)
                if alone and not (shelf_.get("spec") and shelf_.get("cuts_out")):  # (a copy of the user's: it has no such step)
                    there = sorted(n["id"] for n in wf["nodes"] if n["type"] == LOADERS["images"])
                    job = cutting.alone(job, [str(there[k]) for k in alone if k < len(there) and str(there[k]) in job])
                problems = _refused(job, defs)
                if problems:
                    raise HTTPException(422, "; ".join(problems[:5]))
            except HTTPException as e:
                wrong[str(e.detail)] += 1
                break  # its other seeds' jobs are the same but for the seed
            extra = made.like_extra(_source_graph(c, iid)) if not body.artifact and not creation.has_prompt(job) else {}
            name = shelf_.get("menu") or shelf_.get("title") or "Template"
            if cut := _in_pieces(c, shelf_, kind, job, iid, body):
                # a long video, for a template that holds every frame in memory: a piece at a time, joined at the end (segments.py)
                pcs, rate, loader, path = cut
                asked = segments.Asked(c, profile, iid, str(path), shelf_.get("menu") or shelf_.get("title") or "", body.keep_original, len(pcs))
                for k, (first, count, head, kept) in enumerate(pcs):
                    piece = segments.sliced(job, loader, first / rate, count / rate)
                    out.append(sending.Job(piece, workflow.signature(piece), "task", None, f"{name}: piece {k + 1} of {len(pcs)}", inputs=given, workflow=wf, extra=extra,
                                           prompt_less=not creation.has_prompt(job), twice=True, card=False, also=asked.piece(k, head, kept, rate)))
                continue
            out.append(sending.Job(
                job, workflow.signature(job), how, iid if body.retry or not body.artifact else None, shelf_.get("menu") or shelf_.get("title") or "Template",
                what=shelf_.get("menu") or None, artifact=body.artifact, keep=body.keep_original, inputs=given, workflow=wf,
                # a template with no prompt of its own (Fix colours, Smoother motion): its result is described as its source
                extra=extra,
                values=functools.partial(lambda job, iid: creation.to_prompt(c, job, creation.of_image(c, iid, profile) if iid else {}, profile, fill=True), job, iid),
                prompt_less=not creation.has_prompt(job), twice=True))
    return out, skipped, dict(wrong)


@router.post("/api/apply", response_model=S.Queued)
def queue(body: ApplyIn):
    """The template queued, once for each picture or video chosen (those of another kind are skipped)."""
    template, _kind = _template(body.path)
    # several pictures one result is made from are one piece of work, however many they are
    files = [body.image_ids] if _together(template) else body.image_ids
    try:
        return orders.ask(db.connect(), "template", files, body.model_dump(exclude={"image_ids", "front"}), body.front)
    except GenError as e:
        raise HTTPException(422, str(e)) from None
    except comfy.ComfyError as e:
        raise HTTPException(503, str(e)) from None
