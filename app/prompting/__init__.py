"""The prompt helper: words in any language turned into a prompt written the way a model family reads best, by a
small language model running in the engine.

The model is Qwen3-4B, run by ComfyUI's own TextGenerateV2 node from the text encoder file Z-Image and Flux.2 Klein
already use (qwen_3_4b.safetensors): no other runtime, and ComfyUI handles the GPU's memory as for any model. A
rewrite is an engine job of three nodes (graph()); its answer is read when the job ends (finished()).

What each family reads best is a style: one file in styles/ (or the data folder's prompt_styles/, for yours), with
the instructions the language model gets. A new style is a new file.

It learns from use. Every rewrite is kept with the prompt that was finally used (the user's corrections, use()).
The next rewrite for the same style is given the closest of those as examples (examples()), so a correction made
once is followed from then on, with no training. The kept pairs are also what a later fine-tune of the model
would learn from (export())."""
from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

MODEL = "qwen_3_4b.safetensors"
MODEL_URL = "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors"
MODEL_FOLDER = "text_encoders"
CLIP_TYPE = "ltxv"           # as ComfyUI's own Qwen 3 text generation template loads it
MAX_TOKENS = 400
EXAMPLES = 4                 # past rewrites given as examples, at most
RECENT = 2000                # how many of a style's past rewrites are looked through for them
_HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Style:
    id: str
    label: str
    families: tuple[str, ...]   # ("*",): every family no other style names
    for_: str
    instructions: str


def _parse(path: Path) -> Style | None:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        return None
    meta: dict = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    fams = meta.get("families", "").strip()
    families = ("*",) if fams.strip('"') == "*" else tuple(x.strip() for x in fams.strip("[]").split(",") if x.strip())
    return Style(path.stem, meta.get("label") or path.stem, families, meta.get("for", ""), m.group(2).strip())


def styles() -> dict[str, Style]:
    """Every style, as the space has them now (app/texts: Tools > Instructions)."""
    from .. import texts
    out = {}
    for e in texts.of(texts.sets()["prompting.styles"]).values():
        families = tuple(x.strip().strip('"') for x in e.values["families"].split(",") if x.strip())
        out[e.id] = Style(e.id, e.label, families, e.values["about"], e.values["instructions"])
    return out


def _task(id: str, **holes) -> str:
    from .. import texts
    return texts.fill(texts.of(texts.sets()["prompting.tasks"])[id].values["text"], holes)


def shipped() -> dict[str, Style]:
    """The styles that are files: ComfyShelf's, the extensions', then yours (the data folder's prompt_styles/), a file of
    yours replacing one of the same name."""
    from .. import context, extensions
    out: dict[str, Style] = {}
    for root in (_HERE / "styles", *(d for _, d in extensions.folders("prompt_styles")), context.settings.data_dir / "prompt_styles"):
        for f in sorted(root.glob("*.md")) if root.is_dir() else []:
            s = _parse(f)
            if s:
                out[s.id] = s
    return out


def style_for(family: str | None) -> Style:
    """The style for a model family: the one that names it, else the one for every family."""
    all_ = styles()
    named = next((s for s in all_.values() if family and family in s.families), None)
    return named or next((s for s in all_.values() if "*" in s.families), None) or shipped()["natural"]


# ---------------------------------------------------------------- learning from use
def _grams(text: str) -> set[str]:
    t = re.sub(r"\s+", " ", text.lower()).strip()
    return {t[i:i + 3] for i in range(max(1, len(t) - 2))}


def examples(c: sqlite3.Connection, profile: int, style: str, text: str, k: int = EXAMPLES) -> list[tuple[str, str]]:
    """The past rewrites of this style closest to text, as (what was asked, the prompt finally used): the user's
    corrections where they made one. Closest by shared letter groups, among the most recent."""
    rows = c.execute("SELECT source, coalesce(final, result) FROM prompt_rewrites WHERE profile = ? AND style = ? AND final IS NOT NULL "
                     "ORDER BY id DESC LIMIT ?", (profile, style, RECENT)).fetchall()
    want = _grams(text)
    scored = sorted(((len(want & _grams(r[0])) / (len(want | _grams(r[0])) or 1), i, r) for i, r in enumerate(rows)), key=lambda x: (-x[0], x[1]))
    return [(r[0], r[1]) for score, _i, r in scored[:k] if score > 0.05]


CLEAN = "Write no nudity and nothing sexual. Leave out whatever of it the text asks for."  # with adult content off (app/adult.py)


def system_prompt(style: Style, shown: list[tuple[str, str]]) -> str:
    from .. import adult
    return "\n\n".join(x for x in (style.instructions, "" if adult.allowed() else CLEAN, _shown(shown)) if x).strip()


THOUGHT = 4000  # tokens more for a model that thinks first


def room(tokens: int) -> int:
    """How many tokens an answer may have, as the settings say: more or fewer than its kind usually gets, and what thinking takes."""
    from .. import prefs
    p = prefs.now().comfy.writing
    return max(32, round(tokens * p.length / 100)) + (THOUGHT if p.think else 0)


def graph(text: str, system: str, seed: int = 0, max_tokens: int = MAX_TOKENS, model: tuple[str, str] = (MODEL, CLIP_TYPE)) -> dict:
    """The engine job of a rewrite: the language model loaded, the text generated, and the answer reported."""
    from .. import prefs
    p = prefs.now().comfy.writing
    return {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": model[0], "type": model[1], "device": "default"}},
        "2": {"class_type": "TextGenerateV2", "inputs": {
            "clip": ["1", 0], "prompt": text, "max_length": room(max_tokens), "sampling_mode": "on", "sampling_mode.temperature": p.temperature,
            "sampling_mode.top_k": p.top_k, "sampling_mode.top_p": p.top_p, "sampling_mode.min_p": 0.05, "sampling_mode.repetition_penalty": p.repeat,
            "sampling_mode.presence_penalty": 0.0, "sampling_mode.seed": seed, "thinking": p.think, "use_default_template": True,
            "mtp": "auto", "system_prompt": ["4", 0]}, "_meta": {"title": "Rewrite the prompt"}},
        "3": {"class_type": "PreviewAny", "inputs": {"source": ["2", 0]}, "_meta": {"title": "Rewritten prompt"}},
        "4": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": system}, "_meta": {"title": "Style"}},  # a socket only, in ComfyUI
    }


# ---------------------------------------------------------------- describing a picture
# A language model that can see, tried in this order. Each goes through ComfyUI's own TextGenerateV2, which hands it the picture.
_HF = "https://huggingface.co/Comfy-Org"
VISION = (
    ("gemma_3_12B_it_fp4_mixed.safetensors", "ltxv",       # LTX-2's text encoder: Gemma 3 12B
     f"{_HF}/ltx-2/resolve/main/split_files/text_encoders/gemma_3_12B_it_fp4_mixed.safetensors"),
)
# The language models that can write. A text encoder is one only when its file has the whole model: MiniMax H3's (Qwen3-VL
# 32B) has the first 50 of 64 layers and nothing that turns them into words, so it writes the same sign without end.
WHOLE = (  # (file, its CLIPLoader type, link, label, billions of parameters)
    (*VISION[0], "Gemma 3 (12B)", 12),
    (MODEL, CLIP_TYPE, MODEL_URL, "Qwen3 (4B), best in English", 4),
)
ELSEWHERE = {  # on a card that is not NVIDIA's: the file to download instead of one in NVIDIA's own format
    VISION[0][0]: ("gemma_3_12B_it_fp8_scaled.safetensors", f"{_HF}/ltx-2/resolve/main/split_files/text_encoders/gemma_3_12B_it_fp8_scaled.safetensors"),
}
DESCRIBE = "describe"  # the style id a description is kept under
DESCRIBE_SYSTEM = (
    "You see one picture. Describe what it shows, in plain English sentences, for a model that makes {what} from a "
    "prompt: the subject and how it looks (clothing, hair, expression), what it is doing, the setting, the light, the "
    "colours, the framing and the style (photo, painting, 3D render, anime). Describe only what is visible. Do not "
    "guess names, brands or text you cannot read. One paragraph of 40 to 90 words. Answer with the description only: "
    "no title, no quotes, no notes.")


def vision_model(have: list[str]) -> tuple[str, str, str] | None:
    """The first language model that can see among the engine's text encoders: (file, its CLIPLoader type, link)."""
    from .. import families
    for name, kind, url in VISION:
        found = name if name in have else families.find(name, have)
        if found:
            return found, kind, url
    return None


def describe_graph(picture: str, model: tuple[str, str], what: str, seed: int = 0) -> dict:
    """The engine job of a description: the picture loaded (picture: its name in the engine's input folder), the
    language model that sees, and the answer reported (node 3, as a rewrite's)."""
    g = graph("Describe this picture.", _task("describe", what=what), seed=seed)
    g["1"]["inputs"].update(clip_name=model[0], type=model[1])
    g["5"] = {"class_type": "LoadImage", "inputs": {"image": picture}, "_meta": {"title": "Picture"}}
    g["2"]["inputs"]["images.image1"] = ["5", 0]  # an Autogrow input: its first picture
    g["2"]["_meta"]["title"] = "Describe the picture"
    g["3"]["_meta"]["title"] = "Description"
    return g


def submit_description(c: sqlite3.Connection, profile: int, image: tuple[str, str], model: tuple[str, str], what: str,
                       source: str) -> dict:
    """A description of a picture queued at the front: its row (style "describe"), with the job that writes it.
    image: (its file, its name in the engine's input folder), handed in with the job."""
    from .. import jobqueue
    rid = c.execute("INSERT INTO prompt_rewrites (profile, style, source, examples, at, told) VALUES (?, ?, ?, 0, ?, ?)",
                    (profile, DESCRIBE, source, time.time(), _task("describe", what=what))).lastrowid
    job = jobqueue.add(c, describe_graph(image[1], model, what, seed=rid), front=True, source=jobqueue.TEXT_ONLY, inputs=[list(image)])
    c.execute("UPDATE prompt_rewrites SET job = ? WHERE id = ?", (job, rid))
    c.commit()
    jobqueue.queued(c)
    return get(c, profile, rid)


def writers(have: list[str], nvidia: bool = True) -> list[dict]:
    """The language models that can write, those to choose first ahead: {file, type, label, url, folder, here, slow, size
    (billions of parameters, when it is known)}. The engine's (WHOLE), and those of a language model server (servers).
    nvidia: the engine's card is one. On any other, a file in NVIDIA's own format is unpacked again for every word: slow."""
    from .. import families
    from . import servers
    ours = []
    for name, kind, url, label, size in WHOLE:
        found = name if name in have else families.find(name, have, "")
        if not found and not nvidia:
            name, url = ELSEWHERE.get(name, (name, url))
        slow = not nvidia and "fp4" in (found or name)
        ours.append({"file": found or name, "type": kind, "label": f"{label}, slow on this card" if slow else label, "url": url, "folder": MODEL_FOLDER, "here": bool(found), "slow": slow, "size": size})
    theirs = [{**m, "url": "", "folder": "", "here": True, "slow": False} for m in servers.models()]
    return sorted([ours[0], *theirs, *ours[1:]], key=lambda m: m["slow"])


def answer(outputs: dict) -> str | None:
    """The rewritten prompt in a finished job's outputs (PreviewAny's text), tidied."""
    for v in (outputs.get("3") or {}).values():
        if isinstance(v, list) and v and isinstance(v[0], str):
            return tidy(v[0])
    return None


def tidy(text: str) -> str:
    """What the model said, as a prompt: no thinking block, no label or quotes around it."""
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    t = re.sub(r"^(prompt|rewritten prompt)\s*:\s*", "", t, flags=re.I).strip()
    if len(t) > 1 and t[0] == t[-1] and t[0] in "\"'":
        t = t[1:-1].strip()
    return t


# ---------------------------------------------------------------- in workflows
WRITERS = ("TextGenerate", "TextGenerateV2")
_LEARNED = re.compile(r"\{learned:([a-z0-9_-]+)\}")


def _text_of(graph: dict, v) -> str:
    """A text input's value: as given, or the text of the primitive it is wired to."""
    if isinstance(v, str):
        return v
    if isinstance(v, list) and len(v) == 2 and str(v[0]) in graph:
        got = (graph[str(v[0])].get("inputs") or {}).get("value")
        return got if isinstance(got, str) else ""
    return ""


def fill(c: sqlite3.Connection, profile: int, graph: dict) -> dict:
    """A workflow's language model told what it learned, when it asks: a {learned:STYLE} in a text generator's system
    prompt becomes the past rewrites of that style closest to what it is given (or nothing, when there are none).
    Outside ComfyShelf the marker stays as written."""
    out = dict(graph)
    for k, n in graph.items():
        if not isinstance(n, dict) or n.get("class_type") not in WRITERS:
            continue
        v = (n.get("inputs") or {}).get("system_prompt")  # a socket in ComfyUI: the text of the node wired to it
        at, key = (str(v[0]), "value") if isinstance(v, list) and len(v) == 2 and str(v[0]) in graph else (k, "system_prompt")
        system = (out[at].get("inputs") or {}).get(key)
        if not isinstance(system, str) or not _LEARNED.search(system):
            continue
        asked = _text_of(graph, n["inputs"].get("prompt"))
        filled = _LEARNED.sub(lambda m, asked=asked: _shown(examples(c, profile, m.group(1), asked)), system).strip()
        out[at] = {**out[at], "inputs": {**out[at]["inputs"], key: filled}}
    return out


def _shown(ex: list[tuple[str, str]]) -> str:
    return _task("learned", examples="\n\n".join(f"Asked: {a}\nPrompt: {b}" for a, b in ex)) if ex else ""


LEARNED = "The user corrected earlier prompts to these. Follow what they show:\n\n{examples}"


# ---------------------------------------------------------------- the rewrites
PARTS = "parts"  # the style id a story split into parts is kept under
SPLIT = """You split a story into {n} parts for a video model that makes one long video, about four seconds for each part.
Each part is the prompt for its stretch of the video, and the stretches follow each other with no cut.

Rules:
- Exactly {n} parts, in the order things happen, each with about the same amount of action.
- Write in English, whatever language the user wrote in.
- Each part is one continuous action that fits in four seconds: no cuts, no jumps in time or place.
- A story with fewer moments than parts is slowed down: one action spreads over several parts. A story with more
  moments than parts joins the small steps.
- Each part says who does what, how, and what the camera does. When the story says what is heard, the part where it
  happens ends with "Audio:" and those sounds.
- Each part is read alone: name who acts in every part ("the woman", not "she").
- Keep everything the story asks for. Add nothing new.

Answer with the parts only, each on its own line starting with its number: "#1", "#2" and so on up to "#{n}"."""


def split_style(n: int) -> Style:
    """The style that splits a story into n numbered parts (app/prompt_parts), for a video made a part at a time."""
    return Style(PARTS, "Parts", (), "a long video made in parts", _task("parts", n=n))


def submit(c: sqlite3.Connection, profile: int, text: str, style: Style, max_tokens: int = MAX_TOKENS, model: tuple[str, str] = (MODEL, CLIP_TYPE),
           task: str | None = None, after: str | None = None) -> dict:
    """A rewrite queued at the front (a person is waiting for it): its row, with the job that makes it. model: one of
    writers(), as (file, type). task: what the job is, as the Queue names it, when it is not the prompt helper's own
    (an extension's writing: Movie · Scene). after: the job this one comes right after (the one asked before it, of
    several asked together: they are written in the order they were asked, not the last first)."""
    from .. import jobqueue
    from . import servers
    shown = [] if style.id == PARTS or style.id not in styles() else examples(c, profile, style.id, text)  # a split of another length is no example, nor is an extension's own writing
    system = system_prompt(style, shown)
    rid = c.execute("INSERT INTO prompt_rewrites (profile, style, source, examples, at, told) VALUES (?, ?, ?, ?, ?, ?)",
                    (profile, style.id, text, len(shown), time.time(), system)).lastrowid
    if model[1] == servers.TYPE and model[0].startswith(f"{servers.CLOUD}:") and model[0] not in {m["file"] for m in servers.cloud_models()}:
        raise ValueError("That cloud language model is not offered to you.")  # (asked by its name alone: nothing is sent)
    if model[1] == servers.TYPE:  # a server writes it, beside the queue
        c.commit()
        servers.write(rid, profile, model[0], system, text, max_tokens)
        return get(c, profile, rid)
    job = jobqueue.add(c, graph(text, system, seed=rid, max_tokens=max_tokens, model=model), front=True, after=after, source=jobqueue.TEXT_ONLY, task=task)
    c.execute("UPDATE prompt_rewrites SET job = ? WHERE id = ?", (job, rid))
    c.commit()
    jobqueue.queued(c)
    return get(c, profile, rid)


def written(c: sqlite3.Connection, rid: int, text: str | None, why: str) -> None:
    """What a server wrote, kept; none: why not."""
    if text:
        c.execute("UPDATE prompt_rewrites SET state = 'done', result = ? WHERE id = ?", (text, rid))
    else:
        c.execute("UPDATE prompt_rewrites SET state = 'failed', error = ? WHERE id = ?", (why, rid))
    c.commit()


def submit_many(c: sqlite3.Connection, profile: int, texts: list[str], style: Style) -> list[dict]:
    """Rewrites of many texts, queued at the front in their order (each right behind the one before)."""
    from .. import jobqueue
    out, before = [], None
    for text in texts:
        shown = examples(c, profile, style.id, text)
        system = system_prompt(style, shown)
        rid = c.execute("INSERT INTO prompt_rewrites (profile, style, source, examples, at, told) VALUES (?, ?, ?, ?, ?, ?)",
                        (profile, style.id, text, len(shown), time.time(), system)).lastrowid
        job = jobqueue.add(c, graph(text, system, seed=rid), front=before is None, after=before, source=jobqueue.TEXT_ONLY)
        c.execute("UPDATE prompt_rewrites SET job = ? WHERE id = ?", (job, rid))
        c.commit()
        before = job
        out.append(get(c, profile, rid))
    jobqueue.queued(c)
    return out


def get(c: sqlite3.Connection, profile: int, rid: int) -> dict | None:
    r = c.execute("SELECT * FROM prompt_rewrites WHERE id = ? AND profile = ?", (rid, profile)).fetchone()
    if not r:
        return None
    if r["state"] == "waiting" and not r["job"] and time.time() - (r["at"] or 0) > 5:
        from . import servers
        if not servers.writing(rid):  # what was writing it is gone
            written(c, rid, None, servers.LOST)
            return get(c, profile, rid)
    return {"id": r["id"], "style": r["style"], "source": r["source"], "state": r["state"], "result": r["result"],
            "final": r["final"], "error": r["error"], "examples": r["examples"], "job": r["job"], "told": r["told"]}


def finished(c: sqlite3.Connection, job: str, state: str, outputs: dict, error: str | None) -> int | None:
    """A rewrite's job ended: its answer kept (or why there is none). The rewrite's id; None for another job."""
    r = c.execute("SELECT id FROM prompt_rewrites WHERE job = ?", (job,)).fetchone()
    if not r:
        return None
    from . import peek
    text = answer(outputs) if state == "done" else None
    if peek.stopped(r[0]) or text and peek.repeats(text):
        text, error = None, peek.REPEATS
    if text:
        c.execute("UPDATE prompt_rewrites SET state = 'done', result = ? WHERE id = ?", (text, r[0]))
    else:
        why = error or ("The language model gave no answer." if state == "done" else "The rewrite was cancelled.")
        c.execute("UPDATE prompt_rewrites SET state = 'failed', error = ? WHERE id = ?", (why, r[0]))
    c.commit()
    return r[0]


def use(c: sqlite3.Connection, profile: int, rid: int, final: str) -> dict | None:
    """The prompt finally used for a rewrite (as given, or corrected): what the next rewrites learn from."""
    final = final.strip()
    if not final:
        return get(c, profile, rid)
    c.execute("UPDATE prompt_rewrites SET final = ? WHERE id = ? AND profile = ?", (final, rid, profile))
    c.commit()
    return get(c, profile, rid)


def export(c: sqlite3.Connection, profile: int) -> str:
    """Every kept rewrite as JSON lines ({style, messages}): a fine-tuning set for a chat model."""
    rows = c.execute("SELECT style, source, final FROM prompt_rewrites WHERE profile = ? AND final IS NOT NULL ORDER BY id", (profile,))
    all_ = styles()
    return "".join(json.dumps({"style": s, "messages": [
        {"role": "system", "content": all_[s].instructions if s in all_ else ""},
        {"role": "user", "content": src}, {"role": "assistant", "content": fin}]}, ensure_ascii=False) + "\n" for s, src, fin in rows)
