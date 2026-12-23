"""A job that says so (ComfyShelf sends it for video jobs when root turns it on: Settings, "Free memory during video
jobs") runs with a larger RAM headroom: ComfyUI's own cache lets go of models and results no pending node still
needs whenever the machine's free memory falls below that share, checked after every node. A text encoder after
encoding, a first pass's model after its pass and the diffusion model before the decode leave memory that way.

ComfyUI's default headroom (10% of the machine, at most 10 GB) is too late with two engines sharing one machine.
The engine's own setting is put back once the job ends. An engine on the processor runs the classic cache, which
has no headroom: the hint does nothing there."""

KEY = "comfyshelf_ram_headroom"  # extra_data: the share of the machine's memory to keep free during this job (0.4: 40%)


def let_video_jobs_free_memory() -> bool:
    """Patch the executor; True when a job's hint now sets the cache's headroom for that job."""
    import execution
    import psutil

    P = execution.PromptExecutor
    if not hasattr(P, "execute_async"):
        return False
    run = P.execute_async

    async def execute_async(self, prompt, prompt_id, extra_data=None, *args, **kwargs):
        share = (extra_data or {}).get(KEY)
        args_ = getattr(self, "cache_args", None)
        was = args_.get("ram") if isinstance(args_, dict) else None
        if isinstance(share, (int, float)) and 0 < share < 1 and was is not None:
            total = psutil.virtual_memory().total / 2 ** 30  # GB, as the cache counts its headroom
            args_["ram"] = max(was, total * share)
        try:
            return await run(self, prompt, prompt_id, extra_data if extra_data is not None else {}, *args, **kwargs)
        finally:
            if was is not None:
                args_["ram"] = was
    execute_async.__wrapped__ = run
    P.execute_async = execute_async
    return True
