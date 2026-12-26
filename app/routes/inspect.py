"""Inspect: which checkers can run here, each user's defaults, the checkers' models, and queueing the jobs
(app/inspection)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import comfy, context, db, may, orders, schemas as S, users
from ..generate import GenError
from ..inspection import jobs

router = APIRouter(dependencies=[may.anyone])


class CheckerIn(BaseModel):
    id: str
    model: str | None = None
    options: dict = {}


class InspectIn(BaseModel):
    image_ids: list[int]
    checkers: list[CheckerIn]
    rule: str = "any"
    front: bool = False
    again: bool | None = None  # checkers that looked at an image with other settings: run again (true) or not; unset: asked


class DefaultsIn(BaseModel):
    rule: str | None = None
    checkers: dict[str, dict] = {}


class InstallIn(BaseModel):
    checker: str
    on: bool


class DownloadIn(BaseModel):
    checker: str
    model: str


@router.get("/api/inspect", response_model=S.InspectInfo)
def info():
    return jobs.info(context.comfy_client)


@router.put("/api/inspect/defaults", response_model=S.InspectInfo, dependencies=[may.member])
def defaults(body: DefaultsIn):
    jobs.save_defaults(body.model_dump())
    return jobs.info(context.comfy_client)


@router.post("/api/inspect/install", response_model=S.InspectInfo, dependencies=[may.root])
def install(body: InstallIn):
    """A checker with a container of its own (HADM) built and started, or stopped."""
    from .. import manager
    try:
        jobs.switch(body.checker, body.on)
    except (GenError, manager.ManagerError) as e:
        raise HTTPException(400, str(e)) from None
    return jobs.info(context.comfy_client)


@router.post("/api/inspect/download", response_model=S.InspectDownload, dependencies=[may.member])
def download(body: DownloadIn):
    if not users.may_download():
        raise HTTPException(403, "You are not allowed to download models.")
    try:
        return jobs.download(body.checker, body.model)
    except GenError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/api/inspect", response_model=S.InspectResult, dependencies=[may.adds])
def submit(body: InspectIn):
    c = db.connect()
    try:
        request = body.model_dump(exclude={"image_ids", "front"})
        jobs.save_last(request)  # the window starts from this run next time, whatever happens to its jobs
        question = jobs.asks(c, body.image_ids, request)
        if question:
            return {"sent": 0, "adding": 0, "skipped": 0, "failed": 0, "reasons": [], "prompt_ids": [], "ask": question}
        return {**orders.ask(c, "inspect", body.image_ids, request, body.front), "ask": None}
    except GenError as e:
        raise HTTPException(400, str(e)) from None
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e)) from None
