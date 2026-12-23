"""Before a video's latent is decoded, every other model leaves the card. By then the video is sampled, and nothing
but the VAE is needed. ComfyUI keeps the models it loaded in case the next job wants them, and unloads them only as
far as its estimate of the decode's memory says: for some video VAEs (LTX-2.5's at full size) that estimate is far
below what the decode takes, so the diffusion model and the text encoder stayed, the decode was squeezed into what
was left of the card and crawled for many minutes, or the engine died. A card does not spill into the machine's
memory, so nothing else gives way. The next job loads its models again, from the system's file cache: seconds.

Pictures (a latent of four dimensions) are left as ComfyUI does them. So is an engine on the processor."""


def free_the_card_for_video_decodes() -> bool:
    """Patch ComfyUI's VAE decode (whole and tiled); True when it now frees the card for a video's latent."""
    import comfy.model_management as mm
    import comfy.sd as sd

    if mm.cpu_mode():
        return False

    def freeing(decode):
        def video_first(self, samples, *args, **kwargs):
            if getattr(samples, "ndim", 0) == 5 and not mm.is_device_cpu(self.device):  # (batch, channels, frames, height, width): a video
                mm.free_memory(mm.get_total_memory(self.device), self.device, keep_loaded=[m for m in mm.current_loaded_models if m.model is self.patcher])
                mm.soft_empty_cache()
            return decode(self, samples, *args, **kwargs)
        video_first.__wrapped__ = decode
        return video_first

    sd.VAE.decode = freeing(sd.VAE.decode)
    sd.VAE.decode_tiled = freeing(sd.VAE.decode_tiled)
    return True
