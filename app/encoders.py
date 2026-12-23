"""Text encoders and VAEs you choose once: where a workflow names one version of a file (MiniMax H3's text encoder in
NVFP4), the one you said is used instead (its int8, or a remix of it), in every workflow ComfyShelf builds: New
task, Convert to video, Enhance, the templates' windows. A workflow opened on the canvas is left as it is.

Files of one group are the versions of one file and its remixes: those whose name, without its precision, starts with
the group's (families.form_key): qwen3vl_32b_minimax_h3 holds its int8, its NVFP4 and its uncensored remix. A
group's choice is kept by its name ("use:" settings), so it holds for a file downloaded later."""
from __future__ import annotations

from . import db, families
from .anatomy import ENCODER_LOADERS, VAE_LOADERS

SET = "use:"  # settings key prefix: a group's key -> the file used for it
LOADERS = {**ENCODER_LOADERS, **VAE_LOADERS}


def groups(files: list[str]) -> dict[str, list[str]]:
    """These files by group: the shortest key among them each file's key starts with (A-Z within a group)."""
    keys = {f: families.form_key(f) for f in files}
    out: dict[str, list[str]] = {}
    for f, k in keys.items():
        if len(k) < 4:
            continue
        base = min((x for x in keys.values() if len(x) >= 4 and k.startswith(x)), key=len)
        out.setdefault(base, []).append(f)
    return {k: sorted(v, key=str.casefold) for k, v in out.items()}


def group_of(file: str, files: list[str]) -> str | None:
    """The group a file is in, among these."""
    return next((k for k, fs in groups([*files, file]).items() if file in fs), None)


def chosen(c) -> dict[str, str]:
    """Each group's file you chose: {group key: file}."""
    return {r["key"][len(SET):]: r["value"] for r in c.execute("SELECT key, value FROM settings WHERE key LIKE ?", (SET + "%",))}


def choose(c, file: str, files: list[str], on: bool) -> None:
    """This file used for its group (on), or no file chosen for the group (off)."""
    g = group_of(file, files)
    if not g:
        return
    if on:
        db.set_setting(c, SET + g, file)
    else:
        c.execute("DELETE FROM settings WHERE key = ?", (SET + g,))
    c.commit()


def apply(c, client, graph: dict) -> bool:
    """Your chosen text encoders and VAEs into a workflow (an API graph), in place of the versions it names. True when
    something changed."""
    picks = chosen(c) if c is not None else {}
    if not picks or client is None:
        return False
    changed = False
    for n in graph.values():
        keys = LOADERS.get(n.get("class_type")) if isinstance(n, dict) else None
        for key in keys or ():
            v = n["inputs"].get(key)
            if not isinstance(v, str):
                continue
            have = client.combo(n["class_type"], key)
            g = group_of(v, have)
            use = picks.get(g) if g else None
            if use and use != v and use in have:
                n["inputs"][key] = use
                changed = True
    return changed
