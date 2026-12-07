"""Image attributes (app/attributes): what an image can have, of which type, and where each shows; giving them
values; and Settings > Image attributes (root: modules on or off, attributes of one's own; anyone: where each shows)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import attributes, comfymeta, db, jobqueue, users
from .. import schemas as S
from ..attributes import DefinitionError, defined, installed, storage
from .queue import _own as _jobs_here  # the job ids of the request's space (root: all)

router = APIRouter()


def _root() -> None:
    if not users.is_root():
        raise HTTPException(403, "Only root can change which image attributes there are.")


def _changed() -> None:
    """The attributes again, and the counts kept for them (triggers follow the attributes there are)."""
    from .. import counts
    attributes.reload()
    counts.setup(db.connect())


def _me() -> int:
    w = users.current()
    return w.user["id"] if w else 0


@router.get("/api/attributes", response_model=S.Attributes)
def overview():
    """Every attribute (in module order) with where this user shows it, every type, and every module (on or off)."""
    mine = defined.shown(db.connect(), _me())
    out = []
    for a in attributes.all():
        d = a.to_json()
        d["show"] = {**d["show"], **mine.get(a.id, {})}
        d["custom"] = a.module == defined.CUSTOM
        out.append(d)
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
    images: list[int] = []      # images: their own (over their prompt's, for one set on the prompt)
    jobs: list[str] = []        # queued jobs: theirs, for the images they make (over their prompt's)
    value: Any = None           # the value (a list, for an attribute with many)
    inherit: bool = False       # images and jobs: theirs removed, their prompt's again


@router.put("/api/attributes/{id}/values", response_model=S.Ok)
def set_values(id: str, body: ValuesIn):
    """An attribute given to prompts or images (by its module's code), or to queued jobs: the images each makes get
    it, over their prompt's (jobqueue.give). An empty value, for jobs, is none of their own."""
    a = attributes.get(id)
    if not a or not a.hooks.set:
        raise HTTPException(404, "no such attribute to set")
    if not body.prompts and not body.images and not body.jobs:
        raise HTTPException(400, "Say which prompts, jobs or images get the value.")
    if body.prompts and not a.on_prompt:
        raise HTTPException(400, f"{a.label} is given to images, not to prompts.")
    c = db.connect()
    if body.jobs:
        try:
            vals = [] if body.inherit else attributes.clean_value(a, body.value)
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        jobqueue.give(c, _jobs_here(body.jobs), a.id, (vals if a.many else vals[0]) if vals else None)
    if body.prompts or body.images:
        a.hooks.set(a, c, {"prompts": body.prompts, "images": body.images, "jobs": []}, body.value, body.inherit)
    return {"ok": True}


@router.get("/api/attributes/jobs", response_model=S.JobAttrs)
def of_jobs(ids: list[str] = Query(default=[])):
    """Queued jobs' values, as the images they make will have them: each job's own, else its prompt's."""
    c = db.connect()
    out = []
    for pid in _jobs_here(ids[:500]):
        row = c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone()
        if row is None:
            continue
        own = jobqueue.given(c, row)
        try:
            h = comfymeta.parse_graph(json.loads(row["graph"])).get("prompt_hash")
        except Exception:  # noqa: BLE001 - not a workflow we understand: no prompt's values
            h = None
        attrs = {}
        for a in attributes.all():
            if not a.hooks.set:
                continue
            if a.id in own:
                v = own[a.id]
                attrs[a.id] = {"value": v if a.many or not isinstance(v, list) else (v[0] if v else None), "own": True}
            elif a.on_prompt and h:
                vals = storage.prompt_values(c, a.id, row["profile"], h)
                attrs[a.id] = {"value": vals if a.many else (vals[0] if vals else None), "own": False}
        out.append({"id": pid, "attrs": attrs})
    return {"jobs": out}


class ShowIn(BaseModel):
    sidebar: int | None = None
    menu: int | None = None
    panel: bool = False
    card: bool = False
    create: bool = False
    axis: bool = False


@router.put("/api/attributes/{id}/show", response_model=S.Ok)
def set_show(id: str, body: ShowIn):
    """Where this user shows an attribute: the sidebar and the menu (a position each, or none), the side panel, cards,
    at creation, compare axes."""
    if not attributes.get(id):
        raise HTTPException(404, "no such attribute")
    defined.show(db.connect(), _me(), id, body.model_dump())
    return {"ok": True}


class OrderIn(BaseModel):
    where: str          # sidebar | menu
    ids: list[str]      # the attributes shown there, in the order wanted


@router.put("/api/attributes/order", response_model=S.Ok)
def set_order(body: OrderIn):
    """The order this user shows attributes in, in the sidebar or the image menu: numbered again, 10 apart."""
    if body.where not in ("sidebar", "menu"):
        raise HTTPException(400, "The order is the sidebar's or the image menu's.")
    c, me = db.connect(), _me()
    mine = defined.shown(c, me)
    for k, id in enumerate(body.ids):
        a = attributes.get(id)
        if not a:
            continue
        now = {**{f: getattr(a.show, f) for f in ("sidebar", "menu", "panel", "card", "create", "axis")}, **mine.get(id, {}), body.where: (k + 1) * 10}
        defined.show(c, me, id, now)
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


@router.post("/api/attributes", response_model=S.Defined)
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


@router.patch("/api/attributes/{id}", response_model=S.Ok)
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


@router.delete("/api/attributes/{id}", response_model=S.Ok)
def forget(id: str):
    """An attribute root defined, gone with every value given to it."""
    _root()
    a = attributes.get(id)
    if not a or a.module != defined.CUSTOM:
        raise HTTPException(404, "no such attribute of your own")
    defined.forget(db.connect(), id)
    _changed()
    return {"ok": True}


class ModuleIn(BaseModel):
    enabled: bool


@router.put("/api/attributes/modules/{id}", response_model=S.Ok)
def switch(id: str, body: ModuleIn):
    """A module on or off (root); its attributes go with it, their values stay."""
    _root()
    m = next((m for m in attributes.every_module() if m.id == id), None)
    if not m:
        raise HTTPException(404, "no such module")
    if m.required and not body.enabled:
        raise HTTPException(400, f"{m.label} cannot be switched off. The app needs it.")
    c = db.connect()
    c.execute("INSERT INTO attribute_modules (id, enabled) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET enabled = excluded.enabled", (id, int(body.enabled)))
    c.commit()
    _changed()
    return {"ok": True}


@router.put("/api/attributes/{id}/enabled", response_model=S.Ok)
def switch_attribute(id: str, body: ModuleIn):
    """A single attribute on or off for everyone (root), its module staying as it is; its values stay."""
    _root()
    a = next((a for m in attributes.every_module() for a in m.attributes if a.id == id), None)
    if not a:
        raise HTTPException(404, "no such attribute")
    if a.required and not body.enabled:
        raise HTTPException(400, f"{a.label} cannot be switched off. The app needs it.")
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


@router.post("/api/attributes/modules/install", response_model=S.Defined)
async def install(request: Request):
    """A module from its .zip (the request's body), root's to install: its code runs in the app."""
    _root()
    if request.headers.get("content-type", "").split(";")[0].strip() not in ("application/zip", "application/x-zip-compressed", "application/octet-stream"):
        raise HTTPException(415, "A module is sent as a .zip file.")
    return _installed(await request.body())


class FetchIn(BaseModel):
    url: str


@router.post("/api/attributes/modules/fetch", response_model=S.Defined)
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


@router.delete("/api/attributes/modules/{id}", response_model=S.Ok)
def uninstall(id: str):
    """An installed module, removed (the values given to its attributes stay)."""
    _root()
    if not installed.remove(id):
        raise HTTPException(404, "no such installed module")
    _changed()
    return {"ok": True}


@router.get("/api/attributes/modules/{id}/page.js")
def page(id: str):
    """An installed module's page code."""
    p = installed.page(id)
    if not p:
        raise HTTPException(404, "no page code")
    return FileResponse(p, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
