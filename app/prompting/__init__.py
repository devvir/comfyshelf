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
    """Every style: ComfyShelf's, then yours (the data folder's prompt_styles/), a file of yours replacing one of the
    same name."""
    from .. import context
    out: dict[str, Style] = {}
    for root in (_HERE / "styles", context.settings.data_dir / "prompt_styles"):
        for f in sorted(root.glob("*.md")) if root.is_dir() else []:
            s = _parse(f)
            if s:
                out[s.id] = s
    return out


def style_for(family: str | None) -> Style:
    """The style for a model family: the one that names it, else the one for every family."""
    all_ = styles()
    named = next((s for s in all_.values() if family and family in s.families), None)
    return named or next(s for s in all_.values() if "*" in s.families)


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


def system_prompt(style: Style, shown: list[tuple[str, str]]) -> str:
    return f"{style.instructions}\n\n{_shown(shown)}".strip()


def graph(text: str, system: str, seed: int = 0) -> dict:
    """The engine job of a rewrite: the language model loaded, the text generated, and the answer reported."""
    return {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": MODEL, "type": CLIP_TYPE, "device": "default"}},
        "2": {"class_type": "TextGenerateV2", "inputs": {
            "clip": ["1", 0], "prompt": text, "max_length": MAX_TOKENS, "sampling_mode": "on", "sampling_mode.temperature": 0.4,
            "sampling_mode.top_k": 40, "sampling_mode.top_p": 0.9, "sampling_mode.min_p": 0.05, "sampling_mode.repetition_penalty": 1.05,
            "sampling_mode.presence_penalty": 0.0, "sampling_mode.seed": seed, "thinking": False, "use_default_template": True,
            "mtp": "auto", "system_prompt": ["4", 0]}, "_meta": {"title": "Rewrite the prompt"}},
        "3": {"class_type": "PreviewAny", "inputs": {"source": ["2", 0]}, "_meta": {"title": "Rewritten prompt"}},
        "4": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": system}, "_meta": {"title": "Style"}},  # a socket only, in ComfyUI
    }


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
    if not ex:
        return ""
    return "The user corrected earlier prompts to these. Follow what they show:\n\n" + "\n\n".join(f"Asked: {a}\nPrompt: {b}" for a, b in ex)


# ---------------------------------------------------------------- the rewrites
def submit(c: sqlite3.Connection, profile: int, text: str, style: Style) -> dict:
    """A rewrite queued at the front (a person is waiting for it): its row, with the job that makes it."""
    from .. import jobqueue
    shown = examples(c, profile, style.id, text)
    rid = c.execute("INSERT INTO prompt_rewrites (profile, style, source, examples, at) VALUES (?, ?, ?, ?, ?)",
                    (profile, style.id, text, len(shown), time.time())).lastrowid
    job = jobqueue.add(c, graph(text, system_prompt(style, shown), seed=rid), front=True, source=jobqueue.TEXT_ONLY)
    c.execute("UPDATE prompt_rewrites SET job = ? WHERE id = ?", (job, rid))
    c.commit()
    jobqueue.queued(c)
    return get(c, profile, rid)


def submit_many(c: sqlite3.Connection, profile: int, texts: list[str], style: Style) -> list[dict]:
    """Rewrites of many texts, queued at the front in their order (each right behind the one before)."""
    from .. import jobqueue
    out, before = [], None
    for text in texts:
        shown = examples(c, profile, style.id, text)
        rid = c.execute("INSERT INTO prompt_rewrites (profile, style, source, examples, at) VALUES (?, ?, ?, ?, ?)",
                        (profile, style.id, text, len(shown), time.time())).lastrowid
        job = jobqueue.add(c, graph(text, system_prompt(style, shown), seed=rid), front=before is None, after=before, source=jobqueue.TEXT_ONLY)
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
    return {"id": r["id"], "style": r["style"], "source": r["source"], "state": r["state"], "result": r["result"],
            "final": r["final"], "error": r["error"], "examples": r["examples"]}


def finished(c: sqlite3.Connection, job: str, state: str, outputs: dict, error: str | None) -> int | None:
    """A rewrite's job ended: its answer kept (or why there is none). The rewrite's id; None for another job."""
    r = c.execute("SELECT id FROM prompt_rewrites WHERE job = ?", (job,)).fetchone()
    if not r:
        return None
    text = answer(outputs) if state == "done" else None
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
