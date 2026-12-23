"""When a job starts, what the last job left in the engine's cache and this one does not use is let go at once.

ComfyUI keeps every node's results after a job (the models it loaded among them) in case the next job asks for the
same thing again, and gives them up only when the machine's memory runs short, checked between nodes. A job that
uses other models then holds both jobs' models until its first node is done: on a machine whose memory two engines
share, that is often more than there is. Results the new job uses again (the same node with the same inputs) stay,
so nothing is loaded twice for a job that repeats the last one's models.

Only ComfyUI's default cache does this (RAMPressureCache, the one an engine on a graphics card runs with). An
engine on the processor keeps the classic cache, which already lets the last job's results go."""


def let_the_last_jobs_leftovers_go() -> bool:
    """Patch the cache's start of a job; True when the engine now lets go of what the new job does not use."""
    import gc

    import comfy.model_management as mm
    from comfy_execution import caching

    cache = getattr(caching, "RAMPressureCache", None)
    if cache is None or not hasattr(cache, "ram_release"):
        return False
    start = cache.set_prompt

    async def set_prompt(self, dynprompt, node_ids, is_changed_cache):
        await start(self, dynprompt, node_ids, is_changed_cache)
        # every entry the new job did not mark as its own (an earlier job's), whatever memory is free
        if self.ram_release(float("inf")):
            gc.collect()
            mm.soft_empty_cache()
    set_prompt.__wrapped__ = start
    cache.set_prompt = set_prompt
    return True
