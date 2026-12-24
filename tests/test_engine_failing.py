"""engine/comfyshelf_inspect/failing.py: a checker that fails says so as its answer, and the job goes on."""
import importlib.util
from pathlib import Path

import pytest


def _module():
    spec = importlib.util.spec_from_file_location("failing", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_inspect" / "failing.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Stopped(BaseException):
    """As ComfyUI's own: a job being stopped is not an Exception."""


class OutOfMemory(RuntimeError):
    pass


def test_a_checkers_failure_is_its_answer_and_only_being_stopped_or_out_of_memory_end_the_job():
    f = _module()
    said: list = []
    own = f.its_own(lambda e: isinstance(e, OutOfMemory), said.append)

    class Node:
        @own
        def look(self, image, checker, how="fine"):
            if how == "fine":
                return {"ui": {"inspection": [{"checker": checker, "boxes": {}}]}, "result": ({"checker": checker},)}
            raise {"weights": RuntimeError("Weights only load failed. This file can still be loaded, \x1b[1mdo those steps\x1b[0m.\n\t(1) In PyTorch 2.6 ..."),
                   "memory": OutOfMemory("out of memory"), "stopped": Stopped()}[how]
    n = Node()
    assert n.look(image=1, checker="hadm")["ui"]["inspection"][0] == {"checker": "hadm", "boxes": {}}
    out = n.look(image=1, checker="hadm", how="weights")
    assert out["ui"]["inspection"] == [{"checker": "hadm", "error": "Weights only load failed. This file can still be loaded, do those steps."}]
    assert out["result"][0]["error"] and "(1) In PyTorch" in said[0]  # the whole of it in the engine's log, a sentence for the user
    with pytest.raises(OutOfMemory):
        n.look(image=1, checker="hadm", how="memory")
    with pytest.raises(Stopped):
        n.look(image=1, checker="hadm", how="stopped")
    assert len(f.brief(RuntimeError("x" * 900))) == 200 and f.brief(RuntimeError("")) == "RuntimeError"
