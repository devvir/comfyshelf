"""Which family a model file belongs to (families.guess, and shelf.family_source over it): the one guess by name,
with what the user set and what the images say on top."""
from app import families, shelf


def test_a_file_s_family_is_told_by_its_folder_then_its_name_then_the_video_families():
    assert families.guess("SDXL/juggernautXL_ragnarok.safetensors") == ("sdxl", "folder")
    assert families.guess("Chroma1-HD.safetensors") == ("chroma", "name")
    assert families.guess("Wan/remix_high_v3.safetensors") == ("wan", "folder")  # Wan: no picture recipes, told all the same
    assert families.guess("wan2.2_i2v_high_noise_14B.safetensors") == ("wan", "name")
    assert families.guess("something.safetensors") == (None, None)
    assert families.of_file("Wan/remix_high_v3.safetensors") == "wan"


def test_what_the_user_set_comes_first_and_the_images_last():
    assert shelf.family_source("SDXL/x.safetensors", {"SDXL/x.safetensors": "pony"}, {}) == ("pony", "set")
    assert shelf.family_source("odd.safetensors", {}, {"odd.safetensors": "flux"}) == ("flux", "images")
    assert shelf.family_source("SDXL/x.safetensors", {}, {"SDXL/x.safetensors": "flux"}) == ("sdxl", "folder")  # the path before the images
