"""dispatch.pick: which waiting job a free engine takes. Every rule, without an engine."""
from app.dispatch import FITS, FRESH_MODEL, PINNED, SAME_MODEL, WAITED, Card, Job, Policy, models_of, pick

A, B = frozenset({"a.safetensors"}), frozenset({"b.safetensors"})


def line(*models, **more):
    return [Job(str(i), models=m, **{k: v[i] for k, v in more.items() if i in v}) for i, m in enumerate(models)]


def test_the_first_in_line_when_nothing_says_otherwise():
    assert pick([], "gpu0") is None
    p = pick(line(A, B), "gpu0")
    assert p.job.id == "0" and p.why == "" and p.passed == ()
    assert pick(line(A, B, A), "gpu0", holds=frozenset({"c"})).job.id == "0"  # it holds something else: a model is loaded either way
    assert pick(line(B, A), "gpu0", holds=A, policy=Policy(affinity=False)).job.id == "0"  # the rule turned off


def test_a_job_whose_models_the_engine_holds_is_taken_ahead_and_says_why():
    p = pick(line(B, B, A, A), "gpu0", holds=A)
    assert p.job.id == "2" and p.why == SAME_MODEL and p.passed == ("0", "1")
    first = pick(line(A, B), "gpu0", holds=A)
    assert first.job.id == "0" and first.why == ""  # its turn anyway: nothing to explain
    both = frozenset({"unet.safetensors", "vae.safetensors"})
    assert pick(line(B, frozenset({"unet.safetensors"})), "gpu0", holds=both).job.id == "1"  # part of what it holds: nothing to load
    assert pick(line(B, both), "gpu0", holds=frozenset({"unet.safetensors"})).job.id == "0"  # more than it holds: not the same
    assert pick(line(B, frozenset()), "gpu0", holds=A).job.id == "0"  # a job that names no model is nobody's match


def test_an_engine_with_nothing_loaded_leaves_other_engines_their_models():
    p = pick(line(A, A, B), "gpu1", others={"gpu0": A})
    assert p.job.id == "2" and p.why == FRESH_MODEL and p.passed == ("0", "1")
    assert pick(line(A, A), "gpu1", others={"gpu0": A}).job.id == "0"  # nothing else to take: it works rather than waits
    assert pick(line(A, B), "gpu1", others={"gpu0": frozenset()}).why == ""  # no engine holds anything yet: in order


def test_only_the_window_is_looked_at():
    far = line(*([B] * 25 + [A]))
    assert pick(far, "gpu0", holds=A).job.id == "0"
    assert pick(far, "gpu0", holds=A, policy=Policy(window=30)).job.id == "25"


def test_a_job_passed_over_too_often_is_taken_next_whatever_it_loads():
    p = pick(line(B, B, A, skips={0: 3, 1: 10}), "gpu0", holds=A)
    assert p.job.id == "1" and p.why == WAITED and p.passed == ("0",)
    assert pick(line(B, A, skips={0: 10}), "gpu0", holds=A).why == ""  # the first in line: its turn, nothing to explain
    assert pick(line(B, A, skips={0: 2}), "gpu0", holds=A, policy=Policy(max_skips=2)).job.id == "0"  # the limit is a setting


def test_a_job_held_for_or_pinned_to_another_engine_is_left_to_it():
    held = [Job("a", engine="gpu1"), Job("b"), Job("c")]
    assert pick(held, "gpu0").job.id == "b" and pick(held, "gpu1").job.id == "a"
    assert pick([Job("a", engine="gpu1")], "gpu0") is None
    pinned = [Job("a", pin="gpu1", models=A), Job("b", models=B)]
    assert pick(pinned, "gpu0", holds=A).job.id == "b"  # never, even with its models loaded
    p = pick(pinned, "gpu1", holds=B)
    assert p.job.id == "a" and p.why == PINNED  # its own engine takes it first, before a job whose model it holds
    later = [Job("x", models=B), Job("a", pin="gpu1", models=A)]
    assert pick(later, "gpu1", holds=B).job.id == "x"  # a pinned job waits its turn like any other
    assert pick(later, "gpu0").passed == ()  # a job it may not take is not one it passed over


def test_the_models_a_job_loads():
    g = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "SDXL/a.safetensors"}},
         "2": {"class_type": "VAELoader", "inputs": {"vae_name": "v.safetensors"}},
         "3": {"class_type": "LoraLoader", "inputs": {"lora_name": "l.safetensors", "model": ["1", 0]}},
         "4": {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": "t5.safetensors", "clip_name2": "", "type": "flux"}}, "5": "odd"}
    assert models_of(g) == {"SDXL/a.safetensors", "v.safetensors", "t5.safetensors"}  # LoRAs are not what an engine is matched on
    assert models_of({}) == frozenset()


GB = 2**30


def test_a_job_too_big_for_this_card_is_left_for_a_card_it_fits():
    big, small = Job("big", models=A, need=20 * GB), Job("small", models=B, need=6 * GB)
    p = pick([big, small], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)})
    assert p.job.id == "small" and p.why == FITS and p.passed == ()  # not passed over by choice: it could not take it
    p = pick([big, small], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}, policy=Policy(fit=False))
    assert p.job.id == "big" and p.why == ""  # Wait for a card with room off: in order
    assert pick([big, small], "gpu1", room=30 * GB, others={"gpu0": Card(room=12 * GB)}).job.id == "big"
    assert pick([big], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}) is None  # it waits rather than choke on it
    assert pick([big, small], "gpu0", room=12 * GB, others={"gpu1": Card(room=16 * GB)}).job.id == "big"  # fits no card: it runs where a card is free
    assert pick([big, small], "gpu0", room=None, others={"gpu1": Card(room=30 * GB)}).job.id == "big"  # this card's room not known: in order
    assert pick([Job("x", models=A), small], "gpu0", room=1 * GB, others={"gpu1": Card(room=30 * GB)}).job.id == "x"  # a job's need not known: in order
    pinned = Job("p", models=A, need=20 * GB, pin="gpu0")
    assert pick([pinned], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}).why == PINNED  # root said this card: root knows better


def test_a_second_engine_does_not_load_a_model_the_machines_memory_has_no_room_for():
    sizes = {"a.safetensors": 24 * GB, "b.safetensors": 6 * GB}
    line_ = [Job("a", models=A), Job("b", models=B)]
    busy, idle = {"gpu0": Card(holds=A, busy=True)}, {"gpu0": Card(holds=A)}
    assert pick(line_, "gpu1", others=busy, ram_free=10 * GB, sizes=sizes).job.id == "b"  # the other copy of a would not fit beside the first
    assert pick(line_[:1], "gpu1", others=busy, ram_free=10 * GB, sizes=sizes) is None  # it waits for the other engine
    assert pick(line_, "gpu1", others=idle, ram_free=10 * GB, sizes=sizes).job.id == "b"  # (the other holds a: left to it, as ever)
    assert pick(line_[:1], "gpu1", others=idle, ram_free=10 * GB, sizes=sizes).job.id == "a"  # nothing else runs: it is not kept waiting for ever
    assert pick(line_, "gpu1", holds=A, others=busy, ram_free=1 * GB, sizes=sizes).job.id == "a"  # what it holds already costs nothing more
    assert pick(line_, "gpu1", others=busy, ram_free=None, sizes=sizes).job.id == "b"  # memory not known: the other rules alone


def test_a_card_is_not_left_idle_for_memory_its_own_engine_would_let_go():
    """The machine's free memory does not count what this engine's own process holds, which a job's models replace:
    counted against what is free alone, a video waited for as long as the other card had work (20 minutes, with
    thousands of images pinned to that card)."""
    from app.dispatch import short_of_memory
    sizes = {"a.safetensors": 24 * GB, "b.safetensors": 6 * GB}
    video, busy = [Job("a", models=A)], {"gpu0": Card(holds=B, busy=True)}
    # the engine holds 30 GB (other models, or the same ones, not known here after a restart): the job's take their place
    assert pick(video, "gpu1", others=busy, ram_free=10 * GB, sizes=sizes, ram_held=30 * GB).job.id == "a"
    assert pick(video, "gpu1", others=busy, ram_free=10 * GB, sizes=sizes, ram_held=6 * GB) is None  # a fresh engine: no room yet
    assert pick(video, "gpu1", others=busy, ram_free=10 * GB, sizes=sizes) is None  # an engine that does not say: as before
    # root pinned it to this card: it runs there, whatever memory is counted
    pinned = [Job("a", models=A, pin="gpu1")]
    assert pick(pinned, "gpu1", others=busy, ram_free=10 * GB, sizes=sizes).job.id == "a"
    assert not short_of_memory(pinned[0], "gpu1", frozenset(), 0, sizes, None)


def test_a_job_held_back_for_memory_is_not_passed_over_for_ever():
    """Videos first in line, thousands of images behind, both cards on images: each card found the other at work and
    the memory short for a video, and took an image instead, for as long as there were images."""
    from app.dispatch import MEMORY, Policy
    sizes = {"a.safetensors": 30 * GB, "b.safetensors": 6 * GB}
    images = {"gpu0": Card(holds=B, busy=True)}
    video = lambda skips: [Job("v", models=A, skips=skips), Job("i", models=B)]  # noqa: E731
    took = pick(video(0), "gpu1", holds=B, others=images, ram_free=10 * GB, sizes=sizes, policy=Policy(affinity=False))
    assert took.job.id == "i" and took.passed == ("v",) and took.why == MEMORY  # an image meanwhile, and the video is passed over once more
    assert pick(video(10), "gpu1", holds=B, others=images, ram_free=10 * GB, sizes=sizes, policy=Policy(affinity=False)) is None  # often enough: waited for
    assert pick(video(10), "gpu1", holds=B, others=images, ram_free=10 * GB, sizes=sizes) is None  # also with Prefer the loaded model on
    # no card at work any more: the video is taken
    assert pick(video(10), "gpu1", holds=B, others={"gpu0": Card(holds=B)}, ram_free=10 * GB, sizes=sizes, policy=Policy(affinity=False)).job.id == "v"
    # the other card runs a video itself: waiting would take long and the memory is truly taken, so images go on here
    assert pick(video(10), "gpu1", holds=B, others={"gpu0": Card(holds=A, busy=True)}, ram_free=10 * GB, sizes=sizes, policy=Policy(affinity=False)).job.id == "i"
