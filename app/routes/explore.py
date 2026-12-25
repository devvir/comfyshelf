"""The Explorer: models browsed at Civitai and Hugging Face, and downloaded into the models folder (app/explore)."""
from __future__ import annotations

import urllib.error
import urllib.parse

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from .. import explore, manager, may, prefs, sources, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _allowed() -> bool:
    """Adult content may be shown: root's setting turns on the Explorer's NSFW switch; never for the guest."""
    w = users.current()
    return bool(prefs.now().comfy.explore.adult) and not (w and w.guest)


def _adult(nsfw: bool) -> bool:
    """Adult content in this answer: the Explorer's switch on, where the setting allows it."""
    return nsfw and _allowed()


def _site(source: str) -> explore.Site:
    s = explore.BY_ID.get(source)
    if not s:
        raise HTTPException(404, "no such site")
    return s


def _ask(fn):
    """A site's answer, or what went wrong in words a person can use."""
    try:
        return fn()
    except LookupError as e:
        raise HTTPException(404, str(e)) from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except urllib.error.HTTPError as e:
        why = {401: "The site asks for an account key (Settings > ComfyUI).", 403: "The site refused: an account key with access is needed (Settings > ComfyUI).",
               404: "The site has no such model.", 429: "The site says too many requests. Try again in a moment."}.get(e.code, f"The site answered {e.code}.")
        raise HTTPException(502, why) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise HTTPException(502, f"The site did not answer: {getattr(e, 'reason', e)}") from None


@router.get("/api/explore/options", response_model=S.ExploreOptions)
def options():
    """The sites, what each can be filtered by, and what this user may do."""
    pair = lambda xs: [{"value": v, "label": l} for v, l in xs]
    return {"sites": [{"id": s.id, "label": s.label, "types": pair(s.types), "sorts": pair(s.sorts), "periods": pair(s.periods),
                       "bases": _bases(s), "examples": s.examples is not None, "identify": s.identify is not None} for s in explore.ALL],
            "adult": _allowed(), "can_download": users.may_download(), "can_identify": users.is_root()}


def _bases(s: explore.Site) -> list[str]:
    try:
        return s.bases() if s.bases else []
    except Exception:  # noqa: BLE001 - a filter less, not a page less
        return []


@router.get("/api/explore/models", response_model=S.ExplorePage)
def browse(source: str, q: str = "", type: str = "", base: str = "", sort: str = "", period: str = "", after: str = "", nsfw: bool = False):
    s = _site(source)
    return _ask(lambda: s.browse(q=q, type=type, base=base, sort=sort, period=period, after=after, adult=_adult(nsfw)))


@router.get("/api/explore/model", response_model=S.ExploreModel)
def model(source: str, id: str, nsfw: bool = False):
    s = _site(source)
    return _costed(_ask(lambda: s.model(id, adult=_adult(nsfw))))


def _costed(m: dict) -> dict:
    """The model with what each of its files costs on this machine and, for one that is too much, the version listed
    here that is not (any version of the model: a site may list each precision as a version of its own)."""
    from .. import costs, forecast
    files = [f for v in m["versions"] for f in v["files"] if f["folder"].split("/")[0] in costs.FOLDERS and f["size"]]
    for f in files:
        f["cost"], f["heavy"] = forecast.of_file(f["size"], costs.listed(f["name"], f["folder"], f["size"]))
    for f in files:
        if f["heavy"] and (other := costs.lighter(f["name"], files)):
            f["cost"] += f" {other} takes less."
    return m


@router.get("/api/explore/picture")
def picture(source: str, id: str):
    """A model's picture, for its card: a link to the site's picture (none: 404, the card shows the name)."""
    s = _site(source)
    try:
        url = s.picture(id) if s.picture else None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        url = None
    if not url:
        raise HTTPException(404, "no picture")
    return RedirectResponse(url, headers={"Cache-Control": "max-age=86400"})


@router.get("/api/explore/picture/details", response_model=S.ExplorePicture)
def picture_details(source: str, id: str, nsfw: bool = False):
    """One picture with how it was generated, as the site keeps it beside the picture (a list of pictures often
    leaves that out)."""
    s = _site(source)
    if not s.details:
        raise HTTPException(404, "This site keeps no details of its pictures.")
    got = _ask(lambda: s.details(id, adult=_adult(nsfw)))
    if not got:
        raise HTTPException(404, "The site has no details of this picture.")
    return got


@router.get("/api/explore/examples", response_model=list[S.ExplorePicture])
def examples(source: str, version: str, nsfw: bool = False):
    s = _site(source)
    if not s.examples:
        return []
    return _ask(lambda: s.examples(version, adult=_adult(nsfw)))


def _identifier(source: str):
    s = _site(source)
    if not s.identify:
        raise HTTPException(404, "nothing to identify there")
    if not users.is_root():
        raise HTTPException(403, "Only root can identify models.")
    return s


@router.post("/api/explore/identify", response_model=S.ExploreProgress)
def identify(source: str):
    """Read every model file here and ask the site which model each is. Root starts it; it runs once at a time."""
    return _identifier(source).identify()


@router.get("/api/explore/identify", response_model=S.ExploreProgress)
def identifying(source: str):
    return _identifier(source).progress()


PICTURE_HOSTS = ("image.civitai.com", "huggingface.co", "cdn-uploads.huggingface.co")


def _picture_bytes(url: str) -> bytes:
    """A picture of a site as it was uploaded (at most 40 MB): what its file says of how it was made."""
    import urllib.request
    from ..explore import civitai
    from ..sources._base import TIMEOUT, UA
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in PICTURE_HOSTS:
        raise ValueError("not a picture of the sites in the Explorer")
    if host == "image.civitai.com":
        url = civitai.original(url)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=TIMEOUT) as r:
        return r.read(40 << 20)


def _carried(data: bytes) -> dict | None:
    """The workflow a picture file carries (ComfyUI keeps it in a PNG), else its job."""
    import io
    import json
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            info = dict(im.info)
    except OSError:
        return None
    for key in ("workflow", "prompt"):
        try:
            got = json.loads(info.get(key) or "null")
        except ValueError:
            got = None
        if isinstance(got, dict) and got:
            return got
    return None


class Fill(BaseModel):
    positive: str = ""
    negative: str = ""
    sampler: str | None = None
    scheduler: str | None = None
    steps: int | None = None
    cfg: float | None = None
    seed: int | None = None
    width: int | None = None
    height: int | None = None
    checkpoint: str | None = None   # the model file, when the picture's model is a checkpoint
    lora: str | None = None         # the LoRA file, when it is a LoRA


class PictureIn(BaseModel):
    url: str
    workflow: dict | None = None    # what the site kept, when it did
    fill: Fill | None = None        # what the site said of how it was made, in ComfyUI's words


def _plain(f: Fill) -> dict:
    """A plain text-to-image job with what is known: the prompts, the settings, the model."""
    import json
    from .. import context, generate
    g = json.loads(generate.blank_row(context.comfy_client)["graph_json"])
    if f.checkpoint:
        g["1"]["inputs"]["ckpt_name"] = f.checkpoint
    g["2"]["inputs"]["text"], g["3"]["inputs"]["text"] = f.positive, f.negative
    k = g["5"]["inputs"]
    for name, v in (("sampler_name", f.sampler), ("scheduler", f.scheduler), ("steps", f.steps), ("cfg", f.cfg), ("seed", f.seed)):
        if v is not None:
            k[name] = v
    if f.width and f.height:
        g["4"]["inputs"].update(width=f.width, height=f.height)
    if f.lora:  # the LoRA between the checkpoint and what uses it
        g["8"] = {"class_type": "LoraLoader", "inputs": {"lora_name": f.lora, "strength_model": 1.0, "strength_clip": 1.0, "model": ["1", 0], "clip": ["1", 1]}}
        k["model"] = ["8", 0]
        g["2"]["inputs"]["clip"] = g["3"]["inputs"]["clip"] = ["8", 1]
    return g


@router.post("/api/explore/canvas", response_model=S.PictureCanvas)
def picture_canvas(body: PictureIn):
    """A picture's workflow for the canvas: the one the site kept or its file carries (full), else a plain one
    made from the prompt and settings its maker shared (partial)."""
    from .canvas import _as_workflow
    got = body.workflow
    if not got:
        try:
            got = _carried(_picture_bytes(body.url))
        except (ValueError, urllib.error.URLError, TimeoutError, OSError):  # not a site's picture, or not reached: what was shared
            got = None
    if got:
        return {"workflow": _as_workflow(got), "full": True}
    if body.fill and body.fill.positive:
        return {"workflow": _as_workflow(_plain(body.fill)), "full": False}
    raise HTTPException(404, "This picture does not say how it was generated.")


class DownloadIn(BaseModel):
    url: str
    folder: str
    filename: str | None = None


def _may() -> None:
    if not users.may_download():
        raise HTTPException(403, "You are not allowed to download models.")


@router.post("/api/explore/downloads", response_model=S.ModelDownload)
def download(body: DownloadIn):
    """A model file fetched into the models folder: one of a site's own files, by a user who may."""
    _may()
    if not explore.may_fetch(body.url, _allowed()):
        raise HTTPException(400, "Only files from the sites in Explore can be downloaded.")
    try:
        d = manager.start_download(body.url, body.folder, body.filename, sources.token_for(body.url) or None)
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None
    explore._base._have = (0.0, {})  # what is installed: looked at again
    return manager.shown(d)


@router.get("/api/explore/downloads", response_model=list[S.ModelDownload])
def downloads():
    _may()
    return [manager.shown(d) for d in manager.downloads_of()]


@router.post("/api/explore/downloads/{did}/retry", response_model=S.ModelDownload)
def retry(did: str):
    """A failed or cancelled download started again, with the account key in Settings now."""
    _may()
    mine = {d.id: d for d in manager.downloads_of()}
    if did not in mine:
        raise HTTPException(404, "There is no such download.")
    try:
        return manager.shown(manager.retry_download(did, sources.token_for(mine[did].url) or None))
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None


def _mine(did: str) -> manager.Download:
    d = next((d for d in manager.downloads_of() if d.id == did), None)
    if d is None:
        raise HTTPException(404, "There is no such download.")
    return d


@router.post("/api/explore/downloads/{did}/pause", response_model=S.Ok)
def pause(did: str):
    """A download on its way stops where it is; what it fetched is kept for Resume, through a restart too."""
    _may()
    _mine(did)
    try:
        manager.pause_download(did)
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}


@router.post("/api/explore/downloads/{did}/resume", response_model=S.ModelDownload)
def resume(did: str):
    """A paused download goes on from where it stopped."""
    _may()
    d = _mine(did)
    try:
        return manager.shown(manager.resume_download(did, sources.token_for(d.url) or None))
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/api/explore/downloads/pause", response_model=S.DownloadsChanged)
def pause_all():
    """Every download of yours on its way paused (root: every one)."""
    _may()
    n = 0
    for d in manager.downloads_of():
        if d.state in manager.GOING:
            try:
                manager.pause_download(d.id)
                n += 1
            except manager.ManagerError:  # ended meanwhile
                pass
    return {"n": n}


@router.post("/api/explore/downloads/resume", response_model=S.DownloadsChanged)
def resume_all():
    """Every paused download of yours resumed (root: every one)."""
    _may()
    n = 0
    for d in manager.downloads_of():
        if d.state == "paused":
            try:
                manager.resume_download(d.id, sources.token_for(d.url) or None)
                n += 1
            except manager.ManagerError:
                pass
    return {"n": n}


@router.delete("/api/explore/downloads/{did}", response_model=S.Ok)
def cancel(did: str):
    """A download on its way stops; one that ended leaves the list."""
    _may()
    if did not in {d.id for d in manager.downloads_of()}:
        raise HTTPException(404, "There is no such download.")
    try:
        manager.cancel_download(did)
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}
