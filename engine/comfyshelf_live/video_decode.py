"""Before a video's latent is decoded or enlarged (LTX's latent upsampler), the card is cleared for that step. By then
the video is sampled. ComfyUI keeps the models it loaded in case the next job wants them, and unloads them only as
far as its estimate of the step's memory says: for some video VAEs (LTX-2.5's at full size) and for LTX's upsampler
that estimate is far below what the step takes, so the diffusion model and the text encoder stayed, the step was
squeezed into what was left of the card and crawled for many minutes, or the engine died.

A model that leaves the card is copied into the machine's memory (ComfyUI's model patcher on Intel cards keeps no
file-backed copy). Moving every model off the card, a 22B diffusion model included, can fill the machine's memory,
and then the engine is stopped for want of it. So the card is cleared whole only when the machine's memory can take
every model on it, with a margin. Otherwise only a few times the step's own estimate is freed, which moves only part
of a model.

Pictures (a latent of four dimensions) are left as ComfyUI does them. So is an engine on the processor."""

MARGIN = 0.10   # the share of the machine's memory never filled by models moved off the card
HEADROOM = 3    # where the machine cannot take every model: the step's estimate times this is freed


def _ram_free() -> float:
    """The machine's memory that models moved off the card may take: what is available, less the margin."""
    import psutil
    v = psutil.virtual_memory()
    return v.available - v.total * MARGIN


def make_room(mm, device, keep: list, estimate: float, keep_size: float = 0) -> str:
    """Clear the card for a step that needs about estimate bytes, the models in keep (ComfyUI's loaded models) left
    on it. keep_size: what the step's own model still has to load. Says what was done ("whole" or "part")."""
    others = [m for m in mm.current_loaded_models if m.device == device and m not in keep]
    moving = sum(m.model_loaded_memory() for m in others)
    if moving <= _ram_free():
        mm.free_memory(mm.get_total_memory(device), device, keep_loaded=keep)
        how = "whole"
    else:
        mm.free_memory(estimate * HEADROOM + keep_size, device, keep_loaded=keep)
        how = "part"
    mm.soft_empty_cache()
    return how


def free_the_card_for_video_decodes() -> bool:
    """Patch ComfyUI's VAE decode (whole and tiled); True when it now clears the card for a video's latent."""
    import comfy.model_management as mm
    import comfy.sd as sd

    if mm.cpu_mode():
        return False

    def freeing(decode):
        def video_first(self, samples, *args, **kwargs):
            if getattr(samples, "ndim", 0) == 5 and not mm.is_device_cpu(self.device):  # (batch, channels, frames, height, width): a video
                keep = [m for m in mm.current_loaded_models if m.model is self.patcher]
                estimate = self.memory_used_decode(samples.shape, self.vae_dtype)
                make_room(mm, self.device, keep, estimate, 0 if keep else self.patcher.model_size())
            return decode(self, samples, *args, **kwargs)
        video_first.__wrapped__ = decode
        return video_first

    sd.VAE.decode = freeing(sd.VAE.decode)
    sd.VAE.decode_tiled = freeing(sd.VAE.decode_tiled)
    return True


def free_the_card_for_latent_upscales() -> bool:
    """Patch LTX's latent upsampler the same way; True when it now clears the card before enlarging a latent."""
    import math

    import comfy.model_management as mm
    import nodes  # ComfyUI's registry: its built-in node modules load under their paths, so the class is taken from here

    node = nodes.NODE_CLASS_MAPPINGS.get("LTXVLatentUpsampler")
    if mm.cpu_mode() or node is None:
        return False
    run = node.execute.__func__

    def enlarging(cls, samples, upscale_model, vae):
        device = upscale_model.load_device
        if not mm.is_device_cpu(device):
            keep = [m for m in mm.current_loaded_models if m.model is upscale_model]
            estimate = math.prod(samples["samples"].shape) * 3000.0  # ComfyUI's own estimate (nodes_lt_upsampler)
            make_room(mm, device, keep, estimate, 0 if keep else upscale_model.model_size())
        return run(cls, samples, upscale_model, vae)
    enlarging.__wrapped__ = run
    node.execute = classmethod(enlarging)
    node.upsample_latent = node.execute
    return True
