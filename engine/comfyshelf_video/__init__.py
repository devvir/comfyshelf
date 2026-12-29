"""ComfyShelf's long video nodes in the engine (templates/Video): built into the engine's image.

Continue with Wan makes one part of a Wan 2.2 image-to-video that continues the part before, the way Stable Video
Infinity 2.0 Pro is trained to: every part keeps the same anchor picture (who and what the video shows) and takes the
last latent frames of the part before (how things were moving). With the SVI 2.0 Pro LoRAs on both Wan models, parts
chain for minutes without the picture drifting away.

Join video parts puts a part after the frames so far, the frames they share crossfaded, so the seam does not show.

Continue a video's colours takes the step in contrast and colour out of a new part, measured where the part and the
video show the same thing (colour.py).

Append to video puts a new part after a video the way an ffmpeg merge does (append.py): the video's packets are
copied as they are, so what it shows never changes, however many times it is extended. Only the part is encoded,
like the video and at the rate the video was made at. A part that cannot be encoded like it is refused.

Extend video with a part does all that Extend needs after any image-to-video workflow (app/extending.py): the part
brought to the video's size, frame rate and colours, its sound put after the video's.
"""
from __future__ import annotations

MAX = 16384


def _with(cond: list, values: dict) -> list:
    """The conditioning with these values set on each of its entries (as ComfyUI's node_helpers does)."""
    return [[t, {**d, **values}] for t, d in cond]


class ShelfWanContinue:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "positive": ("CONDITIONING",),
            "negative": ("CONDITIONING",),
            "anchor": ("LATENT", {"tooltip": "The picture every part keeps to: who and what the video shows."}),
            "length": ("INT", {"default": 81, "min": 1, "max": MAX, "step": 4, "tooltip": "Frames in this part."}),
            "motion_latents": ("INT", {"default": 1, "min": 0, "max": 128, "tooltip": "Latent frames taken from the part before. One is four frames."}),
        }, "optional": {
            "previous": ("LATENT", {"tooltip": "The part before. Without it, this is the first part."}),
        }}

    RETURN_TYPES = ("CONDITIONING", "CONDITIONING", "LATENT")
    RETURN_NAMES = ("positive", "negative", "latent")
    FUNCTION = "make"
    CATEGORY = "conditioning/video_models"
    DESCRIPTION = "One part of a long Wan 2.2 video that continues the part before (Stable Video Infinity 2.0 Pro)."

    def make(self, positive, negative, anchor, length, motion_latents, previous=None):
        import torch
        from comfy import latent_formats, model_management
        a = anchor["samples"].clone()
        b, c, _, h, w = a.shape
        total = (length - 1) // 4 + 1
        empty = torch.zeros([b, 16, total, h, w], device=model_management.intermediate_device())
        if previous is None or motion_latents == 0:
            cond = a
        else:
            cond = torch.cat([a, previous["samples"][:, :, -motion_latents:].clone().to(a)], dim=2)
        pad = latent_formats.Wan21().process_out(torch.zeros(1, c, max(0, total - cond.shape[2]), h, w, dtype=a.dtype, device=a.device))
        cond = torch.cat([cond, pad], dim=2)[:, :, :total]
        mask = torch.ones((1, 1, total, h, w), device=a.device, dtype=a.dtype)
        mask[:, :, :1] = 0.0
        values = {"concat_latent_image": cond, "concat_mask": mask}
        return _with(positive, values), _with(negative, values), {"samples": empty}


class ShelfJoinVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "frames": ("IMAGE", {"tooltip": "The video so far."}),
            "part": ("IMAGE", {"tooltip": "The next part. Its first frames show the same moment as the last frames so far."}),
            "overlap": ("INT", {"default": 5, "min": 0, "max": 4096, "tooltip": "Frames the two share, crossfaded."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "join"
    CATEGORY = "image/video"
    DESCRIPTION = "The next part after the video so far, the frames they share crossfaded."

    def join(self, frames, part, overlap):
        import torch
        if frames.shape[1:3] != part.shape[1:3]:
            raise ValueError(f"The part is {part.shape[2]}×{part.shape[1]} and the video {frames.shape[2]}×{frames.shape[1]}. Both must be the same size.")
        n = min(overlap, frames.shape[0], part.shape[0])
        if n == 0:
            return (torch.cat([frames, part.to(frames)], dim=0),)
        alpha = torch.linspace(0, 1, n + 2, device=frames.device, dtype=frames.dtype)[1:-1].view(-1, 1, 1, 1)
        blended = (1 - alpha) * frames[-n:] + alpha * part[:n].to(frames)
        return (torch.cat([frames[:-n], blended, part[n:].to(frames)], dim=0),)


PARTS_MOST = 50  # parts Join video parts at once takes (a long video's: 24 at most)


class ShelfJoinParts:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "overlap": ("INT", {"default": 5, "min": 0, "max": 4096, "tooltip": "Frames each part shares with the one before, crossfaded."}),
            "part_1": ("IMAGE", {"tooltip": "The first part."}),
        }, "optional": {f"part_{k}": ("IMAGE", {"tooltip": f"Part {k}."}) for k in range(2, PARTS_MOST + 1)}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "join"
    CATEGORY = "image/video"
    DESCRIPTION = ("A long video's parts, one after another, the frames each shares with the one before crossfaded: joined "
                   "once, into one copy of the video (Join video parts, part after part, copies the video so far each time).")

    def join(self, overlap, part_1, **more):
        import torch
        parts = [part_1, *(more[f"part_{k}"] for k in range(2, PARTS_MOST + 1) if more.get(f"part_{k}") is not None)]
        for p in parts[1:]:
            if p.shape[1:3] != part_1.shape[1:3]:
                raise ValueError(f"A part is {p.shape[2]}×{p.shape[1]} and the first {part_1.shape[2]}×{part_1.shape[1]}. All must be the same size.")
        shared, total = [], part_1.shape[0]
        for p in parts[1:]:  # as Join video parts would, one part after another
            n = min(overlap, total, p.shape[0])
            shared.append(n)
            total += p.shape[0] - n
        out = torch.empty((total, *part_1.shape[1:]), dtype=part_1.dtype, device=part_1.device)
        out[:part_1.shape[0]] = part_1
        at = part_1.shape[0]
        for p, n in zip(parts[1:], shared):
            p = p.to(out)
            if n:
                alpha = torch.linspace(0, 1, n + 2, device=out.device, dtype=out.dtype)[1:-1].view(-1, 1, 1, 1)
                out[at - n:at] = (1 - alpha) * out[at - n:at] + alpha * p[:n]
            out[at:at + p.shape[0] - n] = p[n:]
            at += p.shape[0] - n
        return (out,)


class ShelfAppendVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "video": ("VIDEO", {"tooltip": "The video. It is copied as it is, never encoded again."}),
            "part": ("IMAGE", {"tooltip": "The frames that go after the video."}),
        }}

    RETURN_TYPES = ("VIDEO",)
    FUNCTION = "join"
    CATEGORY = "image/video"
    DESCRIPTION = ("The part after the video, as an ffmpeg merge joins them: the video's picture and sound copied as they are, "
                   "the part encoded like the video at the rate it was made at.")

    def join(self, video, part, sound=None):
        frames = ((part[i, ..., :3] * 255).clamp(0, 255).byte().cpu().numpy() for i in range(part.shape[0]))  # one at a time, as ComfyUI encodes
        return self.joined(video, frames, sound)

    def joined(self, video, frames, sound=None):
        """frames: each an RGB uint8 array, given one after another (they need never all exist at once)."""
        from comfy_api.latest import InputImpl

        from .append import Mismatch, append, encode_like, rate_of
        source = video.get_stream_source()
        try:
            joined = append(source, encode_like(source, frames, rate_of(source)), sound)
        except Mismatch as e:
            raise ValueError(f"The new part cannot be joined to this video without encoding the video again. These differ: {e}. "
                             "The video was not changed.") from None
        return (InputImpl.VideoFromFile(joined),)


class ShelfExtendVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "video": ("VIDEO", {"tooltip": "The video. It is copied as it is, never encoded again."}),
            "part": ("VIDEO", {"tooltip": "The next part, made from the video's last frame by any model, at any size and frame rate."}),
            "last_frame": ("IMAGE", {"tooltip": "The video's last frame: the colours the part goes on in."}),
            "colour_strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05,
                                          "tooltip": "How closely the part's colours follow the colours the video ends on. 0 leaves the part as it was made."}),
        }, "optional": {
            "smooth_times": ("INT", {"default": 1, "min": 1, "max": 16,
                                     "tooltip": "For a part made at another frame rate than the video's: this many times its frames, the ones in between drawn by the model. 1: its own frames."}),
            "smooth_model": ("INTERP_MODEL", {"tooltip": "The model that draws the frames in between (Load Frame Interpolation Model)."}),
        }}

    RETURN_TYPES = ("VIDEO",)
    FUNCTION = "go"
    CATEGORY = "image/video"
    DESCRIPTION = ("The next part after a video: brought to the video's size, frame rate and colours, and joined with its sound. "
                   "The video's own picture is copied as it is.")

    def go(self, video, part, last_frame, colour_strength, smooth_times=1, smooth_model=None):
        from comfy import model_management

        from .append import after_first, at_rate, rate_of
        from .resize import pieces, resize
        source, c = video.get_stream_source(), part.get_components()
        small, rate = c.images[..., :3], rate_of(source)
        k = smooth_times if smooth_model is not None and small.shape[0] > 1 else 1
        made, count = float(c.frame_rate) * k, (small.shape[0] - 1) * k + 1  # with the frames in between: so many, at this rate
        h, w = last_frame.shape[1:3]
        shown = at_rate(count, made, rate)
        if not shown:
            raise ValueError("The new part has one frame, the one the video ends on. Make it longer.")
        device, held = model_management.get_torch_device(), model_management.intermediate_device()
        # The part is never held at the video's size, nor with its frames in between: a few frames at a time are drawn,
        # brought to the size, given the colours and encoded. A 20 second part after a 1080p video at 30 frames a
        # second was held at four times its frames, then three times over at 1080p: tens of GB.
        first = min(1, small.shape[0] - 1)
        measured = resize(small[first:first + max(1, round(float(c.frame_rate) / 4))], w, h, device, held)
        change = ShelfContinueColours.change(measured, last_frame, colour_strength)

        def frames():
            for some in pieces(shown, small.shape[2], small.shape[1], w, h):
                piece = resize(self._taken(small, some, k, smooth_model), w, h, device, held).float()
                if change is not None:
                    piece = (piece @ change[0].to(piece.device).T + change[1].to(piece.device)).clamp(0, 1)
                yield from (piece * 255).clamp(0, 255).byte().cpu().numpy()

        sound = None
        if c.audio is not None and c.audio["waveform"].shape[-1]:
            heard = c.audio["waveform"][0].float().cpu().numpy()
            sound = (after_first(heard, int(c.audio["sample_rate"]), made, len(shown) / rate), int(c.audio["sample_rate"]))
        return ShelfAppendVideo().joined(video, frames(), sound)

    @staticmethod
    def _taken(small, which: list, k: int, model):
        """These frames of the part (numbered with the frames in between counted, k to each of its own): its own as they
        are, the ones in between drawn from the two frames either side of them, for this stretch of the part alone."""
        import torch
        if k == 1:
            return small[torch.tensor(which, device=small.device)]
        from comfy_extras.nodes_frame_interpolation import FrameInterpolate
        a = which[0] // k
        b = min(small.shape[0] - 1, which[-1] // k + 1)
        if b == a:  # (the part's very last frame alone)
            return small[a:a + 1]
        out = FrameInterpolate.execute(model, small[a:b + 1], k)
        more = (getattr(out, "args", None) or out.result)[0][..., :3]
        return more[torch.tensor([i - a * k for i in which], device=more.device)]


class ShelfContinueColours:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "part": ("IMAGE", {"tooltip": "The new part of the video. Every frame of it gets the same change."}),
            "video": ("IMAGE", {"tooltip": "Frames of the video that show what the measured frames of the part show: its last frames."}),
            "first": ("INT", {"default": 1, "min": 0, "max": MAX, "tooltip": "The first frame of the part that is measured."}),
            "frames": ("INT", {"default": 4, "min": 1, "max": 64, "tooltip": "How many frames of the part are measured."}),
            "strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05,
                                   "tooltip": "How closely the part's colours follow the video's. 0 leaves the part as it was made."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "match"
    CATEGORY = "image/video"
    DESCRIPTION = ("A new part of a video given the colours the video ends on: the step in contrast and colour between "
                   "the two is measured on frames that show the same thing, and taken out of every frame of the part.")

    @staticmethod
    def change(measured, video, strength):
        """What every frame of the part is put through (a matrix and an offset, for frame @ matrix.T + offset), measured
        on these frames of it and on the video's. None: nothing to change."""
        import torch

        from .colour import change, stats
        if strength <= 0 or measured.shape[0] == 0 or video.shape[0] == 0:
            return None
        t, offset = change(stats(measured[..., :3].float().cpu().numpy()), stats(video[..., :3].float().cpu().numpy()), strength)
        return torch.from_numpy(t).to(torch.float32), torch.from_numpy(offset).to(torch.float32)

    def match(self, part, video, first, frames, strength):
        import torch

        if part.shape[0] == 0:
            return (part,)
        first = min(first, part.shape[0] - 1)
        found = self.change(part[first:first + frames], video, strength)
        if found is None:
            return (part,)
        t, offset = found[0].to(part.device), found[1].to(part.device)
        out = torch.empty_like(part)
        for i in range(part.shape[0]):  # a frame at a time: a long part is never held twice over
            out[i, ..., :3] = (part[i, ..., :3].float() @ t.T + offset).clamp(0, 1).to(part.dtype)
            if part.shape[-1] > 3:
                out[i, ..., 3:] = part[i, ..., 3:]
        return (out,)


class ShelfVideoFit:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "frames": ("IMAGE", {"tooltip": "The video's frames."}),
            "size_step": ("INT", {"default": 16, "min": 1, "max": 256, "tooltip": "The model draws sizes in steps of this many pixels."}),
            "frame_step": ("INT", {"default": 4, "min": 1, "max": 64, "tooltip": "The model takes this many frames and one more, any number of times."}),
        }}

    RETURN_TYPES = ("IMAGE", "INT", "INT", "INT")
    RETURN_NAMES = ("frames", "width", "height", "count")
    FUNCTION = "fit"
    CATEGORY = "image/video"
    DESCRIPTION = ("The frames made the size and count the model takes, never resampled: the edges and the last frame "
                   "repeated as needed. Width, height and count are the video's own, to crop back to (Crop video to size).")

    def fit(self, frames, size_step, frame_step):
        import torch
        n, h, w = frames.shape[0], frames.shape[1], frames.shape[2]
        ph, pw = -h % size_step, -w % size_step
        pn = -(n - 1) % frame_step
        if not (ph or pw or pn):
            return frames, w, h, n  # already fits: the same frames, no copy
        out = frames
        if ph or pw:  # edges repeated: (frames, h, w, c) -> padded on the right and the bottom
            out = torch.nn.functional.pad(out.movedim(-1, 1), (0, pw, 0, ph), mode="replicate").movedim(1, -1)
        if pn:
            out = torch.cat([out, out[-1:].expand(pn, *out.shape[1:])], dim=0)
        return out, w, h, n


class ShelfVideoCrop:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "frames": ("IMAGE", {"tooltip": "The frames to bring back."}),
            "width": ("INT", {"default": 832, "min": 1, "max": MAX * 4, "forceInput": True}),
            "height": ("INT", {"default": 480, "min": 1, "max": MAX * 4, "forceInput": True}),
            "count": ("INT", {"default": 81, "min": 1, "max": MAX * 64, "forceInput": True}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "crop"
    CATEGORY = "image/video"
    DESCRIPTION = "The first frames of a video, cut to a size from the top left: what Fit video to model added, taken off."

    def crop(self, frames, width, height, count):
        return (frames[:count, :height, :width],)


class ShelfResizeVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "frames": ("IMAGE", {"tooltip": "The video's frames."}),
            "scale_by": ("FLOAT", {"default": 1.0, "min": 0.01, "max": 8.0, "step": 0.01, "tooltip": "Times the video's size. Used when megapixels is 0 and no size is given."}),
            "megapixels": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 16.0, "step": 0.01, "tooltip": "The pixels each frame is brought to, keeping its shape. 0 uses scale by."}),
            "size_step": ("INT", {"default": 1, "min": 1, "max": 256, "tooltip": "Both sides rounded to this many pixels."}),
        }, "optional": {
            "width": ("INT", {"default": 0, "min": 0, "max": MAX * 4, "forceInput": True, "tooltip": "A width to bring the video to."}),
            "height": ("INT", {"default": 0, "min": 0, "max": MAX * 4, "forceInput": True, "tooltip": "A height to bring the video to."}),
        }}

    RETURN_TYPES = ("IMAGE", "INT", "INT")
    RETURN_NAMES = ("frames", "width", "height")
    FUNCTION = "go"
    CATEGORY = "image/video"
    DESCRIPTION = "A whole video resized on the card, a few frames at a time (ComfyUI's lanczos resizes on the processor, frame by frame)."

    def go(self, frames, scale_by, megapixels, size_step, width=0, height=0):
        from comfy import model_management

        from .resize import resize, target
        w, h = target(frames.shape[2], frames.shape[1], scale_by, megapixels, size_step, width, height)
        return resize(frames, w, h, model_management.get_torch_device(), model_management.intermediate_device()), w, h


class ShelfUpscaleVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "upscale_model": ("UPSCALE_MODEL",),
            "frames": ("IMAGE", {"tooltip": "The video's frames."}),
            "scale_by": ("FLOAT", {"default": 2.0, "min": 0.1, "max": 8.0, "step": 0.05, "tooltip": "Times the video's size, whatever the model's own scale."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "go"
    CATEGORY = "image/upscaling"
    DESCRIPTION = ("A whole video through an upscale model, a few frames at a time on the card, each piece brought to the size "
                   "asked at once: the model's full-size result of the whole video is never kept.")

    def go(self, upscale_model, frames, scale_by):
        import comfy.utils
        from comfy import model_management

        from .resize import target, upscale
        device = upscale_model.patcher.load_device
        model_management.load_models_gpu([upscale_model.patcher], memory_required=(512 * 512 * 3) * 4 * max(upscale_model.scale, 1.0) * 384.0,
                                         force_full_load=True)
        w, h = target(frames.shape[2], frames.shape[1], scale_by, 0, 1)
        pbar = comfy.utils.ProgressBar(frames.shape[0])

        def tiled(part, model, scale):
            tile = 512
            while True:
                try:
                    out = comfy.utils.tiled_scale(part, lambda a: model(a.float()), tile_x=tile, tile_y=tile, overlap=32, upscale_amount=scale,
                                                  output_device=device)
                    pbar.update(part.shape[0])
                    return out
                except Exception as e:  # out of the card's memory: smaller tiles, as ComfyUI's own node does
                    model_management.raise_non_oom(e)
                    tile //= 2
                    if tile < 128:
                        raise

        return (upscale(frames, upscale_model, upscale_model.scale, w, h, device, tiled, model_management.intermediate_device()),)


NODE_CLASS_MAPPINGS = {"ShelfWanContinue": ShelfWanContinue, "ShelfJoinVideo": ShelfJoinVideo, "ShelfJoinParts": ShelfJoinParts, "ShelfAppendVideo": ShelfAppendVideo,
                       "ShelfExtendVideo": ShelfExtendVideo,
                       "ShelfContinueColours": ShelfContinueColours,
                       "ShelfVideoFit": ShelfVideoFit, "ShelfVideoCrop": ShelfVideoCrop, "ShelfResizeVideo": ShelfResizeVideo,
                       "ShelfUpscaleVideo": ShelfUpscaleVideo}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfWanContinue": "Continue with Wan (long video)", "ShelfJoinVideo": "Join video parts", "ShelfJoinParts": "Join all video parts",
                              "ShelfAppendVideo": "Append to video (copies the video)", "ShelfExtendVideo": "Extend video with a part", "ShelfVideoFit": "Fit video to model",
                              "ShelfContinueColours": "Continue a video's colours",
                              "ShelfVideoCrop": "Crop video to size", "ShelfResizeVideo": "Resize video (on the card)",
                              "ShelfUpscaleVideo": "Upscale video with model (on the card)"}
