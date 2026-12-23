"""ComfyShelf's long video nodes in the engine (templates/Video): built into the engine's image.

Continue with Wan makes one part of a Wan 2.2 image-to-video that continues the part before, the way Stable Video
Infinity 2.0 Pro is trained to: every part keeps the same anchor picture (who and what the video shows) and takes the
last latent frames of the part before (how things were moving). With the SVI 2.0 Pro LoRAs on both Wan models, parts
chain for minutes without the picture drifting away.

Join video parts puts a part after the frames so far, the frames they share crossfaded, so the seam does not show.

Append to video puts a new part after a video the way an ffmpeg merge does (append.py): the video's packets are
copied as they are, so what it shows never changes, however many times it is extended. Only the part is encoded,
like the video and at the rate the video was made at. A part that cannot be encoded like it is refused.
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

    def join(self, video, part):
        import io
        from fractions import Fraction

        import av
        from comfy_api.latest import InputImpl, Types
        from comfy_api.latest._input_impl import video_types as vt

        from .append import Mismatch, append, rate_of
        source = video.get_stream_source()
        rate = rate_of(source)
        if isinstance(source, io.BytesIO):
            source.seek(0)
        with av.open(source) as c:  # the part encoded as the video is: its depth, colours and chroma, as ComfyUI reads them
            s = c.streams.video[0]
            depth, space, chroma = vt.video_stream_bit_depth(s), vt.video_stream_color_space(s) or "sRGB", vt.video_stream_chroma_subsampling(s)
        made = InputImpl.VideoFromComponents(Types.VideoComponents(images=part, audio=None, frame_rate=Fraction(rate)),
                                             bit_depth=depth, color_space=space, chroma_subsampling=chroma)
        encoded = io.BytesIO()
        made.save_to(encoded, format=Types.VideoContainer.MP4, codec=Types.VideoCodec.AUTO)
        try:
            joined = append(source, encoded)
        except Mismatch as e:
            raise ValueError(f"The new part could not be encoded like the video. These differ: {e}. "
                             "Joining them would mean encoding the video again, so the video was not changed.") from None
        return (InputImpl.VideoFromFile(joined),)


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


NODE_CLASS_MAPPINGS = {"ShelfWanContinue": ShelfWanContinue, "ShelfJoinVideo": ShelfJoinVideo, "ShelfAppendVideo": ShelfAppendVideo,
                       "ShelfVideoFit": ShelfVideoFit, "ShelfVideoCrop": ShelfVideoCrop}
NODE_DISPLAY_NAME_MAPPINGS = {"ShelfWanContinue": "Continue with Wan (long video)", "ShelfJoinVideo": "Join video parts",
                              "ShelfAppendVideo": "Append to video (copies the video)", "ShelfVideoFit": "Fit video to model",
                              "ShelfVideoCrop": "Crop video to size"}
