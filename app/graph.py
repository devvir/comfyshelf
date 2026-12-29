"""ComfyUI graphs (the API format: {id: {class_type, inputs}}), built and checked.

Graph builds one: add() a node with its inputs, where an input is a value or another node's output (Out), and
get back the node to wire into the next ones. Nothing else in the app writes node dicts or [id, slot] links
by hand.

check() reads a graph against ComfyUI's node definitions (GET /object_info/<node>), as ComfyUI itself does
when a job is queued: a node it lacks (a custom node pack not installed), a required input missing, an output
wired into an input of another type, a file that isn't there, a number out of range. Run before anything is
sent, it says what's wrong in a few words, for every job at once, before the queue fills with failures.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable

from . import media

Defs = Callable[[str], "dict | None"]  # a node's definition, None when ComfyUI doesn't have it (comfy.Client.node)

# custom node packs: where a node ComfyUI lacks comes from
PACKS = {
    "FaceDetailer": "ComfyUI Impact Pack", "UltralyticsDetectorProvider": "ComfyUI Impact Subpack",
    "UnetLoaderGGUF": "ComfyUI-GGUF", "CLIPLoaderGGUF": "ComfyUI-GGUF", "DualCLIPLoaderGGUF": "ComfyUI-GGUF",
    "IPAdapterAdvanced": "ComfyUI IPAdapter plus", "IPAdapterFaceID": "ComfyUI IPAdapter plus",
    "IPAdapterUnifiedLoader": "ComfyUI IPAdapter plus", "IPAdapterUnifiedLoaderFaceID": "ComfyUI IPAdapter plus",
    "PrepImageForClipVision": "ComfyUI IPAdapter plus", "OpenposePreprocessor": "ComfyUI ControlNet Aux",
}


def is_link(v: Any) -> bool:
    """A node input that is a link: [the node it comes from, that node's output] (a job's, API format). The one test
    of it."""
    return isinstance(v, list) and len(v) == 2 and isinstance(v[0], (str, int)) and isinstance(v[1], int) and not isinstance(v[1], bool)


@dataclass(frozen=True)
class Out:
    """One output of a node: what an input is wired to."""
    node: str
    index: int = 0

    def link(self) -> list:
        return [self.node, self.index]

    @staticmethod
    def of(link: list) -> "Out":
        return Out(str(link[0]), int(link[1]))


class Node:
    def __init__(self, graph: "Graph", nid: str):
        self.graph, self.id = graph, nid

    @property
    def class_type(self) -> str:
        return self.graph.nodes[self.id]["class_type"]

    @property
    def inputs(self) -> dict:
        return self.graph.nodes[self.id]["inputs"]

    def __getitem__(self, index: int) -> Out:
        return Out(self.id, index)

    def set(self, **inputs) -> "Node":
        self.inputs.update({k: _value(v) for k, v in inputs.items()})
        return self


def _value(v: Any) -> Any:
    return v.link() if isinstance(v, Out) else v[0].link() if isinstance(v, Node) else v


class Graph:
    """A graph being built (a copy of `nodes`, which stays as it was)."""

    def __init__(self, nodes: dict | None = None):
        self.nodes: dict = _copy(nodes or {})

    def add(self, class_type: str, **inputs) -> Node:
        """A new node; an input given a Node is wired to its first output."""
        nid = str(max([int(k) for k in self.nodes if str(k).isdigit()] + [0]) + 1)
        self.nodes[nid] = {"class_type": class_type, "inputs": {k: _value(v) for k, v in inputs.items()}}
        return Node(self, nid)

    def node(self, nid: str | int) -> Node:
        return Node(self, str(nid))

    def find(self, class_type: str) -> list[Node]:
        return [Node(self, k) for k, n in self.nodes.items() if n.get("class_type") == class_type]

    def rewire(self, old: Out, new: Out | list) -> None:
        """Every input wired to `old` gets `new` instead."""
        for n in self.nodes.values():
            for k, v in n.get("inputs", {}).items():
                if is_link(v) and str(v[0]) == old.node and v[1] == old.index:
                    n["inputs"][k] = _value(new) if not isinstance(new, list) else list(new)

    def remove(self, nid: str) -> None:
        del self.nodes[str(nid)]

    def keep(self, out: Node) -> "Graph":
        """Only the nodes this one needs."""
        need, todo = set(), [out.id]
        while todo:
            nid = todo.pop()
            if nid in need or nid not in self.nodes:
                continue
            need.add(nid)
            todo += [str(v[0]) for v in self.nodes[nid].get("inputs", {}).values() if is_link(v)]
        self.nodes = {k: v for k, v in self.nodes.items() if k in need}
        return self

    def api(self) -> dict:
        """The graph as ComfyUI takes it (POST /prompt)."""
        return self.nodes


def _copy(v):
    """A copy of a graph's plain data (dicts, lists, values): what deepcopy makes, several times faster (a batch
    builds a graph for each of hundreds of images)."""
    if isinstance(v, dict):
        return {k: _copy(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_copy(x) for x in v]
    return v if isinstance(v, (str, int, float, bool, type(None))) else copy.deepcopy(v)


# ---------------------------------------------------------------- checking
def _spec(d: dict, name: str) -> tuple[list | None, bool]:
    """An input's spec in a definition, and whether it's required."""
    for part, req in (("required", True), ("optional", False)):
        s = (d.get("input", {}).get(part) or {}).get(name)
        if s is not None:
            return s, req
    return None, False


def _options(spec: list) -> list | None:
    first = spec[0] if spec else None
    if isinstance(first, list):
        return first
    if first == "COMBO" and len(spec) > 1 and isinstance(spec[1], dict):
        return list(spec[1].get("options") or [])
    return None


GROWS = ("COMFY_AUTOGROW_V3", "COMFY_DYNAMICCOMBO_V3")  # an input that is a list of inputs, each named "input.name"
MATCH = "COMFY_MATCHTYPE_V3"  # a node's own type is what is wired into it (a switch, a loop): ComfyUI settles it when it runs


def _types(t: Any) -> set[str]:
    return {x.strip() for x in str(t).split(",")} if isinstance(t, str) else set()


def _title(nid: str, n: dict) -> str:
    t = (n.get("_meta") or {}).get("title") or n.get("class_type")
    return f"{t} ({nid})"


UPLOADS = ("image_upload", "video_upload", "audio_upload", "animated_image_upload", "file_upload")  # inputs naming a file in the input folder


def used(graph: dict, defs: Defs, only: list[str] | None = None) -> dict:
    """The part of a job that makes something: its output nodes and everything they depend on, as ComfyUI runs
    it. A node wired to no output is left out (it would never run). No output node at all: the job as it is.
    only: these output nodes alone (ComfyUI's "run the selected outputs"); their ids, or the ids inside them."""
    get = lambda n: defs(n.get("class_type", "")) or {}  # noqa: E731
    todo = [k for k, n in graph.items() if isinstance(n, dict) and get(n).get("output_node")]
    if only:
        todo = [k for k in todo if k in only or any(k.startswith(o + ":") for o in only)]
    if not todo:
        return graph
    keep = set()
    while todo:
        k = todo.pop()
        if k in keep or k not in graph:
            continue
        keep.add(k)
        todo += [str(v[0]) for v in (graph[k].get("inputs") or {}).values() if is_link(v)]
    return {k: n for k, n in graph.items() if k in keep}


def _moved(file: str, opts: list) -> bool:
    """A file the engine has under the same name in another folder (moved into its family's folder): the job finds
    it there when it is sent (shelf.resolve)."""
    from . import families  # families reads workflows: imported when asked
    return families.present(file, [str(o) for o in opts])


def _from_a_pack(d: dict) -> bool:
    """Whether a node comes from a pack somebody else made (not ComfyUI's own, nor ComfyShelf's)."""
    module = str(d.get("python_module") or "")
    return module.startswith("custom_nodes.") and not module.startswith("custom_nodes.comfyshelf")


NOT_THERE = " isn't in ComfyUI"  # how a model file the engine's list lacks is said (check)


def check(graph: dict, defs: Defs, has: Callable[[str], bool] | None = None) -> list[str]:
    """What ComfyUI would refuse in this graph, in a few words each (none: fine). has: whether a model file is in the
    engine's folders, asked for one its list lacks (the list may be from before a download)."""
    out, seen = [], {}
    get = lambda c: seen[c] if c in seen else seen.setdefault(c, defs(c))  # noqa: E731
    for nid, n in graph.items():
        cls = n.get("class_type", "")
        d = get(cls)
        if d is None:
            pack = PACKS.get(cls)
            out.append(f"ComfyUI lacks the node {cls}" + (f" ({pack})" if pack else ""))
            continue
        inputs = n.get("inputs", {})
        for k, spec in (d.get("input", {}).get("required") or {}).items():
            # a default doesn't stand in: ComfyUI wants every required input given. A growing list's inputs are
            # named after it (values.a, values.b...)
            if k not in inputs and not (spec and spec[0] in GROWS and any(x.startswith(k + ".") for x in inputs)):
                out.append(f"{_title(nid, n)}: needs {k}")
        for k, v in inputs.items():
            spec, _ = _spec(d, k)
            if spec is None:
                continue  # a widget ComfyUI ignores, or one of a node's dynamic inputs
            want = spec[0] if spec else None
            if is_link(v):
                src = graph.get(str(v[0]))
                if src is None:
                    out.append(f"{_title(nid, n)}: {k} is wired to a node that isn't there")
                    continue
                sd = get(src.get("class_type", ""))
                outs = (sd or {}).get("output") or []
                if sd is not None and int(v[1]) >= len(outs):
                    out.append(f"{_title(nid, n)}: {k} is wired to an output {_title(str(v[0]), src)} doesn't have")
                    continue
                got = outs[int(v[1])] if sd is not None else None
                if isinstance(want, str) and isinstance(got, str) and not {"*", MATCH} & {want, got} and not (_types(want) & _types(got)):
                    out.append(f"{_title(nid, n)}: {k} gets {got}, wants {want}")
                continue
            opts = _options(spec)
            o = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if opts is not None and any(o.get(u) for u in UPLOADS):
                continue  # a file in the input folder: sent with the job (uploaded just before), ComfyUI checks it
            if opts is not None:
                if isinstance(v, dict) and isinstance(v.get("__value__"), list):  # a list where several can be picked
                    v = next((x for x in v["__value__"] if x not in opts), None)
                    if v is None:
                        continue
                if _from_a_pack(d) and not (isinstance(v, str) and v.lower().endswith(media.MODEL_EXT)):
                    continue  # its page code may fill the list, and the pack then checks the value: ComfyUI's to say
                if v not in opts and str(v) not in [str(o) for o in opts] and not (isinstance(v, str) and "." in v and (_moved(v, opts) or (has and has(v)))):
                    out.append(f"{_title(nid, n)}: {k} {v}{NOT_THERE}" if isinstance(v, str) and "." in v
                               else f"{_title(nid, n)}: {k} can't be {v}")
                continue
            o = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if want in ("INT", "FLOAT") and isinstance(v, (int, float)) and not isinstance(v, bool):
                if o.get("min") is not None and v < o["min"]:
                    out.append(f"{_title(nid, n)}: {k} {v} is below {o['min']}")
                if o.get("max") is not None and v > o["max"]:
                    out.append(f"{_title(nid, n)}: {k} {v} is above {o['max']}")
    return list(dict.fromkeys(out))
