"""What a job is sorted, grouped and searched by, as columns of job_info: taken from its summary once, so the
database orders and pages the Queue's list (a sort was worked out in Python over every job: ten seconds for 35,000).

Each column holds a value as the job's files say it, never a name the user gave (an alias): names change, and a list
sorted by name ranks the few distinct values of a column when asked (queue._ranked), then lets the database order
the rows by that rank. No imports from the app: the migration that fills these columns uses this module too."""
from __future__ import annotations

import json

COLS = ("d_prompt", "d_model", "d_loras", "d_size", "d_settings", "d_seed", "d_key", "d_family", "d_source", "d_text", "d_hash")
PLAIN = ("d_text",)  # read beside a job's other columns, never looked up by: no index
SEED = "{:020d}"  # a seed as text that sorts as the number does (a seed can be past what the database holds as a number)


def _j(v) -> str:
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def dims(info: dict, source: str | None) -> tuple:
    """A job's values for COLS, from its summary (queue._parse) and where it was queued from."""
    loras = [l.get("short") for l in info.get("lora_files") or []] if "lora_files" in info else [l.get("name") for l in info.get("loras") or []]
    model = info.get("model_file") if "model_file" in info else info.get("model")
    seed = info.get("seed")
    h = info.get("prompt_hash")
    key = info.get("key") or {}
    src = source or "ComfyShelf"
    said = (info.get("positive"), info.get("negative"), model, *loras, info.get("family_label"), info.get("sampler"), info.get("scheduler"),
            info.get("size"), src, seed, h and f"#{h}")
    return (_j([h or "", info.get("positive") or ""]), model or "", _j(loras), info.get("size") or "",
            _j([info.get("steps"), info.get("cfg"), info.get("sampler"), info.get("scheduler")]),
            SEED.format(seed) if isinstance(seed, int) and seed >= 0 else "",  # no seed: first, as a seed of -1 would be
            _j([key.get("model"), key.get("w"), key.get("h"), key.get("steps")]), info.get("family_label") or "", src,
            " ".join(str(x) for x in said if x is not None).casefold(), h or "")
