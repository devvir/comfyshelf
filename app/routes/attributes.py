"""Image attributes (app/attributes): what an image can have, of which type, and where each shows; giving them
values; and Settings > Attributes (root: modules on or off, attributes of one's own; anyone: where each shows)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import attributes, comfymeta, db, events, jobqueue, may, users
from .. import schemas as S
from ..attributes import DefinitionError, defined, installed, storage
from .queue import _own as _jobs_here  # the job ids of the request's space (root: all)

router = APIRouter(dependencies=[may.anyone])


def _root() -> None:
    if not users.is_root():
        raise HTTPException(403, "Only root can add or remove attributes.")


def _changed() -> None:
    """The attributes again, and the counts kept for them (triggers follow the attributes there are)."""
    from .. import counts
    attributes.reload()
    counts.setup(db.connect())


def _me() -> int:
    w = users.current()
    return w.user["id"] if w else 0


def _show(a, mine: dict, k: int) -> dict:
    """Where this user shows an attribute, and its place in every list (one order for all of them: the user's, else
    the definition's). The details panel shows every attribute, and only what is given to a prompt can be given
    before there is an image: neither is a choice."""
    s = {**a.to_json()["show"], **{f: v for f, v in mine.items() if f != "order"}}
    if a.fixed:  # the app's own place for it: after everything people arrange
        return {**a.to_json()["show"], "sidebar": 900_000 + k, "order": 900_000 + k}
    order = mine.get("order") or mine.get("sidebar") or a.show.sidebar or a.show.menu or 100_000 + k
    s["sidebar"] = order if s["sidebar"] is not None else None
    s["menu"] = order if s["menu"] is not None else None
    s["panel"] = a.show.panel
    s["create"] = bool(s["create"] and a.hooks.set and a.on_prompt)
    return {**s, "order": order}


@router.get("/api/attributes", response_model=S.Attributes)
def overview():
    """Every attribute (in module order) with where this user shows it, every type, and every module (on or off)."""
    mine = defined.shown(db.connect(), _me())
    out = []
    for k, a in enumerate(attributes.all()):
        d = a.to_json()
        d["show"] = _show(a, mine.get(a.id, {}), k)
        d["custom"] = a.module == defined.CUSTOM
        out.append(d)
    out.sort(key=lambda d: d["show"]["order"])  # one order, wherever attributes are listed
    off, theirs, gone = attributes.switched_off(), attributes.installed_modules(), attributes.attributes_off()
    return {"attributes": out,
            "types": [{"id": t.id, "label": t.label, "value": t.value, "ranged": t.ranged, "needs": list(t.needs)} for t in attributes.all_types().values()],
            "definable": defined.definable(),
            "modules": [_module(m, off, theirs, gone) for m in attributes.every_module()]}


def _module(m, off: set, theirs: dict, gone: set) -> dict:
    got = theirs.get(m.id)
    return {"id": m.id, "label": m.label, "builtin": m.builtin, "required": m.required, "enabled": m.id not in off,
            "attributes": [{"id": a.id, "label": a.label, "enabled": a.id not in gone, "required": a.required} for a in m.attributes], "installed": got is not None, "version": str((got or {}).get("version") or ""),
            "page": f"/api/attributes/modules/{m.id}/page.js" if got and got.get("page") else None}


class ValuesIn(BaseModel):
    prompts: list[str] = []     # prompt hashes: every image of each (an attribute set on the prompt)
    images: list[int] = []      # images: their own, an override of their prompt's (for one set on the prompt)
    jobs: list[str] = []        # queued jobs: their prompts' (for one set on the prompt), else the images each makes
    value: Any = None           # the value (a list, for an attribute with many)
    inherit: bool = False       # images: their override removed, their prompt's again


@router.put("/api/attributes/{id}/values", response_model=S.Ok, dependencies=[may.adds])
def set_values(id: str, body: ValuesIn):
    """An attribute given to prompts or images (by its module's code), or to queued jobs. An attribute set on the
    prompt is given to the jobs' prompts, and a value a job carried of its own is dropped: what is set is what its
    images get, and nothing in the queue overrides a prompt. The other jobs of those prompts that showed the same
    value through one of their own drop it too (_alike): the change reaches every job that looked the same. Any other attribute goes with the job to its images
    (jobqueue.give; an empty value: none)."""
    a = attributes.get(id)
    if not a or not a.hooks.set:
        raise HTTPException(404, "That attribute cannot be set.")
    if not body.prompts and not body.images and not body.jobs:
        raise HTTPException(400, "Say which prompts, jobs or images get the value.")
    if body.prompts and not a.on_prompt:
        raise HTTPException(400, f"{a.label} is given to images, not to prompts.")
    c = db.connect()
    jobs = _jobs_here(body.jobs, change=True) if body.jobs else []
    if jobs and a.on_prompt:
        alike = _alike(c, a, jobs)
        a.hooks.set(a, c, {"prompts": [], "images": [], "jobs": jobs}, body.value, False)
        jobqueue.give(c, [*jobs, *alike], a.id, None)
    elif jobs:
        try:
            vals = attributes.clean_value(a, body.value)
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        jobqueue.give(c, jobs, a.id, (vals if a.many else vals[0]) if vals else None)
    if body.prompts or body.images:
        a.hooks.set(a, c, {"prompts": body.prompts, "images": body.images, "jobs": []}, body.value, body.inherit)
        c.commit()
        events.emit("image.changed", users.profile_id(), ids=body.images, prompts=body.prompts, what=a.id)
    return {"ok": True}


class IdsIn(BaseModel):
    ids: list[str] = []         # queued jobs, or prompt hashes


def _shared(each: list[dict], attrs: list) -> dict:
    """What some jobs or prompts have of each attribute: the value when all have the same, else mixed."""
    out = {}
    for a in attrs:
        vals = [json.dumps(e.get(a.id), sort_keys=True) for e in each]
        same = len(set(vals)) <= 1
        out[a.id] = {"value": each[0].get(a.id) if each and same else None, "mixed": not same}
    return out


def _prompt_value(c, a, profile: int, h: str | None):
    vals = storage.prompt_values(c, a.id, profile, h) if h else []
    return vals if a.many else (vals[0] if vals else None)


@router.post("/api/attributes/prompts/values", response_model=S.SharedAttrs)
def of_prompts(body: IdsIn):
    """Prompts' values of the attributes set on the prompt (what their images have, unless overridden), as one:
    the value all have, or mixed."""
    c, P = db.connect(), users.profile_id()
    on = [a for a in attributes.all() if a.hooks.set and a.on_prompt]
    hashes = list(dict.fromkeys(body.ids))
    return {"n": len(hashes), "attrs": _shared([{a.id: _prompt_value(c, a, P, h) for a in on} for h in hashes], on)}


def _rows(c, ids: list[str]) -> list:
    rows: list = []
    for i in range(0, len(ids), 900):
        part = ids[i:i + 900]
        rows += c.execute(f"SELECT * FROM queue WHERE id IN ({','.join('?' * len(part))})", part).fetchall()
    return rows


def _job_values(c, rows: list, attrs: list) -> list[tuple[Any, str | None, dict, dict]]:
    """Each job's values, as the images it makes will have them (its own, else its prompt's): (row, its prompt's
    hash, the values, what it carries of its own). Each prompt looked up once."""
    hashes: dict[str, str | None] = {}
    by_prompt: dict[tuple, Any] = {}
    out = []
    for row in rows:
        own = jobqueue.given(c, row)
        g = row["graph"]
        if g not in hashes:
            try:
                hashes[g] = comfymeta.parse_graph(json.loads(g)).get("prompt_hash")
            except Exception:  # noqa: BLE001 - not a workflow we understand: no prompt's values
                hashes[g] = None
        h, vals = hashes[g], {}
        for a in attrs:
            if a.id in own:
                v = own[a.id]
                vals[a.id] = v if a.many or not isinstance(v, list) else (v[0] if v else None)
            elif a.on_prompt:
                k = (a.id, row["profile"], h)
                if k not in by_prompt:
                    by_prompt[k] = _prompt_value(c, a, row["profile"], h)
                vals[a.id] = by_prompt[k]
        out.append((row, h, vals, own))
    return out


def _alike(c, a, jobs: list[str]) -> list[str]:
    """The other jobs waiting with the same prompts that show what these jobs show of an attribute set on the
    prompt, through a value they carry of their own (New task copied it, or gave it). Given to the prompt from one
    job, the value reaches them all: in the queue they looked the same, and nothing there marks one as different."""
    mine = _job_values(c, _rows(c, jobs), [a])
    before = {json.dumps(v.get(a.id), sort_keys=True) for _r, _h, v, _o in mine}
    prompts = {h for _r, h, _v, _o in mine if h}
    if not prompts:
        return []
    picked = set(jobs)
    others = [i for (i,) in c.execute("SELECT id FROM queue WHERE state IN ('waiting', 'running')") if i not in picked]
    return [r["id"] for r, h, v, own in _job_values(c, _rows(c, _jobs_here(others, change=True)), [a])
            if h in prompts and a.id in own and json.dumps(v.get(a.id), sort_keys=True) in before]


@router.post("/api/attributes/jobs/values", response_model=S.SharedAttrs)
def of_jobs(body: IdsIn):
    """Queued jobs' values, as the images they make will have them (a job's own, else its prompt's), as one: the
    value all have, or mixed. Any number of jobs: their rows read together, each prompt looked up once."""
    c = db.connect()
    ids = _jobs_here(list(dict.fromkeys(body.ids)))
    settable = [a for a in attributes.all() if a.hooks.set]
    rows = _rows(c, ids)
    return {"n": len(rows), "attrs": _shared([v for _r, _h, v, _o in _job_values(c, rows, settable)], settable)}


class ShowIn(BaseModel):
    sidebar: int | None = None
    menu: int | None = None
    panel: bool = False
    card: bool = False
    create: bool = False
    axis: bool = False


@router.put("/api/attributes/{id}/show", response_model=S.Ok)
def set_show(id: str, body: ShowIn):
    """Where this user shows an attribute: the gallery's filters and the image menu (any number: there; none: not),
    cards, at creation, compare axes."""
    if not attributes.get(id):
        raise HTTPException(404, "That attribute no longer exists.")
    c = db.connect()
    defined.show(c, _me(), id, {**defined.shown(c, _me()).get(id, {}), **body.model_dump()})  # its place in the lists stays
    return {"ok": True}


class OrderIn(BaseModel):
    ids: list[str]      # every attribute, in the order wanted


@router.put("/api/attributes/order", response_model=S.Ok)
def set_order(body: OrderIn):
    """The order this user lists attributes in, wherever they show: numbered again, 10 apart."""
    c, me = db.connect(), _me()
    mine = defined.shown(c, me)
    for k, id in enumerate(body.ids):
        a = attributes.get(id)
        if a:
            defined.show(c, me, id, {**{f: getattr(a.show, f) for f in ("sidebar", "menu", "card", "create", "axis")}, **mine.get(id, {}), "order": (k + 1) * 10})
    return {"ok": True}


@router.delete("/api/attributes/{id}/show", response_model=S.Ok)
def reset_show(id: str):
    """Where this user shows an attribute: back to its definition's."""
    c = db.connect()
    c.execute("DELETE FROM attribute_show WHERE user = ? AND attr = ?", (_me(), id))
    c.commit()
    return {"ok": True}


class DefineIn(BaseModel):
    label: str
    type: str
    on_prompt: bool = False
    choices: list[str] = []
    min: float | None = None
    max: float | None = None


@router.post("/api/attributes", response_model=S.Defined, dependencies=[may.root])
def define(body: DefineIn):
    """An attribute of one's own (root), on a built-in type: its id."""
    _root()
    try:
        id = defined.define(db.connect(), body.label, body.type, body.on_prompt, {"choices": body.choices, "min": body.min, "max": body.max})
    except DefinitionError as e:
        raise HTTPException(400, str(e)) from None
    _changed()
    return {"id": id}


class ChangeIn(BaseModel):
    label: str | None = None
    on_prompt: bool | None = None
    choices: list[str] | None = None
    min: float | None = None
    max: float | None = None


@router.patch("/api/attributes/{id}", response_model=S.Ok, dependencies=[may.root])
def change(id: str, body: ChangeIn):
    """An attribute of one's own, changed (root): its name, on the prompt or not, its choices, its bounds."""
    _root()
    given = body.model_fields_set
    try:
        defined.change(db.connect(), id, body.label, body.on_prompt,
                       {k: getattr(body, k) for k in ("choices", "min", "max") if k in given} if given & {"choices", "min", "max"} else None)
    except DefinitionError as e:
        raise HTTPException(400, str(e)) from None
    _changed()
    return {"ok": True}


@router.delete("/api/attributes/{id}", response_model=S.Ok, dependencies=[may.root])
def forget(id: str):
    """An attribute root defined, gone with every value given to it."""
    _root()
    a = attributes.get(id)
    if not a or a.module != defined.CUSTOM:
        raise HTTPException(404, "That attribute no longer exists.")
    defined.forget(db.connect(), id)
    _changed()
    return {"ok": True}


class ModuleIn(BaseModel):
    enabled: bool


@router.put("/api/attributes/modules/{id}", response_model=S.Ok, dependencies=[may.root])
def switch(id: str, body: ModuleIn):
    """A module on or off (root); its attributes go with it, their values stay."""
    _root()
    m = next((m for m in attributes.every_module() if m.id == id), None)
    if not m:
        raise HTTPException(404, "That module no longer exists.")
    if m.required and not body.enabled:
        raise HTTPException(400, f"{m.label} cannot be switched off.")
    c = db.connect()
    c.execute("INSERT INTO attribute_modules (id, enabled) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET enabled = excluded.enabled", (id, int(body.enabled)))
    c.commit()
    _changed()
    return {"ok": True}


@router.put("/api/attributes/{id}/enabled", response_model=S.Ok, dependencies=[may.root])
def switch_attribute(id: str, body: ModuleIn):
    """A single attribute on or off for everyone (root), its module staying as it is; its values stay."""
    _root()
    a = next((a for m in attributes.every_module() for a in m.attributes if a.id == id), None)
    if not a:
        raise HTTPException(404, "That attribute no longer exists.")
    if a.required and not body.enabled:
        raise HTTPException(400, f"{a.label} cannot be switched off.")
    defined.switch(db.connect(), id, body.enabled)
    _changed()
    return {"ok": True}


def _installed(data: bytes) -> dict:
    try:
        id = installed.install(data)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    _changed()
    if id not in attributes.installed_modules():
        raise HTTPException(400, "The module's code failed to load. The server's log says why.")
    return {"id": id}


@router.post("/api/attributes/modules/install", response_model=S.Defined, dependencies=[may.root])
async def install(request: Request):
    """A module from its .zip (the request's body), root's to install: its code runs in the app."""
    _root()
    if request.headers.get("content-type", "").split(";")[0].strip() not in ("application/zip", "application/x-zip-compressed", "application/octet-stream"):
        raise HTTPException(415, "A module is sent as a .zip file.")
    return _installed(await request.body())


class FetchIn(BaseModel):
    url: str


@router.post("/api/attributes/modules/fetch", response_model=S.Defined, dependencies=[may.root])
def fetch(body: FetchIn):
    """A module's .zip fetched from a link root gives (https only), then installed."""
    import urllib.error
    import urllib.request
    _root()
    if not body.url.startswith("https://"):
        raise HTTPException(400, "A module's link starts with https://.")
    try:
        with urllib.request.urlopen(urllib.request.Request(body.url, headers={"User-Agent": "ComfyShelf"}), timeout=30) as r:
            data = r.read(installed.MAX + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise HTTPException(502, f"The link did not answer: {getattr(e, 'reason', e)}") from None
    return _installed(data)


@router.delete("/api/attributes/modules/{id}", response_model=S.Ok, dependencies=[may.root])
def uninstall(id: str):
    """An installed module, removed (the values given to its attributes stay)."""
    _root()
    if not installed.remove(id):
        raise HTTPException(404, "That module is not installed.")
    _changed()
    return {"ok": True}


@router.get("/api/attributes/modules/{id}/page.js")
def page(id: str):
    """An installed module's page code."""
    p = installed.page(id)
    if not p:
        raise HTTPException(404, "no page code")
    return FileResponse(p, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
