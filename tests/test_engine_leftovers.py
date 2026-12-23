"""engine/comfyshelf_live/leftovers.py: a job starts without the last job's results it does not use."""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path


def test_a_job_starts_without_what_the_last_job_left_and_it_does_not_use(monkeypatch):
    calls = []

    class RAMPressureCache:
        async def set_prompt(self, dynprompt, node_ids, is_changed_cache):
            calls.append(("marked", list(node_ids)))

        def ram_release(self, target, free_active=False, min_entry_size=0):
            calls.append(("release", target, free_active))
            return self.freed
    mm = types.SimpleNamespace(soft_empty_cache=lambda: calls.append("empty"))
    comfy = types.ModuleType("comfy")
    comfy.model_management = mm
    ce = types.ModuleType("comfy_execution")
    ce.caching = types.SimpleNamespace(RAMPressureCache=RAMPressureCache)
    for name, mod in (("comfy", comfy), ("comfy.model_management", mm), ("comfy_execution", ce), ("comfy_execution.caching", ce.caching)):
        monkeypatch.setitem(sys.modules, name, mod)
    spec = importlib.util.spec_from_file_location("lo", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "leftovers.py")
    lo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lo)
    assert lo.let_the_last_jobs_leftovers_go()
    c = RAMPressureCache()
    c.freed = 0.05
    asyncio.run(c.set_prompt(None, ["1", "2"], None))
    assert calls == [("marked", ["1", "2"]), ("release", float("inf"), False), "empty"]  # the new job's marked first; only the others go
    calls.clear()
    c.freed = 0
    asyncio.run(c.set_prompt(None, ["1"], None))
    assert calls == [("marked", ["1"]), ("release", float("inf"), False)]  # nothing went: nothing to tidy
