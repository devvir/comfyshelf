"""Files of one's own added to the gallery (routes/adding.py)."""
from __future__ import annotations

from ._base import Out


class Added(Out):
    sha256: str      # its content's hash: its image is found by it once the file is read


class AddedImage(Out):
    id: int | None   # the image it became; null while the file is not read yet
