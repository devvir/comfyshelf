"""What choosing a task's workflow is made of: what a task starts from (Source), what the engine and the shelf offer
(Offer), a workflow it can use (Way), and what an origin answers (Offered)."""
from __future__ import annotations

import copy
import functools
import json
from dataclasses import dataclass, field
from pathlib import Path

from .. import comfy, comfymeta, db, encoders, families, loading, media, traits
from .. import made as made_mod
from .. import shelf as shelf_mod
from ..anatomy import Anatomy
from ..shelf import Shelf

OWN = "own"    # the name of the workflow the image or video was made with
FILE = "file:"  # a workflow opened from ComfyUI's workflows folder: "file:<path in it>"
NO_WORKFLOW = "no_workflow"  # a source row's mark: its file carries no workflow (the plain one stands in for its settings)
LISTS = (*dict.fromkeys(cls for cls, _, _ in families.MODEL_LOADERS), shelf_mod.LORA_LIST[0])  # the engine's lists a job is worked out from (Client.known)


class GenError(Exception):
    pass


def is_own(name: str | None) -> bool:
    return name == OWN


def is_video(row) -> bool:
    """What a task starts from is a video."""
    keys = row.keys() if hasattr(row, "keys") else ()
    return bool("path" in keys and row["path"] and media.is_video(Path(row["path"])))


@dataclass(eq=False)
class Way:
    """A workflow a task can use, wherever it comes from: the image's own, a recipe, a template, a file of yours."""
    name: str                     # what New task asks for it by
    label: str | None = None      # what it shows (None: the name)
    graph: dict | None = None     # in ComfyUI's API form
    error: str | None = None      # why it cannot be used, in a word or two beside its name
    problem: str | None = None    # ...and as a sentence, where that is the whole answer
    custom: bool = False          # one of the user's own (saved.py): listed below ours
    parts: dict | None = None     # made in parts the user chooses (converting.parts_of)
    upload: tuple | None = None   # (path, name): the picture put into the engine's input folder when its jobs are queued
    needs: frozenset = frozenset()  # the LoRAs it is built on (file names): without one it makes noise, or needs other settings
    links: dict | None = None     # file name -> where its workflow says to get it. None: it does not say

    @functools.cached_property
    def anatomy(self) -> Anatomy | None:
        return Anatomy(self.graph) if self.graph else None


@dataclass
class Ask:
    """What New task asks: a source, the model and the workflow picked (None: not picked)."""
    c: object
    row: object
    client: comfy.Client
    shelf: Shelf | None
    model: str | None
    name: str | None
    prefer_shelf: bool
    origin: str | None            # the workflow the window first opened with: it keeps to that kind
    offer: "Offer"
    listing: bool = False         # the window asks: the user's own workflows are listed too. What is checked or queued names its own


@dataclass
class Offered:
    """An origin's answer: the workflows that suit the model, and the one to use."""
    model: str | None
    family: str | None
    ways: list[Way]
    pick: Way | None
    problem: str | None = None    # why there is none
    warning: str | None = None
    name: str | None = None       # what was asked for, where no workflow answers it


@dataclass
class Choice:
    """A task's model and workflow, ready to be changed and queued."""
    model: str | None
    family: str | None
    name: str
    graph: dict | None
    anatomy: Anatomy | None
    loader: str | None = None     # the node that loads the model
    workflows: list[dict] = field(default_factory=list)  # the others it could use: {name, error, label}
    own: bool = False             # the workflow the source was made with
    missing: list[dict] = field(default_factory=list)    # the files it names that ComfyUI lacks
    problem: str | None = None
    warning: str | None = None
    parts: dict | None = None
    upload: tuple | None = None
    needs: frozenset = frozenset()  # the LoRAs the workflow is built on (file names, without folder)


def loras_in(graph: dict) -> frozenset:
    """The LoRAs a workflow names, without their folders."""
    return frozenset(base_name(n["inputs"]["lora_name"]) for n in graph.values()
                     if isinstance(n, dict) and isinstance((n.get("inputs") or {}).get("lora_name"), str))


def base_name(file: str) -> str:
    return file.replace("\\", "/").rsplit("/", 1)[-1]


class Source:
    """An image or job a new task starts from, read once: its workflow, what the workflow is made of, what it says."""

    def __init__(self, row):
        self.row = row
        self.graph = json.loads(row["graph_json"])

    @functools.cached_property
    def generation(self) -> dict | None:
        """An enhanced image's generation alone (None for any other): its workflow (graph) makes it in one go, the
        generation and then each enhancement (made.py), and New task starts a new image from the generation, at the
        size typed in the window. The workflow of the first original before it is that generation (its artifact)."""
        keys = self.row.keys() if hasattr(self.row, "keys") else ()
        job = self.row["job"] if "job" in keys else None
        if not job or not self.row["id"]:
            return None
        for r in db.connect().execute("SELECT graph_json FROM artifacts WHERE job = ? AND kind = 'original' AND graph_json IS NOT NULL ORDER BY ord, id", (job,)):
            try:
                g = json.loads(r[0])
            except ValueError:
                continue
            if made_mod.from_text(g) and g != self.graph:
                return g
        return None

    @functools.cached_property
    def anatomy(self) -> Anatomy:
        return Anatomy(self.graph)

    @functools.cached_property
    def meta(self) -> dict:
        return comfymeta.parse_graph(self.graph)


class Offer:
    """What the engine and the shelf offer, worked out once for a request: the model files and their families, each
    family's workflows, each workflow made ready for a model. A batch asks the same of each of its images.
    client: the engine as the request may ask it. New task's check and queueing use client.known(LISTS), which
    waits only for the model and LoRA lists, and only when the engine never gave them (it just started)."""

    def __init__(self, c, client: comfy.Client | None, shelf: Shelf | None):
        self.c, self.client, self.shelf = c, client, shelf
        self._sources: dict[int, tuple] = {}
        self._flows: dict[str, list[Way]] = {}
        self._ready: dict[tuple, tuple] = {}

    def source(self, row) -> Source:
        k = id(row)
        if k not in self._sources:
            self._sources[k] = (row, Source(row))  # the row is held: its id stays its own while the offer lives
        return self._sources[k][1]

    @functools.cached_property
    def files(self) -> dict:
        return shelf_mod.model_files(self.client)

    @functools.cached_property
    def models(self) -> dict[str, list[str]]:
        return shelf_mod.models(self.c, self.client)

    @functools.cached_property
    def traits(self) -> traits.Book:
        return traits.Book(self.c)

    def family_of(self, model: str | None) -> str:
        """"" when nobody can tell, or it is not a model."""
        family = self.traits.of(model).family
        return "" if family == traits.NOT_A_MODEL else family

    @functools.cached_property
    def options(self) -> dict:
        return self.client.options()

    @functools.cached_property
    def defs(self) -> dict:
        """Every node's definition (a template is read with them)."""
        return self.client.object_info(cache_s=300) if self.client else {}

    def here(self, model: str | None) -> str | None:
        """A model as the engine lists it: one it has under the same name in another folder (moved into its family's
        folder), or the same file in another precision. Any other is left as it is."""
        if not model or not self.files or model in self.files:
            return model
        return families.find(model, list(self.files), pattern="") or model

    def flows(self, family: str) -> list[Way]:
        """A family's shelf workflows (its recipes written first, when missing)."""
        if family not in self._flows:
            if self.shelf and self.shelf.root:
                shelf_mod.ensure(self.c, self.client, self.shelf, family)
            self._flows[family] = [Way(w["name"], graph=w["graph"], error=w["error"])
                                   for w in (shelf_mod.workflows(self.client, self.shelf, family) if self.shelf else [])]
        return self._flows[family]

    def ready(self, w: Way, model: str | None) -> tuple[dict, Anatomy, list[dict]]:
        """A workflow made ready for a model: (graph, what it is made of, the files it names that ComfyUI lacks)."""
        key = (id(w.graph), model)
        if key not in self._ready:
            g, a = w.graph, w.anatomy
            if model and a.loader:
                g = companions(g, a, model, self.client)
            mine = copy.deepcopy(g)
            if encoders.apply(self.c, self.client, mine):  # the text encoders and VAEs you chose, in place of their other versions
                g = mine
            a = a if g is w.graph else Anatomy(g)
            self._ready[key] = (g, a, shelf_mod.missing(self.client, g), w.graph)  # the workflow is held: its id stays its own
        return self._ready[key][:3]


def companions(graph: dict, a: Anatomy, model: str, client: comfy.Client) -> dict:
    """The other passes of a two-pass workflow load the chosen model's own file for them when ComfyUI has it: its
    step-1 file, or a Wan 2.2 high-noise model's low-noise file (a GGUF one through the GGUF loader)."""
    out, main = None, a.model_file or ""
    for nid, n in graph.items():
        f = n.get("inputs", {}).get("unet_name")
        if nid == a.loader.node or not isinstance(f, str):
            continue
        if families.COMPANION.search(f):
            mine = families.companion(model, client.combo(n["class_type"], "unet_name"))
        elif main and families.low_partner(main, [f]):  # this pass loads the low-noise file of the workflow's own model
            have = [*client.combo("UNETLoader", "unet_name"), *client.combo(loading.gguf_of("UNETLoader"), "unet_name")]
            mine = families.low_partner(model, have)
        else:
            continue
        if mine and mine != f:
            out = out or json.loads(json.dumps(graph))
            loading.put(out[nid], mine, "unet_name")
    return out or graph
