"""app/steps.py: where in a job the machine's memory is taken, kept from the jobs that ran."""
import sqlite3

from app import steps

GB = 2 ** 30
GRAPH = {"1": {"class_type": "UNETLoader"}, "2": {"class_type": "CLIPTextEncode"}, "3": {"class_type": "KSampler"}, "4": {"class_type": "VAEDecodeTiled"}}
MODELS = frozenset({"diffusion_models/a.safetensors"})


def ran(*most, nodes="1234"):
    return [{"node": n, "at": i * 10.0, "ram": 0, "most": m * GB} for i, (n, m) in enumerate(zip(nodes, most))]


def base(tmp_path):
    c = sqlite3.connect(tmp_path / "t.db")
    c.execute("CREATE TABLE steps_seen (models TEXT PRIMARY KEY, steps TEXT NOT NULL, at REAL)")
    return c


def test_a_job_is_kept_room_for_the_steps_it_has_still_to_run(tmp_path):
    """The decode takes the most, at the very end: a job at its sampler still has it to come, one past it has not."""
    c = base(tmp_path)
    steps.keep(c, MODELS, 5, ran(12, 20, 22, 48), GRAPH)
    known = steps.known(c, MODELS, 5)
    assert [s["kind"] for s in known] == ["UNETLoader", "CLIPTextEncode", "KSampler", "VAEDecodeTiled"]
    assert steps.still(known, GRAPH, "3") == 48 * GB       # sampling: the decode is still to come
    assert steps.still(known, GRAPH, "4") == 48 * GB       # decoding
    assert steps.still(known, GRAPH, None) is None          # no node said: not known
    assert steps.still(None, GRAPH, "3") is None            # nothing kept
    assert steps.still(known, {"3": {"class_type": "Other"}}, "3") is None  # another workflow: what was kept says nothing of it
    early = ran(48, 20, 22, 21)                             # the other way round: the most is taken first
    assert steps.still(steps.told(early, GRAPH), GRAPH, "3") == 22 * GB


def test_a_node_the_engine_did_not_run_again_keeps_what_was_known_of_it(tmp_path):
    """A second job with the same words: the engine has the text encoder's result and does not run it. What it took
    the first time stays, in its place."""
    c = base(tmp_path)
    steps.keep(c, MODELS, 5, ran(12, 30, 22, 48), GRAPH)
    steps.keep(c, MODELS, 5, ran(13, 23, 47, nodes="134"), GRAPH)
    known = steps.known(c, MODELS, 5)
    assert [(s["node"], s["most"] // GB) for s in known] == [("1", 13), ("2", 30), ("3", 23), ("4", 47)]
    # a job at a node never seen (made from the same workflow, with one more node): counted from the last step that was
    more = GRAPH | {"9": {"class_type": "ImageScale"}}
    assert steps.still(known, more, "9", ran=["1", "3"]) == 47 * GB
    assert steps.still(known, more, "9", ran=[]) is None


def test_steps_are_kept_by_size_like_what_a_job_takes(tmp_path):
    c = base(tmp_path)
    steps.keep(c, MODELS, 5, ran(12, 20, 22, 48), GRAPH)
    steps.keep(c, MODELS, 2, ran(12, 20, 21, 24), GRAPH)
    assert steps.known(c, MODELS, 2)[-1]["most"] == 24 * GB
    assert steps.known(c, MODELS, 4)[-1]["most"] == 48 * GB  # not run at that size: the nearest larger one's
    assert steps.known(c, frozenset({"other"}), 2) is None
    steps.keep(c, MODELS, 2, [{"node": "77", "most": 5}], GRAPH)  # a node the workflow does not have: nothing to keep
    assert steps.known(c, MODELS, 2)[-1]["most"] == 24 * GB
