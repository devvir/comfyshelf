"""What the editor needs from the world around it, in its own terms. The host supplies these when it builds the editor
(`reel.service.Editor`); the editor never reaches for anything else.

Locations are opaque strings that the host's adapters agree on (a file path, in the adapters shipped here). The
domain never sees them: it only knows media ids.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Literal, Protocol

from .domain.history import Document
from .domain.media import SourceFacts
from .domain.model import Project

Progress = Callable[[float], None]    # 0..1 as the work goes


class Cancelled(Exception):
    """Work stopped because it was cancelled."""


class Cancel(Protocol):
    @property
    def cancelled(self) -> bool: ...


class MediaStore(Protocol):
    """The host's media: where a media id can be read, and where a finished render is handed over."""

    def locate(self, media: str) -> str:
        """Where the renderer and prober can read a media id. Raises KeyError if there is no such media."""
        ...

    def scratch(self, suffix: str) -> str:
        """A fresh place to write a file that is not delivered yet (a render in progress)."""
        ...

    def deliver(self, location: str, name: str, folder: str = "") -> str:
        """Hands a finished file over to the host under a name it may adjust, in a folder of its own if one is named
        (as the host names it); returns its media id there."""
        ...


class Sounds(Protocol):
    """Sound the editor keeps itself: music and recordings a person brings, for a host whose library holds none. Each space
    has its own, and each is media like any other (MediaStore.locate finds it)."""

    def all(self, space: str) -> list[str]:
        """The media ids of a space's sounds, by name."""
        ...

    def add(self, space: str, name: str, location: str) -> str:
        """Keeps a file (moved from its location) under a name it may adjust. Returns its media id."""
        ...

    def remove(self, space: str, media: str) -> None:
        """Raises KeyError if the space has no such sound."""
        ...


class Prober(Protocol):
    def probe(self, location: str) -> SourceFacts:
        """What a piece of media is. Raises ValueError if it cannot be read as video, sound or a picture."""
        ...


class Stills(Protocol):
    """Pictures and sound shapes of sources, for drawing clips on the timeline."""

    def still(self, location: str, at: Fraction, width: int, out: str) -> None:
        """Writes a JPEG of the source at a moment (seconds), scaled to a width."""
        ...

    def peaks(self, location: str, per_second: int) -> list[float]:
        """The loudness of the source's sound, 0..1, sampled that many times a second."""
        ...


@dataclass(frozen=True)
class Target:
    """What to render: the whole project or a part of it, into a file at a location."""
    location: str
    quality: Literal["preview", "final"] = "final"
    start: int = 0                 # the first frame
    end: int | None = None         # the frame after the last; the project's end by default
    width: int | None = None       # a smaller picture than the project's, for previews
    container: Literal["mp4", "ts"] = "mp4"
    offset: Fraction = Fraction(0)  # where this part's timestamps start, in seconds (preview segments play as one)


@dataclass(frozen=True)
class Preparation:
    """Slow work a renderer needs done once before it can draw a project as it should, such as measuring the motion of
    a shaky clip. Until it is done, a render draws what depends on it plainly: a clip to steady, unsteady."""
    key: str      # the same work has the same key, for every project that needs it
    label: str    # what is being done, for the person: "Measure camera shake"
    run: Callable[[Progress, "Cancel"], None]


class Renderer(Protocol):
    effects: frozenset[str]        # the effect kinds this renderer can make
    transitions: frozenset[str]

    def preparations(self, project: Project, locate: Callable[[str], str]) -> list[Preparation]:
        """What is still to be done before the project renders as it should; empty when nothing is. Each is kept by
        the renderer once done, so it is listed no more."""
        ...

    def render(self, project: Project, locate: Callable[[str], str], target: Target, progress: Progress, cancel: Cancel) -> None:
        """Renders the project (or a part) to the target's location. Raises Cancelled, or RuntimeError on failure."""
        ...

    def frame(self, project: Project, locate: Callable[[str], str], at: int, width: int, out: str) -> None:
        """Writes one frame of the project as a picture scaled to a width: a PNG if `out` ends in .png, else a JPEG."""
        ...


class ShotDetector(Protocol):
    def shots(self, location: str, start: Fraction, end: Fraction, sensitivity: float, progress: Progress, cancel: Cancel) -> list[Fraction]:
        """The moments (seconds into the source) where one shot cuts to another, between two moments.
        Sensitivity 0..1: higher finds subtler cuts."""
        ...


class Projects(Protocol):
    """Where documents are kept. Each belongs to a space: a name the host gives (a user, a team), opaque here."""

    def load(self, project_id: str) -> Document | None: ...

    def space_of(self, project_id: str) -> str | None:
        """The space a project belongs to; None if there is no such project."""
        ...

    def save(self, doc: Document, space: str | None = None) -> None:
        """Stores a document, replacing the one with its id. A new one goes in `space`; an existing one keeps its own."""
        ...

    def delete(self, project_id: str) -> None: ...

    def all(self, space: str) -> list[Document]:
        """Every document of a space, most recently changed first."""
        ...


class Cache(Protocol):
    """Rendered previews, kept by a key that changes whenever what they show changes."""

    def get(self, key: str) -> str | None:
        """Where the file for a key is, if it is kept."""
        ...

    def put(self, key: str, location: str) -> str:
        """Keeps a file written elsewhere under a key; returns where it is kept now."""
        ...

    def scratch(self, suffix: str) -> str: ...


class Ids(Protocol):
    def new(self, prefix: str) -> str: ...


class Events(Protocol):
    """Tells whoever listens what changed: a project, a job's progress. Must not block."""

    def publish(self, topic: str, data: dict) -> None: ...


class Workers(Protocol):
    """Runs work off the caller's thread. Heavy work (renders, shot detection) goes through here, so the host can
    decide how much runs at once and when."""

    def run(self, kind: Literal["render", "analyse", "preview"], work: Callable[[], None]) -> None:
        """Runs the work, now or later. Previews are waited on by a person: a host should not queue them behind
        exports."""
        ...
