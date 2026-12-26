"""Several videos of the gallery one after another as a new video beside the first. The videos joined stay as they are."""
from app.extension import APIRouter, BaseModel, HTTPException, library, may

router = APIRouter(dependencies=[may.anyone, may.adds])


class Part(BaseModel):
    id: int                     # a video of the gallery
    start: float | None = None  # seconds, the first frame used (none: its first)
    end: float | None = None    # seconds, the last frame used (none: its last)


class Videos(BaseModel):
    parts: list[Part]   # in the order they follow each other
    fit: str = "crop"   # a video of another size than the first: crop (filled and cut) or bars (whole, with black bars)


class Merged(BaseModel):
    id: int


@router.post("/videos", response_model=Merged)
def merge(body: Videos):
    try:
        return {"id": library.join([(p.id, p.start, p.end) for p in body.parts], body.fit)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
