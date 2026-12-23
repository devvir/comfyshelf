"""Text encoders and VAEs chosen once (encoders.py): used wherever a workflow names another version of them."""
from app import db, encoders
from tests.test_generate import env  # noqa: F401 - the fixture

H3 = ["qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "qwen3vl_32b_minimax_h3_int8_convrot_uncensored.safetensors"]
OTHER = ["umt5_xxl_fp8_e4m3fn_scaled.safetensors", "umt5_xxl_fp16.safetensors", "clip_l.safetensors"]


class Engine:
    def combo(self, node, key):
        return [*H3, *OTHER]


def test_the_versions_of_a_file_and_its_remixes_are_one_group():
    g = encoders.groups([*H3, *OTHER])
    assert sorted(map(sorted, g.values())) == sorted([sorted(H3), sorted(OTHER[:2]), [OTHER[2]]])


def test_the_one_you_chose_is_used_where_a_workflow_names_another_version(env):  # noqa: F811
    c = db.connect()
    graph = {"1": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax"}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "clip_l.safetensors", "type": "stable_diffusion"}}}
    assert not encoders.apply(c, Engine(), graph)  # nothing chosen: each workflow's own
    encoders.choose(c, H3[1], [*H3, *OTHER], True)
    assert encoders.apply(c, Engine(), graph) and graph["1"]["inputs"]["clip_name"] == H3[1]
    assert graph["2"]["inputs"]["clip_name"] == "clip_l.safetensors"  # another group: left as it is
    encoders.choose(c, H3[1], [*H3, *OTHER], False)
    assert encoders.chosen(c) == {}
