"""Similar images: the measures of likeness there are (app/looks), and how much of the space each can compare. The
images themselves are the gallery's, narrowed (attributes/modules/core_similar.py)."""
from __future__ import annotations

from fastapi import APIRouter

from .. import db, looks, may, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/similar/measures", response_model=list[S.Measure])
def measures():
    c = db.connect()
    cover = looks.coverage(c, users.profile_id())
    return [{"id": m.id, "label": m.label, "about": m.about, "cut": looks.cut(m.id), "ready": cover[m.id][0], "of": cover[m.id][1]} for m in looks.all()]
