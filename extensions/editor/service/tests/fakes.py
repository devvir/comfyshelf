"""In-memory stand-ins for every port, so the editor's use cases are tested with no files, processes or engine."""
import threading
from fractions import Fraction

from conftest import Counter

from reel.domain.history import Document
from reel.ports import Cancelled, Preparation, Target


class Media:
    def __init__(self, known):
        self.known, self.files, self.delivered = dict(known), {}, []

    def locate(self, media):
        if media not in self.known:
            raise KeyError(media)
        return f"loc:{media}"

    def scratch(self, suffix):
        return f"scratch{len(self.files)}{suffix}"

    def deliver(self, location, name, folder=""):
        self.delivered.append((location, name, folder))
        return f"media:{folder + '/' if folder else ''}{name}"


class Sounds:
    def __init__(self):
        self.kept = {}

    def all(self, space):
        return sorted(self.kept.get(space, []))

    def add(self, space, name, location):
        self.kept.setdefault(space, set()).add(f"sounds:{space}/{name}")
        return f"sounds:{space}/{name}"

    def remove(self, space, media):
        self.kept.get(space, set()).remove(media)


class Prober:
    def __init__(self, known):
        self.known, self.calls = known, 0

    def probe(self, location):
        self.calls += 1
        return self.known[location.removeprefix("loc:")]


class Renderer:
    effects = frozenset({"color", "fade", "volume"})
    transitions = frozenset({"dissolve"})

    def __init__(self):
        self.renders: list[tuple[Target, int]] = []
        self.fail = None
        self.slow: set[str] = set()      # media whose clips need preparing before they render as they should
        self.prepared: list[str] = []    # what was prepared, in order

    def preparations(self, project, locate):
        media = {c.media for t in project.tracks for c in t.clips} & self.slow
        return [Preparation(f"measure:{m}", "Measure camera shake", lambda progress, cancel, m=m: self._prepare(m, progress))
                for m in sorted(media) if f"measure:{m}" not in self.prepared]

    def _prepare(self, media, progress):
        progress(0.5)
        self.prepared.append(f"measure:{media}")

    def render(self, project, locate, target, progress, cancel):
        for c in (c for t in project.tracks for c in t.clips):
            locate(c.media)
        for f in (0.25, 0.5, 1.0):
            if cancel.cancelled:
                raise Cancelled()
            progress(f)
        if self.fail:
            raise RuntimeError(self.fail)
        self.renders.append((target, project.duration))

    def frame(self, project, locate, at, width, out):
        self.renders.append((Target(out, start=at, end=at + 1, width=width), project.duration))


class Stills:
    def still(self, location, at, width, out):
        pass

    def peaks(self, location, per_second):
        return [0.5] * per_second


class Shots:
    def __init__(self, found):
        self.found = found

    def shots(self, location, start, end, sensitivity, progress, cancel):
        progress(1.0)
        return [t for t in self.found if start < t < end]


class Projects:
    def __init__(self):
        self.docs: dict[str, Document] = {}
        self.spaces: dict[str, str] = {}

    def load(self, project_id):
        return self.docs.get(project_id)

    def space_of(self, project_id):
        return self.spaces.get(project_id)

    def save(self, doc, space=None):
        self.spaces.setdefault(doc.project.id, space or "")
        self.docs[doc.project.id] = doc

    def delete(self, project_id):
        self.docs.pop(project_id, None)
        self.spaces.pop(project_id, None)

    def all(self, space):
        return [d for k, d in self.docs.items() if self.spaces[k] == space]


class Cache:
    def __init__(self):
        self.kept, self.n = {}, 0

    def get(self, key):
        return self.kept.get(key)

    def put(self, key, location):
        self.kept[key] = location
        return location

    def scratch(self, suffix):
        self.n += 1
        return f"cache{self.n}{suffix}"


class Events:
    def __init__(self):
        self.sent = []

    def publish(self, topic, data):
        self.sent.append((topic, dict(data)))


class Inline:
    """Runs work at once, on the caller's thread."""

    def __init__(self):
        self.kinds = []

    def run(self, kind, work):
        self.kinds.append(kind)
        work()


class Held:
    """Keeps work until released, as a busy host would."""

    def __init__(self):
        self.waiting = []

    def run(self, kind, work):
        self.waiting.append(work)

    def release(self):
        while self.waiting:
            threading.Thread(target=self.waiting.pop(0)).start()


def editor(known=None, workers=None, shots=()):
    from reel.service import Editor
    known = known or {}
    parts = dict(projects=Projects(), media=Media(known), prober=Prober(known), renderer=Renderer(), stills=Stills(),
                 shots=Shots([Fraction(s) for s in shots]), sounds=Sounds(), cache=Cache(), ids=Counter(), events=Events(), workers=workers or Inline())
    return Editor(**parts), parts
