"""The Models tab: denoisers and LoRAs by family, VAEs and text encoders, with short names."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import comfy, context, db, families, may, shelf, users
from ..explore import mine
from ..comfymeta import strip_ext

from .. import schemas as S
from ..states import IMG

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
    groups = families.grouped({f: v for f, v in fams.items() if f != shelf.NOT_A_MODEL})
    if shelf.NOT_A_MODEL in fams:
        groups.append({"key": shelf.NOT_A_MODEL, "family": shelf.NOT_A_MODEL, "label": "Not a model", "files": sorted(fams[shelf.NOT_A_MODEL], key=str.casefold)})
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
    over, known, al, notes = shelf.family_overrides(c), shelf.known_families(c), db.aliases(c), db.notes(c)
    P = users.profile_id()
    used = dict(c.execute(f"SELECT model_file, COUNT(*) FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND model_file IS NOT NULL GROUP BY model_file", (P,)).fetchall())  # how much this space uses each
    lora_used: dict[str, int] = {}
    for r in c.execute(f"SELECT lora_names, COUNT(*) n FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND lora_names != '' GROUP BY lora_names", (P,)):
        for x in (r["lora_names"] or "").split("|"):
            if x:
                lora_used[x] = lora_used.get(x, 0) + r["n"]
    den = []
    for f, (cls, _key, kind) in files.items():
        fam, src = shelf.family_source(f, over, known)
        den.append({"file": f, "kind": shelf.KIND_LABEL[kind], "loader": cls, "family": fam, "source": src, "images": used.get(f, 0),
                    "short": strip_ext(f), "alias": al.get(("model", strip_ext(f)), ""), "note": notes.get(("model", strip_ext(f)), "")})
    lo, words = [], mine.words()
    for f in loras:
        fam, src = shelf.family_source(f, over, {})
        lo.append({"file": f, "family": fam, "source": src, "images": lora_used.get(strip_ext(f), 0),
                   "short": strip_ext(f), "alias": al.get(("lora", strip_ext(f)), ""), "note": notes.get(("lora", strip_ext(f)), ""),
                   "words": words.get(f.replace("\\", "/").rsplit("/", 1)[-1])})
    # which shelf workflows use each VAE / text encoder
    by: dict[str, list[str]] = {}
    for fam in families.FAMILIES:
        for w in context.shelf.workflows(fam) if context.shelf.root else []:
            for n in (w["graph"] or {}).values():
                for k in shelf.FILE_KEYS:
                    v = n.get("inputs", {}).get(k) if isinstance(n, dict) else None
                    if isinstance(v, str):
                        by.setdefault(v, []).append(f"{families.label(fam)}/{w['name']}")
    oth = [{"kind": k, "label": label, "files": [{"file": f, "short": strip_ext(f), "alias": al.get((k, strip_ext(f)), ""), "note": notes.get((k, strip_ext(f)), ""),
                                                  "used_by": sorted(set(by.get(f, [])))} for f in others[k]]}
           for k, (label, _l) in OTHERS.items()]
    return {"denoisers": _group(den), "loras": _group(lo), "others": oth,
            "families": [[k, f.label] for k, f in families.FAMILIES.items()]}
