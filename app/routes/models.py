"""The Models tab: denoisers and LoRAs by family, VAEs and text encoders, with short names."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import comfy, context, converting, db, families, may, model_folders, shelf, traits, users
from ..explore import mine
from ..traits import user, workflows
from ..comfymeta import strip_ext

from .. import schemas as S
from ..states import ACTIVE, IMG, sql_in
from ..words import counted, plural

router = APIRouter(dependencies=[may.anyone])
OTHERS = {"vae": ("VAEs", (("VAELoader", "vae_name"),)),
          "text_encoder": ("Text encoders", (("CLIPLoader", "clip_name"), ("DualCLIPLoader", "clip_name1"), ("CLIPLoaderGGUF", "clip_name"),
                                             ("DualCLIPLoaderGGUF", "clip_name1")))}


def _group(rows: list[dict]) -> list[dict]:
    """Rows grouped by family (Pony apart from SDXL...), known families first, in their order."""
    by_file = {r["file"]: r for r in rows}
    fams: dict[str, list] = {}
    for r in rows:
        fams.setdefault(r["family"], []).append(r["file"])
    groups = families.grouped({f: v for f, v in fams.items() if f != traits.NOT_A_MODEL})
    if traits.NOT_A_MODEL in fams:
        groups.append({"key": traits.NOT_A_MODEL, "family": traits.NOT_A_MODEL, "label": "Not a model", "files": sorted(fams[traits.NOT_A_MODEL], key=str.casefold)})
    return [g | {"files": [by_file[f] for f in g["files"]]} for g in groups]


@router.get("/api/models", response_model=S.Models)
def models():
    c, client = db.connect(), context.comfy_client
    try:
        files = shelf.model_files(client)
        loras = client.combo(*shelf.LORA_LIST)
        others = {k: sorted({f for cls, key in loaders for f in client.combo(cls, key)}, key=str.casefold) for k, (_l, loaders) in OTHERS.items()}
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))
    book, al, notes = traits.Book(c), db.aliases(c), db.notes(c)
    from .. import archive, model_check
    disk, held, keep, last = archive.on_disk(), archive.archived(c), archive.kept(c), archive.last_used(c)

    def facts(kind: str, f: str) -> dict:
        """Its file, the main it is in, size, last use, Always keep, whether the store has it, and whether it is whole.
        A model only in the store: its size there, and no main."""
        rel = next((f"{fo}/{f}" for fo in FOLDERS[kind] if f"{fo}/{f}" in disk), None)
        stored = next((f"{fo}/{f}" for fo in FOLDERS[kind] if f"{fo}/{f}" in held), None)
        if rel is None and stored:  # gone from the mains since the engine listed it (just archived): only in the store
            return _stored(stored, held[stored], f, keep, last)
        name = f.replace("\\", "/").rsplit("/", 1)[-1]
        at = disk[rel]["folder"] if rel else None
        whole = model_check.complete_now(at.path / rel, disk[rel]["size"], disk[rel]["mtime"]) if at else None
        return {"rel": rel, "folder": at.slot if at else None, "size": disk[rel]["size"] if rel else None,
                "last_used": last.get(archive._stem(f)), "kept": name in keep, "archived": bool(rel) and rel in held, "complete": whole,
                **_costs(rel, at.path / rel if at else None)}
    P = users.profile_id()
    used: dict[str, int] = {}  # how much this space uses each, by name: a file moved into another folder is the same model
    for f, n in c.execute(f"SELECT model_file, COUNT(*) FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND model_file IS NOT NULL GROUP BY model_file", (P,)):
        used[strip_ext(f)] = used.get(strip_ext(f), 0) + n
    lora_used: dict[str, int] = {}
    for r in c.execute(f"SELECT lora_names, COUNT(*) n FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND lora_names != '' GROUP BY lora_names", (P,)):
        for x in (r["lora_names"] or "").split("|"):
            if x:
                lora_used[x] = lora_used.get(x, 0) + r["n"]
    from .. import defaults
    picks = defaults.chosen(c)
    den = []
    for f, (cls, _key, kind) in files.items():
        own = book.of(f)
        fam, src = own.family, own.family_from
        den.append({"file": f, "kind": shelf.KIND_LABEL[kind], "loader": cls, "family": fam, "source": src, "images": used.get(strip_ext(f), 0),
                    "short": strip_ext(f), "alias": al.get(("model", strip_ext(f)), ""), "note": notes.get(("model", strip_ext(f)), ""),
                    "default_for": [k for (pf, k), v in picks.items() if v == f and pf == fam],
                    "can_default": bool(fam) and own.half != "low",  # a low-noise file comes with its high one
                    **_makes(own), **facts("model", f)})
    lo, words = [], mine.words()
    for f in loras:
        fam, src = book.family(f)
        lo.append({"file": f, "family": fam, "source": src, "images": lora_used.get(strip_ext(f), 0),
                   "short": strip_ext(f), "alias": al.get(("lora", strip_ext(f)), ""), "note": notes.get(("lora", strip_ext(f)), ""),
                   "words": words.get(f.replace("\\", "/").rsplit("/", 1)[-1]), **facts("lora", f)})
    # the models only the store (the archive or backup folder) holds: in their family's list like any other, saying where
    # they are, so a model is found in one place wherever it is (Restore on its row)
    listed = {(r["file"]) for r in den + lo}
    for rel, x in held.items():
        top, _, f = rel.partition("/")
        if rel in disk or f in listed:
            continue
        if top in FOLDERS["model"] and f:
            own = book.of(f)
            fam, src = own.family, own.family_from
            den.append({"file": f, "kind": shelf.KIND_LABEL[families.DIFFUSION if top != "checkpoints" else families.CHECKPOINT], "family": fam,
                        "source": src, "images": used.get(strip_ext(f), 0), "short": strip_ext(f), "alias": al.get(("model", strip_ext(f)), ""),
                        "note": notes.get(("model", strip_ext(f)), ""), **_makes(own), **_stored(rel, x, f, keep, last)})
        elif top in FOLDERS["lora"] and f:
            fam, src = book.family(f)
            lo.append({"file": f, "family": fam, "source": src, "images": lora_used.get(strip_ext(f), 0), "short": strip_ext(f),
                       "alias": al.get(("lora", strip_ext(f)), ""), "note": notes.get(("lora", strip_ext(f)), ""),
                       "words": words.get(f.rsplit("/", 1)[-1]), **_stored(rel, x, f, keep, last)})
    # which shelf workflows use each VAE / text encoder
    by: dict[str, list[str]] = {}
    for fam in families.FAMILIES:
        for w in context.shelf.workflows(fam) if context.shelf.root else []:
            for n in (w["graph"] or {}).values():
                for k in shelf.FILE_KEYS:
                    v = n.get("inputs", {}).get(k) if isinstance(n, dict) else None
                    if isinstance(v, str):
                        by.setdefault(v, []).append(f"{families.label(fam)}/{w['name']}")
    from .. import encoders
    picks = encoders.chosen(c)
    grouped = {k: {f: g for g, fs in encoders.groups(others[k]).items() for f in fs if len(fs) > 1} for k in others}
    oth = [{"kind": k, "label": label, "files": [{"file": f, "short": strip_ext(f), "alias": al.get((k, strip_ext(f)), ""), "note": notes.get((k, strip_ext(f)), ""),
                                                  "used_by": sorted(set(by.get(f, []))), **facts(k, f),
                                                  "versions": f in grouped[k], "chosen": f in grouped[k] and picks.get(grouped[k][f]) == f}
                                                 for f in others[k]]
                                       + [{"file": rel.partition("/")[2], "short": strip_ext(rel.partition("/")[2]), "alias": "", "note": "", "used_by": [],
                                           **_stored(rel, x, rel.partition("/")[2], keep, last)}
                                          for rel, x in held.items() if rel not in disk and rel.partition("/")[0] in FOLDERS[k]
                                          and rel.partition("/")[2] not in others[k]]}
           for k, (label, _l) in OTHERS.items()]
    kinds = {fam: workflows.of_family(c, fam) for fam in {r["family"] for r in den} if fam}
    return {"denoisers": _group(den), "loras": _group(lo), "others": oth,
            "makes": {fam: k for fam, k in kinds.items() if len(k) > 1}, "kind_labels": converting.KINDS,
            "families": [[k, f.label] for k, f in families.FAMILIES.items()] + [[k, families.label(k)] for k in families.OTHER_NAMES],
            "unmoved": list(model_folders.unmoved)}


def _costs(rel: str | None, path) -> dict:
    """What this file costs here (costs.py), for the folders whose files are large enough to matter."""
    from .. import costs, forecast
    if not rel or path is None or rel.partition("/")[0] not in costs.FOLDERS:
        return {}
    try:
        cost, heavy = forecast.of_file(costs.card(path), costs.ram_of(path))
    except OSError:  # gone since the folder was read
        return {}
    return {"cost": cost, "heavy": heavy}


def _makes(own: traits.Traits) -> dict:
    """What a model makes, and how that was told."""
    return {"makes": list(own.kinds), "makes_source": own.kinds_from}


class UseIn(BaseModel):
    file: str
    on: bool  # False: no file chosen for its group (each workflow uses the version it names)


@router.put("/api/models/use", response_model=S.Ok, dependencies=[may.root])
def model_use(body: UseIn):
    """A text encoder or VAE used wherever a workflow names another version of it, or a remix of it (encoders.py)."""
    from .. import encoders
    client = context.comfy_client
    try:
        lists = [sorted({f for cls, key in loaders for f in client.combo(cls, key)}) for _l, loaders in OTHERS.values()]
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))
    have = next((fs for fs in lists if body.file in fs), None)  # its own kind's files: a VAE is no version of a text encoder
    if have is None:
        raise HTTPException(404, "ComfyUI does not have this file.")
    encoders.choose(db.connect(), body.file, have, body.on)
    return {"ok": True}


class DefaultIn(BaseModel):
    file: str
    on: bool  # False: no longer the default for anything


@router.put("/api/models/default", response_model=S.Ok, dependencies=[may.root])
def model_default(body: DefaultIn):
    """A model used by default for its family and each kind it makes, wherever a template names another (defaults.py)."""
    from .. import defaults
    c, client = db.connect(), context.comfy_client
    try:
        files = shelf.model_files(client)
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e))
    if body.file not in files:
        raise HTTPException(404, "ComfyUI does not have this model.")
    if not body.on:
        defaults.choose(c, body.file, "", [], False)
        return {"ok": True}
    own = traits.of(c, body.file)
    if not own.family:
        raise HTTPException(422, "This model's family is not known. Set its family first.")
    if own.half == "low":
        raise HTTPException(422, "A low-noise model comes with its high-noise model. Use the high-noise model by default instead.")
    defaults.choose(c, body.file, own.family, list(own.kinds) or ["t2i"], True)
    return {"ok": True}


class MakesIn(BaseModel):
    file: str
    makes: list[str] | None = None  # None or empty: ComfyShelf tells again


@router.put("/api/models/makes", response_model=S.Ok, dependencies=[may.root])
def model_makes(body: MakesIn):
    """Say what a model makes (text to image, image to video...), where its family makes more than one kind."""
    bad = [k for k in body.makes or [] if k not in converting.KINDS]
    if bad:
        raise HTTPException(400, f"There is no kind of task called {bad[0]!r}.")
    user.set_kinds(db.connect(), body.file, body.makes)
    return {"ok": True}


def _stored(rel: str, x: dict, f: str, keep, last: dict) -> dict:
    """The facts of a model only the store holds: no main, its size there, since when it is there."""
    from .. import archive
    return {"rel": rel, "folder": None, "size": x["size"], "last_used": last.get(archive._stem(f)), "kept": f.rsplit("/", 1)[-1] in keep,
            "archived": True, "complete": x["complete"], "stored_at": x["archived_at"]}


# where each kind of model is kept, under the models folder (a file is named from one of them, as ComfyUI lists it)
FOLDERS = {"model": ("checkpoints", "diffusion_models", "unet"), "lora": ("loras",), "vae": ("vae",), "text_encoder": ("text_encoders", "clip")}


class DeleteIn(BaseModel):
    kind: str  # model | lora | vae | text_encoder
    file: str  # as listed: its name, with its folders below the kind's own


def _in_queue(c, file: str) -> int:
    """How many jobs waiting or running load this file."""
    n = 0
    for (graph,) in c.execute(f"SELECT graph FROM queue WHERE state IN {sql_in(ACTIVE)} AND instr(graph, ?) > 0", (json.dumps(file)[1:-1],)):
        nodes = json.loads(graph).values()
        n += any(v == file for node in nodes if isinstance(node, dict) for v in (node.get("inputs") or {}).values())
    return n


@router.post("/api/models/delete", response_model=S.Ok, dependencies=[may.root])
def delete_model(body: DeleteIn):
    """A model file deleted from the models folder. Refused while jobs in the queue need it. The images made with
    it stay as they are."""
    from .. import folders
    client = context.comfy_client
    if body.kind not in FOLDERS:
        raise HTTPException(400, f"There is no kind of model called {body.kind!r}.")
    mains = [f.path for f in folders.mains() if f.reachable()]
    if not mains:
        raise HTTPException(400, "ComfyShelf cannot reach the models folder from here.")
    found = None
    if ".." not in Path(body.file).parts and not Path(body.file).is_absolute():
        found = next((p for base in mains for p in (base / folder / body.file for folder in FOLDERS[body.kind]) if (p.is_file() or p.is_symlink())
                      and p.parent.resolve().is_relative_to(base.resolve())), None)  # not through a linked folder to elsewhere
    if found is None:
        raise HTTPException(404, "This file is no longer in a main model folder.")
    c = db.connect()
    n = _in_queue(c, body.file)
    if n:
        raise HTTPException(409, f"{plural(n, 'queued job')} {counted(n, 'uses', 'use')} this model. Cancel {counted(n, 'the job', 'the jobs')} first.")
    try:
        found.unlink()  # (a link to a file of another install: the link goes, the other install keeps its file)
    except OSError as e:
        raise HTTPException(400, f"The file could not be deleted: {e.strerror or e}.") from None
    from .. import engines
    for e in (engines.machine.all if engines.machine else []):
        e.client.drop()  # the engines list their models again: nothing kept from before
    client.drop()
    return {"ok": True}
