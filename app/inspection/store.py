"""What checkers found, kept per image (by content), space and checker; and what the gallery shows of it: the
attributes Checked (clean or flagged) and Flaws, set from every checker's latest result by the rule the run asked
for. What each checker said is in the image's details (of())."""
from __future__ import annotations

import json
import time

from . import BY_ID, Result
from .flaws import known

TABLE = """CREATE TABLE IF NOT EXISTS inspections (   -- what each checker found in an image (app/inspection)
  sha256  TEXT NOT NULL,
  profile INTEGER NOT NULL,
  checker TEXT NOT NULL,
  verdict TEXT NOT NULL,     -- clean | flagged | skipped | failed (it could not look: said says why; it runs again)
  flaws   TEXT,              -- JSON list of flaws.py ids
  said    TEXT,              -- what it said (its reasoning)
  model   TEXT,
  at      REAL,
  settings TEXT,             -- JSON {model, options} it ran with (settings_of): a run with the same ones skips it
  PRIMARY KEY (sha256, profile, checker)
);
CREATE TABLE IF NOT EXISTS inspect_jobs (   -- the runs' jobs: which image, which checkers, which rule
  prompt_id TEXT PRIMARY KEY,
  sha256    TEXT NOT NULL,
  profile   INTEGER NOT NULL,
  checkers  TEXT NOT NULL,   -- JSON {output node id: {checker, model, options}}
  rule      TEXT NOT NULL,   -- any | all
  items     TEXT             -- a job of several images: JSON [[sha256, checkers], ...] (sha256 and checkers: the first's)
);
"""


def settings_of(model: str | None, options: dict) -> str:
    """A checker's settings as kept with its result, so two runs' compare equal when they are the same."""
    return json.dumps({"model": model, "options": options}, sort_keys=True)


def save(c, sha: str, profile: int, checker: str, model: str | None, r: Result, options: dict | None = None) -> None:
    c.execute("INSERT OR REPLACE INTO inspections (sha256, profile, checker, verdict, flaws, said, model, at, settings) VALUES (?,?,?,?,?,?,?,?,?)",
              (sha, profile, checker, r.verdict, json.dumps(list(r.flaws)), r.text, model, time.time(), settings_of(model, options or {})))


def of(c, sha: str, profile: int) -> list[dict]:
    """Every checker's latest result for an image, best checkers first."""
    rows = c.execute("SELECT * FROM inspections WHERE sha256 = ? AND profile = ?", (sha, profile)).fetchall()
    order = {cid: i for i, cid in enumerate(BY_ID)}
    return sorted(({"checker": r["checker"], "label": BY_ID[r["checker"]].label if r["checker"] in BY_ID else r["checker"], "verdict": r["verdict"],
                    "flaws": json.loads(r["flaws"] or "[]"), "said": r["said"] or "", "model": r["model"], "at": r["at"]} for r in rows),
                  key=lambda x: order.get(x["checker"], 99))


def combined(results: list[dict], rule: str) -> tuple[str | None, list[str]]:
    """(Checked, Flaws) from these results: flagged when any checker flags it (rule any), or only when every checker
    that looked flags it (all); None when none looked."""
    looked = [r for r in results if r["verdict"] in ("clean", "flagged")]
    if not looked:
        return None, []
    flagged = [r for r in looked if r["verdict"] == "flagged"]
    hit = bool(flagged) and (rule != "all" or len(flagged) == len(looked))
    return ("flagged", list(known(f for r in flagged for f in r["flaws"]))) if hit else ("clean", [])




def show(c, sha: str, profile: int, rule: str) -> None:
    """The image's Checked and Flaws, from its checkers' latest results."""
    from ..attributes import storage
    checked, flaws = combined(of(c, sha, profile), rule)
    storage.put(c, "checked", profile, "image", [sha], [checked] if checked else [])
    storage.put(c, "flaws", profile, "image", [sha], flaws)
