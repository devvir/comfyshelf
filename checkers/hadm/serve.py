"""HADM as a small service for the engine's ShelfHADM node (engine/comfyshelf_inspect).

GET /health says whether it runs and which weights it finds. POST /detect?kind=local|global&threshold=0.5, with an
image as the body, answers {"boxes": [{"label", "score", "box": [x1, y1, x2, y2]}]}: HADM-L's malformed parts (face,
torso, arm, leg, hand, feet), or HADM-G's missing and extra ones. Each model is loaded on first use and kept.

Its weights are in MODELS/hadm (HADM-L_0249999.pth, HADM-G_0249999.pth). With --random, a model has random
weights instead: CI checks the build that way, without downloading them.
"""
from __future__ import annotations

import hmac
import io
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = "/opt/hadm"  # its configs (the package itself is installed)
WEIGHTS = {"local": "HADM-L_0249999.pth", "global": "HADM-G_0249999.pth"}
CONFIGS = {"local": "projects/ViTDet/configs/eva2_o365_to_coco/demo_local.py", "global": "projects/ViTDet/configs/eva2_o365_to_coco/demo_global.py"}
RANDOM = "--random" in sys.argv
_models: dict = {}
_lock = threading.Lock()
if int(os.environ.get("HADM_THREADS") or 0) > 0:  # fewer threads than the processor's cores, when asked
    torch.set_num_threads(int(os.environ["HADM_THREADS"]))


def device() -> str:
    return "cuda" if torch.cuda.is_available() else "cpu"


def weights(kind: str) -> str:
    return os.path.join(os.environ.get("MODELS", "/models"), "hadm", WEIGHTS[kind])


class whole_checkpoints:
    """HADM's weights are checkpoints as its authors' training saved them: the tensors, and the plain Python objects
    around them. PyTorch reads only tensors unless told otherwise, and refused these files ("Weights only load
    failed"). While this is open, a checkpoint is read whole. They come from HADM's authors' own links, as the code
    this container runs does."""
    def __enter__(self):
        self.read = torch.load
        torch.load = lambda *a, **k: self.read(*a, **{**k, "weights_only": False})

    def __exit__(self, *exc):
        torch.load = self.read


def brief(e: BaseException) -> str:
    """An error in a sentence, for the person who started the job: its first line, without the terminal's colour
    codes, and no essay (PyTorch's errors run to paragraphs)."""
    import re
    line = next((x.strip() for x in re.sub(r"\x1b\[[0-9;]*m", "", str(e)).splitlines() if x.strip()), type(e).__name__)
    return line if len(line) <= 200 else line[:197].rstrip() + "..."


def load(kind: str):
    """(inferencer, class names) for HADM-L (local) or HADM-G (global), as its README's demo builds them."""
    from detectron2.config import LazyConfig, instantiate
    from detectron2.checkpoint import DetectionCheckpointer
    from detectron2.data.datasets.human_artifact_dataset import GLOBAL_HUMAN_ARTIFACT_CATEGORIES, LOCAL_HUMAN_ARTIFACT_CATEGORIES
    from detectron2.engine.defaults import DefaultInferencer
    from detectron2.modeling import ema
    cfg = LazyConfig.load(os.path.join(ROOT, CONFIGS[kind]))
    cfg.train.device = device()
    cfg.model.backbone.net.use_act_checkpoint = False  # training only
    cfg.model.backbone.net.xattn = False  # attention in plain PyTorch: xformers is not installed (the same results)
    cfg.train.model_ema.enabled = True
    cfg.train.model_ema.use_ema_weights_for_eval_only = True
    model = instantiate(cfg.model)
    model.to(cfg.train.device)
    if not RANDOM:
        ema.may_build_model_ema(cfg, model)
        with whole_checkpoints():
            DetectionCheckpointer(model, **ema.may_get_ema_checkpointer(cfg, model)).load(weights(kind))
        ema.apply_model_ema(model)
    model.eval()
    names = [c["class_name"] for c in sorted(LOCAL_HUMAN_ARTIFACT_CATEGORIES if kind == "local" else GLOBAL_HUMAN_ARTIFACT_CATEGORIES, key=lambda c: c["id"])]
    return DefaultInferencer(cfg, model), names


def detect(kind: str, data: bytes, threshold: float) -> list[dict]:
    with _lock:
        if kind not in _models:
            _models[kind] = load(kind)
        run, names = _models[kind]
        img = Image.open(io.BytesIO(data)).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=95)  # its models were taught on JPEG images
        bgr = np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))[:, :, ::-1].copy()
        out = run(bgr)["instances"].to("cpu")
    boxes = out.get("pred_boxes").tensor.tolist()
    scores = out.get("scores").tolist()
    classes = out.get("pred_classes").tolist()
    return [{"label": names[c] if c < len(names) else str(c), "score": round(s, 3), "box": [round(v, 1) for v in b]}
            for b, s, c in zip(boxes, scores, classes) if s >= threshold]


# the key the API and the engine send (app/shelf_token.py): any user or program on this machine reaches this port.
# Unset (CI's --check): nothing asked
TOKEN = os.environ.get("SHELF_TOKEN", "")


class Handler(BaseHTTPRequestHandler):
    def _refused(self) -> bool:
        if TOKEN and not hmac.compare_digest(self.headers.get("x-shelf-token") or "", TOKEN):
            self._json(401, {"error": "Only ComfyShelf talks to HADM."})
            return True
        return False

    def _json(self, code: int, body: dict) -> None:
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self._refused():
            return
        if urlsplit(self.path).path != "/health":
            return self._json(404, {"error": "not found"})
        self._json(200, {"ok": True, "device": device(), "weights": {k: RANDOM or os.path.isfile(weights(k)) for k in WEIGHTS}})

    def do_POST(self):
        if self._refused():
            return
        u = urlsplit(self.path)
        if u.path != "/detect":
            return self._json(404, {"error": "not found"})
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        kind = q.get("kind", "local")
        if kind not in WEIGHTS:
            return self._json(400, {"error": "kind is local or global"})
        if not RANDOM and not os.path.isfile(weights(kind)):
            return self._json(409, {"error": f"HADM's weights are not downloaded: hadm/{WEIGHTS[kind]}."})
        data = self.rfile.read(int(self.headers.get("content-length") or 0))
        try:
            self._json(200, {"boxes": detect(kind, data, float(q.get("threshold", 0.5)))})
        except Exception as e:  # noqa: BLE001 - said to the engine, which says it to the user
            print(f"HADM failed ({kind}): {e}", flush=True)  # the whole of it, in the container's log
            self._json(500, {"error": f"HADM failed: {brief(e)}"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if "--check" in sys.argv:  # CI: one detection of each kind, with random weights, on a made-up image
        buf = io.BytesIO()
        Image.fromarray((np.random.rand(640, 480, 3) * 255).astype("uint8")).save(buf, "PNG")
        for kind in WEIGHTS:
            boxes = detect(kind, buf.getvalue(), 0.0)
            print(f"{kind}: {len(boxes)} boxes", boxes[:2])
        # a checkpoint as training saves it (tensors among plain objects) is read: the real weights are such files,
        # and no check here downloads them
        import argparse
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "check.pth")
            torch.save({"model": {"w": torch.zeros(2)}, "args": argparse.Namespace(lr=0.1), "at": np.float64(1.5)}, f)
            with whole_checkpoints():
                assert torch.load(f, map_location="cpu")["args"].lr == 0.1
            try:
                torch.load(f, map_location="cpu")
                print("(this PyTorch reads whole checkpoints by itself)")
            except Exception as e:  # noqa: BLE001 - what the weights met before
                assert brief(e) and "\x1b" not in brief(e) and len(brief(e)) <= 200
        print("checkpoint: read")
        sys.exit(0)
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8290"))), Handler).serve_forever()
