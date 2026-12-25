"""The models a template is applied with, chosen for the file it is applied to (app/routes/applying.py): a template
names the models it was made with, but a video made with a finetune of the same family (a Wan 2.2 remix) is
extended with that finetune, and a file the engine does not have gives way to one it has.

In order, for each model a template's loader names:
1. the source's own model of the same family and kind, when its workflow says it and the engine has it (a Wan 2.2
   pair: its high-noise file for the template's high-noise loader, its low-noise file for the low-noise one);
2. the template's own file, when the engine has it;
3. one the engine has named alike (another precision or version of the same file);
4. for a Wan 2.2 pair, another pair of the same family and kind the engine has.
What is left is missing, and the window offers it for download."""
from __future__ import annotations

from . import canvas, families, loading, media, traits

UNET = ("UNETLoader", "UnetLoaderGGUF")
MODEL_FILE = media.MODEL_EXT  # (media.py)


def _nodes(wf: dict) -> list[dict]:
    return [*(wf.get("nodes") or []), *(n for s in (wf.get("definitions") or {}).get("subgraphs") or [] for n in s.get("nodes") or [])]


def _source_unets(graph: dict | None) -> list[str]:
    """The diffusion model files a generation's workflow (its API form) loaded."""
    return [n["inputs"]["unet_name"] for n in (graph or {}).values()  # any loader of one: GGUF's, MultiGPU's, a pack's
            if isinstance(n, dict) and isinstance((n.get("inputs") or {}).get("unet_name"), str)]


def _pair(files: list[str]) -> tuple[str, str] | None:
    """A Wan 2.2 high-noise file and its low-noise file among these."""
    for f in files:
        low = families.low_partner(f, files)
        if low:
            return f, low
    return None


def _same_kind(book: traits.Book, a: str, b: str) -> bool:
    """Both of one family, neither made for what the other is not (a text-to-video model for a picture's template)."""
    return bool(book.of(a).family) and book.of(a).family == book.of(b).family and not book.mismatch(a, b)


MODEL_SLOTS = (*UNET, "CheckpointLoaderSimple")  # the loaders of a main model, whose file a default can take (defaults.py)


def choose(wf: dict, defs, source: dict | None, default=None, book: traits.Book | None = None) -> dict[str, str]:
    """{template's file: the file to use instead}, for the template's model loaders (see the module's order).
    default(file, have): your default in place of a template's own model file (defaults.for_slot), or None.
    book: what the models are; without one, told by their paths alone."""
    book = book or traits.Book(None)
    slots = []  # (file, the engine's files for that input)
    for n in _nodes(wf):
        d = defs(n.get("type")) or {}
        for w, v in zip(canvas.widgets(d, n.get("widgets_values")), n.get("widgets_values") or []):
            spec = w.get("spec")
            if isinstance(v, str) and v.lower().endswith(MODEL_FILE) and w.get("input") and spec and canvas._spec_type(spec) == "COMBO":
                have = spec[0] if isinstance(spec[0], list) else canvas._spec_options(spec).get("options") or []
                gguf = loading.gguf_of(n.get("type"))  # its GGUF loader's files too: a .gguf there becomes that loader (canvas.gguf_loaders)
                more = dict(canvas.input_specs(defs(gguf))).get(w["input"]) if gguf and defs(gguf) else None
                if more:
                    have = [*have, *(more[0] if isinstance(more[0], list) else canvas._spec_options(more).get("options") or [])]
                slots.append((v, [str(x) for x in have], n.get("type")))
    out: dict[str, str] = {}
    unets = [(f, have) for f, have, t in slots if t in UNET]
    mine = _pair([f for f, _ in unets])
    theirs = _pair(_source_unets(source))
    have_unets = sorted({h for _, hv in unets for h in hv})
    # a template with one half of a pair only (Redraw: the low-noise model draws detail): that half of the file's own pair
    half = [f for f, _ in unets if book.of(f).half] if not mine else []
    if len(half) == 1:
        role = book.of(half[0]).half
        same = next((x for x in _source_unets(source) if book.of(x).half == role), None)
        if same and same != half[0] and _same_kind(book, same, half[0]) and families.present(same, have_unets):
            out[half[0]] = same
    picked = default(mine[0], have_unets) if mine and default else None
    if mine and theirs and _same_kind(book, theirs[0], mine[0]) and all(families.present(f, have_unets) for f in theirs):
        out = {mine[0]: theirs[0], mine[1]: theirs[1]}
    elif picked and (low := families.low_partner(picked, have_unets)):  # your default pair, its low-noise file with it
        out = {mine[0]: picked, mine[1]: low}
    elif mine and not all(families.present(f, have_unets) for f in mine):
        other = next((p for p in (_pair_of(f, have_unets) for f in have_unets) if p and _same_kind(book, p[0], mine[0])), None)
        if other:
            out = {mine[0]: other[0], mine[1]: other[1]}
    paired = set(mine or ())
    for f, have, t in slots:
        if f in out or t not in MODEL_SLOTS or f in paired or not default:
            continue
        mine_default = default(f, have)  # a model of its own (not one of a pair): your default for it
        if mine_default:
            out[f] = mine_default
    for f, have, _t in slots:
        if f in out or f in have:
            continue
        alt = families.find(f, have)  # the same name in another folder, the same file in another precision, a look-alike
        if alt and book.of(alt).half == book.of(f).half and book.of(alt).starts_from in (book.of(f).starts_from, None):
            out[f] = alt  # never the other half of a Wan pair, nor a model of the other kind, in its place
    return out


def _pair_of(high: str, have: list[str]) -> tuple[str, str] | None:
    low = families.low_partner(high, have)
    return (high, low) if low else None


def apply(wf: dict, use: dict[str, str]) -> dict:
    """The template with its model files replaced (in place, and returned)."""
    if not use:
        return wf
    for n in _nodes(wf):
        vals = n.get("widgets_values")
        if isinstance(vals, list):
            n["widgets_values"] = [use.get(v, v) if isinstance(v, str) else v for v in vals]
    return wf
