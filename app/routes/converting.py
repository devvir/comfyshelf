"""Convert to video: the templates that make a video from one picture (app/converting.py). Each user's menu of them
is a setting (convert.menu.entries); New task opens with one."""
from __future__ import annotations

from fastapi import APIRouter

from .. import converting, may
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/convert/candidates", response_model=list[S.VideoCandidate])
def candidates():
    """Every template, ours and yours, that takes one picture and makes a video: what a menu entry can be."""
    return converting.candidates()
