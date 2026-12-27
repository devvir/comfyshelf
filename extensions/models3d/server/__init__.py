"""3D models in the gallery: GLB files, as ComfyUI's own 3D nodes save them. The gallery keeps them beside pictures
and videos, with a picture of each for its card, and what the model is made of for the side panel."""
import contextlib
from pathlib import Path

from app.extension import APIRouter, BaseModel, HTTPException, Kind, library, may

from . import glb

router = APIRouter(dependencies=[may.anyone])


def info(path: Path):
    return glb.carried(path), glb.SIDE, glb.SIDE


@contextlib.contextmanager
def picture(path: Path, at: float):
    try:
        im = glb.drawn(path)
    except (KeyError, IndexError, TypeError, ValueError, MemoryError) as e:  # a file that says one thing and holds another
        raise OSError(f"{path.name} cannot be drawn: {e}") from None
    try:
        yield im
    finally:
        im.close()


KINDS = [Kind("3d", "3D models", "3D model", (".glb",), out=frozenset({"SaveGLB"}), info=info, picture=picture, letter="m")]


class OFFERS:  # what another extension may ask of this one (app.extension.others.get("models3d"))
    """A 3D model's file, read: drawn(path, turn, tilt) is a picture of it from a side, in degrees; facts(path) is what
    it is made of. Both raise OSError for a file that cannot be read."""
    drawn = staticmethod(glb.drawn)
    facts = staticmethod(glb.facts)


class Facts(BaseModel):
    points: int
    triangles: int
    textures: int | None  # the side of its largest texture, in pixels
    colours: bool         # its points carry colours of their own


@router.get("/models/{id}", response_model=Facts)
def facts(id: int):
    """What a 3D model of the gallery is made of."""
    row = library.file(id)
    path = Path(row["path"])
    if path.suffix.lower() != ".glb" or not path.is_file():
        raise HTTPException(404, "That file is not a 3D model of the gallery.")
    try:
        return glb.facts(path)
    except OSError as e:
        raise HTTPException(422, str(e)) from None
