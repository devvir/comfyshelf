"""What a model file is, told by what is in it (signatures.py, model_header.py, told.py): a meaningless name is no matter."""
import json
import struct

import pytest

from app import families, model_header, signatures, told, traits
from app.traits import images, user
from tests.test_queue import env  # noqa: F401


def shapes_of(s: signatures.Sign) -> dict[str, tuple[int, ...]]:
    """The least a file has that fits a line."""
    out = {k.replace(".*", ".weight"): (8, 8) for k in s.has}
    for k, (at, n) in s.size.items():
        out[k] = tuple(n if i == at else 8 for i in range(2))
    return out


def safetensors(path, shapes, notes=None):
    head = json.dumps({**({"__metadata__": notes} if notes else {}), **{k: {"dtype": "F16", "shape": list(v), "data_offsets": [0, 0]} for k, v in shapes.items()}}).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(head)) + head)


def gguf(path, shapes, notes=None):
    def words(s):
        return struct.pack("<Q", len(s)) + s.encode()
    out = b"GGUF" + struct.pack("<IQQ", 3, len(shapes), 2 + len(notes or {}))
    out += words("general.architecture") + struct.pack("<I", 8) + words("wan")
    out += words("tokenizer.scores") + struct.pack("<IIQ", 9, 6, 40) + b"\0" * 160
    for k, v in (notes or {}).items():
        out += words(k) + struct.pack("<IIQ", 9, 5, len(v)) + struct.pack(f"<{len(v)}i", *v)
    for k, v in shapes.items():
        out += words(k) + struct.pack("<I", len(v)) + b"".join(struct.pack("<Q", d) for d in reversed(v)) + struct.pack("<IQ", 1, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(out)


@pytest.mark.parametrize("s", signatures.SIGNS, ids=lambda s: f"{s.family}-{s.starts}")
def test_each_line_is_reached_and_names_a_family_there_is(s):
    assert s.family in families.FAMILIES or s.family in families.OTHER_LABELS
    t = signatures.tell(model_header.Header(shapes_of(s), {"config": s.noted}))
    assert t == signatures.Told(s.family, s.starts)  # no line above takes it first
    inside = {f"model.diffusion_model.{k}": v for k, v in shapes_of(s).items()} | {f"model.diffusion_model.more.{i}": (1,) for i in range(6)}
    assert signatures.tell(model_header.Header(inside | {"first_stage_model.x": (1,)}, {"config": s.noted})).family == s.family  # in a whole checkpoint


def test_what_cannot_be_told_is_not_guessed():
    assert signatures.tell(model_header.Header({"some.weight": (8, 8)})) is None
    fifteen = {"txt_in.individual_token_refiner.blocks.0.norm1.weight": (8,), "vision_in.proj.0.weight": (8, 8)}
    assert signatures.tell(model_header.Header(fifteen)) is None  # Hunyuan Video 1.5, or Capybara


def test_a_lora_says_what_it_was_trained_on():
    def of(**notes):
        t = signatures.tell(model_header.Header({"lora_unet_x.alpha": ()}, notes))
        return t and t.family
    assert of(ss_base_model_version="sdxl_base_v1-0") == "sdxl"
    assert of(ss_base_model_version="sd_v1") == "sd15"
    assert of(**{"modelspec.architecture": "flux-1-dev/lora"}) == "flux"
    assert of(**{"modelspec.architecture": "stable-diffusion-xl-v1-base/lora"}) == "sdxl"
    assert of(ss_base_model_version="something") is None


def test_a_gguf_file_is_read_too(tmp_path):
    # its patch embedding has five dimensions, which the format does not take: kept flat, its shape noted
    gguf(tmp_path / "x.gguf", {"head.modulation": (1, 2, 5120), "patch_embedding.weight": (5120 * 36, 4)}, {"comfy.gguf.orig_shape.patch_embedding.weight": [5120, 36, 1, 2, 2]})
    h = model_header.read(tmp_path / "x.gguf")
    assert h.shapes["patch_embedding.weight"] == (5120, 36, 1, 2, 2) and h.shapes["head.modulation"] == (1, 2, 5120)
    assert signatures.tell(h) == signatures.Told("wan", "i2v")
    (tmp_path / "cut.gguf").write_bytes((tmp_path / "x.gguf").read_bytes()[:60])
    assert model_header.read(tmp_path / "cut.gguf") is None


@pytest.fixture
def c(env):  # noqa: F811
    images._kept = (0.0, None, {})
    yield env[0]
    for t in ("model_told", "model_files", "model_info"):
        env[0].execute(f"DELETE FROM {t}")
    env[0].execute("DELETE FROM settings WHERE key LIKE 'family:%' OR key LIKE 'makes:%'")
    env[0].commit()


def test_the_file_wins_over_its_name_and_the_user_over_the_file(c, tmp_path):
    wan = {"head.modulation": (1, 2, 5120), "patch_embedding.weight": (5120, 36, 1, 2, 2)}
    safetensors(tmp_path / "diffusion_models/abc_v3.safetensors", wan)
    safetensors(tmp_path / "diffusion_models/Flux/my_t2v.safetensors", wan)
    for rel in told.files(tmp_path):
        assert told.look(c, tmp_path, rel)
        assert not told.look(c, tmp_path, rel)  # read once
    own = traits.of(c, "abc_v3.safetensors")
    assert (own.family, own.family_from, own.starts_from, own.kinds, own.kinds_from) == ("wan", "file", "i2v", ("i2v",), "file")
    wrong = traits.of(c, "Flux/my_t2v.safetensors")
    assert (wrong.family, wrong.starts_from) == ("wan", "i2v")
    user.set_family(c, "abc_v3.safetensors", "ltx")
    assert traits.of(c, "abc_v3.safetensors").family_from == "set"
    safetensors(tmp_path / "diffusion_models/abc_v3.safetensors", {"joint_blocks.0.context_block.attn.qkv.weight": (8, 8)})
    user.set_family(c, "abc_v3.safetensors", None)
    assert told.look(c, tmp_path, "diffusion_models/abc_v3.safetensors") and traits.of(c, "abc_v3.safetensors").family == "sd35"  # another file under the same name


def test_civitai_says_what_a_file_is_when_the_file_does_not(c):
    c.execute("INSERT INTO model_files VALUES ('diffusion_models/abc.ckpt', 1, 1, 'aa')")
    c.execute("INSERT INTO model_info VALUES ('aa', ?, 1)", (json.dumps({"base": "Wan Video 2.2 I2V-A14B"}),))
    own = traits.of(c, "abc.ckpt")
    assert (own.family, own.family_from, own.starts_from, own.kinds) == ("wan", "civitai", "i2v", ("i2v",))
    assert [families.of_base(b) for b in ("Qwen", "Flux.1 D", "ZImageTurbo", "Illustrious", "SD 1.5", "Other")] == ["qwen_image", "flux", "zimage", "sdxl", "sd15", None]


def test_a_new_file_goes_to_its_family_by_what_is_in_it(c, tmp_path):
    from app import model_folders
    safetensors(tmp_path / "diffusion_models/abc.safetensors", {"head.modulation": (1, 2, 5120), "patch_embedding.weight": (5120, 16, 1, 2, 2)})
    assert model_folders.place(c, tmp_path, "diffusion_models", "abc.safetensors") == "diffusion_models/Wan/abc.safetensors"


def test_reading_what_files_are_leaves_the_database_free(c, tmp_path):
    """Models are put in order by a thread of its own when ComfyShelf starts. It kept its line of the table unsaved
    once, and with it the whole database: nothing else could be saved until a restart."""
    import sqlite3
    import threading

    from app import db, model_folders
    safetensors(tmp_path / "diffusion_models/nobody_knows.safetensors", {"some.weight": (8, 8)})
    safetensors(tmp_path / "loras/abc.safetensors", {"x": ()}, {"ss_base_model_version": "sdxl_base_v1-0"})
    held = []

    def tidy():
        model_folders.tidy(tmp_path)
        held.append(db.connect().in_transaction)
    t = threading.Thread(target=tidy)
    t.start()
    t.join()
    assert held == [False]
    other = sqlite3.connect(db._path, timeout=0.1)
    other.execute("INSERT INTO settings(key, value) VALUES ('test.free', '1')")
    other.rollback()
    other.close()
