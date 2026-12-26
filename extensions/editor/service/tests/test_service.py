"""The editor's use cases, through its public interface, with every port faked."""
import threading
from fractions import Fraction

import pytest
from conftest import MUSIC, TEN_SECONDS
from fakes import Held, editor

from reel.domain.errors import EditError
from reel.service import Conflict, NotFound

KNOWN = {"a": TEN_SECONDS, "b": TEN_SECONDS, "m": MUSIC}


def test_a_project_from_sources_merges_them_in_the_sources_format():
    ed, parts = editor(KNOWN)
    v = ed.create("Trip", sources=["a", "b", "m"])
    p = v["project"]
    assert (p["width"], p["height"], p["rate"], v["duration"], v["undo"]) == (640, 360, "30/1", 1800, None)  # the music is 60 s
    video, audio = p["tracks"]
    assert [c["media"] for c in video["clips"]] == ["a", "b"] and [c["media"] for c in audio["clips"]] == ["m"]
    assert [x["id"] for x in ed.all()] == [p["id"]]


def test_edits_look_up_facts_once_and_undo_and_redo_with_a_revision_check():
    ed, parts = editor(KNOWN)
    pid = ed.create("Cut")["project"]["id"]
    track = ed.get(pid)["project"]["tracks"][0]["id"]
    v = ed.edit(pid, [{"edit": "insert", "track": track, "media": "a", "id": "A"},
                      {"edit": "insert", "track": track, "media": "a", "length": 30, "id": "B"}], label="Add clips")
    assert (v["revision"], v["undo"], parts["prober"].calls) == (1, "Add clips", 1)
    with pytest.raises(Conflict) as stale:
        ed.edit(pid, [{"edit": "split", "clip": "A", "at": 10}], revision=0)
    assert stale.value.current["revision"] == 1
    v = ed.edit(pid, [{"edit": "split", "clip": "A", "at": 10}], revision=1)
    assert ed.undo(pid, revision=2)["redo"] == "Split"
    assert ed.redo(pid)["revision"] == 4
    assert ("project", {"id": pid, "revision": 4, "look": "", "space": ""}) in parts["events"].sent


def test_a_refused_edit_says_why_and_changes_nothing():
    ed, _ = editor(KNOWN)
    pid = ed.create("Cut", sources=["a"])["project"]["id"]
    clip = ed.get(pid)["project"]["tracks"][0]["clips"][0]["id"]
    with pytest.raises(EditError, match="inside it"):
        ed.edit(pid, [{"edit": "split", "clip": clip, "at": 0}])
    with pytest.raises(NotFound):
        ed.edit(pid, [{"edit": "insert", "track": "x", "media": "nowhere"}])
    assert ed.get(pid)["revision"] == 0


def test_capabilities_offer_only_what_the_renderer_makes():
    ed, _ = editor()
    caps = ed.capabilities()
    assert [e["name"] for e in caps["effects"]] == ["color", "fade", "volume"]
    assert [t["name"] for t in caps["transitions"]] == ["dissolve"]
    assert "split" in caps["edits"] and caps["effects"][0]["params"][0]["name"] == "brightness"


def test_preview_sections_are_rendered_once_and_only_again_where_an_edit_reaches():
    ed, parts = editor(KNOWN)
    pid = ed.create("Cut", sources=["a", "b"])["project"]["id"]
    playlist = ed.playlist(pid)
    keys = [line.removeprefix("sections/").removesuffix(".ts") for line in playlist.splitlines() if line.startswith("sections/")]
    assert len(keys) == 10 and "#EXTINF:2.000000," in playlist and playlist.endswith("#EXT-X-ENDLIST\n")
    first = ed.section(keys[0])
    assert ed.section(keys[0]) == first and len(parts["renderer"].renders) == 1
    target = parts["renderer"].renders[0][0]
    assert (target.start, target.end, target.container, target.width, target.offset) == (0, 60, "ts", 640, 0)
    second_clip = ed.get(pid)["project"]["tracks"][0]["clips"][1]["id"]
    ed.edit(pid, [{"edit": "add_effect", "clip": second_clip, "kind": "color"}])
    after = [line for line in ed.playlist(pid).splitlines() if line.startswith("sections/")]
    changed = [a != f"sections/{k}.ts" for a, k in zip(after, keys)]
    assert changed == [False] * 5 + [True] * 5  # the effect is on the second clip only: its sections change
    with pytest.raises(NotFound):
        ed.section("unknown")


def test_one_render_serves_everyone_waiting_for_the_same_section():
    held = Held()
    ed, parts = editor(KNOWN, workers=held)
    pid = ed.create("Cut", sources=["a"])["project"]["id"]
    key = ed.playlist(pid).splitlines()[6].removeprefix("sections/").removesuffix(".ts")
    got = []
    waiting = [threading.Thread(target=lambda: got.append(ed.section(key))) for _ in range(3)]
    for t in waiting:
        t.start()
    while not held.waiting:
        pass
    held.release()
    for t in waiting:
        t.join(5)
    assert len(got) == 3 and len(set(got)) == 1 and len(parts["renderer"].renders) == 1


def test_export_reports_progress_and_hands_the_file_over():
    ed, parts = editor(KNOWN)
    pid = ed.create("Holiday", sources=["a"])["project"]["id"]
    job = ed.export(pid)
    assert ed.job(job["id"])["state"] == "done" and ed.job(job["id"])["result"] == "media:Holiday.mp4"
    assert ed.job(ed.export(pid, "Cut", folder="mine")["id"])["result"] == "media:mine/Cut.mp4"
    progress = [d["progress"] for t, d in parts["events"].sent if t == "job" and d["id"] == job["id"]]
    assert progress[-1] == 1.0 and 0.5 in progress
    parts["renderer"].fail = "The encoder stopped."
    failed = ed.export(pid)
    assert (ed.job(failed["id"])["state"], ed.job(failed["id"])["error"]) == ("failed", "The encoder stopped.")
    with pytest.raises(EditError, match="empty"):
        ed.export(ed.create("Nothing")["project"]["id"])


def test_a_cancelled_job_does_not_run():
    held = Held()
    ed, parts = editor(KNOWN, workers=held)
    job = ed.export(ed.create("Holiday", sources=["a"])["project"]["id"])
    assert ed.cancel(job["id"])["state"] == "cancelled"
    held.release()
    assert ed.job(job["id"])["state"] == "cancelled" and parts["renderer"].renders == []


def test_shots_come_back_as_frames_on_the_timeline_for_a_split():
    ed, _ = editor(KNOWN, shots=[Fraction(3), Fraction(4), Fraction(9)])
    pid = ed.create("Cut")["project"]["id"]
    track = ed.get(pid)["project"]["tracks"][0]["id"]
    ed.edit(pid, [{"edit": "insert", "track": track, "media": "a", "source_in": "2", "length": 120, "at": 30, "id": "A"}])
    job = ed.find_shots(pid, "A")
    assert ed.job(job["id"])["result"] == [60, 90]  # the clip shows source 2 s to 6 s from frame 30; 9 s is past it
    ed.edit(pid, [{"edit": "reverse", "clip": "A"}])  # now 6 s down to 2 s: 4 s is 2 s in, 3 s is 3 s in
    assert ed.job(ed.find_shots(pid, "A")["id"])["result"] == [90, 120]


def test_a_space_sees_only_its_own_projects_and_jobs():
    ed, parts = editor(KNOWN)
    mine = ed.create("Mine", sources=["a"], space="alice")["project"]["id"]
    theirs = ed.create("Theirs", sources=["a"], space="bob")["project"]["id"]
    assert [p["id"] for p in ed.all(space="alice")] == [mine] and ed.all() == []
    for call in (lambda: ed.get(theirs, space="alice"), lambda: ed.edit(theirs, [{"edit": "rename", "to": "x"}], space="alice"),
                 lambda: ed.undo(theirs, space="alice"), lambda: ed.playlist(theirs, space="alice"), lambda: ed.export(theirs, space="alice"),
                 lambda: ed.delete(theirs, space="alice")):
        with pytest.raises(NotFound):
            call()
    job = ed.export(mine, space="alice")
    assert ed.jobs(space="bob") == [] and ed.jobs(space="alice")[0]["id"] == job["id"]
    with pytest.raises(NotFound):
        ed.cancel(job["id"], space="bob")
    assert all(d.get("space") == "alice" for t, d in parts["events"].sent if t == "job")
    assert ed.get(theirs, space="bob")["project"]["name"] == "Theirs"


def test_a_frame_is_saved_at_full_size_into_the_host():
    ed, parts = editor(KNOWN)
    pid = ed.create("Trip", sources=["a"])["project"]["id"]
    assert ed.save_frame(pid, 95, folder="mine") == {"media": "media:mine/Trip 0m03.17s.png"}
    target, _ = parts["renderer"].renders[-1]
    assert (target.start, target.width, target.location.endswith(".png")) == (95, 640, True)
    with pytest.raises(EditError, match="outside"):
        ed.save_frame(pid, 300)
    with pytest.raises(NotFound):
        ed.save_frame(pid, 1, space="bob")


def test_a_clip_that_needs_preparing_is_prepared_once_as_a_job_and_its_previews_are_made_again():
    ed, parts = editor(KNOWN)
    renderer = parts["renderer"]
    renderer.slow = {"b"}
    pid = ed.create("Cut", sources=["a"])["project"]["id"]
    track = ed.get(pid)["project"]["tracks"][0]["id"]
    before = ed.playlist(pid)
    v = ed.edit(pid, [{"edit": "insert", "track": track, "media": "b", "id": "B"}])
    assert v["look"] != ""                       # answered at once, before the preparation
    assert renderer.prepared == ["measure:b"]    # then done, as a job (workers run at once here)
    job = next(j for j in ed.jobs() if j["kind"] == "prepare")
    assert (job["label"], job["state"], job["progress"]) == ("Measure camera shake", "done", 1.0)
    assert ed.get(pid)["look"] == ""
    assert ("project", {"id": pid, "revision": 1, "look": "", "space": ""}) in parts["events"].sent
    ed.edit(pid, [{"edit": "split", "clip": "B", "at": 400}])
    assert renderer.prepared == ["measure:b"]    # once, whatever is edited after
    assert ed.playlist(pid) != before


def test_an_export_does_the_preparing_it_needs_first():
    ed, parts = editor(KNOWN)
    renderer = parts["renderer"]
    pid = ed.create("Cut", sources=["a"])["project"]["id"]
    renderer.slow = {"a"}                        # after the project was made, so nothing started yet
    job = ed.export(pid)
    assert renderer.prepared == ["measure:a"] and ed.job(job["id"])["state"] == "done"
