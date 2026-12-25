"""What a text-to-image workflow is made of, whatever the model family.

Families wire their graphs differently: SD and SDXL put every setting on one KSampler; Flux
adds a FluxGuidance node; ComfyUI's Chroma template uses SamplerCustomAdvanced with a
RandomNoise (seed), KSamplerSelect (sampler), BasicScheduler (scheduler, steps) and CFGGuider
(cfg); Z-Image adds ModelSamplingAuraFlow (shift) in front of a KSampler. Instead of a list of
known workflows, the graph is walked from its sampler and each setting is located where it
actually lives: a Slot, the (node, input) holding its literal value, past primitive/seed nodes.
New jobs change those slots and nothing else, so the workflow stays what it was.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .comfymeta import CONDITIONING_FOLLOW, STRING_KEYS, Graph, ParseError, _is_link, strip_ext
from .families import CHECKPOINT, DIFFUSION, detect, label, loader_kind, of_file as family_of_file  # noqa: F401 (re-exported)

SAMPLERS = ("KSampler", "KSamplerAdvanced", "SamplerCustomAdvanced", "SamplerCustom")
DETAILERS = ("FaceDetailer",)  # Impact Pack: samples like a KSampler (an enhanced image's only sampler)
LITERAL_KEYS = ("value", "seed", "noise_seed", "int", "float", "number", "values.a") + STRING_KEYS
TEXT_KEYS = ("text", "prompt", "user_prompt")  # where an encoder takes the words


def text_key(sl: Slot, part: str = "text") -> str:
    """A prompt's words as a setting a new task may change: text:<node>.<input> (each of SDXL's G and L its own)."""
    return f"text:{sl.node}.{sl.key}"
MODEL_KEYS = ("ckpt_name", "unet_name")



EXTRAS = re.compile(r"LoadImage|ControlNet|IPAdapter|VAEEncode|Inpaint|InstantID|PuLID|Redux|StyleModel|ReferenceLatent", re.I)


# the loaders of a text encoder and of a VAE, with the inputs that name their files (a dual loader: two encoders)
ENCODER_LOADERS = {"CLIPLoader": ("clip_name",), "DualCLIPLoader": ("clip_name1", "clip_name2"),
                   "TripleCLIPLoader": ("clip_name1", "clip_name2", "clip_name3"),
                   "QuadrupleCLIPLoader": ("clip_name1", "clip_name2", "clip_name3", "clip_name4"),
                   "CLIPLoaderGGUF": ("clip_name",), "DualCLIPLoaderGGUF": ("clip_name1", "clip_name2")}
VAE_LOADERS = {"VAELoader": ("vae_name",)}


@dataclass(frozen=True)
class Slot:
    node: str
    key: str


@dataclass(frozen=True)
class Length:
    """How long a video is, where a workflow counts it in frames: the setting that says how many, how many are shown
    a second, and the steps the model takes (4 x n + 1 frames for most, 8 x n + 1 for LTX)."""
    slot: Slot
    fps: float
    step: int

    def seconds(self, frames: int) -> float:
        return round((frames - 1) / self.fps, 2)

    def frames(self, seconds: float) -> int:
        return max(1, round(float(seconds) * self.fps / self.step)) * self.step + 1


# what writes a video's file, and its input that says how many frames are shown a second
SHOWS = {"CreateVideo": "fps", "VHS_VideoCombine": "frame_rate", "SaveWEBM": "fps", "SaveAnimatedWEBP": "fps"}
BETWEEN = re.compile(r"rife|film|interpol", re.I)  # nodes that draw frames in between: more frames than were made
# the inputs that carry the picture itself (a latent, an image): followed back from the sampler to find its sizes
PICTURE_INPUTS = ("latent_image", "samples", "latent", "latents", "pixels", "image", "images")


class Anatomy:
    def __init__(self, graph: dict):
        self.graph = graph
        self.g = Graph(graph)
        self.nodes = self.g.nodes
        ks = sorted((k for k, n in self.nodes.items() if n["class_type"] in SAMPLERS), key=lambda x: (len(x), x)) \
            or sorted((k for k, n in self.nodes.items() if n["class_type"] in DETAILERS), key=lambda x: (len(x), x))
        if not ks:
            raise ParseError("no sampler (KSampler or SamplerCustom) in the graph")
        # an image generated, then enhanced (made.py): the later samplers start from the first one's decoded picture.
        # The sampler with nothing decoded before it makes the picture, and is the one that describes it. Samplers
        # that share a latent (a schedule split in two) or stand side by side: the first by number, and said so
        decoded = lambda k: any(self.nodes[b]["class_type"].startswith("VAEDecode") for b in self._behind(k) if b in self.nodes)  # noqa: E731
        first = [k for k in ks if not decoded(k)] if len(ks) > 1 else ks
        first = first or ks
        # a schedule split in passes (Wan 2.2's high and low noise, base and refiner): one of them describes the
        # model and prompt (the first by number: a recipe's chosen model may be a later pass's), each has its own settings
        self.passes = self._passes(first[0])
        self.sampler = first[0]
        rest = [k for k in first if k not in self.passes]
        self.warnings = [f"{len(first)} samplers found, used node {self.sampler}"] if rest and len(first) > 1 else []
        self.slots: dict[str, Slot] = {}
        self.model_link = self.positive_link = self.negative_link = None
        node = self.nodes[self.sampler]
        if node["class_type"] == "SamplerCustomAdvanced":
            self._custom_advanced(node["inputs"])
        else:  # KSampler, KSamplerAdvanced, SamplerCustom: everything (or most) on the node itself
            inp = node["inputs"]
            self.model_link, self.positive_link, self.negative_link = inp.get("model"), inp.get("positive"), inp.get("negative")
            for name, keys in (("seed", ("seed", "noise_seed")), ("steps", ("steps",)), ("cfg", ("cfg",)),
                               ("sampler", ("sampler_name",)), ("scheduler", ("scheduler",)), ("denoise", ("denoise",))):
                self._put(name, self.sampler, keys)
            if _is_link(inp.get("sampler")):
                self._put("sampler", self._id(inp["sampler"]), ("sampler_name",))
            if _is_link(inp.get("sigmas")):
                self._sigmas(inp["sigmas"])
        self._guidance()
        self.chain = self._model_chain()
        self.loader = self._loader()
        self._shift()
        # what a new task may change. A split schedule: the steps and where each pass starts belong to the whole;
        # sampler, scheduler, CFG and shift to each pass (name@1, name@2...)
        self.groups: dict[str, list[Slot]] = {}
        if len(self.passes) > 1:
            self._pass_slots()
            noisy = next((p for p in self.passes if self.nodes[p]["inputs"].get("add_noise") not in ("disable", False)), self.passes[0])
            self.slots.pop("seed", None)
            self._put("seed", noisy, ("noise_seed", "seed"))  # the seed: the pass that adds the noise
            self.free = ({"seed"} & set(self.slots)) | set(self.groups) | {k for k in self.slots if "@" in k}
        else:
            self.free = {"seed"} & set(self.slots) if self._split() else set(self.slots)
        seconds = next((k for k, n in self.nodes.items() if n["class_type"] in ("PrimitiveInt", "PrimitiveFloat")
                        and (n.get("_meta") or {}).get("title") == "Seconds"), None)
        if seconds:  # a video's length, where a template sets it once (LTX, MiniMax H3): a setting of its own
            self.slots["seconds"] = Slot(seconds, "value")
            self.free.add("seconds")
        self.length = None if seconds else self._length()  # counted in frames: said and set in seconds all the same
        if self.length:
            self.free.add("seconds")
        self._file_slots()
        self.size = self._size()
        self.family = self._family()
        self.text = {"positive": self._text(self.positive_link, "positive"), "negative": self._text(self.negative_link, "negative")}
        self.prompts = self._prompt_sets()
        for ps in self.prompts[1:]:  # the other prompts' words: changed by a new task as settings are
            for role in ("positive", "negative"):
                for part, sl in (ps[role] or {}).items():
                    if not any(sl == m for m in (self.text["positive"] or {}).values()) and not any(sl == m for m in (self.text["negative"] or {}).values()):
                        self.slots[text_key(sl, part)] = sl
                        self.free.add(text_key(sl, part))

    def _length(self) -> Length | None:
        """The video's length, when one node makes its empty frames from a number that is written in the workflow. A
        video made in parts has a length for each: that is what its number of parts is for."""
        makes = [k for k, n in self.nodes.items() if {"length", "width", "height"} <= n.get("inputs", {}).keys()]
        slots = {self.slot(k, "length") for k in makes}  # (a camera's path beside the video's own: the same number)
        slot = slots.pop() if len(slots) == 1 else None
        shows = [s for k, n in self.nodes.items() if n["class_type"] in SHOWS and (s := self.slot(k, SHOWS[n["class_type"]]))]
        if not slot or len({self.value_of(s) for s in shows}) != 1 or any(BETWEEN.search(n["class_type"]) for n in self.nodes.values()):
            return None
        frames, fps = self.value_of(slot), self.value_of(shows[0])
        step = 8 if "LTXV" in self.nodes[makes[0]]["class_type"] else 4
        if not isinstance(frames, int) or not isinstance(fps, (int, float)) or fps <= 0 or frames <= 1 or (frames - 1) % step:
            return None
        return Length(slot, float(fps), step)

    def _file_slots(self) -> None:
        """The text encoders and the VAE the workflow loads, as settings (text_encoder, text_encoder_2..., vae): the
        first loader's file, and every loader of the same kind that loads the same one (a second pass's), together."""
        self.files: dict[str, tuple[str, str]] = {}  # setting -> (loader class, input): where its choices come from
        for kind, loaders in (("text_encoder", ENCODER_LOADERS), ("vae", VAE_LOADERS)):
            ids = sorted((k for k, n in self.nodes.items() if n.get("class_type") in loaders), key=lambda x: (len(x), x))
            if not ids:
                continue
            first = self.nodes[ids[0]]
            for i, key in enumerate(loaders[first["class_type"]]):
                v = first["inputs"].get(key)
                if not isinstance(v, str) or _is_link(v):
                    continue
                name = kind if i == 0 else f"{kind}_{i + 1}"
                self.groups[name] = [Slot(k, key) for k in ids if self.nodes[k]["class_type"] == first["class_type"]
                                     and self.nodes[k]["inputs"].get(key) == v]
                self.files[name] = (first["class_type"], key)
                self.free.add(name)

    # ---------- finding slots
    def _id(self, link) -> str:
        return str(link[0])

    def slot(self, nid: str, key: str) -> Slot | None:
        """Where the value of this input is set: here, or on the primitive/seed node it comes from."""
        for _ in range(10):
            n = self.nodes.get(nid)
            if not n or key not in n.get("inputs", {}):
                return None
            v = n["inputs"][key]
            if not _is_link(v):
                return Slot(nid, key)
            up = self.nodes.get(self._id(v))
            if not up:
                return None
            if up["class_type"] == "StringConcatenate":  # a fixed preamble (a system prompt) + the words: the words
                ui = up.get("inputs", {})
                if _is_link(ui.get("string_a")) or not isinstance(ui.get("string_b"), (str, list)):
                    return None
                nid, key = self._id(v), "string_b"
                continue
            k2 = next((k for k in (key,) + LITERAL_KEYS if k in up.get("inputs", {})), None)
            if k2 is None:
                return None
            nid, key = self._id(v), k2
        return None

    def _put(self, name: str, nid: str, keys: tuple[str, ...]) -> None:
        for k in keys:
            s = self.slot(nid, k)
            if s:
                self.slots[name] = s
                return

    def _custom_advanced(self, inp: dict) -> None:
        """SamplerCustomAdvanced: noise, guider, sampler and sigmas each come from their own node."""
        if _is_link(inp.get("noise")):
            self._put("seed", self._id(inp["noise"]), ("noise_seed", "seed"))
        if _is_link(inp.get("guider")):
            gid = self._id(inp["guider"])
            gi = self.nodes.get(gid, {}).get("inputs", {})
            self.model_link = gi.get("model")
            self.positive_link = next((gi[k] for k in ("positive", "conditioning", "cond1") if _is_link(gi.get(k))), None)
            self.negative_link = gi.get("negative")
            self._put("cfg", gid, ("cfg", "cfg_conds"))
        if _is_link(inp.get("sampler")):
            self._put("sampler", self._id(inp["sampler"]), ("sampler_name",))
        if _is_link(inp.get("sigmas")):
            self._sigmas(inp["sigmas"])

    def _sigmas(self, link) -> None:
        """BasicScheduler and friends: scheduler, steps, denoise (past SplitSigmas and the like)."""
        for _ in range(10):
            nid = self._id(link)
            inp = self.nodes.get(nid, {}).get("inputs", {})
            if "steps" in inp or "scheduler" in inp:
                self._put("steps", nid, ("steps",))
                self._put("scheduler", nid, ("scheduler",))
                self._put("denoise", nid, ("denoise",))
                if self.model_link is None and _is_link(inp.get("model")):
                    self.model_link = inp["model"]
                return
            if not _is_link(inp.get("sigmas")):
                return
            link = inp["sigmas"]

    def _prompt_sets(self) -> list[dict]:
        """Every prompt the workflow samples with: a pair of positive and negative for each node that takes both (a
        sampler, a face fixer, a video's conditioning), the main sampler's first. Pairs that lead to the same words
        are one. Each: its label, the positive's and negative's places (as self.text) and links."""
        def key(t):
            return None if t is None else tuple(sorted((p, s.node, s.key) for p, s in t.items()))
        out, seen = [], set()
        main = {"node": self.sampler, "positive_link": self.positive_link, "negative_link": self.negative_link, **self.text}
        others = []
        for nid in sorted(self.nodes, key=lambda x: (len(x), x)):
            inp = self.nodes[nid].get("inputs", {})
            if nid != self.sampler and _is_link(inp.get("positive")) and _is_link(inp.get("negative")):
                others.append({"node": nid, "positive_link": inp["positive"], "negative_link": inp["negative"],
                               "positive": self._text(inp["positive"], "positive"), "negative": self._text(inp["negative"], "negative")})
        for ps in [main] + others:
            k = (key(ps["positive"]), key(ps["negative"]))
            if not ps["positive"] or k in seen:
                continue  # words that can't be read (made by another node), or the same as a pair before
            seen.add(k)
            out.append(ps | {"label": self._prompt_label(ps, len(out) + 1)})
        return out

    def _prompt_label(self, ps: dict, i: int) -> str:
        """A prompt's name: its node's title (less a trailing "prompt"), else its sampler's own title, else Main for
        the first and Prompt 2, 3... for the others. A title that only says the node's kind is no name."""
        def title(nid):
            n = self.nodes.get(nid, {})
            t = ((n.get("_meta") or {}).get("title") or "").strip()
            plain = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())  # noqa: E731
            return "" if not t or plain(t) == plain(n.get("class_type", "")) or plain(t).startswith("cliptextencode") else t
        first = next(iter(ps["positive"].values()), None)
        t = re.sub(r"\s*prompt$", "", title(first.node) if first else "", flags=re.I).strip()
        return t or title(ps["node"]) or ("Main" if i == 1 else f"Prompt {i}")

    def _passes(self, nid: str) -> list[str]:
        """The KSamplerAdvanced nodes of a schedule split in passes, in order (each one's latent the one before's):
        [] when the sampler runs the whole schedule alone."""
        adv = lambda k: self.nodes.get(k, {}).get("class_type") == "KSamplerAdvanced"  # noqa: E731
        if not adv(nid):
            return []
        before = lambda k: (lambda v: self._id(v) if _is_link(v) and adv(self._id(v)) else None)(self.nodes[k]["inputs"].get("latent_image"))  # noqa: E731
        out, seen = [nid], {nid}
        while (b := before(out[0])) and b not in seen:
            out.insert(0, b)
            seen.add(b)
        while (a := next((k for k, n in self.nodes.items() if adv(k) and k not in seen and before(k) == out[-1]), None)):
            out.append(a)
            seen.add(a)
        return out if len(out) > 1 else []

    def _pass_slots(self) -> None:
        """Each pass's own settings (name@1...), and the ones written to every pass: steps, and the step where the
        second pass takes over (switch, when there are two)."""
        for i, nid in enumerate(self.passes, 1):
            for name, keys in (("sampler", ("sampler_name",)), ("scheduler", ("scheduler",)), ("cfg", ("cfg",))):
                self._put(f"{name}@{i}", nid, keys)
            cur, seen = self.nodes[nid]["inputs"].get("model"), set()
            while _is_link(cur) and self._id(cur) not in seen:  # its model's way back to its loader: a shift on it
                m = self._id(cur)
                seen.add(m)
                n = self.nodes.get(m, {})
                if n.get("class_type", "").startswith("ModelSampling"):
                    self._put(f"shift@{i}", m, ("shift",))
                    break
                cur = n.get("inputs", {}).get("model")
        steps = [self.slot(nid, "steps") for nid in self.passes]
        if all(steps):
            self.groups["steps"] = steps
        if len(self.passes) == 2:
            ends = [self.slot(self.passes[0], "end_at_step"), self.slot(self.passes[1], "start_at_step")]
            if all(ends):
                self.groups["switch"] = ends

    def pass_info(self) -> list[dict]:
        """Each pass, as the details show it: its model file, steps from and to, sampler, scheduler, CFG, shift."""
        out = []
        steps = self.value("steps")
        for i, nid in enumerate(self.passes, 1):
            inp = self.nodes[nid]["inputs"]
            end = inp.get("end_at_step")
            loader, loras = None, []
            cur, seen = inp.get("model"), set()
            while _is_link(cur) and self._id(cur) not in seen and loader is None:
                m = self._id(cur)
                seen.add(m)
                mi = self.nodes.get(m, {}).get("inputs", {})
                loader = next((mi[k] for k in MODEL_KEYS if isinstance(mi.get(k), str)), None)
                loras[0:0] = self.g._loras_at(mi)
                cur = mi.get("model")
            out.append({"model": loader, "loras": [{"name": strip_ext(x["name"]), "strength": x["strength_model"]} for x in loras], "start": inp.get("start_at_step"),
                        "end": min(end, steps) if isinstance(end, int) and isinstance(steps, int) else end,
                        "sampler": self.value(f"sampler@{i}"), "scheduler": self.value(f"scheduler@{i}"),
                        "cfg": self.value(f"cfg@{i}"), "shift": self.value(f"shift@{i}"),
                        "noise": inp.get("add_noise") not in ("disable", False)})
        return out

    def _split(self) -> bool:
        """A KSamplerAdvanced running part of the steps (two passes, two models, base and refiner...)."""
        n = self.nodes[self.sampler]
        if n["class_type"] != "KSamplerAdvanced":
            return False
        i = n["inputs"]
        start, end, steps = i.get("start_at_step"), i.get("end_at_step"), i.get("steps")
        return all(isinstance(v, int) for v in (start, end, steps)) and (start > 0 or end < steps)

    def _guidance(self) -> None:
        """Flux-style distilled guidance: a FluxGuidance node on the positive conditioning."""
        cur, seen = self.positive_link, set()
        while _is_link(cur) and self._id(cur) not in seen:
            nid = self._id(cur)
            seen.add(nid)
            n = self.nodes.get(nid, {})
            inp = n.get("inputs", {})
            if "guidance" in inp:
                self._put("guidance", nid, ("guidance",))
                return
            cur = next((inp[k] for k in ("positive",) + CONDITIONING_FOLLOW if _is_link(inp.get(k))), None)

    def _model_chain(self) -> list[str]:
        """Node ids from the sampler's model input back to the loader (sampler side first)."""
        out, cur = [], self.model_link
        while _is_link(cur) and self._id(cur) not in out:
            nid = self._id(cur)
            out.append(nid)
            inp = self.nodes.get(nid, {}).get("inputs", {})
            if any(isinstance(inp.get(k), str) for k in MODEL_KEYS):
                break
            cur = inp.get("model")
        return out

    def _loader(self) -> Slot | None:
        for nid in self.chain:
            inp = self.nodes[nid].get("inputs", {})
            for k in MODEL_KEYS:
                if isinstance(inp.get(k), str):
                    return Slot(nid, k)
        return None

    def _shift(self) -> None:
        for nid in self.chain:  # ModelSamplingAuraFlow / ModelSamplingSD3: one "shift"
            if self.nodes[nid]["class_type"].startswith("ModelSampling"):
                self._put("shift", nid, ("shift",))

    def _text(self, link, role: str) -> dict | None:
        """Where a prompt's words are typed: {"text": Slot} or {"g": Slot, "l": Slot} (SDXL encoder);
        {} when the workflow makes it empty (ConditioningZeroOut); None when it can't be found or set."""
        cur, seen = link, set()
        while _is_link(cur) and self._id(cur) not in seen:
            nid = self._id(cur)
            seen.add(nid)
            n = self.nodes.get(nid, {})
            inp = n.get("inputs", {})
            if "text_g" in inp or "text_l" in inp:
                g, l = self.slot(nid, "text_g"), self.slot(nid, "text_l")
                return {"g": g, "l": l} if g and l else None
            if "clip" in inp or n["class_type"].startswith("CLIPTextEncode"):
                # an encoder; one with both prompts gives the negative on its second output
                keys = ("negative_prompt",) if role == "negative" and cur[1] == 1 and "negative_prompt" in inp else TEXT_KEYS
                k = next((k for k in keys if k in inp), None)
                if k:
                    s = self.slot(nid, k)
                    return {"text": s} if s else None
            if n["class_type"] == "ConditioningZeroOut":
                return {}
            cur = next((inp[k] for k in (role,) + CONDITIONING_FOLLOW if _is_link(inp.get(k))), None)
        return None

    def _latent_nodes(self) -> list[str]:
        """The node making the sampler's starting latent (an encoder can, too), then any empty latent."""
        sinp = self.nodes[self.sampler]["inputs"]
        first = [self._id(sinp["latent_image"])] if _is_link(sinp.get("latent_image")) else []
        return first + [nid for nid, n in self.nodes.items() if "Latent" in n["class_type"] and nid not in first]

    def _size(self) -> dict | None:
        for nid in self._latent_nodes():
            n = self.nodes.get(nid, {})
            if "width" in n.get("inputs", {}):
                w, h = self.slot(nid, "width"), self.slot(nid, "height")
                if w and h:
                    return {"width": w, "height": h}
        return None

    # ---------- the family
    def _family(self) -> str:
        """From the text encoder loaders (CLIPLoader(type="chroma"), DualCLIPLoader(type="flux")...),
        else from what the graph and its model file say."""
        loaders = []
        prompting = self._prompt_encoders()
        for nid, n in self.nodes.items():
            inp = n.get("inputs", {})
            if "CLIPLoader" in n["class_type"] and (not prompting or nid in prompting):
                t = inp.get("type")
                names = " ".join(str(v) for k, v in inp.items() if k.startswith("clip_name"))
                loaders.append((t.lower() if isinstance(t, str) else None, names))
        model_family = family_of_file(self.model_file)
        fam = detect(loaders, {n["class_type"] for n in self.nodes.values()}, model_family)
        if fam:
            return fam
        if "guidance" in self.slots:
            return "flux"  # an all-in-one Flux checkpoint
        if self.loader and self.loader.key == "ckpt_name":  # a checkpoint with its own text encoder
            if any(n["class_type"] == "CLIPTextEncodeSDXL" for n in self.nodes.values()):
                return "sdxl"
            if model_family:  # SD, SDXL, or an all-in-one Z-Image / Flux / SD3.5... checkpoint named so
                return model_family
            w, h = self.latent_size() or (0, 0)
            return "sdxl" if w * h >= 0.6 * 1024 * 1024 else "sd15" if w * h else "sdxl"
        return model_family or "other"

    def _prompt_encoders(self) -> set[str]:
        """The text encoder loaders that encode the prompt the sampler is given: reached from a text encode node
        behind the sampler, through its clip input (and the LoRAs on the way). Not one that only loads a language
        model to write the prompt's words (a story's writer, whose loader type says nothing of the video model).
        Empty when none can be told: every loader counts then."""
        out = set()
        for nid in self._behind(self.sampler) if self.sampler in self.nodes else ():
            n = self.nodes.get(nid, {})
            link = (n.get("inputs") or {}).get("clip")
            if "TextEncode" not in n.get("class_type", "") or not _is_link(link):
                continue
            at, seen = str(link[0]), set()
            while at in self.nodes and at not in seen:  # back along the clip: LoRA loaders, then the loader itself
                seen.add(at)
                m = self.nodes[at]
                if "CLIPLoader" in m["class_type"]:
                    out.add(at)
                    break
                up = (m.get("inputs") or {}).get("clip")
                if not _is_link(up):
                    break
                at = str(up[0])
        return out

    def _behind(self, nid: str) -> set[str]:
        """Every node a node's inputs come from, however far back."""
        seen, todo = set(), [nid]
        while todo:
            for v in (self.nodes.get(todo.pop(), {}).get("inputs") or {}).values():
                if _is_link(v) and str(v[0]) not in seen:
                    seen.add(str(v[0]))
                    todo.append(str(v[0]))
        return seen

    @property
    def plain(self) -> bool:
        """A plain text-to-image workflow: one sampler, no input images, ControlNets or adapters."""
        return not self.warnings and len(self.passes) < 2 and not any(EXTRAS.search(n["class_type"]) for n in self.nodes.values())

    # ---------- reading and writing
    @property
    def model_file(self) -> str | None:
        return self.nodes[self.loader.node]["inputs"][self.loader.key] if self.loader else None

    def value_of(self, s: Slot):
        return self.nodes[s.node]["inputs"][s.key]

    def value(self, name: str):
        if name == "seconds" and self.length:
            return self.length.seconds(self.value_of(self.length.slot))
        s = self.slots.get(name) or (self.groups.get(name) or [None])[0]
        return self.nodes[s.node]["inputs"][s.key] if s else None

    def latent_size(self) -> tuple[int, int] | None:
        if not self.size:
            return None
        w, h = self.value_of(self.size["width"]), self.value_of(self.size["height"])
        return (w, h) if isinstance(w, int) and isinstance(h, int) else None

    def set_prompt(self, graph: dict, role: str, words: dict | None) -> bool:
        """Type a prompt ({"text"} or {"g", "l"}) into this workflow's encoder. False when it has no
        place for it (a negative the workflow zeroes out)."""
        slots = self.text.get(role)
        if slots is None:
            raise ValueError(f"The {role} prompt of this workflow was not found.")
        if not slots:
            return False
        words = words or {}
        g = words.get("g", words.get("text", "")) or ""
        l = words.get("l", words.get("text", "")) or ""
        if "text" in slots:
            s = slots["text"]
            graph[s.node]["inputs"][s.key] = words["text"] if "text" in words else (g if not l or l == g else f"{g}, {l}")
        else:
            graph[slots["g"].node]["inputs"][slots["g"].key] = g
            graph[slots["l"].node]["inputs"][slots["l"].key] = l
        return True

    def _sizes_along(self) -> list[tuple[Slot, Slot]]:
        """The other widths and heights on the picture's way, besides the size itself: the latents and pictures the
        sampler starts from, back to where they begin (an empty latent before a hires pass's upscale, a resize of an
        input picture), and every node after the sampler (that upscale, a resize before saving). Left as they were,
        a new size would be stretched to the template's own by one of them."""
        if self.sampler not in self.nodes or not self.size:
            return []
        own = {(self.size["width"].node, self.size["width"].key), (self.size["height"].node, self.size["height"].key)}
        up, todo = set(), [self.sampler]
        while todo:  # back from the sampler, along what carries the picture alone
            for k, v in (self.nodes.get(todo.pop(), {}).get("inputs") or {}).items():
                if k in PICTURE_INPUTS and _is_link(v) and self._id(v) not in up:
                    up.add(self._id(v))
                    todo.append(self._id(v))
        after = {nid for nid in self.nodes if nid != self.sampler and self.sampler in self._behind(nid)}
        out = []
        for nid in sorted(up | after):
            n = self.nodes[nid]
            if n.get("class_type") == "CLIPTextEncodeSDXL" or not {"width", "height"} <= set(n.get("inputs") or {}):
                continue
            w, h = self.slot(nid, "width"), self.slot(nid, "height")
            if not w or not h or {(w.node, w.key), (h.node, h.key)} & own:
                continue
            if all(isinstance(self.value_of(x), int) for x in (w, h)):
                out.append((w, h))
        return list(dict.fromkeys(out))

    def set_size(self, graph: dict, width: int, height: int) -> bool:
        """The picture's size. Every other size on its way (an upscale, a resize) changes in step, by the same factor
        on each side, so the picture keeps the shape asked for."""
        if not self.size:
            return False
        was = self.latent_size()
        if was and all(was):
            fw, fh = int(width) / was[0], int(height) / was[1]
            for w, h in self._sizes_along():
                for s, f in ((w, fw), (h, fh)):
                    old = self.value_of(s)
                    if old <= 0:  # 0: that side follows the other, the shape kept
                        continue
                    graph[s.node]["inputs"][s.key] = max(8, round(old * f / 8) * 8) if old % 8 == 0 else max(1, round(old * f))
        graph[self.size["width"].node]["inputs"][self.size["width"].key] = int(width)
        graph[self.size["height"].node]["inputs"][self.size["height"].key] = int(height)
        for n in graph.values():  # SDXL's encoder conditions on the size too
            if n.get("class_type") == "CLIPTextEncodeSDXL":
                for k, v in (("width", width), ("height", height), ("target_width", width), ("target_height", height)):
                    if not _is_link(n["inputs"].get(k)):
                        n["inputs"][k] = int(v)
        return True

    def set_model(self, graph: dict, file: str, loader_class: str | None = None) -> None:
        """Load this model file, in the loader its kind needs (loading.put). loader_class: the engine's loader that
        lists the file (its kind: checkpoint or diffusion model)."""
        from . import loading
        if not self.loader:
            raise ValueError("This workflow has no model loader.")
        loading.put(graph[self.loader.node], file, self.loader.key, loader_kind(loader_class) if loader_class else None)

    @property
    def loader_kind(self) -> str | None:
        return loader_kind(self.nodes[self.loader.node]["class_type"]) if self.loader else None

    def set(self, graph: dict, name: str, value) -> None:
        """Write a setting into a graph with this anatomy (a copy of the analysed one)."""
        if name == "seconds" and self.length:
            graph[self.length.slot.node]["inputs"][self.length.slot.key] = self.length.frames(value)
            return
        if name in self.groups:  # every pass: the steps (a last pass running to the end keeps doing so), the switch
            if name == "steps":
                last = self.slot(self.passes[-1], "end_at_step")
                if last and graph[last.node]["inputs"][last.key] == self.value("steps"):
                    graph[last.node]["inputs"][last.key] = value
            for s in self.groups[name]:
                graph[s.node]["inputs"][s.key] = value
            return
        s = self.slots.get(name) if name != "model" else self.loader
        if s is None:
            raise ValueError(f"This workflow has no {name} to change.")
        graph[s.node]["inputs"][s.key] = value
