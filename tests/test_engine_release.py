"""engine/comfyshelf_live/release.py: a job that asks runs with a larger RAM headroom; the engine's own comes back."""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path

GB = 2 ** 30


def test_a_video_job_runs_with_the_headroom_it_asks_for_and_the_engines_own_comes_back(monkeypatch):
    seen = []

    class PromptExecutor:
        cache_args = {"ram": 6.2, "ram_inactive": 1.0}

        async def execute_async(self, prompt, prompt_id, extra_data=None, execute_outputs=None):
            seen.append(self.cache_args["ram"])
            if (extra_data or {}).get("fail"):
                raise RuntimeError("boom")
    monkeypatch.setitem(sys.modules, "execution", types.SimpleNamespace(PromptExecutor=PromptExecutor))
    monkeypatch.setitem(sys.modules, "psutil", types.SimpleNamespace(virtual_memory=lambda: types.SimpleNamespace(total=62 * GB)))
    spec = importlib.util.spec_from_file_location("rl", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "release.py")
    rl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rl)
    assert rl.let_video_jobs_free_memory()
    e = PromptExecutor()
    asyncio.run(e.execute_async({}, "a", {rl.KEY: 0.4}))
    asyncio.run(e.execute_async({}, "b", {}))
    try:
        asyncio.run(e.execute_async({}, "c", {rl.KEY: 0.4, "fail": True}))
    except RuntimeError:
        pass
    assert [round(x, 1) for x in seen] == [24.8, 6.2, 24.8] and e.cache_args["ram"] == 6.2  # 40% of 62 GB; then the engine's own, after a failure too
