"""Automatic scores: how good an image looks (the LAION aesthetic predictor, on CLIP ViT-L/14) and how well
it matches its prompt (CLIP similarity). A separate process, at the lowest priority and with few threads,
scores new images in the background, newest first. The CLIP image embedding is kept too, for a model of
your own taste later. Scores are kept by file content, like your stars."""
from __future__ import annotations

import logging
import os
import sys
import time
import urllib.request
from pathlib import Path

from . import db
from .states import IMG

log = logging.getLogger("comfyshelf.scores")

MODEL = "clip-vit-l-14+laion-aesthetic-v2"  # stored with each score: another scorer scores everything again
HEAD_URL = "https://raw.githubusercontent.com/christophschuhmann/improved-aesthetic-predictor/main/sac%2Blogos%2Bava1-l14-linearMSE.pth"
BATCH = 8
IDLE_SECONDS = 20  # nothing to score: look again after this


class ClipScorer:
    """CLIP ViT-L/14 (OpenAI's weights) and the aesthetic predictor's small network on top of its embedding.
    Weights are downloaded once into models_dir (about 1 GB)."""

    def __init__(self, models_dir: Path, threads: int):
        import open_clip
        import torch
        from torch import nn

        torch.set_num_threads(max(1, min(threads, os.cpu_count() or 1)))  # more threads than CPUs: some 25x slower
        torch.set_num_interop_threads(1)
        models_dir.mkdir(parents=True, exist_ok=True)
        self.torch = torch
        self.model, _, self.prep = open_clip.create_model_and_transforms("ViT-L-14", pretrained="openai", cache_dir=str(models_dir))
        self.model.eval()
        self.tok = open_clip.get_tokenizer("ViT-L-14")
        head = models_dir / "sac+logos+ava1-l14-linearMSE.pth"
        if not head.exists():
            urllib.request.urlretrieve(HEAD_URL, head.with_suffix(".part"))
            head.with_suffix(".part").rename(head)

        class Head(nn.Module):  # as the predictor was trained: on the L2-normalized embedding
            def __init__(self):
                super().__init__()
                self.layers = nn.Sequential(nn.Linear(768, 1024), nn.Dropout(0.2), nn.Linear(1024, 128), nn.Dropout(0.2),
                                            nn.Linear(128, 64), nn.Dropout(0.1), nn.Linear(64, 16), nn.Linear(16, 1))

            def forward(self, x):
                return self.layers(x)

        self.head = Head()
        self.head.load_state_dict(torch.load(head, map_location="cpu"))
        self.head.eval()

    def score(self, images: list, prompts: list[str | None]) -> list[tuple[float, float | None, bytes]]:
        """PIL images and their positive prompts -> (aesthetic, prompt match or None, embedding) each."""
        torch = self.torch
        with torch.no_grad():
            e = self.model.encode_image(torch.stack([self.prep(im) for im in images])).float()
            e = e / e.norm(dim=-1, keepdim=True)
            aes = self.head(e).squeeze(1).tolist()
            match: list[float | None] = [None] * len(images)
            have = [i for i, p in enumerate(prompts) if p]
            if have:  # the tokenizer cuts a prompt at CLIP's 77 tokens
                t = self.model.encode_text(self.tok([prompts[i] for i in have])).float()
                t = t / t.norm(dim=-1, keepdim=True)
                for k, i in enumerate(have):
                    match[i] = float((e[i] * t[k]).sum() * 100)
        return [(aes[i], match[i], e[i].half().numpy().tobytes()) for i in range(len(images))]


def score_batch(c, scorer, n: int = BATCH) -> int:
    """Score up to n images that have no score from this scorer, newest first. Returns how many."""
    from PIL import Image

    rows = c.execute(f"""SELECT i.sha256, MIN(i.path) path, MAX(i.positive) positive FROM images i
                        LEFT JOIN scores s ON s.sha256 = i.sha256 AND s.model = ?
                        WHERE i.missing = {IMG.PRESENT} AND s.sha256 IS NULL
                        GROUP BY i.sha256 ORDER BY MAX(i.made_at) DESC LIMIT ?""", (MODEL, n)).fetchall()
    ok, bad = [], []
    for r in rows:
        try:
            with Image.open(r["path"]) as im:
                ok.append((r, im.convert("RGB")))
        except OSError:
            bad.append(r)  # unreadable: recorded without a score, not tried again and again
    now = time.time()
    out = [(r["sha256"], MODEL, a, m, e, now) for (r, _), (a, m, e) in zip(ok, scorer.score([im for _, im in ok], [r["positive"] for r, _ in ok]) if ok else [])]
    out += [(r["sha256"], MODEL, None, None, None, now) for r in bad]
    c.executemany("""INSERT INTO scores (sha256, model, aesthetic, match, emb, at) VALUES (?,?,?,?,?,?)
                         ON CONFLICT (sha256) DO UPDATE SET model = excluded.model, aesthetic = excluded.aesthetic,
                         match = excluded.match, emb = excluded.emb, at = excluded.at""", out)
    c.commit()
    return len(rows)


def _status(c, text: str) -> None:
    db.set_setting(c, "scores_status", text)
    c.commit()


def work(db_path: str, models_dir: str, threads: int) -> None:
    """The background process: lowest priority, few threads; ends when the server that started it does."""
    os.nice(19)
    os.environ["OMP_WAIT_POLICY"] = "PASSIVE"  # waiting threads sleep instead of spinning on cores ComfyUI uses
    os.environ.setdefault("HF_HOME", str(Path(models_dir) / "hf"))  # the container's user may have no writable home
    parent = os.getppid()
    db.init(Path(db_path))
    c = db.connect()
    scorer = None
    while os.getppid() == parent:
        try:
            if scorer is None:
                if not c.execute(f"""SELECT 1 FROM images i LEFT JOIN scores s ON s.sha256 = i.sha256 AND s.model = ?
                                    WHERE i.missing = {IMG.PRESENT} AND s.sha256 IS NULL LIMIT 1""", (MODEL,)).fetchone():
                    _status(c, "")
                    time.sleep(IDLE_SECONDS)
                    continue
                _status(c, "loading the scorer (first time: downloading about 1 GB)")
                scorer = ClipScorer(Path(models_dir), threads)
                _status(c, "")
            if not score_batch(c, scorer):
                time.sleep(IDLE_SECONDS)
        except Exception as e:  # no network for the first download, a broken install...: say so, try later
            log.exception("scoring failed")
            _status(c, f"error: {e}")
            scorer = None
            time.sleep(600)


def worker(settings):
    """Its own Python process (python -m app.scores), so torch never loads in the web server; while scores are on."""
    from . import prefs
    from .workers import Process
    return Process("scores", "app.scores", lambda: [str(settings.db_path), str(settings.models_dir), str(prefs.now().gallery.scores.threads)],
                   enabled=lambda: prefs.now().gallery.scores.on)


def check() -> None:
    """The scorer's packages work together in this install: CLIP is put together (no weights: nothing downloaded)
    and reads one picture and one prompt. CI runs this in the built image, where a package at a version that no
    longer fits would otherwise only show as images without predicted stars."""
    import open_clip
    import torch
    from PIL import Image

    model, _, prep = open_clip.create_model_and_transforms("ViT-L-14")
    with torch.no_grad():
        e = model.encode_image(torch.stack([prep(Image.new("RGB", (64, 64)))]))
        t = model.encode_text(open_clip.get_tokenizer("ViT-L-14")(["a picture"]))
    assert e.shape == t.shape == (1, 768), (e.shape, t.shape)
    print("The scorer works.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if sys.argv[1:] == ["--check"]:
        check()
    else:
        work(sys.argv[1], sys.argv[2], int(sys.argv[3]))
