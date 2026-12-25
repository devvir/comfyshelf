"""What a model makes (makes.py): told by the templates made for it and the words of its name, of what its family's
workflows make; said otherwise in Library > Models, and followed by New task's model list."""
from app import db, makes
from tests.test_generate import env  # noqa: F401 - the fixture


def test_a_model_makes_what_its_templates_and_its_name_say_of_what_its_family_makes():
    assert makes.of_family("sdxl")[:1] == ["t2i"] and "t2v" not in makes.of_family("sdxl")  # pictures only
    assert {"t2v", "i2v"} <= set(makes.of_family("wan"))
    assert "i2v" in makes.guess("wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "wan")[0]  # the low-noise one of the pair too
    assert "t2v" not in makes.guess("wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan")[0]
    assert {"t2v", "i2v"} <= set(makes.guess("wan2.2_ti2v_5B_fp16.safetensors", "wan")[0])
    kinds, how = makes.guess("Wan/my_own_finetune.safetensors", "wan")  # its name says nothing: what its family makes
    assert how == "family" and kinds == makes.of_family("wan")


def test_what_you_say_a_model_makes_is_kept_and_cleared(env):  # noqa: F811
    c = db.connect()
    f = "Wan/my_own_finetune.safetensors"
    makes.put(c, f, ["i2v"])
    assert makes.of(f, "wan", makes.overrides(c)) == (["i2v"], "set")
    makes.put(c, f, None)
    assert makes.of(f, "wan", makes.overrides(c))[1] == "family"
