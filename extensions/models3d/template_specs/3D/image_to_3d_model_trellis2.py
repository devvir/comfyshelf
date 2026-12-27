"""The same with TRELLIS.2 itself: it does not read how the picture was taken, and makes up more of what the picture
does not show."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("template_specs_models3d_image_to_3d_model", Path(__file__).with_name("image_to_3d_model.py"))
_one = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_one)

MODELS = _one.MODELS
SPEC = {
    "title": "Image to 3D model (TRELLIS.2)",
    "purpose": "Make a 3D model of what a picture shows, with TRELLIS.2.",
    "description": "Give it a picture of one object, a character or a piece of furniture. TRELLIS.2 makes a 3D model of it, "
                   "with its colours as textures, and makes up the sides the picture does not show. The model is saved as a "
                   "GLB file, which the gallery shows and games and 3D programs open. A model takes a few minutes.",
    "tags": ["3D", "Image to 3D", "TRELLIS.2"],
    "vram": 24,
    "tips": {**_one.TIPS, "TRELLIS.2 model": "The model that makes the 3D model."},
}


def build(b):
    _one.model(b, trellis=True)
