"""A whole video resized, or upscaled with a model, on the card a few frames at a time. ComfyUI's own nodes do it
on the processor (lanczos goes through PIL, one frame after another), or move the whole video to the card and keep
the model's 4× result of every frame in memory. Here only the result is kept: what goes to the card at once is
bounded, and each piece is brought back as soon as it is done. Plain PyTorch, so it can be tested without an engine."""
from __future__ import annotations

import math

CHUNK_BYTES = 768 * 2 ** 20  # what one piece may take on the card, the input and its result together


def target(w: int, h: int, scale_by: float, megapixels: float, step: int, width: int = 0, height: int = 0) -> tuple[int, int]:
    """The size a video is brought to: the width and height given (one of them 0: kept to the video's shape), else
    the pixels given (megapixels, as ComfyUI counts them: 1024 × 1024 each), else times scale_by. Both sides rounded
    to the step."""
    if width or height:
        width = width or round(w * height / h)
        height = height or round(h * width / w)
        return max(step, round(width / step) * step), max(step, round(height / step) * step)
    s = math.sqrt(megapixels * 1024 * 1024 / (w * h)) if megapixels else scale_by
    return max(step, round(w * s / step) * step), max(step, round(h * s / step) * step)


def _frames_at_once(w: int, h: int, w2: int, h2: int, element: int, factor: float = 1.0) -> int:
    per = (w * h + w2 * h2 * factor) * 3 * element
    return max(1, int(CHUNK_BYTES // per))


def pieces(which: list, w: int, h: int, width: int, height: int) -> list[list]:
    """These frames (their numbers) in pieces small enough to be resized and kept at width × height a piece at a time."""
    k = _frames_at_once(w, h, width, height, 4)
    return [which[i:i + k] for i in range(0, len(which), k)]


def resize(frames, width: int, height: int, device, out_device=None):
    """(frames, h, w, c) brought to width × height, on device a piece at a time: bicubic with antialiasing (close to
    lanczos, without its ringing on hard edges). The same frames when the size is already that."""
    import torch
    n, h, w, c = frames.shape
    if (w, h) == (width, height):
        return frames
    out = torch.empty((n, height, width, c), dtype=frames.dtype, device=out_device or frames.device)
    k = _frames_at_once(w, h, width, height, 4)
    for i in range(0, n, k):
        part = frames[i:i + k].to(device, torch.float32).movedim(-1, 1)
        part = torch.nn.functional.interpolate(part, size=(height, width), mode="bicubic", antialias=True, align_corners=False)
        out[i:i + k] = part.clamp_(0, 1).movedim(1, -1).to(out.device, out.dtype)
    return out


def upscale(frames, model, scale, width: int, height: int, device, tiled, out_device=None):
    """(frames, h, w, c) through an upscale model (model: a piece of frames in, (n, c, h·scale, w·scale) out, tiled
    as ComfyUI tiles it), then to width × height: a piece at a time, the model's full-size result of a piece only."""
    import torch
    n, h, w, c = frames.shape
    out = torch.empty((n, height, width, c), dtype=frames.dtype, device=out_device or frames.device)
    k = _frames_at_once(w, h, int(w * scale), int(h * scale), 4, factor=2.0)
    for i in range(0, n, k):
        part = frames[i:i + k, ..., :3].to(device, torch.float32).movedim(-1, 1)
        big = tiled(part, model, scale)
        if big.shape[-2:] != (height, width):
            big = torch.nn.functional.interpolate(big.to(device, torch.float32), size=(height, width), mode="bicubic", antialias=True, align_corners=False)
        out[i:i + k, ..., :3] = big.clamp_(0, 1).movedim(1, -1).to(out.device, out.dtype)
        if c == 4:  # an alpha channel: resized as it is
            out[i:i + k, ..., 3:] = resize(frames[i:i + k, ..., 3:], width, height, device, out.device)
    return out
