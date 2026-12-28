"""The import's last stage (notes/design/import.md, section 3): the staged files move into place and the other
install's database is merged into this one, kind by kind. It only adds: nothing of this install is replaced, except
where a question was answered "theirs".

Every step can run again (a stage that stopped half way is started again): a row is added only when it is not here
yet, and a file only when its place is free."""
from __future__ import annotations

import json
import logging
import os
import secrets
import shutil
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from .. import db, events, export, hashes, model_folders, users
from ..states import IMG, JOB
from . import match
from .paths import under

log = logging.getLogger("comfyshelf.import")


class Merge:
    def __init__(self, s: dict, src: sqlite3.Connection, staging: Callable[[str], Path], manifests: dict[str, list[dict]],
                 report: Callable[[str], None] = lambda step: None):
        self.s, self.src, self.staging, self.manifests, self.report = s, src, staging, manifests, report
        self.c = db.connect()
        self.answers = {q["id"]: q["answer"] for q in s.get("questions", [])}
        self.chosen = s.get("choices", {})
        self.users: dict[int, int | None] = {}
        self.spaces: dict[int, int] = {}
        self.attrs: dict[str, str | None] = {}  # their attribute ids to ours (None: left out)
        self.done: dict[str, int] = {}

    # ------------------------------------------------------------------ helpers
    def columns(self, table: str) -> list[str]:
        """The columns both databases have (the other one was brought up to this version's tables)."""
        mine = [r[1] for r in self.c.execute(f"PRAGMA table_info({table})")]
        theirs = {r[1] for r in self.src.execute(f"PRAGMA table_info({table})")}
        return [c for c in mine if c in theirs]

    def copy_rows(self, table: str, rows, change: Callable[[dict], dict | None] = lambda r: r) -> int:
        """Rows of theirs added here when not here yet (by the table's own keys), each changed first (None: left out)."""
        n = 0
        for r in rows:
            r = change(dict(r))
            if r is None:
                continue
            cols = ",".join(r)
            n += self.c.execute(f"INSERT OR IGNORE INTO {table} ({cols}) VALUES ({','.join('?' * len(r))})", tuple(r.values())).rowcount  # noqa: S608
        self.c.commit()
        return n

    def answer(self, q: str, default: str) -> str:
        return self.answers.get(q, default)

    # ------------------------------------------------------------------ users and spaces
    def map_people(self) -> None:
        """Their users and spaces to this install's: matched, or added (users ticked); else every image goes into
        one space here (the one chosen, root's own unless said)."""
        if not self.chosen.get("users"):
            into = self.s.get("into") or users.own_profile(self.c, users.root(self.c))["id"]
            root = users.root(self.c)["id"]
            self.users = {r["id"]: (root if r["role"] == users.ROOT else None) for r in self.src.execute("SELECT id, role FROM users")}
            self.spaces = {r["id"]: into for r in self.src.execute("SELECT id FROM profiles")}
            return
        same = self.answer("users", "same") == "same"
        self.users = match.users(self.src, same)
        added = 0
        for r in self.src.execute("SELECT * FROM users WHERE role = 'user' ORDER BY id"):
            if self.users.get(r["id"]) is None:
                self.users[r["id"]] = self._add_user(dict(r))
                added += 1
        found = match.spaces(self.src, same)
        own = {r["owner"]: r["id"] for r in self.c.execute("SELECT id, owner FROM profiles WHERE owner IS NOT NULL")}
        for r in self.src.execute("SELECT * FROM profiles"):
            if found.get(r["id"]) is not None:
                self.spaces[r["id"]] = found[r["id"]]
            elif r["owner"] is not None and own.get(self.users.get(r["owner"])) is not None:
                self.spaces[r["id"]] = own[self.users[r["owner"]]]
            elif r["owner"] is None:
                self.spaces[r["id"]] = self._add_space(r["name"])
        for r in self.src.execute("SELECT user_id, profile_id FROM user_profiles"):
            u, p = self.users.get(r["user_id"]), self.spaces.get(r["profile_id"])
            if u is not None and p is not None:
                self.c.execute("INSERT OR IGNORE INTO user_profiles (user_id, profile_id) VALUES (?, ?)", (u, p))
        self.c.commit()
        self.done["users"] = added

    def _free(self, test: Callable[[str], bool], name: str) -> str:
        if not test(name):
            return name
        n = 2
        while test(f"{name} ({n})"):
            n += 1
        return f"{name} ({n})"

    def _add_user(self, r: dict) -> int:
        """A user of theirs, with their password: the name taken, it becomes "Ana (2)"."""
        name = self._free(lambda x: bool(users.user_by_name(self.c, x)) or x.lower() in (users.ROOT, users.GUEST), r["name"])
        slug = self._free(lambda x: bool(self.c.execute("SELECT 1 FROM profiles WHERE slug = ?", (users.own_slug(x),)).fetchone()), name)
        cur = self.c.execute("INSERT INTO users (name, role, pw_hash, key, must_set, disabled, created_at, can_download) VALUES (?, 'user', ?, ?, ?, ?, ?, ?)",
                             (name, r["pw_hash"], secrets.token_hex(32), r["must_set"], r["disabled"], r["created_at"], r.get("can_download") or 0))
        if r.get("can_download"):  # (what root let them do there, as it is kept here: limits.py)
            self.c.execute("INSERT OR REPLACE INTO user_limits (user, what, may) VALUES (?, 'download', 1)", (cur.lastrowid,))
        uid = cur.lastrowid
        self.c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (?, ?, ?, ?)", (users.own_slug(slug), name, uid, time.time()))
        self.c.commit()
        return uid

    def _add_space(self, name: str) -> int:
        taken = lambda x: bool(self.c.execute("SELECT 1 FROM profiles WHERE lower(name) = lower(?) OR slug = ?", (x, users.slug_of(x))).fetchone())  # noqa: E731
        name = self._free(taken, name)
        cur = self.c.execute("INSERT INTO profiles (slug, name, owner, created_at) VALUES (?, ?, NULL, ?)", (users.slug_of(name), name, time.time()))
        self.c.commit()
        return cur.lastrowid

    def folder_of(self, space: int) -> Path:
        p = dict(self.c.execute("SELECT * FROM profiles WHERE id = ?", (space,)).fetchone())
        return users.folder(export.roots()["images"], p)

    # ------------------------------------------------------------------ images
    def images(self, trash: bool = False) -> None:
        """Each image of theirs into the space it maps to: from what was fetched, or a copy of the same picture here.
        One already in that space is not added again. Its details come with it, as they were made there."""
        kind = "trash" if trash else "images"
        root = export.roots()["images"]
        if root is None:
            return
        state = IMG.TRASHED if trash else IMG.PRESENT
        theirs = {(r["sha256"], r["slug"]): dict(r) for r in self.src.execute(
            "SELECT i.*, p.slug AS slug FROM images i JOIN profiles p ON p.id = i.profile WHERE i.missing = ?", (state,))}
        cols = [c for c in self.columns("images") if c != "id"]  # its job too: what links it to its artifacts (a UUID)
        told, batch, n = events.Batch(), root / ".trash" / time.strftime("import-%Y%m%d-%H%M%S"), 0
        for f in self.manifests.get(kind, []):
            r = theirs.get((f["sha256"], f["space"]))
            space = self.spaces.get(r["profile"]) if r else None
            if r is None or space is None:
                continue
            if self.c.execute("SELECT 1 FROM images WHERE sha256 = ? AND profile = ? AND missing IN (?, ?)", (f["sha256"], space, IMG.PRESENT, IMG.TRASHED)).fetchone():
                continue
            parts = f["path"].split("/")
            if parts[0] == ".trash":
                parts = parts[1:]
            rest = Path(*parts[1:]) if parts[0] == f["space"] and len(parts) > 1 else Path(*parts)
            place = under(self.folder_of(space), rest.as_posix())
            dest = _free_path(batch / place.name if trash else place)
            if not self._bring(under(self.staging(kind), f["path"]), f["sha256"], dest):
                continue
            st = dest.stat()
            row = {k: r[k] for k in cols} | {"path": str(dest), "size": st.st_size, "mtime_ns": st.st_mtime_ns, "missing": state,
                                             "profile": space, "first_seen": time.time(), "last_seen": time.time(),
                                             "origin": str(place) if trash else None, "trashed": r["trashed"] if trash else None}
            cur = self.c.execute(f"INSERT INTO images ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))  # noqa: S608
            if r["prompt_hash"]:
                p = self.src.execute("SELECT text, negative, first_seen FROM prompts WHERE profile = ? AND hash = ?", (r["profile"], r["prompt_hash"])).fetchone()
                if p:
                    self.c.execute("INSERT OR IGNORE INTO prompts (profile, hash, text, negative, first_seen) VALUES (?, ?, ?, ?, ?)",
                                   (space, r["prompt_hash"], p["text"], p["negative"], p["first_seen"]))
            self.c.commit()
            if not trash:
                told.add("image.arrived", space, id=cur.lastrowid, sha=r["sha256"], prompt_hash=r["prompt_hash"], gen_sig=r["gen_sig"], job=None)
            n += 1
            if n % 100 == 0:
                told.flush()
                self.report(kind)
        told.flush()
        self.done[kind] = n

    def _bring(self, staged: Path, sha: str, dest: Path) -> bool:
        """The picture to dest: the fetched file moved there, else a copy of the same picture already here."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        if staged.is_file():
            _move(staged, dest)
            return True
        for r in self.c.execute("SELECT path FROM images WHERE sha256 = ? AND missing IN (?, ?)", (sha, IMG.PRESENT, IMG.TRASHED)):
            if Path(r["path"]).is_file():
                shutil.copy2(r["path"], dest)
                return True
        return False

    # ------------------------------------------------------------------ details
    def details(self) -> None:
        """Their collections, tags, stars and attributes, prompt names and notes: on the images and prompts here in
        the space they map to. Several values are combined; one value that differs follows question 2."""
        self._attribute_defs()
        theirs_win = self.answer("details", "ours") == "theirs"
        present = lambda p, sha: self.c.execute("SELECT 1 FROM images WHERE profile = ? AND sha256 = ?", (p, sha)).fetchone()  # noqa: E731
        n = 0
        for r in self.src.execute("SELECT * FROM attribute_values"):
            p, attr = self.spaces.get(r["profile"]), self.attrs.get(r["attr"], r["attr"])
            if p is None or attr is None or (r["kind"] == "image" and not present(p, r["target"])):
                continue
            key = (p, attr, r["kind"], r["target"])
            if not match.many(r["attr"], self.src):
                ours = [x[0] for x in self.c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = ? AND kind = ? AND target = ?", key)]
                if ours and (r["value"] in ours or not theirs_win):
                    continue
                if ours:
                    self.c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = ? AND target = ?", key)
            if r["kind"] == "prompt":  # the prompt, known to the space, with its text
                q = self.src.execute("SELECT text, negative, first_seen FROM prompts WHERE profile = ? AND hash = ?", (r["profile"], r["target"])).fetchone()
                if q:
                    self.c.execute("INSERT OR IGNORE INTO prompts (profile, hash, text, negative, first_seen) VALUES (?, ?, ?, ?, ?)", (p, r["target"], *q))
            n += self.c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, ?, ?, ?, ?)",
                                (*key, r["value"], r["at"])).rowcount
        self.c.commit()
        for table, col in (("aliases", "alias"), ("notes", "note")):
            for r in self.src.execute(f"SELECT * FROM {table}"):  # noqa: S608 - fixed names
                u = 0 if r["user"] == 0 else self.users.get(r["user"])
                if u is None:
                    continue
                ours = self.c.execute(f"SELECT {col} FROM {table} WHERE kind = ? AND name = ? AND user = ?", (r["kind"], r["name"], u)).fetchone()  # noqa: S608
                if ours is None or (theirs_win and ours[0] != r[col]):
                    self.c.execute(f"INSERT OR REPLACE INTO {table} (kind, name, {col}, user) VALUES (?, ?, ?, ?)", (r["kind"], r["name"], r[col], u))  # noqa: S608
                    n += 1
        self.c.commit()
        self.done["details"] = n

    def _attribute_defs(self) -> None:
        """Attributes root defined there: a new one comes over; one of the same id with another type keeps this
        install's (their values left out), or comes over as "Style (2)" (question 3)."""
        here = {r["id"]: json.loads(r["def"]) for r in self.c.execute("SELECT id, def FROM attribute_defs")}
        differ = set(match.differing_attributes(self.src))
        theirs_win = self.answer("attributes", "ours") == "theirs"
        for r in self.src.execute("SELECT id, def, at FROM attribute_defs"):
            if r["id"] not in here:
                self.c.execute("INSERT INTO attribute_defs (id, def, at) VALUES (?, ?, ?)", (r["id"], r["def"], r["at"]))
            elif r["id"] in differ and theirs_win:
                d = json.loads(r["def"])
                new = self._free(lambda x: x in here, r["id"]).replace(" (", "_").rstrip(")")
                d["label"] = f"{d.get('label', r['id'])} (2)"
                self.c.execute("INSERT OR IGNORE INTO attribute_defs (id, def, at) VALUES (?, ?, ?)", (new, json.dumps(d), r["at"]))
                self.attrs[r["id"]] = new
            elif r["id"] in differ:
                self.attrs[r["id"]] = None
        self.c.commit()

    # ------------------------------------------------------------------ what took GPU time
    def inspections(self) -> None:
        cols = self.columns("inspections")
        n = self.copy_rows("inspections", self.src.execute(f"SELECT {','.join(cols)} FROM inspections"),  # noqa: S608
                           lambda r: r | {"profile": self.spaces[r["profile"]]} if self.spaces.get(r["profile"]) is not None else None)
        for table in ("scores", "looks"):
            cols = self.columns(table)
            n += self.copy_rows(table, self.src.execute(f"SELECT {','.join(cols)} FROM {table}"))  # noqa: S608
        self.done["inspections"] = n

    def artifacts(self) -> None:
        """What their jobs kept along the way (artifacts.py), for the images that came: each file into this output
        folder's .artifacts/, where it was there, and its row with the path here and the space it maps to. An
        artifact already here (the same job and content) is not added again."""
        root = export.roots()["images"]
        if root is None:
            return
        rows = {r["id"]: dict(r) for r in self.src.execute("SELECT * FROM artifacts")}
        cols = [c for c in self.columns("artifacts") if c != "id"]
        n = 0
        for f in self.manifests.get("artifacts", []):
            r = rows.get(f.get("id"))
            space = self.spaces.get(r["profile"]) if r else None
            if r is None or space is None:
                continue
            if self.c.execute("SELECT 1 FROM artifacts WHERE job = ? AND sha256 = ?", (r["job"], f["sha256"])).fetchone():
                continue
            dest, staged = under(root, f["path"]), under(self.staging("artifacts"), f["path"])
            if dest.exists() and not (staged.is_file() or hashes.of_file(dest) == f["sha256"]):
                dest = _free_path(dest)  # another file by that name: both kept
            if staged.is_file():
                dest.parent.mkdir(parents=True, exist_ok=True)
                _move(staged, dest)
            elif not dest.is_file():
                continue  # neither fetched nor here
            row = {k: r[k] for k in cols} | {"path": str(dest), "profile": space, "sha256": f["sha256"]}
            self.c.execute(f"INSERT INTO artifacts ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))  # noqa: S608
            n += 1
        self.c.commit()
        self.done["artifacts"] = n

    def rewrites(self) -> None:
        """The prompt helper's finished rewrites, with the corrections made to them: later rewrites in the space they
        map to learn from them. One already here (the same request and prompt) is not added again."""
        cols = [c for c in self.columns("prompt_rewrites") if c not in ("id", "job")]
        n = 0
        for r in self.src.execute("SELECT * FROM prompt_rewrites WHERE state = 'done'"):
            space = self.spaces.get(r["profile"])
            if space is None or self.c.execute("SELECT 1 FROM prompt_rewrites WHERE profile = ? AND style = ? AND source = ? AND final IS ?",
                                               (space, r["style"], r["source"], r["final"])).fetchone():
                continue
            row = {k: r[k] for k in cols} | {"profile": space}
            self.c.execute(f"INSERT INTO prompt_rewrites ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))  # noqa: S608
            n += 1
        self.c.commit()
        self.done["rewrites"] = n

    def times(self) -> None:
        cols = self.columns("durations")
        self.done["times"] = self.copy_rows("durations", self.src.execute(f"SELECT {','.join(cols)} FROM durations"))  # noqa: S608

    # ------------------------------------------------------------------ files
    def files(self, kind: str, question: str) -> None:
        """Models, workflows, templates, uploads: each fetched file into its place. One whose name is taken here by
        another file keeps both (question 4 or 5): theirs gets a suffix."""
        to = export.roots().get(kind)
        staged = self.staging(kind)
        if to is None or not staged.is_dir():
            return
        n = 0
        here: dict[tuple[str, str], list[Path]] = {}  # models: the files of each kind here by name, in any folder
        if kind == "models":
            for p in to.rglob("*"):
                if p.is_file() and len(p.relative_to(to).parts) > 1:
                    here.setdefault((p.relative_to(to).parts[0], p.name.lower()), []).append(p)
        for f in self.manifests.get(kind, []):
            src = under(staged, f["path"])
            if not src.is_file():
                continue
            parts = f["path"].split("/")
            if any(model_folders.same_file(src, p) for p in here.get((parts[0], parts[-1].lower()), [])):
                continue  # the same model is here already, maybe in another folder (its family's): not a second copy
            dest = under(to, f["path"])
            if dest.exists():
                if self.answer(question, "both") == "skip":
                    continue
                dest = _free_path(dest, "-imported")
            dest.parent.mkdir(parents=True, exist_ok=True)
            _move(src, dest)
            n += 1
        if kind == "models":
            try:
                if model_folders.tidy(to, self.c):  # what came into a kind's folder, into its family's folder
                    from .. import manager
                    manager._engines_look_again()
            except Exception:  # noqa: BLE001 - the models stay where they came; the next start puts them in place
                log.exception("putting imported models into their family's folder")
            cols = self.columns("model_info")
            self.copy_rows("model_info", self.src.execute(f"SELECT {','.join(cols)} FROM model_info"))  # noqa: S608
        self.done[kind] = n

    def packs(self) -> None:
        """Their node packs on this install's list: a missing one added, one at another version as question 6 says.
        The Manager's Apply builds them in."""
        from ..manager import Pack, _norm, read_packs, write_packs
        head, mine = read_packs()
        by = {_norm(p.url): p for p in mine}
        theirs_win, n = self.answer("packs", "ours") == "theirs", 0
        for p in self.s.get("packs", []):
            here = by.get(_norm(p["url"]))
            if here is None:
                mine.append(Pack(p["url"], p["commit"], [f"# imported from {self.s.get('address', 'another ComfyShelf')}"]))
                n += 1
            elif here.commit != p["commit"] and theirs_win:
                here.commit = p["commit"]
                n += 1
        if n:
            write_packs(head, mine)
        self.done["packs"] = n

    def queue(self) -> None:
        """Their waiting jobs, at the end of this queue, in their order."""
        from .. import jobqueue
        cols = [c for c in self.columns("queue") if c not in ("engine", "pin", "skips", "why", "retried", "care", "started_at", "finished_at", "error")]
        last = self.c.execute("SELECT COALESCE(MAX(position), 0) FROM queue").fetchone()[0]
        root = users.root(self.c)["id"]
        rows = self.src.execute(f"SELECT {','.join(cols)} FROM queue WHERE state = ? ORDER BY position", (JOB.WAITING,)).fetchall()  # noqa: S608
        n = 0
        for i, r in enumerate(rows, 1):
            space = self.spaces.get(r["profile"])
            if space is None:
                continue
            row = dict(r) | {"position": last + i, "profile": space, "user": self.users.get(r["user"]) or root, "source": "import"}
            n += self.c.execute(f"INSERT OR IGNORE INTO queue ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values())).rowcount  # noqa: S608
        self.c.commit()
        if n:
            jobqueue.queued(self.c)
        self.done["queue"] = n

    # ------------------------------------------------------------------ all of it
    def run(self) -> dict[str, int]:
        steps: list[tuple[str, Callable[[], None]]] = [("users", self.map_people)]
        on = lambda k: bool(self.chosen.get(k))  # noqa: E731
        if on("images"):
            steps.append(("images", self.images))
        if on("trash"):
            steps.append(("trash", lambda: self.images(trash=True)))
        if on("artifacts"):
            steps.append(("artifacts", self.artifacts))
        if on("details"):
            steps.append(("details", self.details))
        if on("rewrites"):
            steps.append(("rewrites", self.rewrites))
        if on("inspections"):
            steps.append(("inspections", self.inspections))
        if on("models"):
            steps.append(("models", lambda: self.files("models", "models")))
        if on("workflows"):
            steps += [("workflows", lambda: self.files("workflows", "workflows")), ("templates", lambda: self.files("templates", "templates"))]
        if on("uploads"):
            steps.append(("uploads", lambda: self.files("uploads", "uploads")))
        if on("packs"):
            steps.append(("packs", self.packs))
        if on("times"):
            steps.append(("times", self.times))
        if on("queue"):
            steps.append(("queue", self.queue))
        for name, step in steps:
            self.report(name)
            step()
        return self.done


def _move(src: Path, dest: Path) -> None:
    try:
        os.rename(src, dest)
    except OSError:  # another disk
        shutil.move(str(src), str(dest))


def _free_path(p: Path, mark: str = "~") -> Path:
    """p, or the first of p~2, p~3... (p-imported, p-imported-2...) not taken."""
    if not p.exists():
        return p
    n = 1 if mark != "~" else 2
    while True:
        q = p.with_name(f"{p.stem}{mark}{'' if n == 1 else n}{p.suffix}" if mark != "~" else f"{p.stem}~{n}{p.suffix}")
        if not q.exists():
            return q
        n += 1
