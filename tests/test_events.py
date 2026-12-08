"""Events (app/events.py): listeners get what is emitted, one failing does not stop the others, an unknown event is
a mistake, and a batch says nothing until it is flushed."""
import pytest

from app import events


def test_listeners_hear_what_is_emitted_and_one_failing_spoils_nothing():
    heard: list[tuple[str, int | None, dict]] = []

    @events.on("image.restored")
    def broken(_e):
        raise RuntimeError("a listener with a bug")

    @events.on("image.restored")
    def fine(e):
        heard.append((e.name, e.profile, e.data))

    events.emit("image.restored", 3, ids=[1, 2])
    events.drain()
    assert heard == [("image.restored", 3, {"ids": [1, 2]})]

    b = events.Batch()
    b.add("image.restored", 4, ids=[5])
    events.drain()
    assert len(heard) == 1  # not committed yet: not said
    b.flush()
    events.drain()
    assert heard[-1] == ("image.restored", 4, {"ids": [5]})
    events._listeners["image.restored"] = [f for f in events._listeners["image.restored"] if f not in (broken, fine)]


def test_an_event_not_in_the_list_is_a_mistake():
    with pytest.raises(ValueError):
        events.emit("image.exploded")
    with pytest.raises(ValueError):
        events.on("no.such")


def test_a_page_is_sent_its_own_space_events_only():
    import asyncio

    from app.routes.events import sent_to

    async def run():
        q, stop = events.stream(sent_to(0, 5))
        events.emit("image.restored", 7, ids=[1])                                       # another space's
        events.emit("download.ended", None, name="x", state="done", error=None, user=6)  # another user's
        events.emit("image.restored", 0, ids=[2])
        events.emit("engine.stopped")                                                  # everyone's
        got = [await asyncio.wait_for(q.get(), 2) for _ in range(2)]
        stop()
        return got

    got = asyncio.run(run())
    assert [(e.name, e.data) for e in got] == [("image.restored", {"ids": [2]}), ("engine.stopped", {})]
