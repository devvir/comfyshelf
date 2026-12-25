"""dispatch.pick: which waiting job a free engine takes. Every rule, without an engine."""
from app.dispatch import FITS, FRESH_MODEL, PINNED, SAME_MODEL, URGENT, WAITED, Card, Job, Memory, Policy, models_of, pick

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
    assert p.job.id == "small" and p.why == FITS and p.passed == ("big",)  # left for the other card, and counted: it is passed over once more
    p = pick([big, small], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}, policy=Policy(fit=False))
    assert p.job.id == "big" and p.why == ""  # Wait for a card with room off: in order
    assert pick([big, small], "gpu1", room=30 * GB, others={"gpu0": Card(room=12 * GB)}).job.id == "big"
    assert pick([big], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}) is None  # it waits rather than choke on it
    assert pick([big, small], "gpu0", room=12 * GB, others={"gpu1": Card(room=16 * GB)}).job.id == "big"  # fits no card: it runs where a card is free
    assert pick([big, small], "gpu0", room=None, others={"gpu1": Card(room=30 * GB)}).job.id == "big"  # this card's room not known: in order
    assert pick([Job("x", models=A), small], "gpu0", room=1 * GB, others={"gpu1": Card(room=30 * GB)}).job.id == "x"  # a job's need not known: in order
    pinned = Job("p", models=A, need=20 * GB, pin="gpu0")
    assert pick([pinned], "gpu0", room=12 * GB, others={"gpu1": Card(room=30 * GB)}).why == PINNED  # root said this card: root knows better


# The owner's machine: 64 GB, two cards. What an engine's process holds while running: a Remix video 37 GB (its two
# models are copied into memory), a base Wan video 10 GB (read through the cache), an image 10 GB.
BOX = 63 * GB
REMIX, BASE, IMAGE = 37 * GB, 10 * GB, 10 * GB


def box(free: float) -> Memory:
    return Memory(free=int(free * GB), total=BOX, margin=4 * GB)


def test_memory_is_set_aside_for_a_job_just_handed_over():
    """Two videos started a second apart: the first had loaded nothing yet, so free memory still had room for the
    second, and one engine was stopped for memory soon after. What a job will take is set aside when it is handed."""
    video2 = [Job("v2", models=A, ram=REMIX), Job("i", models=B, ram=IMAGE)]
    loading = {"gpu0": Card(holds=A, busy=True, ram_now=10 * GB, ram_job=REMIX)}  # v1, handed over a moment ago
    took = pick(video2, "gpu1", holds=B, others=loading, mem=box(40), ram_held=10 * GB)
    assert took.job.id == "i" and took.passed == ("v2",)  # 40 free, less 4, less the 27 v1 will still take: 9. An image fits, a second video does not
    loaded = {"gpu0": Card(holds=A, busy=True, ram_now=REMIX, ram_job=REMIX)}
    assert pick(video2, "gpu1", holds=B, others=loaded, mem=box(13), ram_held=10 * GB).job.id == "i"  # the same once v1 is loaded
    # two base Wan videos side by side, as ever: 10 GB each
    base2 = [Job("b2", models=A, ram=BASE)]
    assert pick(base2, "gpu1", holds=B, others={"gpu0": Card(holds=A, busy=True, ram_now=4 * GB, ram_job=BASE)}, mem=box(46), ram_held=10 * GB).job.id == "b2"


def test_the_first_job_in_line_is_waited_for_not_passed_over():
    """A video first, images behind, both cards on images: the card that comes free takes the video if there is room
    for it beside the other card's image; and nothing is taken that would leave no room for it."""
    from app.dispatch import MEMORY, waits_for_memory
    order = Policy(affinity=False)  # the line's order (with Prefer the loaded model on, an image may go first, a bounded number of times)
    line = [Job("v", models=A, ram=REMIX), Job("b", models=A, ram=BASE), Job("i", models=B, ram=IMAGE)]
    image = {"gpu0": Card(holds=B, busy=True, ram_now=IMAGE, ram_job=IMAGE)}
    assert pick(line, "gpu1", holds=B, others=image, mem=box(40), ram_held=IMAGE, policy=order).job.id == "v"  # 37 in place of its 10: 27 of the 36 there are
    # memory short (another program holds 20 GB): the video waits, and a job behind is taken only if the video would still fit beside it
    # (here no job fits beside it: 37 for the video, 10 for the job, 23 held by what is not an engine, of 59)
    assert pick(line, "gpu1", holds=B, others=image, mem=box(20), ram_held=IMAGE, policy=order) is None
    from app.dispatch import fits_beside
    roomy = Memory(free=40 * GB, total=127 * GB, margin=4 * GB)  # a machine with twice the memory, 67 GB of it taken by another program
    assert fits_beside(line[1], line[0], roomy, image, IMAGE)
    took = pick(line, "gpu1", holds=B, others={"gpu0": Card(holds=A, busy=True, ram_now=10 * GB, ram_job=REMIX)}, mem=roomy, ram_held=IMAGE, policy=order)
    assert took.job.id == "b" and took.why == MEMORY and took.passed == ("v",)  # taken ahead of it, and said so
    two = [Job("v", models=A, ram=REMIX), Job("v2", models=A, ram=REMIX)]
    assert pick(two, "gpu1", holds=B, others=image, mem=box(20), ram_held=IMAGE) is None  # a second video: never beside the first
    job, need, free = waits_for_memory(two, "gpu1", image, Policy(), None, box(20), IMAGE)
    assert job.id == "v" and need == 27 * GB and free == 16 * GB  # what the job says while it waits
    # the other card done and idle: alone on the machine is the most room there is, so it runs
    assert pick(two, "gpu1", holds=B, others={"gpu0": Card(holds=B, ram_now=IMAGE)}, mem=box(20), ram_held=IMAGE).job.id == "v"
    # root said this card: it runs there, whatever memory is counted. So does a job nothing is known of.
    assert pick([Job("v", models=A, ram=REMIX, pin="gpu1")], "gpu1", others=image, mem=box(5), ram_held=IMAGE).job.id == "v"
    assert pick([Job("v", models=A)], "gpu1", others=image, mem=box(5), ram_held=IMAGE).job.id == "v"
    assert pick([Job("v", models=A, ram=REMIX)], "gpu1", others=image, mem=box(5)).job.id == "v"  # an engine that does not say what it holds


def test_a_job_left_for_another_card_is_not_left_for_ever():
    """Wait for a card with room had no bound: a card that left a job for a card it fits never asked whether that
    card would take it, and the job was not counted as passed over. Videos first in line waited twelve hours behind
    seventy thousand images (the cases of the review of 2026-12-23, notes/dispatch-review.md)."""
    line = lambda skips: [Job("v", models=A, need=29 * GB, ram=REMIX, skips=skips), Job("i", models=B, need=7 * GB, ram=IMAGE)]  # noqa: E731
    # A1: this card is too small for the video, the other has the room
    other = {"gpu1": Card(holds=B, room=31 * GB, busy=True, ram_now=IMAGE, ram_job=IMAGE)}
    took = pick(line(0), "gpu0", holds=B, others=other, room=26 * GB, mem=box(40), ram_held=IMAGE)
    assert took.job.id == "i" and took.passed == ("v",)  # an image meanwhile, and the video is passed over once more
    assert pick(line(10), "gpu0", holds=B, others=other, room=26 * GB, mem=box(40), ram_held=IMAGE).job.id == "v"  # often enough: it is taken here
    # A2: a card whose room is not known, or that takes no jobs, is not one a job is left for
    for away in (Card(holds=B, room=None, busy=True), Card(holds=B, room=31 * GB, usable=False)):
        assert pick(line(0), "gpu0", holds=B, others={"gpu1": away}, room=26 * GB, policy=Policy(affinity=False)).job.id == "v"


def test_two_cards_never_pass_the_first_job_over_without_end():
    """Both cards at work on images, a video first, thousands of images behind: handed out one after the other, the
    video starts within the passes the setting allows, whatever the cards' rooms and the memory (the review's
    simulation, each card deciding on its own). With memory short for it beside an image, it starts as soon as one
    card waits and the other's image ends."""
    for fit in (True, False):
        for rooms in ((26, 31), (26, 26), (31, 26), (26, None), (31, 31)):
            for free in (40, 30, 20):
                skips, started, policy = 0, None, Policy(fit=fit)
                busy = {"gpu0": True, "gpu1": True}
                room = lambda k, rooms=rooms: None if rooms[int(k[-1])] is None else rooms[int(k[-1])] * GB  # noqa: E731
                for n in range(80):
                    me, other = f"gpu{n % 2}", f"gpu{1 - n % 2}"
                    busy[me] = False  # its image is done
                    line = [Job("v", models=A, need=29 * GB, ram=REMIX, skips=skips), *(Job(f"i{k}", models=B, need=7 * GB, ram=IMAGE) for k in range(5))]
                    there = Card(holds=B, room=room(other), busy=busy[other], ram_now=IMAGE, ram_job=IMAGE if busy[other] else None)
                    took = pick(line, me, holds=B, others={other: there}, room=room(me), mem=box(free), ram_held=IMAGE, policy=policy)
                    if took is None:
                        continue  # it waits: the other card's job ends next
                    if took.job.id == "v":
                        started = n
                        break
                    busy[me], skips = True, skips + ("v" in took.passed)
                assert started is not None and started <= 2 * policy.max_skips + 4, (fit, rooms, free, started, skips)


def test_a_job_someone_waits_for_is_taken_first_whatever_the_card_holds():
    """The prompt helper's text: asked for in the middle of a task. Even with a job of its loaded model in line, and
    a job passed over too often, the next free card takes it."""
    jobs = line(A, B, A, frozenset({"llm.safetensors"}), skips={1: 50}, urgent={3: True})
    p = pick(jobs, "gpu0", holds=A)
    assert p.job.id == "3" and p.why == URGENT and p.passed == ("0", "1", "2")
    assert pick(line(frozenset({"llm.safetensors"}), A, urgent={0: True}), "gpu0", holds=A).why == ""  # first anyway: nothing to say
    assert pick(line(A, B, pin={1: "gpu1"}, urgent={1: True}), "gpu0").job.id == "0"  # one pinned to another card stays that card's


def test_engines_at_rest_let_go_for_a_job_that_is_short_of_memory():
    from app.dispatch import let_go
    gb = 2 ** 30
    job = Job("a", ram=40 * gb)
    busy = {"gpu0": Card(busy=True, ram_now=10 * gb, ram_job=10 * gb)}
    mem = Memory(free=20 * gb, total=64 * gb)  # 40 wanted, 3 held already: 17 short
    assert let_go(job, 3 * gb, mem, busy, {"gpu1": 12 * gb, "all": 25 * gb}) == ["all"]  # the one that gives the most is enough
    assert let_go(job, 3 * gb, mem, busy, {"gpu1": 12 * gb, "all": 15 * gb}) == ["all", "gpu1"]
    assert let_go(job, 3 * gb, mem, busy, {"gpu1": 12 * gb}) == []  # not enough: its models would be read again for nothing
    assert let_go(job, 3 * gb, Memory(free=50 * gb, total=64 * gb), busy, {"gpu1": 12 * gb}) == []  # there is room
    assert let_go(Job("b"), 3 * gb, mem, busy, {"gpu1": 40 * gb}) == []  # nothing known of the job
