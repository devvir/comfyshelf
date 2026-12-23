"""Long videos with Wan 2.2 and Stable Video Infinity 2.0 Pro (SVI): parts of 81 frames, each continuing the one
before. Every part keeps the same anchor picture (who and what the video shows) and takes the last latent frames of
the part before (how things move), so faces and clothes hold even when they leave the frame at a seam. The SVI LoRAs
on both Wan models are trained for exactly this; the 4-step LoRAs keep each part fast."""
from __future__ import annotations

from app.graph import Out

from ..templates import HF, Builder
from ._parts import Wan, decode_video, load_image, save_video, video_size

PART = 81      # frames a part makes
OVERLAP = 5    # frames a part shares with the one before: its anchor frame and the four of the latent it continues
STEP = PART - OVERLAP
FPS = 16
SVI = "SVI_v2_PRO_Wan2.2-I2V-A14B_{NOISE}_lora_rank_128_fp16.safetensors"
MODELS = {SVI.format(NOISE=n): ("loras", f"{HF}/Kijai/WanVideo_comfy/resolve/main/LoRAs/Stable-Video-Infinity/v2.0/{SVI.format(NOISE=n)}")
          for n in ("HIGH", "LOW")}


def frames(parts: int) -> int:
    return PART + (parts - 1) * STEP


def choose_parts(default: int) -> dict:
    """What New task offers: how many parts, and what each adds (the window shows the video's length)."""
    return {"default": default, "min": 1, "max": 24, "first": PART, "step": STEP, "fps": FPS}


def svi_wan(b: Builder, prompt: str | Out) -> Wan:
    """Wan 2.2 image to video with its 4-step LoRAs, and the SVI 2.0 Pro LoRAs after them."""
    return Wan(b, "i2v", prompt, more=[("SVI 2.0 Pro LoRA", SVI, 1.0)])


def in_parts(b: Builder, w: Wan, prompts: list[Out], picture: Out) -> Out:
    """The video, a part at a time, each part continuing the one before (ShelfWanContinue), all the parts joined once
    at the end with the frames they share crossfaded (ShelfJoinParts): joined part after part, each join copied the
    video so far again, and a long video's job held many copies of it."""
    with b.stage("Anchor"):
        anchor = b.add("VAEEncode", title="Anchor: the picture every part keeps to", pixels=picture, vae=w.vae)[0]
    pieces, before = [], None
    for i, pos in enumerate(prompts, 1):
        with b.stage(f"Part {i}"):
            c = b.add("ShelfWanContinue", title=f"Part {i}: continues part {i - 1}" if before is not None else "Part 1",
                      positive=pos, negative=w.neg, anchor=anchor, length=PART, motion_latents=1,
                      **({"previous": before} if before is not None else {}))
            before = w.denoise(b, c[0], c[1], c[2])
            pieces.append(decode_video(b, before, w.vae))
    if len(pieces) == 1:
        return pieces[0]
    with b.stage("Save"):
        return b.add("ShelfJoinParts", title="The parts, their shared frames crossfaded", overlap=OVERLAP,
                     **{f"part_{k}": x for k, x in enumerate(pieces, 1)})[0]


def long_video(b: Builder, prompts: list[str | Out]) -> None:
    """A long video from a picture, a prompt per part (typed, or written by the prompt helper)."""
    w = svi_wan(b, prompts[0])
    with b.stage("Prompt"):
        encoded = [w.pos] + [b.text(w.clip, p, f"Part {k} prompt") for k, p in enumerate(prompts[1:], 2)]
    with b.stage("Picture"):
        start, _ = load_image(b, "First frame")
        start, _w, _h = video_size(b, start)
    save_video(b, in_parts(b, w, encoded, start), FPS)


# prompts for any number of parts: a scene that keeps moving, one beat per part, then quieter beats
BEATS = [
    "She turns her head toward the camera and smiles. The camera slowly pushes in.",
    "She stands up and walks toward the window. The camera follows her.",
    "She rests her hand on the glass and looks out at the street. The camera circles slowly to her side.",
    "She opens the window and the curtains move in the wind. She laughs. The camera stays still.",
    "She turns back toward the room and walks past the camera. The camera pans to follow her.",
    "She sits down on the sofa and picks up a cup of coffee. The camera slowly pulls back.",
]


def beat(k: int) -> str:
    return BEATS[k] if k < len(BEATS) else "She keeps moving naturally, looking around the room. The camera drifts slowly."
