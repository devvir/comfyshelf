"""The API's answers: other ComfyShelf servers on this network (app/importing/nearby.py)."""
from __future__ import annotations

from ._base import Out


class NearbyShelf(Out):
    address: str           # its page: http://192.168.0.39:8865
    name: str              # its machine's name on the network, when it has one ("" otherwise)
