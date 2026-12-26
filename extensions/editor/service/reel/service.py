"""The editor: the one object a host talks to. It is built with its ports (`Editor(...)`) and does everything through
them: it never opens a file, starts a process or reads a setting itself.

Results are plain data (dicts and lists) so any transport can carry them; `reel.api` carries them over HTTP.
"""
import hashlib
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable, Literal

from .domain import codec, effects, preview, transitions
from .domain.edits import EDITS
from .domain.errors import EditError
from .domain.history import Document
from .domain.media import PLAIN, SourceFacts, colour_of
from .domain.model import Project, Track
from .domain.time import rate_of
from .ports import (Cache, Cancelled, Events, Ids, MediaStore, Prober, Projects, Renderer, ShotDetector, Sounds, Stills,
                    Target,
                    Workers)


class NotFound(KeyError):
    """No project, job or media with that id."""


class Conflict(Exception):
    """The project changed since the caller last saw it. `current` is the project as it is now."""

    def __init__(self, current: dict):
        super().__init__("The project was changed elsewhere. It has been reloaded.")
        self.current = current


@dataclass
class Job:
    id: str
    kind: Literal["export", "shots", "prepare"]
    project: str
    label: str
    space: str = ""
    state: Literal["waiting", "running", "done", "failed", "cancelled"] = "waiting"
    progress: float = 0.0
    result: Any = None
    error: str | None = None
    created: float = field(default_factory=time.time)
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)

    @property
    def cancelled(self) -> bool:
        return self._stop.is_set()

    def view(self) -> dict:
        return {k: getattr(self, k) for k in ("id", "kind", "project", "label", "state", "progress", "result", "error", "created")}


class _Never:
    cancelled = False


class Editor:
    """Projects belong to spaces (a name the host gives each of its users, or ""): every call names the space it is
    made for, and a project, job or event of another space is not there for it."""

    def __init__(self, *, projects: Projects, media: MediaStore, prober: Prober, renderer: Renderer, stills: Stills,
                 shots: ShotDetector, sounds: Sounds, cache: Cache, ids: Ids, events: Events, workers: Workers,
                 clock: Callable[[], float] = time.time):
        self.projects, self.media, self.prober, self.renderer = projects, media, prober, renderer
        self.stills, self.shot_detector, self.cache, self.ids = stills, shots, cache, ids
        self.kept_sounds = sounds
        self.events, self.workers, self.clock = events, workers, clock
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._facts: dict[str, SourceFacts] = {}
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._sections: OrderedDict[str, tuple[Project, int, int, int]] = OrderedDict()  # preview key -> what it shows, how wide
        self._rendering: dict[str, threading.Event] = {}
        self._preparing: dict[str, Job] = {}            # preparation key -> the job doing it
        self._prepared: dict[str, threading.Lock] = {}  # preparation key -> held while it is done
        self._prep_guard = threading.Lock()              # over the two above

    # --- what this editor can do -------------------------------------------------------------------------------------

    def capabilities(self) -> dict:
        """The edits, effect kinds (with their settings) and transitions this editor offers, for building a UI."""
        fx = [codec.encode(k) for name, k in sorted(effects.KINDS.items()) if name in self.renderer.effects]
        for f in fx:
            f.pop("split", None)
            f.pop("join", None)
        return {
            "edits": sorted(EDITS),
            "effects": fx,
            "transitions": [codec.encode(k) for name, k in sorted(transitions.KINDS.items()) if name in self.renderer.transitions],
            "preview": {"section_seconds": preview.SECTION_SECONDS},
        }

    # --- projects ----------------------------------------------------------------------------------------------------

    def create(self, name: str, *, width: int | None = None, height: int | None = None, rate: str | None = None,
               sources: list[str] = (), space: str = "") -> dict:
        """A new project. Its format comes from the first source when not given; the sources are placed one after the
        other on its first video track (a merge), sound alone on an audio track."""
        facts = [self.facts(m) for m in sources]
        first = next((f for f in facts if f.has_video and f.width), None)
        w = width or (first.width if first else 1920)
        h = height or (first.height if first else 1080)
        r = rate_of(rate) if rate else (first.rate if first and first.rate else Fraction(30))
        project = Project(id=self.ids.new("project"), name=name.strip() or "Untitled", width=w - w % 2, height=h - h % 2, rate=r,
                          tracks=(Track(self.ids.new("track"), "video"), Track(self.ids.new("track"), "audio")))
        doc = Document(project.checked())
        if sources:
            v, a = project.tracks[0].id, project.tracks[1].id
            edits = [codec.edit_from_data({"edit": "insert", "track": v if f.has_video else a, "media": m, "facts": codec.encode(f)})
                     for m, f in zip(sources, facts)]
            doc = Document(doc.apply(edits, self.ids).project)  # the starting point is not a step to undo
        self.projects.save(doc, space)
        return self._view(doc)

    def get(self, project_id: str, *, space: str = "") -> dict:
        d = self._load(project_id, space)
        self._prepare(d.project, space)
        return self._view(d)

    def all(self, *, space: str = "") -> list[dict]:
        return [{"id": d.project.id, "name": d.project.name, "duration": d.project.duration, "rate": codec.encode(d.project.rate),
                 "revision": d.revision} for d in self.projects.all(space)]

    def delete(self, project_id: str, *, space: str = "") -> None:
        self._load(project_id, space)
        self.projects.delete(project_id)
        self.events.publish("project", {"id": project_id, "deleted": True, "space": space})

    def edit(self, project_id: str, edits: list[dict], *, revision: int | None = None, label: str | None = None, space: str = "") -> dict:
        """Applies edits (in their plain form) as one step. With `revision`, refuses if the project changed since then.
        A source's facts are looked up when an edit names media without them."""
        self._load(project_id, space)
        parsed = [codec.edit_from_data(self._with_facts(e)) for e in edits]
        return self._change(project_id, space, revision, lambda d: d.apply(parsed, self.ids, label))

    def undo(self, project_id: str, *, revision: int | None = None, space: str = "") -> dict:
        return self._change(project_id, space, revision, Document.undo)

    def redo(self, project_id: str, *, revision: int | None = None, space: str = "") -> dict:
        return self._change(project_id, space, revision, Document.redo)

    def facts(self, media: str) -> SourceFacts:
        """What a piece of media is (probed once, then remembered)."""
        if colour_of(media):
            return PLAIN
        if media not in self._facts:
            try:
                location = self.media.locate(media)
            except KeyError:
                raise NotFound(media) from None
            try:
                self._facts[media] = self.prober.probe(location)
            except ValueError as e:
                raise EditError(f"This file cannot be edited: {e}") from None
        return self._facts[media]

    # --- sounds: music and recordings the editor keeps itself --------------------------------------------------------

    def sounds(self, *, space: str = "") -> list[dict]:
        return [self._sound(m) for m in self.kept_sounds.all(space)]

    def add_sound(self, name: str, location: str, *, space: str = "") -> dict:
        """Keeps a file that was brought, when there is sound in it."""
        try:
            facts = self.prober.probe(location)
        except ValueError:
            raise EditError("This file is not a sound that can be played.") from None
        if not facts.has_audio:
            raise EditError("There is no sound in this file.")
        return self._sound(self.kept_sounds.add(space, name, location))

    def remove_sound(self, media: str, *, space: str = "") -> None:
        """Forgets a sound that no project plays, or could play again by undoing."""
        used = [d.project.name for d in self.projects.all(space)
                if any(c.media == media for p in (d.project, *(x.project for x in (*d.past, *d.future))) for t in p.tracks for c in t.clips)]
        if used:
            raise EditError(f"This sound is used in {used[0]}." if len(used) == 1 else f"This sound is used in {len(used)} projects.")
        try:
            self.kept_sounds.remove(space, media)
        except KeyError:
            raise NotFound(media) from None
        self._facts.pop(media, None)

    def _sound(self, media: str) -> dict:
        return {"media": media, "name": media.rsplit("/", 1)[-1], "facts": codec.encode(self.facts(media))}

    def sound(self, media: str, *, space: str = "") -> str:
        """Where a sound is, to listen to it."""
        if media not in self.kept_sounds.all(space):
            raise NotFound(media)
        return self._locate(media)

    # --- looking at sources ------------------------------------------------------------------------------------------

    def still(self, media: str, at: Fraction, width: int) -> str:
        """A picture of a source at a moment, for the timeline; kept once made."""
        if colour_of(media):
            raise NotFound(media)  # (nothing of it to see but its colour)
        k = f"still:{media}:{at}:{width}"
        hit = self.cache.get(k)
        if hit:
            return hit
        out = self.cache.scratch(".jpg")
        self.stills.still(self._locate(media), at, width, out)
        return self.cache.put(k, out)

    def peaks(self, media: str, per_second: int = 20) -> list[float]:
        return self.stills.peaks(self._locate(media), per_second)

    # --- preview -----------------------------------------------------------------------------------------------------

    def playlist(self, project_id: str, width: int = 640, *, space: str = "") -> str:
        """The project's preview as an HLS playlist of sections. A section is named by its key, so one an edit did
        not touch is not rendered again, and players can keep it."""
        p = self._load(project_id, space).project
        lines = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-MEDIA-SEQUENCE:0",
                 f"#EXT-X-TARGETDURATION:{preview.SECTION_SECONDS + 1}"]
        for s, e in preview.sections(p):
            k = self._remember(p, s, e, width)
            lines += [f"#EXTINF:{float(Fraction(e - s) / p.rate):.6f},", f"sections/{k}.ts"]
        lines.append("#EXT-X-ENDLIST")
        return "\n".join(lines) + "\n"

    def section(self, key: str) -> str:
        """Where the rendered section with a key is, rendering it first if needed. Two requests for the same section
        wait for one render."""
        hit = self.cache.get(key)
        if hit:
            return hit
        with self._guard:
            known = self._sections.get(key)
            if known is None:
                raise NotFound(key)
            pending = self._rendering.get(key)
            mine = pending is None
            if mine:
                pending = self._rendering[key] = threading.Event()
        if not mine:
            pending.wait()
            hit = self.cache.get(key)
            if hit:
                return hit
            raise RuntimeError("The preview could not be made.")
        try:
            project, start, end, width = known
            out = self.cache.scratch(".ts")
            target = Target(out, "preview", start, end, width=width, container="ts", offset=Fraction(start) / project.rate)
            self._wait_for(lambda: self.renderer.render(project, self._locate, target, lambda _: None, _Never()), "preview")
            return self.cache.put(key, out)
        finally:
            with self._guard:
                self._rendering.pop(key, None)
            pending.set()

    def frame(self, project_id: str, at: int, width: int = 640, *, space: str = "") -> str:
        """One frame of the project, for scrubbing; kept by what it shows."""
        p = self._load(project_id, space).project
        if not 0 <= at < max(p.duration, 1):
            raise EditError("That frame is outside the timeline.")
        k = "frame:" + preview.key(p, at, at + 1, f"{width}:{self._look(p)}")
        hit = self.cache.get(k)
        if hit:
            return hit
        out = self.cache.scratch(".jpg")
        self.renderer.frame(p, self._locate, at, width, out)
        return self.cache.put(k, out)

    def save_frame(self, project_id: str, at: int, folder: str = "", *, space: str = "") -> dict:
        """One frame of the project at its full size, as a PNG handed to the host (into `folder`, if named), as a
        picture to keep or to start something new from. Returns the new media id."""
        p = self._load(project_id, space).project
        if not 0 <= at < p.duration:
            raise EditError("That frame is outside the timeline.")
        out = self.media.scratch(".png")
        self._ready(p, lambda _: None, _Never())  # a picture to keep shows the project as it should look
        self._wait_for(lambda: self.renderer.frame(p, self._locate, at, p.width, out), "preview")
        seconds = at / p.rate
        name = f"{p.name} {int(seconds // 60)}m{float(seconds % 60):05.2f}s.png"
        return {"media": self.media.deliver(out, name, folder)}

    # --- long work ---------------------------------------------------------------------------------------------------

    def export(self, project_id: str, name: str | None = None, folder: str = "", *, space: str = "") -> dict:
        """Renders the whole project and hands the file to the host (into `folder`, if named). Returns the job; its
        result is the new media id."""
        p = self._load(project_id, space).project
        if p.duration == 0:
            raise EditError("The timeline is empty.")
        job = self._job("export", p.id, f"Export {p.name}", space)

        def work():
            share = 1 / (1 + len(self._pending(p)))  # each preparation still to do counts as much as the render
            self._ready(p, lambda f: self._progress(job, f * (1 - share)), job)
            out = self.media.scratch(".mp4")
            self.renderer.render(p, self._locate, Target(out), lambda f: self._progress(job, 1 - share + f * share), job)
            return self.media.deliver(out, f"{name or p.name}.mp4", folder)
        self._start(job, "render", work)
        return job.view()

    def find_shots(self, project_id: str, clip_id: str, sensitivity: float = 0.5, *, space: str = "") -> dict:
        """Finds where shots change inside a clip. The job's result is the timeline frames to split it at (as a
        `split_many` edit would take them); nothing is changed until that edit is applied."""
        p = self._load(project_id, space).project
        _, c = p.find(clip_id)
        if not c.facts.has_video or c.facts.duration is None:
            raise EditError("Shots can only be found in a video clip.")
        job = self._job("shots", p.id, "Find shots", space)

        def work():
            found = self.shot_detector.shots(self._locate(c.media), c.source_in, c.source_out(p.rate), sensitivity,
                                             lambda f: self._progress(job, f), job)
            step = p.rate / c.speed
            at = [c.start + round(((c.source_out(p.rate) - t) if c.reversed else (t - c.source_in)) * step) for t in found]
            return sorted({f for f in at if c.start < f < c.end})
        self._start(job, "analyse", work)
        return job.view()

    def jobs(self, *, space: str = "") -> list[dict]:
        return [j.view() for j in reversed(self._jobs.values()) if j.space == space]

    def job(self, job_id: str, *, space: str = "") -> dict:
        return self._job_of(job_id, space).view()

    def cancel(self, job_id: str, *, space: str = "") -> dict:
        j = self._job_of(job_id, space)
        j._stop.set()
        if j.state == "waiting":
            j.state = "cancelled"
            self._announce(j)
        return j.view()

    # --- inside ------------------------------------------------------------------------------------------------------

    def _load(self, project_id: str, space: str) -> Document:
        d = self.projects.load(project_id) if self.projects.space_of(project_id) == space else None
        if d is None:
            raise NotFound(project_id)
        return d

    def _job_of(self, job_id: str, space: str) -> Job:
        j = self._jobs.get(job_id)
        if not j or j.space != space:
            raise NotFound(job_id)
        return j

    def _lock(self, project_id: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(project_id, threading.Lock())

    def _change(self, project_id: str, space: str, revision: int | None, how: Callable[[Document], Document]) -> dict:
        with self._lock(project_id):
            d = self._load(project_id, space)
            if revision is not None and revision != d.revision:
                raise Conflict(self._view(d))
            d = how(d)
            self.projects.save(d)
        view = self._view(d)
        self.events.publish("project", {"id": project_id, "revision": d.revision, "look": view["look"], "space": space})
        self._prepare(d.project, space)
        return view

    def _view(self, d: Document) -> dict:
        return {"project": codec.project_to_data(d.project), "revision": d.revision, "duration": d.project.duration,
                "undo": d.can_undo, "redo": d.can_redo, "look": self._look(d.project)}

    # --- preparations: slow work a render needs first (measuring a shaky clip) ---------------------------------------

    def _pending(self, p: Project) -> list:
        try:
            return self.renderer.preparations(p, self._locate)
        except NotFound:
            return []

    def _look(self, p: Project) -> str:
        """Changes when what the project draws changes without an edit: when a preparation it needs is done. Part of
        every preview key, so previews made before are not shown after."""
        keys = sorted(x.key for x in self._pending(p))
        return hashlib.sha1("|".join(keys).encode()).hexdigest()[:12] if keys else ""

    def _prepare(self, p: Project, space: str) -> None:
        """Starts, as jobs, the preparations the project still needs, each once whoever needs it."""
        for prep in self._pending(p):
            with self._prep_guard:  # not self._guard: making a job takes that one
                running = self._preparing.get(prep.key)
                if running and running.state in ("waiting", "running"):
                    continue
                job = self._preparing[prep.key] = self._job("prepare", p.id, prep.label, space)

            def work(prep=prep, job=job):
                self._prepare_one(p, prep, lambda f: self._progress(job, f), job)
                d = self.projects.load(p.id)
                if d is not None:  # what it draws changed: its previews are made again
                    self.events.publish("project", {"id": p.id, "revision": d.revision, "look": self._look(d.project), "space": space})
            self._start(job, "analyse", work)

    def _prepare_one(self, p: Project, prep, progress, cancel) -> None:
        with self._prep_guard:
            lock = self._prepared.setdefault(prep.key, threading.Lock())
        with lock:  # done by one caller; the others wait, then find it done
            if any(x.key == prep.key for x in self._pending(p)):
                prep.run(progress, cancel)
        progress(1.0)

    def _ready(self, p: Project, progress, cancel) -> None:
        """Does now whatever the project still needs before it renders as it should."""
        pending = self._pending(p)
        for i, prep in enumerate(pending):
            self._prepare_one(p, prep, lambda f, i=i: progress((i + f) / len(pending)), cancel)

    def _with_facts(self, data: dict) -> dict:
        if isinstance(data, dict) and isinstance(data.get("media"), str) and "facts" not in data and data.get("edit") in ("insert", "overwrite", "replace"):
            return {**data, "facts": codec.encode(self.facts(data["media"]))}
        return data

    def _locate(self, media: str) -> str:
        if colour_of(media):
            return media
        try:
            return self.media.locate(media)
        except KeyError:
            raise NotFound(media) from None

    def _remember(self, p: Project, start: int, end: int, width: int) -> str:
        k = preview.key(p, start, end, f"{width}:{start}:{self._look(p)}")
        with self._guard:
            self._sections[k] = (p, start, end, width)
            self._sections.move_to_end(k)
            while len(self._sections) > 20000:
                self._sections.popitem(last=False)
        return k

    def _wait_for(self, work: Callable[[], None], kind) -> None:
        done, failure = threading.Event(), []

        def run():
            try:
                work()
            except BaseException as e:  # carried back to the waiting caller
                failure.append(e)
            finally:
                done.set()
        self.workers.run(kind, run)
        done.wait()
        if failure:
            raise failure[0]

    def _job(self, kind, project_id: str, label: str, space: str) -> Job:
        job = Job(id=self.ids.new("job"), kind=kind, project=project_id, label=label, space=space, created=self.clock())
        with self._guard:
            self._jobs[job.id] = job
            while len(self._jobs) > 200:
                old = next(iter(self._jobs.values()))
                if old.state in ("waiting", "running"):
                    break
                self._jobs.popitem(last=False)
        self._announce(job)
        return job

    def _start(self, job: Job, kind, work: Callable[[], Any]) -> None:
        def run():
            if job.cancelled:
                return
            job.state = "running"
            self._announce(job)
            try:
                job.result = work()
                job.state, job.progress = "done", 1.0
            except Cancelled:
                job.state = "cancelled"
            except EditError as e:
                job.state, job.error = "failed", str(e)
            except Exception as e:  # a render or analysis that failed: its message is for the person
                job.state, job.error = "failed", str(e) or e.__class__.__name__
            self._announce(job)
        self.workers.run(kind, run)

    def _progress(self, job: Job, fraction: float) -> None:
        if job.cancelled:
            raise Cancelled()
        if fraction - job.progress >= 0.01 or fraction >= 1:
            job.progress = max(0.0, min(1.0, fraction))
            self._announce(job)

    def _announce(self, job: Job) -> None:
        self.events.publish("job", {**job.view(), "space": job.space})

