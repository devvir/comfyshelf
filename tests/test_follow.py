"""The models a template is applied with, chosen for the file (app/follow.py)."""
from app import follow

T_HIGH, T_LOW = "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"
L_HIGH, L_LOW = "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"
R_HIGH, R_LOW = "Wan/wan22RemixT2VI2V_i2vHighV20.safetensors", "Wan/wan22RemixT2VI2V_i2vLowV20.safetensors"


def _defs(unets: list[str], loras: list[str]):
    d = {"UNETLoader": {"name": "UNETLoader", "input": {"required": {"unet_name": [unets], "weight_dtype": [["default", "fp8_e4m3fn"]]}}},
         "LoraLoaderModelOnly": {"name": "LoraLoaderModelOnly", "input": {"required": {"model": ["MODEL"], "lora_name": [loras],
                                                                                       "strength_model": ["FLOAT", {"default": 1.0}]}}}}
    return d.get


def _template() -> dict:
    return {"nodes": [{"id": 1, "type": "UNETLoader", "widgets_values": [T_HIGH, "default"]},
                      {"id": 2, "type": "UNETLoader", "widgets_values": [T_LOW, "default"]},
                      {"id": 3, "type": "LoraLoaderModelOnly", "widgets_values": [L_HIGH, 1.0]},
                      {"id": 4, "type": "LoraLoaderModelOnly", "widgets_values": [L_LOW, 1.0]}]}


def _source(*unets: str) -> dict:
    return {str(i): {"class_type": "UNETLoader", "inputs": {"unet_name": u, "weight_dtype": "default"}} for i, u in enumerate(unets)}


def test_a_video_made_with_a_finetune_is_extended_with_it_high_for_high_low_for_low():
    defs = _defs([R_HIGH, R_LOW], [L_HIGH, L_LOW])  # the base model is not even here
    wf = follow.apply(_template(), follow.choose(_template(), defs, _source(R_LOW, R_HIGH)))
    assert [n["widgets_values"][0] for n in wf["nodes"]] == [R_HIGH, R_LOW, L_HIGH, L_LOW]


def test_the_source_s_model_is_used_even_when_the_template_s_is_here():
    defs = _defs([T_HIGH, T_LOW, R_HIGH, R_LOW], [L_HIGH, L_LOW])
    assert follow.choose(_template(), defs, _source(R_HIGH, R_LOW)) == {T_HIGH: R_HIGH, T_LOW: R_LOW}


def test_a_text_to_video_source_or_one_the_engine_lacks_is_not_followed():
    t2v = ("wan2.2_t2v_high_noise_14B.safetensors", "wan2.2_t2v_low_noise_14B.safetensors")
    defs = _defs([T_HIGH, T_LOW, *t2v], [L_HIGH, L_LOW])
    assert follow.choose(_template(), defs, _source(*t2v)) == {}
    assert follow.choose(_template(), _defs([T_HIGH, T_LOW], [L_HIGH, L_LOW]), _source(R_HIGH, R_LOW)) == {}


def test_without_the_template_s_files_ones_the_engine_has_stand_in():
    other_lora_high, other_lora_low = L_HIGH.replace(".safetensors", "_bf16.safetensors"), L_LOW.replace(".safetensors", "_bf16.safetensors")
    defs = _defs([R_HIGH, R_LOW], [other_lora_high, other_lora_low])
    use = follow.choose(_template(), defs, None)  # a picture: no workflow to follow
    assert use[T_HIGH] == R_HIGH and use[T_LOW] == R_LOW
    assert use[L_HIGH] == other_lora_high and use[L_LOW] == other_lora_low
