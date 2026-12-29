"""A template applied to a file from the Enhance menu: the settings on its box, shown in a window and changed there."""
import copy
import json
import random
from pathlib import Path

from app import canvas, graph
from app.routes import applying
from tests.test_templates import DEFS

ROOT = Path(__file__).resolve().parent.parent / "templates"


def test_the_window_shows_the_settings_on_the_box_and_a_change_reaches_the_job():
    wf = json.loads((ROOT / "Video" / "wan22_extend_video.json").read_text())
    shown = {s["name"]: s for s in applying._settings(wf, DEFS)}
    assert list(shown) == ["Prompt", "Wan high-noise model", "Wan low-noise model", "length", "colour strength", "seed"]
    # the new part goes on in the colours the video ends on (ShelfContinueColours), unless turned down
    assert shown["colour strength"]["value"] == 1 and (shown["colour strength"]["min"], shown["colour strength"]["max"]) == (0, 1)
    same = {s["name"]: s for s in applying._settings(json.loads((ROOT / "Video" / "wan22_extend_video_svi.json").read_text()), DEFS)}
    assert same["colour strength"]["value"] == 1 and same["colour strength"]["field"] == "colour"  # Extend, same person: the same
    assert shown["Prompt"]["kind"] == "STRING" and shown["Prompt"]["multiline"]
    assert shown["length"]["kind"] == "INT" and shown["length"]["value"] == 81 and shown["length"]["step"]
    assert shown["Wan high-noise model"]["kind"] == "COMBO" and shown["Wan high-noise model"]["options"] is not None
    assert [s["field"] for s in shown.values()] == ["", "", "", "", "colour", ""]  # what each sets: More settings groups them so
    applying._set(wf, {"Prompt": "a red fox runs off", "length": 49}, DEFS)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    assert "a red fox runs off" in [n["inputs"].get("text") for n in job.values()]
    assert [n["inputs"]["length"] for n in job.values() if n["class_type"] == "WanImageToVideo"] == [49]
    # the video as it was, every packet copied, then the new part: never the video encoded again (engine/comfyshelf_video/append.py)
    joined = next(n for n in job.values() if n["class_type"] == "ShelfExtendVideo")
    assert job[joined["inputs"]["video"][0]]["class_type"] == "LoadVideo"
    part = job[joined["inputs"]["part"][0]]
    assert part["class_type"] == "CreateVideo" and part["inputs"]["fps"] == 16  # its own rate said: at the right speed in a video of any other
    assert not any(n["class_type"] == "ConcatenateVideo" for n in job.values())
    seeds = {n["inputs"]["noise_seed"] for n in job.values() if n["class_type"] == "KSamplerAdvanced" and n["inputs"]["add_noise"] == "enable"}
    assert len(seeds) == 1 and seeds != {0}  # a seed not given: a new try's, not the template's idle 0
    applying._set(wf, {"seed": 7}, DEFS)
    assert {n["inputs"]["noise_seed"] for n in canvas.to_api(wf, DEFS, random.Random(0)).values()
            if n["class_type"] == "KSamplerAdvanced" and n["inputs"]["add_noise"] == "enable"} == {7}


def test_a_template_without_a_box_has_no_settings_to_show():
    wf = json.loads((ROOT / "Basics" / "simple_image.json").read_text())
    assert applying._settings(wf, DEFS) == []


def test_the_window_lists_the_model_files_the_engine_lacks_with_where_to_get_them():
    wf = json.loads((ROOT / "Video" / "slower_video.json").read_text())
    got = applying._missing(wf, DEFS)  # this engine has no frame interpolation model
    assert [(m["name"], m["where"]) for m in got] == [("film_net_fp16.safetensors", "models/frame_interpolation")] and got[0]["url"].startswith("https://")
    film = {"input": {"required": {"model_name": ["COMBO", {"options": ["film_net_fp16.safetensors"]}]}}}
    assert applying._missing(wf, lambda t: film if t == "FrameInterpolationModelLoader" else DEFS(t)) == []


def test_a_seed_in_the_window_is_random_for_each_job_unless_one_is_typed(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})  # (no database: no names given to models)
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: None)
    got = {s["name"]: s for s in applying.settings(1, "local:shelf/Video/wan22_extend_video.json")["settings"]}
    assert got["seed"]["random"] and got["seed"]["value"] is None and not got["length"].get("random")


def test_fix_identity_picks_the_person_on_the_first_frame_and_makes_any_length_in_parts(monkeypatch):
    """Fix identity: the person is points on the video's first frame (none until clicked); the video is made in parts
    of 81 frames, as many as its length needs, each continuing the part before."""
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: "She walks along the beach.")
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})  # (no database: no names given to models)
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: None)
    path = "local:shelf/Video/wan22_fix_identity.json"
    got = {s["name"]: s for s in applying.settings(1, path)["settings"]}
    assert got["Person"]["points"] and got["Person"]["value"] == "" and got["Prompt"]["value"] == "She walks along the beach."
    assert got["seed"]["random"]
    assert applying._points('[{"x": 10, "y": 20}]') == [{"x": 10, "y": 20}] and applying._points("") == [] and applying._points("nope") == []
    part = {"frames": 81, "step": 76}
    assert [applying.parts_for(n, part) for n in (None, 40, 81, 82, 157, 158, 241)] == [1, 1, 1, 2, 2, 3, 4]
    wf, _ = applying._template(path)
    for frames, parts in ((49, 1), (161, 3)):
        monkeypatch.setattr(applying, "_path_of", lambda c, iid, artifact=None: ROOT / "Video" / "wan22_fix_identity.json")
        monkeypatch.setattr(applying.media, "timing", lambda p, n=frames: (16.0, n))
        built = applying._for_file(None, wf, 1)
        applying._set(built, {"Person": '[{"x": 300, "y": 200}]'}, DEFS)
        job = canvas.to_api(built, DEFS, random.Random(0))
        made = [n for n in job.values() if n["class_type"] == "WanSCAILToVideo"]
        assert len(made) == parts, (frames, len(made))
        assert sum(1 for m in made if "previous_frames" in m["inputs"]) == parts - 1  # each part after the first continues the one before
        where = [n["inputs"]["positive_coords"] for n in job.values() if n["class_type"] == "SAM3_Detect"]
        assert len(where) == 1 and job[where[0][0]]["inputs"]["value"] == '[{"x": 300, "y": 200}]'  # the points clicked
        seeds = {n["inputs"]["noise_seed"] for n in job.values() if n["class_type"] == "SamplerCustom"}
        assert len(seeds) == 1  # one seed for every part


def test_fix_face_draws_only_the_face_and_keeps_every_other_pixel(monkeypatch):
    """Fix face: the face is a point on the first frame; SAM3 follows that person and every face, and where they meet
    is drawn again by VACE, part after part; the result is pasted on the video's own frames through that mask, so
    nothing else changes. Each part after the first keeps its first frames as the part before made them."""
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: "She walks along the beach.")
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})  # (no database: no names given to models)
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: None)
    path = "local:shelf/Video/wan21_fix_face.json"
    got = {s["name"]: s for s in applying.settings(1, path)["settings"]}
    assert got["Face"]["points"] and got["Face"]["value"] == ""
    assert "SAM3 finds" in got["Part to redraw"]["tip"] and got["Face"]["tip"]  # each setting says what it does
    assert "length" not in got  # each part's frames are what the parts are built for: not a setting
    wf, _ = applying._template(path)
    for frames, parts in ((49, 1), (161, 3)):
        monkeypatch.setattr(applying, "_path_of", lambda c, iid, artifact=None: ROOT / "Video" / "wan21_fix_face.json")
        monkeypatch.setattr(applying.media, "timing", lambda p, n=frames: (16.0, n))
        built = applying._for_file(None, wf, 1)
        applying._set(built, {"Face": '[{"x": 300, "y": 200}]'}, DEFS)
        job = canvas.to_api(built, DEFS, random.Random(0))
        drawn = [n for n in job.values() if n["class_type"] == "WanVaceToVideo"]
        assert len(drawn) == parts and all("control_masks" in d["inputs"] and "reference_image" in d["inputs"] for d in drawn)
        kept = [n for n in job.values() if n["class_type"] == "BatchMasksNode"]
        assert len(kept) == parts - 1  # each part after the first: nothing drawn in the frames it continues
        tracked = [n for n in job.values() if n["class_type"] == "SAM3_VideoTrack"]
        assert {"initial_mask" in t["inputs"] for t in tracked} == {True, False}  # the person clicked, and every face
        assert any(n["class_type"] == "MaskComposite" and n["inputs"]["operation"] == "and" for n in job.values())  # their face only
        last = next(n for n in job.values() if n["class_type"] == "CreateVideo")
        pasted = job[last["inputs"]["images"][0]]
        assert pasted["class_type"] == "ImageCompositeMasked" and job[pasted["inputs"]["destination"][0]]["class_type"] == "GetVideoComponents"


def test_extend_starts_on_the_finetune_the_video_was_made_with_and_needs_no_base_model(monkeypatch):
    """A video made with a Wan 2.2 remix: the window starts on that remix's pair, and the base files are not missing.
    A missing file a setting names counts only while that setting names it (the page drops it on another choice)."""
    import copy
    from types import SimpleNamespace
    high, low = "Wan/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_v2.0.safetensors", "Wan/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_v2.0.safetensors"

    def defs(t):
        d = DEFS(t)
        if t == "UNETLoader" and d:
            d = copy.deepcopy(d)
            d["input"]["required"]["unet_name"] = [[high, low]]
        return d
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=defs))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})  # (no database: no names given to models)
    source = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": high, "weight_dtype": "default"}},
              "2": {"class_type": "UNETLoader", "inputs": {"unet_name": low, "weight_dtype": "default"}}}
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: source)
    got = applying.settings(1, "local:shelf/Video/wan22_extend_video.json")
    shown = {s["name"]: s["value"] for s in got["settings"]}
    assert shown["Wan high-noise model"] == high and shown["Wan low-noise model"] == low
    assert not any(m["name"].startswith("wan2.2_i2v_") and "noise_14B" in m["name"] for m in got["missing"]), got["missing"]
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: None)  # nothing to follow, nothing alike: missing, by its setting
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=lambda t: {**DEFS(t), "input": {"required": {
        **DEFS(t)["input"]["required"], "unet_name": [["other.safetensors"]]}}} if t == "UNETLoader" else DEFS(t)))
    gone = {m["name"]: m["setting"] for m in applying.settings(1, "local:shelf/Video/wan22_extend_video.json")["missing"]}
    assert gone["wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"] == "Wan high-noise model"


def test_a_low_noise_slot_offers_only_low_noise_models_and_a_high_noise_slot_only_high():
    """Redraw draws detail: its Wan model must be a low-noise one. Extend's two slots each get their half of a pair."""
    import gzip
    from tests.test_templates import DEFS
    files = ["wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
             "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "Wan/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors",
             "Wan/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors", "wan2.2_ti2v_5B_fp16.safetensors"]
    info = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "engine_object_info.json.gz").read_bytes()))
    unet = json.loads(json.dumps(info["UNETLoader"]))
    unet["input"]["required"]["unet_name"][0] = files
    defs = lambda t: unet if t == "UNETLoader" else DEFS(t)  # noqa: E731
    redraw = {s["name"]: s for s in applying._settings(json.loads((ROOT / "Video" / "wan22_redraw_video.json").read_text()), defs)}
    assert redraw["Wan low-noise model"]["options"] == [files[0]]  # text to video, low noise: an image-to-video model takes a picture Redraw has not
    extend = {s["name"]: s for s in applying._settings(json.loads((ROOT / "Video" / "wan22_extend_video.json").read_text()), defs)}
    assert extend["Wan high-noise model"]["options"] == [files[1], files[3]] and extend["Wan low-noise model"]["options"] == [files[2], files[4]]


def test_extend_starts_on_the_gguf_model_the_video_was_made_with(monkeypatch):
    """A video made with a GGUF Wan 2.2 pair: the GGUF loader's files count as the engine's, so the window starts on
    that pair rather than on the template's base files (the job then loads them with the GGUF loader)."""
    import copy
    from types import SimpleNamespace
    high, low = "Wan/Wan2.2-T2V_I2V-RemixHigh-GGUF-Q8_0.gguf", "Wan/Wan2.2-T2V_I2V-RemixLow-GGUF-Q8_0.gguf"
    base = ["wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"]

    def defs(t):
        d = DEFS("UNETLoader" if t == "UnetLoaderGGUF" else t)  # (the GGUF nodes: the same input, the GGUF files)
        if t in ("UNETLoader", "UnetLoaderGGUF") and d:
            d = copy.deepcopy(d)
            d["input"]["required"]["unet_name"] = [base if t == "UNETLoader" else [high, low]]
        return d
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=defs))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})
    source = {"1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": high}}, "2": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": low}}}
    monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None: source)
    for t in ("wan22_extend_video", "wan22_extend_video_svi"):  # Extend, and Extend, same person: the same
        got = {s["name"]: s for s in applying.settings(1, f"local:shelf/Video/{t}.json")["settings"]}
        assert got["Wan high-noise model"]["value"] == high and got["Wan low-noise model"]["value"] == low, t
    # Redraw has the low-noise half only: the low-noise half of the video's own pair
    assert {s["name"]: s["value"] for s in applying.settings(1, "local:shelf/Video/wan22_redraw_video.json")["settings"]}["Wan low-noise model"] == low
    # the video's model by default, not alone: the template's own (image to video) is offered too, though the
    # GGUF's name says it makes both kinds
    assert got["Wan high-noise model"]["options"] == [base[0], high] and got["Wan low-noise model"]["options"] == [base[1], low]


def test_your_default_model_comes_after_the_videos_own_and_before_the_templates(tmp_path):
    """Use by default (defaults.py): a template's model slot starts on the default for its family and kind, its
    low-noise file with it; the model the video was made with still comes first."""
    import copy

    from app import db, defaults
    from app.follow import choose
    db._local.__dict__.clear()
    db.init(tmp_path / "d.sqlite")
    c = db.connect()
    high, low = "Wan/Wan2.2-T2V_I2V-RemixHigh-GGUF-Q8_0.gguf", "Wan/Wan2.2-T2V_I2V-RemixLow-GGUF-Q8_0.gguf"
    base = ["wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"]
    other = ["Wan/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_v2.0.safetensors", "Wan/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_v2.0.safetensors"]

    def defs(t):
        d = DEFS("UNETLoader" if t == "UnetLoaderGGUF" else t)
        if t in ("UNETLoader", "UnetLoaderGGUF") and d:
            d = copy.deepcopy(d)
            d["input"]["required"]["unet_name"] = [[*base, *other] if t == "UNETLoader" else [high, low]]
        return d
    wf = json.loads((ROOT / "Video" / "wan22_extend_video.json").read_text())
    defaults.choose(c, high, "wan", ["t2v", "i2v"], True)
    assert defaults.kinds_of(c, high) == ["t2v", "i2v"]
    default = lambda f, have: defaults.for_slot(c, f, have)  # noqa: E731
    assert choose(wf, defs, None, default) == {base[0]: high, base[1]: low}  # no video to follow: yours
    made_with = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": other[0]}}, "2": {"class_type": "UNETLoader", "inputs": {"unet_name": other[1]}}}
    assert choose(wf, defs, made_with, default) == {base[0]: other[0], base[1]: other[1]}  # the video's own first
    defaults.choose(c, high, "", [], False)
    assert defaults.kinds_of(c, high) == [] and choose(wf, defs, None, default) == {}  # none: the template's own


def test_every_video_window_starts_on_the_gguf_pair_a_video_was_made_with(monkeypatch):
    """Each Wan 2.2 template that works on a video, for a video made by any Wan 2.2 template with a GGUF pair: every
    Wan 2.2 model the window starts on is that video's own (Redraw: its low-noise half)."""
    import copy
    from types import SimpleNamespace

    from app import canvas, families
    high, low = "Wan/Wan2.2-T2V_I2V-RemixHigh-GGUF-Q8_0.gguf", "Wan/Wan2.2-T2V_I2V-RemixLow-GGUF-Q8_0.gguf"

    def defs(t):
        d = DEFS("UNETLoader" if t == "UnetLoaderGGUF" else t)
        if t == "UnetLoaderGGUF" and d:
            d = copy.deepcopy(d)
            d["input"]["required"]["unet_name"] = [[high, low]]
        return d
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=defs))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})

    def made_with_gguf(wf):  # the job as the engine ran it, its Wan 2.2 loaders given the GGUF pair
        g = canvas.to_api(copy.deepcopy(wf), defs)
        for n in g.values():
            role = families.noise_role(str(n["inputs"].get("unet_name", ""))) if n.get("class_type") == "UNETLoader" else None
            if role:
                n["class_type"], n["inputs"] = "UnetLoaderGGUF", {"unet_name": high if role == "high" else low}
        return g
    files = sorted((ROOT / "Video").glob("wan22*.json"))
    made = {f.stem: made_with_gguf(json.loads(f.read_text())) for f in files}
    made = {k: g for k, g in made.items() if any(n["class_type"] == "UnetLoaderGGUF" for n in g.values())}
    windows = [f.stem for f in files if (json.loads(f.read_text()).get("extra") or {}).get("shelf", {}).get("applies_to") == "videos"]
    assert len(made) > 10 and {"wan22_extend_video", "wan22_extend_video_svi", "wan22_redraw_video"} <= set(windows)
    for by, source in made.items():
        monkeypatch.setattr(applying, "_source_of", lambda c, iid, artifact=None, source=source: source)
        for t in windows:
            for s in applying.settings(1, f"local:shelf/Video/{t}.json")["settings"]:
                v = s.get("value")
                if isinstance(v, str) and families.noise_role(v) and "wan2.2" in v.lower():
                    assert v in (high, low), (by, t, s["name"], v)


def test_edit_with_words_is_in_a_picture_s_enhance_menu_and_still_a_way_to_change_a_picture_in_new_task():
    wf = json.loads((ROOT / "Edit" / "edit_with_words.json").read_text())
    shelf = wf["extra"]["shelf"]
    assert (shelf["applies_to"], shelf["menu"]) == ("images", "Edit with words")
    assert [s["name"] for s in applying._settings(wf, DEFS)][0] == "What to change"
    from app import converting
    assert any("edit_with_words" in t["path"] for t in converting.of_kind("i2i"))


def test_restore_a_photograph_from_the_enhance_menu_its_switches_reach_the_job():
    """A picture's Enhance menu has Restore photograph: its window shows the switches, and what is chosen is what runs
    (Keep the photograph off: the model's picture is saved, and the photograph is not mixed back in)."""
    wf = json.loads((ROOT / "Edit" / "restore_photo.json").read_text())
    shelf = wf["extra"]["shelf"]
    assert (shelf["applies_to"], shelf["menu"]) == ("images", "Restore photograph")
    shown = {s["name"]: s for s in applying._settings(wf, DEFS)}
    assert list(shown)[:4] == ["What to restore", "Colourise", "Keep the photograph", "Enlarge 2×"]
    assert (shown["Colourise"]["value"], shown["Keep the photograph"]["value"], shown["Enlarge 2×"]["value"]) == (False, True, False)
    assert shown["Keep the photograph"]["kind"] == "BOOLEAN" and "softness" in shown["What to restore"]["value"]
    job = canvas.to_api(copy.deepcopy(wf), DEFS, random.Random(0))
    keep = next(n for n in job.values() if n["class_type"] == "ShelfKeepPhoto")
    assert job[keep["inputs"]["photo"][0]]["class_type"] == "LoadImage"          # the photograph itself, at its own size
    assert job[keep["inputs"]["restored"][0]]["class_type"] == "VAEDecode"       # and the model's picture, for its colours
    switches = {n["_meta"]["title"]: n["inputs"]["switch"] for n in job.values() if n["class_type"] == "ComfySwitchNode"}
    assert switches == {"Colourise": False, "Keep the photograph": True, "Enlarge 2×": False}
    applying._set(wf, {"Keep the photograph": False, "Colourise": True}, DEFS)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    assert {n["_meta"]["title"]: n["inputs"]["switch"] for n in job.values() if n["class_type"] == "ComfySwitchNode"} == \
        {"Colourise": True, "Keep the photograph": False, "Enlarge 2×": False}


def test_a_restored_photographs_prompt_is_the_one_its_switch_chose():
    """The job's words are read through the Colourise switch, off or on. (On, the switch's own yes was taken for the
    words, and the result arrived with "parser error: expected string or bytes-like object, got 'bool'".)"""
    from app import comfymeta
    said = {}
    for colourise in (False, True):
        wf = json.loads((ROOT / "Edit" / "restore_photo.json").read_text())
        applying._set(wf, {"Colourise": colourise}, DEFS)
        said[colourise] = comfymeta.parse_graph(canvas.to_api(wf, DEFS, random.Random(0)))["positive"]
    assert said[False].startswith("Restore this old photograph.") and "Colourise" not in said[False]
    assert said[True].startswith("Restore this old photograph.") and said[True].endswith("natural skin tones.")
    assert comfymeta.normalize_text(True) == "" and comfymeta.normalize_text(None) == "" and comfymeta.normalize_text(" a  b ") == "a b"


def test_a_template_for_several_pictures_has_a_loader_for_each_and_calls_them_as_its_model_does(monkeypatch):
    """Characters in a new scene: built again with as many pictures as were picked, each in a loader of its own and
    given to the model in that order. "picture 2" in the prompt is written as the model's tag."""
    from types import SimpleNamespace

    import pytest
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    two = json.loads((ROOT / "Video" / "h3_reference_to_video.json").read_text())
    wf = applying._for_file(None, two, 1, pictures=4)
    loaders = sorted((n for n in wf["nodes"] if n["type"] == "LoadImage"), key=lambda n: n["id"])
    assert [n["title"] for n in loaders] == [f"Picture {i}" for i in range(1, 5)]
    for i, n in enumerate(loaders):
        n["widgets_values"][0] = f"{i + 1}.png"
    applying._set(wf, {"Prompt": "The man in picture 1 waves at <Picture 2>. Imagen 3 is the street, and picture 7 is nobody."}, DEFS)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    assert any("The man in <Picture 1> waves at <Picture 2>. <Picture 3> is the street, and picture 7 is nobody." in map(str, n["inputs"].values()) for n in job.values())
    node = next(n for n in job.values() if n["class_type"] == "MiniMaxH3ReferenceToVideo")
    refs = [v for k, v in sorted(node["inputs"].items()) if "ref_image" in k and isinstance(v, list)]

    def loaded(ref):  # the picture a link comes from, through what scales it
        n = job[ref[0]]
        return n["inputs"]["image"] if n["class_type"] == "LoadImage" else loaded(next(v for v in n["inputs"].values() if isinstance(v, list)))
    assert [loaded(r) for r in refs] == ["1.png", "2.png", "3.png", "4.png"]
    assert applying._groups(two, [5, 3, 9]) == [[5, 3, 9]]  # one job of them all, in the order given
    ends = json.loads((ROOT / "Video" / "wan22_first_last_frame.json").read_text())
    for wf, ids, says in ((ends, [1, 2, 3], "works on 2 pictures"), (two, [1], "works on 2 to 9 pictures"), (two, list(range(10)), "2 to 9")):
        with pytest.raises(applying.HTTPException, match=says) as e:
            applying._groups(wf, ids)
        assert e.value.status_code == 422


def test_a_template_drawn_with_a_loader_for_the_most_pictures_leaves_out_those_a_job_has_none_for(monkeypatch):
    """Somebody's own template, which ComfyShelf cannot build anew: its unused loaders go, and what only they fed. They
    kept the picture the template was saved with, and it was in the job."""
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    ours = json.loads((ROOT / "Video" / "h3_reference_to_video.json").read_text())
    drawn = applying._for_file(None, ours, 1, pictures=5)
    drawn["extra"]["shelf"].pop("spec")
    before = copy.deepcopy(drawn)
    for many in (1, 3, 5):
        theirs, built = (canvas.to_api(applying._for_file(None, wf, 1, pictures=many), DEFS, random.Random(0)) for wf in (drawn, ours))
        kinds = lambda job: sorted(n["class_type"] for n in job.values())  # noqa: E731
        assert kinds(theirs) == kinds(built) and kinds(theirs).count("LoadImage") == many
        assert len(graph.check(theirs, DEFS)) == len(graph.check(built, DEFS))  # nothing left without what it needs
    assert drawn == before
    assert applying._together(drawn)["max"] == 5 and applying._together(ours)["max"] == 9  # never more than it has loaders for


def test_a_template_saved_from_the_canvas_keeps_what_its_card_says(monkeypatch, tmp_path):
    """Its menu, tips and pictures: a template can be made in the app. Not what the app builds the shipped one from."""
    from app import templates
    monkeypatch.setattr(templates, "roots", lambda: {"mine": ("Yours", [tmp_path])})
    ours = json.loads((ROOT / "Video" / "h3_reference_to_video.json").read_text())
    templates.save("My cast", ours, "")
    [t] = templates.index()[0]["templates"]
    assert (t["title"], t["menu"], t["applies_to"], t["scenes"], t["together"]["max"]) == ("My cast", "My cast", "images", True, 2)
    card = json.loads((tmp_path / "My cast.json").read_text())["extra"]["shelf"]
    assert card["tips"] == ours["extra"]["shelf"]["tips"] and "spec" not in card
    templates.save("Longer", json.loads((ROOT / "Video" / "wan22_fix_identity.json").read_text()))  # built for each video's length
    assert "applies_to" not in next(t for t in templates.index()[0]["templates"] if t["title"] == "Longer")


def test_a_file_in_its_folder_is_not_missing_whatever_the_engine_s_list_says(tmp_path, monkeypatch):
    """Downloaded a moment ago, while the engine was at work: its list of the folder is the one from before. The window
    offered the file for download again."""
    from app import folders
    wf = json.loads((ROOT / "Video" / "slower_video.json").read_text())
    monkeypatch.setattr(folders, "builtin_dir", lambda: tmp_path)
    monkeypatch.setattr(folders, "extra", lambda slot: None)
    assert [m["name"] for m in applying._lacking(wf, DEFS)] == ["film_net_fp16.safetensors"]
    (tmp_path / "frame_interpolation").mkdir()
    (tmp_path / "frame_interpolation" / "film_net_fp16.safetensors.part").write_bytes(b"x")  # on its way: still missing
    assert len(applying._lacking(wf, DEFS)) == 1
    (tmp_path / "frame_interpolation" / "film_net_fp16.safetensors").write_bytes(b"x")
    assert applying._lacking(wf, DEFS) == []


def test_a_job_is_not_refused_for_a_file_that_is_in_its_folder(tmp_path, monkeypatch):
    """The window counted the file as there, and queueing refused it: it read a list of the engine from before."""
    from app import folders, graph
    old = {"LoadMoGeModel": {"input": {"required": {"model_name": ["COMBO", {"options": []}]}}}}
    job = {"9": {"class_type": "LoadMoGeModel", "inputs": {"model_name": "moge_2_vitl_normal_fp16.safetensors"}}}
    monkeypatch.setattr(folders, "builtin_dir", lambda: tmp_path)
    monkeypatch.setattr(folders, "extra", lambda slot: None)
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: old)  # (the engine at work: the list kept is given again)
    assert applying._refused(job, old) == ["LoadMoGeModel (9): model_name moge_2_vitl_normal_fp16.safetensors isn't in ComfyUI"]
    (tmp_path / "geometry_estimation").mkdir()
    (tmp_path / "geometry_estimation" / "moge_2_vitl_normal_fp16.safetensors").write_bytes(b"x")
    assert applying._refused(job, old) == []
    new = {"LoadMoGeModel": {"input": {"required": {"model_name": ["COMBO", {"options": ["moge_2_vitl_normal_fp16.safetensors"]}]}}}}
    (tmp_path / "geometry_estimation" / "moge_2_vitl_normal_fp16.safetensors").unlink()
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: new if fresh else old)
    assert applying._refused(job, old) == []  # the engine's list as it is now has it
    assert graph.check(job, old.get) != []
