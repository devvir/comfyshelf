"""The user's own saved workflows in New task (saved.py): offered below ours, in the same form, each user their own."""
import json

import pytest

from app import context, converting, db, generate, saved, templates, users
from tests.test_generate import _template, env  # noqa: F401 - the fixture
from tests.test_new_task_kinds import videos  # noqa: F401 - the fixture

TEXT = "template:saved:mine/my text video.json"


@pytest.fixture
def mine(videos, monkeypatch):  # noqa: F811
    """A text and a picture workflow of root's, and one of another user's."""
    monkeypatch.setattr(context, "comfy_client", videos)
    t2v = converting.read(next(t["path"] for t in converting.of_kind("t2v") if t["family"] == "wan"))
    i2v = converting.read(next(t["path"] for t in converting.of_kind("i2v") if t["family"] == "wan"))
    videos.put_user_file("workflows/mine/my text video.json", t2v)
    videos.put_user_file("workflows/from a picture.json", i2v)
    videos.put_user_file("workflows/notes.json", {"nodes": []})
    videos.put_user_file("comfyshelf/users/7/workflows/theirs.json", t2v)
    saved.forget()
    yield videos
    saved.forget()


def ask(client, **kw):
    kw.setdefault("workflow", None)
    return generate.template_info(db.connect(), generate.blank_row(client), client, None, kw.pop("model", None), kw.pop("workflow"), **kw)


def test_they_are_offered_below_ours_for_their_kind_and_family_and_never_picked_first(mine):
    info = ask(mine, workflow="kind:t2v")
    wan = next(f["file"] for g in info["models"] if g["family"] == "wan" for f in g["files"] if "t2v_high" in f["file"])
    info = ask(mine, workflow="kind:t2v", model=wan)
    assert not info["workflow"].startswith("template:saved:")
    assert [w["custom"] for w in info["workflows"]] == sorted(w["custom"] for w in info["workflows"])  # below ours
    assert [(w["name"], w["label"]) for w in info["workflows"] if w["custom"]] == [(TEXT, "mine/my text video")]  # not the one that starts from a picture
    ltx = next(f["file"] for g in info["models"] if g["family"] == "ltx" for f in g["files"])
    assert not any(w["custom"] for w in ask(mine, workflow="kind:t2v", model=ltx)["workflows"])


def test_one_picked_opens_in_the_same_form_and_the_way_back_is_there(mine):
    first = ask(mine, workflow="kind:t2v")
    then = ask(mine, workflow=TEXT, model="Wan/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", origin="kind:t2v")
    assert then["workflow"] == TEXT and not then["problem"] and then["family"] == "wan"
    assert any(not w["custom"] for w in then["workflows"]) and first["origin"] == then["origin"]
    # in the window of a template of ours too
    ours = "template:" + next(t["path"] for t in converting.of_kind("t2v") if t["family"] == "wan")
    assert TEXT in [w["name"] for w in ask(mine, workflow=ours)["workflows"]]
    there = ask(mine, workflow=TEXT, origin=ours)
    assert there["workflow"] == TEXT and [w["name"] for w in there["workflows"]] == [ours, TEXT]


def test_the_form_goes_by_what_the_file_says_and_the_file_gone_is_said(mine):
    wf = json.loads(json.dumps(converting.read("saved:mine/my text video.json")))
    assert converting.kind_of(wf) == "t2v" and not templates.ours("saved:mine/my text video.json")
    assert ask(mine, workflow="template:saved:gone.json")["problem"] == "The workflow gone no longer exists."
    assert "no longer exists" in ask(mine, workflow="template:saved:../../x.json")["problem"]


def test_each_user_has_their_own(mine):
    assert {w["title"] for w in saved.every(db.connect(), mine.object_info().get)} == {"mine/my text video", "from a picture"}
    w = users.Who({"id": 7, "name": "ana", "role": "user"}, {"id": 9, "slug": ":ana:", "name": "ana"})
    token = users.who.set(w)
    try:
        assert [x["title"] for x in saved.every(db.connect(), mine.object_info().get)] == ["theirs"]
        with pytest.raises(ValueError):
            saved.read("saved:from a picture.json")
    finally:
        users.who.reset(token)


def test_what_is_queued_reads_the_one_asked_for_and_never_the_list(mine, monkeypatch):
    """Queueing never waits for an engine: only the window lists the workflows (an engine elsewhere holds them)."""
    monkeypatch.setattr(saved, "every", lambda *a: pytest.fail("the list was read"))
    c, row = db.connect(), generate.blank_row(mine)
    for origin in (None, "kind:t2v"):
        ch = generate.choose(c, row, mine, None, "Wan/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", TEXT, origin=origin)
        assert ch.name == TEXT and ch.graph and not ch.problem
