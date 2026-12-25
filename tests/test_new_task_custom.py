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


# ---------------------------------------------------------------- Convert to video: a family's entry, and Custom
def picture(c):
    return c.execute("SELECT * FROM images WHERE path LIKE '%.png' AND graph_json IS NOT NULL ORDER BY id LIMIT 1").fetchone()


def convert(client, family, model=None, workflow=None):
    c, name = db.connect(), f"kind:i2v?family={family}"
    return generate.template_info(c, picture(c), client, None, model, workflow or name, origin=name if workflow else None)


def test_a_familys_entry_opens_on_its_usual_template_with_every_other_one_and_family_there(mine):
    info = convert(mine, "wan")
    assert (info["kind"], info["kind_label"], info["family"], info["problem"]) == ("i2v", "Image to video", "wan", None)
    assert "wan22_image_to_video.json" in info["workflow"] and info["length"]["way"] == "one_go"
    assert {"template:local:shelf/Video/wan22_long_story_svi.json", "template:local:shelf/Video/wan22_image_to_video_varied.json",
            "template:saved:from a picture.json"} <= {w["name"] for w in info["workflows"]}
    assert info["origin"] == "kind:i2v?family=wan" and {"wan"} < {g["family"] for g in info["models"]} | {"wan", "other"}
    long = convert(mine, "wan", info["model"], info["length"]["parts"])  # the longer way, picked by its length
    assert long["workflow"] == info["length"]["parts"] and long["length"]["way"] == "parts"


def test_a_family_with_none_of_its_models_here_offers_the_usual_ones_files(mine):
    info = convert(mine, "minimax_h3")
    assert info["family"] == "minimax_h3" and "h3_image_to_video" in info["workflow"] and not info["problem"]


def test_a_family_starts_on_a_model_of_yours_with_its_usual_template(mine, monkeypatch):
    """Not the first by name: a Wan model with no template of its own got the one for motion paths, or the 5B one."""
    own = "Wan/mySmooth_i2v_high.safetensors"
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda c: {own: ("UNETLoader", "unet_name", "diffusion")})
    info = convert(mine, "wan")
    assert info["model"] == own and "wan22_image_to_video.json" in info["workflow"]
    old = converting.by_kind("i2v", "LTX/ltx-2-19b-dev-fp8.safetensors", "ltx", None, [])[0]
    assert old["path"].endswith("/ltx2_image_to_video.json")  # its own generation's, not the newest
    for kind in ("i2v", "t2v"):  # one model for the whole video, not Wan 2.2's pair, nor the one for motion paths
        old = converting.by_kind(kind, "Wan/Wan2.1_14B_FusionX.safetensors", "wan", None, [])[0]
        assert "/wan21_" in old["path"] and old["path"].endswith(("wan21_image_to_video.json", "wan21_text_to_video.json"))
    t2v = "Wan/mySmooth_t2v_high.safetensors"
    assert "wan22_text_to_video.json" in ask(mine, workflow="kind:t2v", model=t2v)["workflow"]


def test_the_menu_lists_every_family_and_the_workflows_that_start_from_a_picture(mine):
    from app.routes import converting as route
    fams = route.video_families()
    assert {"wan", "ltx", "minimax_h3", "hunyuan_video", "kandinsky5"} <= {f.key if hasattr(f, "key") else f["key"] for f in fams}
    assert [f["key"] for f in fams][:3] == ["ltx", "minimax_h3", "wan"]  # those that make long videos first
    assert [(e["label"], e["workflow"]) for e in route.custom()] == [("from a picture", "template:saved:from a picture.json")]
    c = db.connect()
    info = generate.template_info(c, picture(c), mine, None, None, "template:saved:from a picture.json")
    assert info["workflow"] == "template:saved:from a picture.json" and not info["problem"]
