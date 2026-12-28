"""app/measures.py: what jobs were seen to take, kept by their models and by how much they make."""
import sqlite3

from app import measures as needs

GB = 2 ** 30
SCHEMA = "CREATE TABLE needs (models TEXT PRIMARY KEY, peak INTEGER NOT NULL, at REAL, ram INTEGER)"


def _video(frames: int, w: int = 832, h: int = 480) -> dict:
    return {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan.safetensors"}},
            "2": {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": w, "height": h, "length": frames, "batch_size": 1}}}


def test_a_jobs_size_class_is_how_much_it_makes_and_none_when_its_workflow_does_not_say():
    assert needs.size_class({"1": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}}}) == 0
    assert needs.size_class({"1": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 4}}}) == 2
    assert needs.size_class(_video(81)) == 5 and needs.size_class(_video(481)) == 8  # a 5-second and a 30-second video: apart
    assert needs.size_class(_video(81)) == needs.size_class(_video(97))              # about as much: one class
    assert needs.size_class({"1": {"class_type": "LoadVideo", "inputs": {"file": "a.mp4"}}}) is None  # the video says its size, not the workflow
    assert needs.size_class({"1": {"class_type": "X", "inputs": {"width": ["2", 0], "height": 480}}}) is None


def test_a_short_video_is_not_held_back_by_what_a_long_one_with_the_same_models_took():
    c = sqlite3.connect(":memory:")
    c.execute(SCHEMA)
    models = frozenset({"wan.safetensors", "umt5.safetensors"})
    assert needs.measured(c, models, "ram", 5) is None
    needs.seen(c, models, 8, 50 * GB)   # the long one
    assert needs.measured(c, models, "ram", 8) == 50 * GB
    assert needs.measured(c, models, "ram", 5) == 50 * GB  # nothing seen at its size yet: a larger one's, which it will not pass
    needs.seen(c, models, 5, 24 * GB)   # the short one ran
    assert needs.measured(c, models, "ram", 5) == 24 * GB and needs.measured(c, models, "ram", 8) == 50 * GB
    assert needs.measured(c, models, "ram", 6) == 50 * GB  # between the two: the larger one's
    assert needs.measured(c, models, "ram", 9) == 50 * GB  # larger than any seen: the nearest below, until it runs
    needs.seen(c, models, 5, 22 * GB)   # the last run's figure, not the largest
    assert needs.measured(c, models, "ram", 5) == 22 * GB
    needs.learned(c, models, 5, 20 * GB)
    needs.learned(c, models, 5, 18 * GB)  # a card's memory: the most seen
    assert needs.measured(c, models, "peak", 5) == 20 * GB and needs.measured(c, models, "ram", 5) == 22 * GB
    assert needs.measured(c, frozenset({"wan.safetensors"}), "ram", 5) is None  # other models: nothing of these
    # a workflow that does not say its size: what was seen for one that did not either, else the most seen for the models
    assert needs.measured(c, models, "ram", None) == 50 * GB
    needs.seen(c, models, None, 30 * GB)
    assert needs.measured(c, models, "ram", None) == 30 * GB


def test_what_was_seen_before_sizes_were_kept_still_counts_until_the_size_itself_is_seen():
    c = sqlite3.connect(":memory:")
    c.execute(SCHEMA)
    models = frozenset({"h3.safetensors"})
    c.execute("INSERT INTO needs (models, peak, at, ram) VALUES (?, ?, 0, ?)", (needs.key(models), 21 * GB, 41 * GB))
    assert needs.measured(c, models, "ram", 5) == 41 * GB and needs.measured(c, models, "peak", 5) == 21 * GB
    needs.seen(c, models, 5, 26 * GB)
    assert needs.measured(c, models, "ram", 5) == 26 * GB and needs.measured(c, models, "peak", 5) == 21 * GB  # (its card memory: still only the old figure)


def test_a_first_try_takes_a_chance_with_memory_and_a_retry_takes_none():
    """What a job was seen to take is a peak it holds for a moment: on its first try a share of it free is enough
    (a setting). A job that ran out of memory is given all of it."""
    from app import dispatch
    mem = dispatch.Memory(free=40 * GB, total=62 * GB, margin=4 * GB, first=0.85)
    cards = {"gpu1": dispatch.Card(frozenset(), 30 * GB, True)}  # the other card at work
    job = lambda ram, tried=False: dispatch.Job("a", models=frozenset({"m"}), ram=ram * GB, tried=tried)  # noqa: E731
    assert dispatch.fits_now(job(36), "gpu0", mem, cards, 0)            # 36 GB free of the 40, less the margin: it fits anyway
    assert dispatch.fits_now(job(41), "gpu0", mem, cards, 0)            # 85% of 41 is under 36: the chance is taken
    assert not dispatch.fits_now(job(41, tried=True), "gpu0", mem, cards, 0)  # it ran out of memory once: all of it, or it waits
    assert not dispatch.fits_now(job(44), "gpu0", mem, cards, 0)        # too far over, even for a first try
    strict = dispatch.Memory(free=40 * GB, total=62 * GB, margin=4 * GB)  # the setting at 100
    assert not dispatch.fits_now(job(41), "gpu0", strict, cards, 0)
