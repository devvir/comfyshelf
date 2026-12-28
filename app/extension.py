"""What an extension may use of ComfyShelf's server. An extension imports this and nothing else of the app:

    from app.extension import APIRouter, database, library, may

Every name here is a promise (docs/dev/extensions.md lists them). One that changes or goes raises extensions.API, and
extensions made for the one before are switched off with a sentence saying so. Something missing is added here, on
purpose."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from . import events, may, media, needs
from .attributes import Attribute, Hooks, Module, Show, Type
from .attributes.kit import attribute
from .attributes.types.text import by_name
from .choosing import GenError as Refused  # what a kind of work raises when it cannot be done, with a sentence for the user
from .db import connect as database
from .kinds import Kind  # a kind of file the library holds, added with a KINDS list (app/kinds.py)
from .orders import Outcome
from .services import forward  # a request passed on to a service of the extension's own (app/services.py)
from . import texts
from .texts import Entry as TextEntry
from .texts import Field as TextField
from .texts import Texts
from .workers import Loop

__all__ = ["APIRouter", "Attribute", "BaseModel", "HTTPException", "Hooks", "Kind", "Loop", "Module", "Outcome", "Refused", "Request", "Response", "Show", "TextEntry", "TextField", "Texts", "Type", "attribute",
           "by_name", "database", "events", "forward", "library", "may", "media", "needs", "others", "queue", "spaces", "templates", "texts", "writing"]


class others:  # noqa: N801
    """The other extensions: what one offers is what it names OFFERS. An extension that asks names the other in its
    manifest, under "requires" (it cannot work without) or "uses" (it does more with)."""

    @staticmethod
    def get(id: str):
        """What the extension offers, to be asked each time it is needed. None: it is switched off, not installed, or does
        not run. One that is required is always there while the asking one runs."""
        from . import extensions
        return extensions.offered(id)


class library:  # noqa: N801 - used as a module is: library.file(id)
    """The files of the space the request is in."""

    @staticmethod
    def file(id: int):
        """A file's row (path, sha256, prompt_hash, width, height, job...): one of the gallery, or one of an extension's own
        (pictures). 404 when this space has no such file."""
        from . import users
        from .states import IMG
        r = database().execute(f"SELECT * FROM images WHERE id = ? AND profile = ? AND missing IN ({IMG.PRESENT}, {IMG.OWNED})", (id, users.profile_id())).fetchone()
        if r is None:
            raise HTTPException(404, "That file is no longer in the gallery.")
        return r

    @staticmethod
    def has(path) -> bool:
        """Whether a file, by where it is, is of the space the request is in."""
        from . import users
        return database().execute("SELECT 1 FROM images WHERE path = ? AND profile = ? LIMIT 1", (str(path), users.profile_id())).fetchone() is not None

    @staticmethod
    def folders() -> tuple[Path, Path]:
        """The output folder, and the one new files wait in until they are filed (arrivals): the only two the gallery's
        files are in."""
        from . import context
        return context.settings.scan_dirs[0], context.settings.staging_dir

    @staticmethod
    def arrivals() -> Path:
        """Where a program puts a finished file for it to be filed into the space the request is in."""
        from . import context, users
        slug = database().execute("SELECT slug FROM profiles WHERE id = ?", (users.profile_id(),)).fetchone()["slug"]
        return context.settings.staging_dir / slug

    @staticmethod
    def files(ids) -> dict:
        """Those of these files that are in the gallery, or an extension's own: {id: row}, whatever their space (the caller
        knows whose they are)."""
        from .states import IMG
        ids = list(ids)
        return {r["id"]: r for i in range(0, len(ids), 500) for r in database().execute(
            f"SELECT id, sha256, path, kind, profile FROM images WHERE missing IN ({IMG.PRESENT}, {IMG.OWNED}) AND id IN ({','.join('?' * len(ids[i:i + 500]))})", ids[i:i + 500])}

    @staticmethod
    def made_by(jobs) -> dict:
        """The file each of these jobs made, for those that are here: {job: row}. One that left the gallery to be a part of a
        result (library.gather) has a row too, with artifact set: its id is the artifact's, not a file's."""
        from .states import IMG
        jobs, out = list(jobs), {}
        for i in range(0, len(jobs), 500):
            for r in database().execute(f"SELECT id, sha256, path, kind, job FROM images WHERE missing = {IMG.PRESENT} AND job IN ({','.join('?' * len(jobs[i:i + 500]))}) ORDER BY id", jobs[i:i + 500]):
                out.setdefault(r["job"], r)
            for r in database().execute(f"SELECT id, sha256, path, profile, source_job FROM artifacts WHERE kind = 'part' AND source_job IN ({','.join('?' * len(jobs[i:i + 500]))}) ORDER BY id", jobs[i:i + 500]):
                out.setdefault(r["source_job"], {"id": r["id"], "sha256": r["sha256"], "path": r["path"], "kind": media.kind(r["path"]), "job": r["source_job"], "profile": r["profile"], "artifact": True})
        return out

    @staticmethod
    def gather(job: str, parts, stay: bool = False, clear: bool = False) -> int:
        """The files a result was joined from, made its artifacts, in this order: (the job that made it, its label) each. job:
        the result's (library.join). They leave the gallery, or stay there too (stay). One that was a part already and is in the gallery stays there, unless clear is set. HOLDS says while it is needed whatever
        happens to the result."""
        from . import artifacts, context, users
        return artifacts.gather(database(), context.settings, job, list(parts), users.profile_id(), stay, clear)

    @staticmethod
    def back(jobs) -> None:
        """What was made by these jobs and is a part of a result, back in the gallery, where it was."""
        from . import artifacts, context, users
        for j in jobs:
            for (aid,) in database().execute("SELECT id FROM artifacts WHERE kind = 'part' AND source_job = ? AND profile = ?", (j, users.profile_id())).fetchall():
                artifacts.restore(database(), context.settings, aid)

    @staticmethod
    def show(jobs) -> None:
        """What was made by these jobs and is a part of a result, in the gallery too: the result keeps it."""
        from . import artifacts, context, users
        for j in jobs:
            r = database().execute("SELECT id FROM artifacts WHERE kind = 'part' AND source_job = ? AND profile = ? LIMIT 1", (j, users.profile_id())).fetchone()
            if r:
                iid = artifacts.to_gallery(database(), context.settings, r["id"])
                database().execute("UPDATE images SET job = ? WHERE id = ? AND job IS NOT ?", (j, iid, j))
                database().commit()

    @staticmethod
    def tag(ids, add, remove=()) -> None:
        """Files given these tags beside those they have, their prompt's included. remove: tags taken from them."""
        import json

        from . import labels, users
        from .attributes import storage
        c, profile, without, done = database(), users.profile_id(), {t.lower() for t in remove}, []
        for i in ids:
            r = c.execute(f"SELECT sha256, {storage.as_json('tags', True)} AS tags FROM images WHERE id = ? AND profile = ?", (i, profile)).fetchone()
            if r is None:
                continue
            had = json.loads(r["tags"])
            now = labels.clean_tags([t for t in had if t.lower() not in without] + list(add))
            if now != had:
                labels.set_images(c, [r["sha256"]], tags=now, profile=profile)
                done.append(i)
        c.commit()
        if done:
            events.emit("image.changed", profile, ids=done, prompts=[], what="tags")

    @staticmethod
    def url(kind: str, file) -> str:
        """The address of a file (kind: file) or of its thumbnail (thumb), from its row."""
        from .db import media_url
        if "artifact" in file.keys():
            return f"/api/artifacts/{file['id']}/{kind}?v={file['sha256'][:12]}"
        return media_url(kind, file["id"], file["sha256"])

    @staticmethod
    def box(value):
        """A part of a picture, as [left, top, width, height] in shares of its size, made to fit in it. None: all of it."""
        from . import cutting
        return cutting.box_of(value)

    @staticmethod
    def part(file, box, size: int = 384) -> bytes:
        """A part of a picture (box), small, as a WebP: to show it."""
        from . import cutting
        return cutting.preview(file["path"], box, size)

    @staticmethod
    def trash(file) -> None:
        """A file to the trash of the space the work is for."""
        from . import context, trash, users
        trash.delete(database(), context.settings, users.profile_id(), [(file["id"], file["sha256"])])

    @staticmethod
    def metadata(path: str, prompt: str) -> dict[str, str]:
        """What a file says it was made with, with this as its prompt: for a file made from it (library.join)."""
        from .routes.applying import described
        return described(path, prompt)

    @staticmethod
    def beside(path, word: str):
        """A free name for a file made from this one, in its folder: "clip trimmed.mp4"."""
        from pathlib import Path

        from .replacing import beside
        return beside(Path(path), word)

    @staticmethod
    def join(parts, fit: str = "crop", name: str | None = None, metadata: dict[str, str] | None = None, job: str | None = None, like: str | None = None) -> int:
        """Videos one after another as a new one beside the first, which gives it what it was given (tags, stars...).
        parts: (id, or a row of made_by, start, end) each, in seconds, None for the video's own start or end. fit: how a video of another
        size than the first is made to fit, crop or bars. name: the file's. metadata: what it says it was made with, in
        place of the first's. job: a name for what its artifacts are found by (library.gather). like: the hash of the file whose
        stars and tags it is given, in place of the first's. The new file's id. ValueError, with a sentence, for what cannot be."""
        from . import users
        from .merging import merge
        which = lambda f: f if isinstance(f, int) else f"artifact:{f['id']}" if "artifact" in f.keys() else f["id"]  # noqa: E731
        return merge(database(), users.profile_id(), [(which(f), start, end) for f, start, end in parts], fit, name, metadata, job, like)

    @staticmethod
    def take_place(id: int, new, label: str, keep: bool = False) -> int:
        """A new file in the place of one of the library's, which is kept as its artifact under this label, and in the
        gallery too when keep is set. The new file's id."""
        from . import context
        from .replacing import take_place
        return take_place(database(), context.settings, id, new, label, keep)


class pictures:  # noqa: N801
    """Pictures that are the extension's own (app/owned.py): kept and read like any picture (library.file, library.url,
    library.part, templates.job take their ids), and not in the gallery. owner: the extension's id."""

    NotKept = None  # set below: why a picture was not kept, as a sentence

    @staticmethod
    def keep(owner: str, name: str, data: bytes) -> int:
        """A picture from the user's device, kept as the extension's. Its id. Raises pictures.NotKept."""
        from . import context, owned, users
        return owned.keep(database(), context.settings, users.profile_id(), owner, name, data)

    @staticmethod
    def copy(owner: str, id: int) -> int | None:
        """A picture of the gallery made the extension's own too: another picture from then on (the gallery's stays, and
        each has a life of its own). Its id; one that is the extension's already is itself. None: no such picture."""
        from . import context, owned, users
        return owned.copy(database(), context.settings, users.profile_id(), owner, id)

    @staticmethod
    def of(owner: str, limit: int = 200) -> list:
        """The extension's pictures in the space the request is in, the newest first: rows (id, sha256, path, width, height)."""
        from . import owned, users
        return owned.of(database(), users.profile_id(), owner, limit=limit)

    @staticmethod
    def drop(owner: str, id: int) -> bool:
        """One of the extension's pictures gone for good."""
        from . import owned, users
        return owned.drop(database(), users.profile_id(), owner, id)


def _not_kept():
    from . import owned
    return owned.NotKept


pictures.NotKept = _not_kept()


class spaces:  # noqa: N801
    """Who a request is from, and the space it is in."""

    @staticmethod
    def current() -> int:
        from . import users
        return users.profile_id()

    @staticmethod
    def user() -> int | None:
        from . import users
        w = users.current()
        return w.user["id"] if w else None

    @staticmethod
    def being(user: int | None, space: int):
        """With this, work done later is this user's, in this space: with spaces.being(user, space): ..."""
        from . import users
        return users.being(database(), user, space)


class queue:  # noqa: N801
    """The queue. Asking for work is a put: it is written down and answered, and the jobs are made behind (ORDERS)."""

    @staticmethod
    def ask(kind: str, ids: list[int], request: dict, front: bool = False) -> dict:
        """Work of a kind of ORDERS, for these ids. What the page's `asked` says of it: sent, adding, failed, reasons."""
        from . import orders
        return orders.ask(database(), kind, ids, request, front) if ids else orders.NOTHING

    @staticmethod
    def asked(kind: str, key: str, value) -> bool:
        """Whether work of a kind, asked with this in its request, is still being made into jobs."""
        return database().execute("SELECT 1 FROM orders WHERE kind = ? AND json_extract(request, ?) = ? LIMIT 1", (kind, f"$.{key}", value)).fetchone() is not None

    @staticmethod
    def send(jobs: list) -> list[str]:
        """Jobs (templates.job) in the queue, in their order. Their ids."""
        from . import sending
        return list(sending.queue(database(), jobs)[0].values())

    @staticmethod
    def states(jobs) -> dict[str, dict]:
        """How each of these jobs is doing, those the queue still knows: {job: {state: waiting, running, done, failed or
        cancelled, error, ended: when}}."""
        from .states import JOB
        jobs, says = list(jobs), {JOB.WAITING: "waiting", JOB.RUNNING: "running", JOB.DONE: "done", JOB.FAILED: "failed"}
        return {r["id"]: {"state": says.get(r["state"], "cancelled"), "error": r["error"], "ended": r["finished_at"]}
                for i in range(0, len(jobs), 500) for r in database().execute(
                    f"SELECT id, state, error, finished_at FROM queue WHERE id IN ({','.join('?' * len(jobs[i:i + 500]))})", jobs[i:i + 500])}

    @staticmethod
    def cancel(jobs: list[str]) -> None:
        """These jobs cancelled. The engine is told beside, never waited for."""
        from . import context, jobqueue
        if jobs:
            jobqueue.cancel(database(), context.comfy_client, jobs, wait=False)


class templates:  # noqa: N801
    """Templates as makers of jobs."""

    @staticmethod
    def of_scenes(path: str) -> int:
        """The most pictures a template takes, one that makes scenes: several pictures, a Prompt and a length in Seconds.
        Refused, for one that does not."""
        from .routes.applying import takes_scenes
        return takes_scenes(path)

    @staticmethod
    def for_scenes() -> dict[str, list[dict]]:
        """The templates a scene of a movie can be made with, by what it starts from: the pictures of who is in it (refs), words
        (words) or its first picture (still). Each: {path, title, mine: it is one of the user's, settings: their names}."""
        import json

        from . import converting
        from . import templates as every
        from .routes.applying import _box
        out: dict[str, list[dict]] = {"refs": [], "words": [], "still": []}
        for g in every.index():
            for t in g["templates"]:
                f = every.file(t["path"])
                try:
                    wf = json.loads(f.read_text()) if f else {}
                    found, kind = _box(wf), converting.kind_of(wf)
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    continue
                names = [i["name"] for i in found[0].get("inputs") or [] if i.get("widget")] if found else []
                if "Prompt" not in names:
                    continue
                how = "refs" if t.get("together") and t.get("scenes") and "Seconds" in names else {"t2v": "words", "i2v": None if t.get("together") else "still"}.get(kind)
                if how:
                    out[how].append({"path": t["path"], "title": t["title"], "mine": not every.ours(t["path"]), "settings": names})
        return out

    @staticmethod
    def job(path: str, pictures: list[int], values: dict, seed: int, task: str, also=None, boxes: list | None = None, shape: float | None = None,
            alone: tuple[int, ...] = ()):
        """One job of a template that makes one thing of these pictures, or of words alone (no pictures). shape: how wide for how
        high it is made, where the template has a width and a height. boxes: for each, the part of it to use
        (library.box), or None for all of it. alone: those (0, 1...) whose people are cut out of the picture first, so what is behind them is
        not seen, where the template can. values: its settings, by name. task: what the Queue calls it. also(id): written together with the job. Refused, with a sentence, when it cannot be."""
        from . import comfy, context, cutting
        from .routes import applying
        files = library.files(pictures) if boxes and any(boxes) else {}
        body = applying.ApplyIn(path=path, image_ids=pictures, values=values, seeds=applying.Seeds(mode="list", spec=str(seed)))
        try:
            cuts = [cutting.cut(context.settings.data_dir, files[p]["path"], files[p]["sha256"], b) if b and p in files else None for p, b in zip(pictures, boxes)] if files else None
            made, _, why = applying.jobs_of(database(), body, groups=[pictures], cuts=cuts, shape=shape, alone=alone)
        except OSError:
            raise Refused("A picture could not be read.") from None
        except HTTPException as e:
            if e.status_code == 503:  # the engine is not answering: tried again later
                raise comfy.ComfyError(str(e.detail)) from None
            raise Refused(str(e.detail)) from None
        if not made:
            raise Refused(next(iter(why), "The job could not be queued."))
        made[0].task, made[0].also = task, also
        return made[0]


class writing:  # noqa: N801
    """The language models that write: the engine's, and those of a language model server (Settings, ComfyUI)."""

    @staticmethod
    def models() -> list[dict]:
        """The language models there are to write with, those to choose first ahead: {file, type, label, here, slow, size
        (billions of parameters, or None)}, and for one that is not here, its url and folder."""
        from . import comfy, context, prompting
        try:
            have = context.comfy_client.combo("CLIPLoader", "clip_name")
        except comfy.ComfyError:
            have = []
        return prompting.writers(have, comfy.on_nvidia(context.comfy_client))

    @staticmethod
    def ask(name: str, instructions: str, text: str, model: dict, length: int = 2000, task: str | None = None, after: str | None = None) -> dict:
        """What a language model (one of models()) writes for this text, told these instructions: a job at the front of
        the queue, or asked of a language model server. {id, job}: no job from a server. The event prompt.rewritten (id) says when it is there. name: what kind of writing it is.
        length: the most tokens it writes. task: what the Queue calls the job (Movie · Scene); none: the prompt helper's name.
        after: the job of the one asked just before, when several are asked together: they are written in that order."""
        from . import prompting, users
        style = prompting.Style(name, name, (), "", instructions)
        return prompting.submit(database(), users.profile_id(), text, style, max_tokens=length, model=(model["file"], model["type"]), task=task, after=after)

    @staticmethod
    def answer(id: int, space: int) -> dict | None:
        """{state: waiting, done or failed, result, error, job}."""
        from . import prompting
        return prompting.get(database(), space, id)

    @staticmethod
    def stop(id: int, space: int) -> None:
        """One being written, stopped."""
        from . import prompting
        from .prompting import servers
        got = prompting.get(database(), space, id)
        if got and got["state"] == "waiting" and not servers.stop(id) and got["job"]:
            queue.cancel([got["job"]])
