"""Prompt aliases, short names for models and LoRAs, and notes on both."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import db, labels, may, naming, users

from .. import schemas as S
from ..states import IMG

router = APIRouter(dependencies=[may.anyone])


class AliasIn(BaseModel):
    alias: str = ""


class BulkAliasIn(BaseModel):
    hashes: list[str]
    alias: str = ""


class ModelAliasIn(BaseModel):
    kind: str
    name: str
    alias: str = ""


NOTE_MAX = 120


class NoteIn(BaseModel):
    kind: str
    name: str
    note: str = Field("", max_length=NOTE_MAX)


def _clean(alias: str) -> str | None:
    return naming.clean_alias(alias)


@router.get("/api/prompts", response_model=list[S.PromptRow])
def prompts():
    c = db.connect()
    rows = c.execute(f"""SELECT p.hash, p.text, p.negative, {labels.PROMPT_NAME} AS alias, COUNT(i.id) n, MAX(i.made_at) last FROM prompts p
                        LEFT JOIN images i ON i.profile = p.profile AND i.prompt_hash = p.hash AND i.missing = {IMG.PRESENT}
                        WHERE p.profile = ? GROUP BY p.hash ORDER BY last DESC""", (users.profile_id(),)).fetchall()
    rows = sorted(rows, key=lambda r: (bool(r["alias"]), (r["alias"] or "").lower(), -(r["last"] or 0)))  # unnamed first
    notes = db.notes(c)
    return [{"hash": r["hash"], "short": r["hash"][:8], "alias": r["alias"], "text": r["text"], "negative": r["negative"], "count": r["n"],
             "note": notes.get(("prompt", r["hash"]), "")} for r in rows]


@router.put("/api/prompts/{h}", response_model=S.PromptAlias, dependencies=[may.adds])
def set_prompt_alias(h: str, body: AliasIn):
    c = db.connect()
    alias = _clean(body.alias)
    if c.execute("SELECT 1 FROM images WHERE profile = ? AND prompt_hash = ? LIMIT 1", (users.profile_id(), h)).fetchone():
        db.know_prompts(c, users.profile_id(), [h])  # a prompt of an image this space has: never one it only knows the hash of
    if labels.name_prompts(c, users.profile_id(), [h], alias) == 0:
        raise HTTPException(404)
    c.commit()
    return {"hash": h, "alias": alias}


@router.put("/api/prompts", response_model=S.PromptsNamed, dependencies=[may.adds])
def set_prompt_alias_bulk(body: BulkAliasIn):
    """Give several prompts one alias, so they share a folder (their file names keep their own hashes)."""
    c = db.connect()
    alias = _clean(body.alias)
    db.know_prompts(c, users.profile_id(), body.hashes)
    n = labels.name_prompts(c, users.profile_id(), body.hashes, alias)
    c.commit()
    return {"updated": n, "alias": alias}


class CategoryIn(BaseModel):
    old: str
    new: str = ""  # nothing: the names lose their category (its main name, its alias)


@router.put("/api/prompt-categories", response_model=S.CategoryRenamed, dependencies=[may.adds])
def rename_category(body: CategoryIn):
    """Every alias in a category at once: "old/name" -> "new/name", "old" -> "new"."""
    c = db.connect()
    new = naming.safe(body.new.replace("/", "-")) if body.new.strip() else None
    P = users.profile_id()
    rows = {r[0] for r in c.execute("""SELECT DISTINCT value FROM attribute_values WHERE profile = ? AND attr = 'collection' AND kind = 'prompt'
                     AND (value = ? OR (value >= ? || '/' AND value < ? || '0'))""", (P, *(body.old,) * 3))}
    rows |= {a for a in labels.queued_collections(c, P) if a == body.old or a.startswith(body.old + "/")}  # jobs' own, too
    for a in sorted(rows):
        rest = a[len(body.old) + 1:]  # "" for the main name
        labels.rename_prompts(c, P, a, f"{new}/{rest}".rstrip("/") if new else (rest or None))
    c.commit()
    return {"aliases": len(rows), "category": new}


@router.get("/api/aliases", response_model=list[S.AliasRow])
def get_aliases():
    c = db.connect()
    al = db.aliases(c)
    P = users.profile_id()  # the models and LoRAs this space's images used: no other's
    models = [r["model"] for r in c.execute("SELECT DISTINCT model FROM images WHERE profile = ? AND model IS NOT NULL ORDER BY model", (P,))]
    loras = sorted({x for r in c.execute("SELECT DISTINCT lora_names FROM images WHERE profile = ?", (P,)) for x in (r["lora_names"] or "").split("|") if x})
    names = {("model", m) for m in models} | {("lora", l) for l in loras} | set(al)
    return [{"kind": k, "name": n, "alias": al.get((k, n), "")} for k, n in sorted(names, key=lambda kn: (kn[0], kn[1].casefold()))]


@router.put("/api/aliases", response_model=S.Ok, dependencies=[may.adds, may.member])
def set_alias(body: ModelAliasIn):
    if body.kind not in ("model", "lora", "vae", "text_encoder"):
        raise HTTPException(400, "kind must be model, lora, vae or text_encoder")
    db.set_alias(db.connect(), body.kind, body.name, naming.safe(body.alias) if body.alias.strip() else "")  # the user's own
    return {"ok": True}


@router.put("/api/notes", response_model=S.Note, dependencies=[may.adds, may.member])
def set_note(body: NoteIn):
    if body.kind not in ("model", "lora", "vae", "text_encoder", "prompt"):
        raise HTTPException(400, "kind must be model, lora, vae, text_encoder or prompt")
    db.set_note(db.connect(), body.kind, body.name, body.note)
    return {"kind": body.kind, "name": body.name, "note": body.note.strip()}
