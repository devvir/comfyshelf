"""What a model file is (app/traits): one answer for its family, what it makes, what a video model starts from and
which of a pair it is, from what the user said, its path, the images and the workflows there are."""
import re
from pathlib import Path

import pytest

from app import follow, traits
from app.traits import images, user, workflows
from tests.test_queue import env  # noqa: F401

APP = Path(traits.__file__).parent.parent


@pytest.fixture
def c(env):  # noqa: F811
    images._kept = (0.0, None, {})
    yield env[0]
    env[0].execute("DELETE FROM settings WHERE key LIKE 'family:%' OR key LIKE 'makes:%'")  # nothing said is left for other tests
    env[0].commit()


def test_a_family_is_told_by_the_folder_then_the_name_then_the_video_families():
    said = traits.Book(None).family
    assert said("SDXL/juggernautXL_ragnarok.safetensors") == ("sdxl", "folder")
    assert said("Chroma1-HD.safetensors") == ("chroma", "name")
    assert said("Wan/remix_high_v3.safetensors") == ("wan", "folder")  # Wan: no picture recipes, told all the same
    assert said("wan2.2_i2v_high_noise_14B.safetensors") == ("wan", "name")
    assert said("something.safetensors") == ("", None)
    assert traits.of(None, None).family == ""


def test_what_the_user_set_comes_first_and_the_images_last(c):
    for f in ("odd.safetensors", "SDXL/x.safetensors", "SDXL/y.safetensors"):
        c.execute("INSERT INTO images (sha256, size, mtime_ns, path, model_file, family) VALUES (?, 1, 1, ?, ?, 'flux')", (f, f"/{f}.png", f))
    user.set_family(c, "SDXL/x.safetensors", "chroma")
    said = traits.Book(c).family
    assert said("SDXL/x.safetensors") == ("chroma", "set")
    assert said("SDXL/y.safetensors") == ("sdxl", "folder")  # the path before the images
    assert said("odd.safetensors") == ("flux", "images")
    user.set_family(c, "SDXL/x.safetensors", None)
    assert traits.Book(c).family("SDXL/x.safetensors") == ("sdxl", "folder")


def test_a_model_makes_what_its_templates_and_its_name_say_of_what_its_family_makes():
    assert workflows.of_family(None, "sdxl")[:1] == ["t2i"] and "t2v" not in workflows.of_family(None, "sdxl")  # pictures only
    assert {"t2v", "i2v"} <= set(workflows.of_family(None, "wan"))
    of = traits.Book(None).of
    assert "i2v" in of("wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors").kinds  # the low-noise one of the pair too
    assert "t2v" not in of("wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors").kinds
    assert {"t2v", "i2v"} <= set(of("wan2.2_ti2v_5B_fp16.safetensors").kinds)
    assert of("smoothMixWan2214B_t2vV40High.safetensors").kinds == ("t2v",)  # the word stuck to the next one
    own = of("Wan/my_own_finetune.safetensors")  # its name says nothing: what its family makes
    assert own.kinds_from == "family" and list(own.kinds) == workflows.of_family(None, "wan")


def test_a_picture_model_that_starts_a_video_makes_pictures():
    """Library said Z-Image makes videos from text: one template draws its first picture with it, and Wan does the rest."""
    book = traits.Book(None)
    assert not {"t2v", "i2v", "v2v"} & set(book.of("z_image_turbo_bf16.safetensors").kinds)
    assert "t2v" not in workflows.of_family(None, "zimage") and "t2i" in book.of("z_image_turbo_bf16.safetensors").kinds


def test_what_you_say_a_model_makes_is_kept_and_cleared(c):
    f = "Wan/my_own_finetune.safetensors"
    user.set_kinds(c, f, ["i2v"])
    own = traits.of(c, f)
    assert (own.kinds, own.kinds_from, own.starts_from) == (("i2v",), "set", "i2v")
    user.set_kinds(c, f, None)
    assert traits.of(c, f).kinds_from == "family" and traits.of(c, f).starts_from is None


def test_a_template_shows_a_use_of_a_model_not_its_limits():
    """VACE has a template from a picture only, and makes videos from text too: no warning about it."""
    book = traits.Book(None)
    assert book.of("wan2.1_vace_14B_fp16.safetensors").starts_from is None
    assert book.mismatch("wan2.1_vace_14B_fp16.safetensors", "wan2.2_t2v_high_noise_14B.safetensors") is None
    assert "from text only" in book.mismatch("wan2.2_t2v_x.safetensors", "wan2.2_i2v_x.safetensors")


def test_what_the_user_said_counts_where_a_template_follows_a_model(c):
    """The family and kinds set in the Library reached New task's list and nothing else: extending a video made with a
    model of an unusual name went back to the template's own model."""
    from tests.test_follow import L_HIGH, L_LOW, T_HIGH, T_LOW, _defs, _source, _template
    high, low = "mine_high_v1.safetensors", "mine_low_v1.safetensors"
    defs = _defs([T_HIGH, T_LOW, high, low], [L_HIGH, L_LOW])
    go = lambda: follow.choose(_template(), defs, _source(high, low), book=traits.Book(c))  # noqa: E731
    assert go() == {}
    for f in (high, low):
        user.set_family(c, f, "wan")
    assert go() == {T_HIGH: high, T_LOW: low}
    user.set_kinds(c, high, ["t2v"])  # made for text: not for a template that starts from a picture
    assert go() == {}


def test_nobody_tells_what_a_model_is_by_itself():
    """families.guess and the words of names are read by the sources alone. What a workflow's own family is
    (anatomy.py, comfymeta.py) is read from the file, with no database at hand."""
    wrong = re.compile(r"families\.(guess|noise_role)\(|\.fits\b(?!\()")
    found = [f"{p.relative_to(APP)}: {line.strip()}" for p in APP.rglob("*.py") if p.parent.name != "traits" and p.name != "families.py"
             for line in p.read_text().splitlines() if wrong.search(line)]
    assert [x for x in found if not x.startswith("inspection")] == []


def test_every_source_is_found():
    assert [s.__name__ for s in traits._sources()] == ["User", "File", "Civitai", "Path", "Workflows", "Images", "Least"]
