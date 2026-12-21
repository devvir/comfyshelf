"""Other ComfyShelf servers on this network, for the import (app/importing/nearby.py). Root's alone."""
from __future__ import annotations

from fastapi import APIRouter

from .. import may
from .. import schemas as S
from ..importing import nearby

router = APIRouter(dependencies=[may.root])


@router.get("/api/import/nearby", response_model=list[S.NearbyShelf])
def find():
    return nearby.find()
