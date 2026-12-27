"""The prompt helper (app/prompting): words in any language rewritten for a model family by a language model in the
engine, and the prompts finally used given to the next rewrites as examples."""
import os
import time
from pathlib import Path

TMP = Path(os.environ["SCAN_DIRS"]).parent

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db, prefs, prompting  # noqa: E402


@pytest.fixture(scope="module")
def app():
    db._local.__dict__.clear()
    import app.web as web
    from app import comfy, context
    from tests.fake_comfy import FakeComfy
    db.init(context.settings.db_path)
    prefs.forget()
    for k, v in (("library.scan.min_age", 0), ("library.scan.every_minutes", 0), ("gallery.scores.on", False)):  # as the other modules: no work of the app's own
        prefs.put(k, v)
    fc = FakeComfy(TMP / "images" / ".staging", run_seconds=0.05)
    srv = fc.serve()
    old = context.comfy_client
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    with TestClient(web.app) as c:
        yield c, fc
    srv.shutdown()
    context.comfy_client = old


def _answered(c, rid):
    for _ in range(200):
        got = c.get(f"/api/prompting/rewrite/{rid}").json()
        if got["state"] != "waiting":
            return got
        time.sleep(0.05)
    raise AssertionError("no answer")


def test_each_family_has_its_style(app):
    assert prompting.style_for("sdxl").id == "tags" and prompting.style_for("zimage").id == "natural"
    assert prompting.style_for("wan").id == "video" and prompting.style_for(None).id == "natural"
    assert prompting.tidy('<think>hm</think> Prompt: "a red fox in snow"') == "a red fox in snow"


def test_a_rewrite_runs_in_the_engine_and_corrections_teach_the_next_ones(app):
    c, fc = app
    info = c.get("/api/prompting").json()
    assert info["model"]["here"] and {s["id"] for s in info["styles"]} >= {"natural", "tags", "video"}
    r = c.post("/api/prompting/rewrite", json={"text": "un zorro rojo en la nieve", "family": "sdxl"}).json()
    assert r["style"] == "tags" and r["state"] == "waiting" and r["examples"] == 0
    got = _answered(c, r["id"])
    assert got["state"] == "done" and got["result"] == "Rewritten: un zorro rojo en la nieve"
    assert "comma-separated" in fc.last_system and "corrected" not in fc.last_system
    # the user corrects it: the next rewrite of something close is shown that correction
    c.post(f"/api/prompting/rewrite/{r['id']}/use", json={"final": "photo, red fox, fresh snow, (pine forest:1.2), morning light"})
    r2 = c.post("/api/prompting/rewrite", json={"text": "un zorro rojo en la nieve al atardecer", "family": "sdxl"}).json()
    assert r2["examples"] == 1
    _answered(c, r2["id"])
    assert "(pine forest:1.2)" in fc.last_system and "un zorro rojo en la nieve" in fc.last_system
    # another style learns nothing from it
    r3 = c.post("/api/prompting/rewrite", json={"text": "un zorro rojo en la nieve", "family": "zimage"}).json()
    assert r3["style"] == "natural" and r3["examples"] == 0
    _answered(c, r3["id"])
    lines = c.get("/api/prompting/export").text.strip().splitlines()
    assert len(lines) == 1 and '"assistant", "content": "photo, red fox' in lines[0]
    assert c.get("/api/prompting").json()["learned"] == 1


def test_a_story_is_split_into_numbered_parts_for_a_video_made_in_parts(app):
    """New task's "Split a story into N parts": the same helper, told to answer one numbered part for each stretch of
    the video (app/prompt_parts). A split of another length is no example for this one, so none is shown."""
    c, fc = app
    r = c.post("/api/prompting/rewrite", json={"text": "Ella abre la ventana y saluda.", "parts": 5}).json()
    assert r["style"] == "parts" and r["examples"] == 0
    assert _answered(c, r["id"])["state"] == "done"
    assert "Exactly 5 parts" in fc.last_system and '"#5"' in fc.last_system
    c.post(f"/api/prompting/rewrite/{r['id']}/use", json={"final": "#1 a\n#2 b\n#3 c\n#4 d\n#5 e"})
    again = c.post("/api/prompting/rewrite", json={"text": "Ella abre la ventana y saluda.", "parts": 8}).json()
    assert again["examples"] == 0
    _answered(c, again["id"])
    assert "Exactly 8 parts" in fc.last_system and "corrected" not in fc.last_system
    assert "parts" not in {s["id"] for s in c.get("/api/prompting").json()["styles"]}  # not a style to choose for a rewrite


def test_a_prompt_in_parts_says_what_is_wrong_with_it():
    from app import prompt_parts as pp
    good = "#1 She looks up.\n\n#2: She stands.\nShe walks.\n#3 She waves."
    assert pp.parts(good) == [(1, "She looks up."), (2, "She stands.\nShe walks."), (3, "She waves.")]
    assert pp.problem(good, 3) is None and pp.problem(pp.write(["a", "b"]), 2) is None
    assert "has 3 parts and the video has 8" in pp.problem(good, 8)
    assert "not written in parts" in pp.problem("She looks up. Price #1 in town.", 2)  # a # inside a line is no mark
    assert "before #1" in pp.problem("A story.\n#1 a\n#2 b", 2)
    assert "#2 twice" in pp.problem("#1 a\n#2 b\n#2 c", 3) and "no part #2" in pp.problem("#1 a\n#3 c", 2)
    assert "#2 of the prompt is empty" in pp.problem("#1 a\n#2\n#3 c", 3) and "not in order" in pp.problem("#2 a\n#1 b", 2)


def test_a_workflows_language_model_is_told_what_was_learned_when_it_asks():
    """A {learned:STYLE} in a text generator's system prompt becomes the closest corrections of that style, for the
    words it is given (also through a primitive); without any, it becomes nothing."""
    c = db.connect()
    c.execute("INSERT INTO prompt_rewrites (profile, style, source, final, at) VALUES (0, 'video', 'un gato saltando', 'A cat leaps onto a table; slow push in.', 0)")
    c.commit()
    g = {"1": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": "un gato saltando a la mesa"}},
         "5": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": "Write for video.\n\n{learned:video}"}},
         "2": {"class_type": "TextGenerateV2", "inputs": {"prompt": ["1", 0], "system_prompt": ["5", 0]}},
         "3": {"class_type": "TextGenerateV2", "inputs": {"prompt": "x", "system_prompt": "Tags.\n\n{learned:tags}"}},
         "4": {"class_type": "TextGenerateV2", "inputs": {"prompt": "x", "system_prompt": "As it is."}}}
    out = prompting.fill(c, 0, g)
    assert "A cat leaps onto a table" in out["5"]["inputs"]["value"] and "{learned" not in out["5"]["inputs"]["value"]
    assert out["3"]["inputs"]["system_prompt"] == "Tags." and out["4"] is g["4"] and g["5"]["inputs"]["value"].endswith("{learned:video}")


def test_one_in_the_engine_that_only_repeats_itself_is_stopped_with_the_reason(app, monkeypatch):
    from app.prompting import peek
    c, fc = app
    monkeypatch.setattr(fc, "run_seconds", 30)  # it would write for long
    try:
        r = c.post("/api/prompting/rewrite", json={"text": "una historia", "family": "zimage"}).json()
        for _ in range(400):
            if fc.running and fc.running[0] == r["job"]:
                break
            time.sleep(0.02)
        peek.engine_wrote(r["job"], ", " * 100, 100)
        assert not peek.stopped(r["id"])
        peek.engine_wrote(r["job"], ", " * 300, 300)
        assert peek.stopped(r["id"])
        got = _answered(c, r["id"])
        assert got["state"] == "failed" and got["error"] == peek.REPEATS
    finally:
        monkeypatch.undo()


def test_many_prompts_rewritten_in_their_order(app):
    c, fc = app
    got = c.post("/api/prompting/rewrites", json={"texts": ["uno", " ", "dos", "tres"], "style": "video"}).json()
    assert [r["source"] for r in got] == ["uno", "dos", "tres"] and {r["style"] for r in got} == {"video"}
    ids = ",".join(str(r["id"]) for r in got)
    for _ in range(200):
        now = c.get("/api/prompting/rewrites", params={"ids": ids}).json()
        if all(r["state"] != "waiting" for r in now):
            break
        time.sleep(0.05)
    assert [r["result"] for r in now] == ["Rewritten: uno", "Rewritten: dos", "Rewritten: tres"]


def test_a_rewrite_has_no_card_in_the_gallery(app):
    """A rewrite makes text, not an image: no card while it waits or runs."""
    c, fc = app
    cards = lambda: (db.connect().execute("SELECT COUNT(*) FROM images").fetchone()[0], c.get("/api/images", params={"meta": "with"}).json()["total"])  # noqa: E731
    were = cards()  # (the database is every test's)
    fc.paused = True
    try:
        r = c.post("/api/prompting/rewrite", json={"text": "una casa", "family": "zimage"}).json()
        time.sleep(0.5)
        assert cards() == were
        assert "Rewrite: una casa" in c.get("/api/queue").text  # the Queue says what it rewrites
    finally:
        fc.paused = False
    _answered(c, r["id"])
    assert cards() == were


def test_a_picture_is_described_by_a_language_model_that_sees(app, monkeypatch):
    """Describe the picture: a job of the prompt helper's, with the picture handed in and a text encoder that can
    see; read back as a rewrite. Without such a model the window is told which one to download; a video is refused."""
    c, fc = app
    info = c.get("/api/prompting").json()
    assert not info["vision"]["here"] and info["vision"]["name"] == prompting.VISION[0][0] and info["vision"]["url"].startswith("https://")
    from PIL import Image
    pic, clip = TMP / "described.png", TMP / "clip.mp4"
    Image.new("RGB", (8, 8), "red").save(pic)
    clip.write_bytes(b"not really a video")
    con = db.connect()
    iid = con.execute("INSERT INTO images(sha256, size, mtime_ns, path) VALUES ('d1', 1, 1, ?)", (str(pic),)).lastrowid
    vid = con.execute("INSERT INTO images(sha256, size, mtime_ns, path) VALUES ('d2', 1, 1, ?)", (str(clip),)).lastrowid
    con.commit()
    try:  # (the app's own database, which the next test modules count images in: the two rows go again)
        img = {"id": iid}
        r = c.post("/api/prompting/describe", json={"image_id": img["id"], "video": True})
        assert r.status_code == 422 and "language model that can see" in r.json()["detail"]
        from app.routes import prompting as route
        monkeypatch.setattr(route, "_encoders", lambda: ["qwen_3_4b.safetensors", "gemma_3_12B_it_fp4_mixed.safetensors"])  # LTX-2's is here
        assert c.get("/api/prompting").json()["vision"]["here"]
        r = c.post("/api/prompting/describe", json={"image_id": img["id"], "video": True}).json()
        assert r["style"] == prompting.DESCRIBE and r["state"] == "waiting"
        got = _answered(c, r["id"])
        assert got["state"] == "done" and got["result"] == "Rewritten: Describe this picture."
        assert "makes videos" in fc.last_system and "Describe only what is visible" in fc.last_system
        assert c.post("/api/prompting/describe", json={"image_id": vid}).status_code == 422  # a video: no one picture to describe
        assert c.post("/api/prompting/describe", json={"image_id": 999999}).status_code == 404
    finally:
        con.execute("DELETE FROM images WHERE id IN (?, ?)", (iid, vid))
        con.commit()


def test_with_adult_content_off_nothing_sexual_is_asked_for():
    from app import prefs
    style = next(iter(prompting.styles().values()))
    try:
        prefs.put("comfy.explore.adult", False)
        assert prompting.CLEAN in prompting.system_prompt(style, [])
        prefs.put("comfy.explore.adult", True)
        assert prompting.CLEAN not in prompting.system_prompt(style, [])
    finally:
        prefs.put("comfy.explore.adult", None)


def test_the_words_are_there_for_who_begins_to_look_and_the_last_are_always_said(app, monkeypatch):
    from app import events
    from app.prompting import peek
    c, _ = app
    said = []
    monkeypatch.setattr(events, "emit", lambda name, space, **data: said.append(data["text"]))
    monkeypatch.setattr(peek, "EVERY_S", 0.05)
    space = c.get("/api/access").json()["profile"]["id"]
    for text in ("one", "one two", "one two three"):  # written faster than they are said, and then nothing for a long time
        peek.tell(991, space, text, text.count(" ") + 1)
    assert c.get("/api/prompting/written/991").json() == {"tokens": 3, "text": "one two three"}
    end = time.time() + 5
    while said[-1] != "one two three" and time.time() < end:
        time.sleep(0.01)
    assert said == ["one", "one two three"] and c.get("/api/prompting/written/992").json()["tokens"] == 0
    peek.tell(993, space + 1, "somebody else's", 1)
    assert c.get("/api/prompting/written/993").json()["text"] == ""
