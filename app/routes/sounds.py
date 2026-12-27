"""Sound files given to a task (app/sounds.py): the request's body is the file."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .. import context, may, sounds, users
from .. import schemas as S

router = APIRouter(dependencies=[may.member])


@router.post("/api/sounds", response_model=S.SoundKept, dependencies=[may.adds])
async def keep(request: Request, name: str):
    """A sound file kept for the tasks of the space the user is in. ComfyShelf's own work: no engine is asked."""
    data = await request.body()
    label = name.replace("\\", "/").split("/")[-1].strip()
    try:
        return {"id": sounds.keep(context.settings, users.profile_id(), label, data), "label": label}
    except sounds.NotKept as e:
        raise HTTPException(400, str(e)) from None
