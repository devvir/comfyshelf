"""A video cut to the part between a start and an end. The new video takes the original's place, and the original is kept
as its artifact, so Restore brings it back."""
from pathlib import Path

from app.extension import APIRouter, BaseModel, HTTPException, library, may, media

router = APIRouter(dependencies=[may.anyone, may.adds])


class Part(BaseModel):
    start: float  # seconds, the first frame kept
    end: float    # seconds, the last frame kept
    keep_original: bool = False  # the original stays in the gallery too


class Trimmed(BaseModel):
    id: int


@router.post("/videos/{id}", response_model=Trimmed)
def trim(id: int, body: Part):
    video = library.file(id)
    if not media.is_video(video["path"]) or not Path(video["path"]).is_file():
        raise HTTPException(422, "Only a video in the gallery can be trimmed.")
    if body.end <= body.start:
        raise HTTPException(422, "The end must come after the start.")
    new = library.beside(video["path"], "trimmed").with_suffix(".mp4")
    media.trim(Path(video["path"]), new, body.start, body.end)
    return {"id": library.take_place(id, new, "Before trimming", keep=body.keep_original)}
