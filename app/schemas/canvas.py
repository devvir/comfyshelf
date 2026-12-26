"""The API's answers: the canvas."""
from __future__ import annotations

from ._base import Json, Out
from .tasks import Progress


class CanvasWidget(Out):
    """A widget ComfyUI's page makes for a node, in the order workflow files keep their values."""
    name: str
    input: str | None
    prompt: bool
    control_of: str | None = None
    default: str | None = None
    page: str | None = None  # made by the page's own code (its kind: load3D, webcam...), not from the definition
    own: bool = False        # a field only the node's own pack can draw (its type is known to nobody else)


class CanvasNodes(Out):
    nodes: dict[str, Json]  # each node's definition, as ComfyUI gives it (GET /object_info)
    widgets: dict[str, list[CanvasWidget]]


class CanvasStarted(Out):
    prompt_id: str
    unused: list[str] = []   # nodes wired to no output: left out of the job (their titles)


class CanvasError(Out):
    node: str
    type: str | None
    message: str | None


class CanvasUploaded(Out):
    name: str


class CanvasRun(Out):
    done: list[str]
    node: str | None
    outputs: dict[str, Json]
    error: CanvasError | None
    finished: bool
    progress: Progress | None
    cancelled: bool = False  # taken out of the queue before it ran
