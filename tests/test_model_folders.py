"""Models in their family's folder: moved there when ComfyShelf starts, downloaded there, and found there by the
workflows that named them where they were."""
from pathlib import Path

from app import db, model_folders, shelf
from app.traits import user
from app.explore import civitai


def _put(p: Path, data: bytes = b"m" * 4096) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def test_a_model_in_a_kinds_folder_goes_into_its_familys_folder(tmp_path):
    db.init(tmp_path / "t.sqlite")
    c = db.connect()
    root = tmp_path / "models"
    _put(root / "checkpoints" / "juggernautXL_v9.safetensors")       # its name says SDXL
    _put(root / "checkpoints" / "juggernautXL_v9.preview.png", b"p")  # what goes with it
    _put(root / "checkpoints" / "mystery.safetensors")               # a family nothing tells: it stays
    _put(root / "loras" / "pony_style_v2.safetensors")              # Pony, a line of SDXL: its own folder
    _put(root / "diffusion_models" / "smoothMixWan2214B_i2vV20High.safetensors")
    _put(root / "checkpoints" / "mine" / "fluxDev.safetensors")       # already in a folder: yours, left there
    _put(root / "checkpoints" / "SDXL" / "dreamshaperXL.safetensors", b"same" * 1024)
    _put(root / "checkpoints" / "dreamshaperXL.safetensors", b"same" * 1024)  # the same file twice: one stays
    _put(root / "checkpoints" / "SDXL" / "realvisXL.safetensors", b"one" * 1024)
    _put(root / "checkpoints" / "realvisXL.safetensors", b"two" * 1024)       # another file of that name: neither moves
    _put(root / "checkpoints" / "odd_one.safetensors")
    head = b'{"blocks.0.self_attn.q.weight": {"dtype": "F16", "shape": [1], "data_offsets": [0, 2]}}'
    _put(root / "checkpoints" / "wan22Enhanced_nsfwV2Q8High.safetensors", len(head).to_bytes(8, "little") + head + b"\0\0")  # a diffusion model alone, called a checkpoint
    _put(root / "checkpoints" / "Wan" / "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", len(head).to_bytes(8, "little") + head + b"\0\0")  # one in a family folder already
    user.set_family(c, "odd_one.safetensors", "flux")                   # its family, said by hand: kept with it
    assert model_folders.tidy(root) == 7
    has = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    assert has == ["checkpoints/Flux/odd_one.safetensors", "checkpoints/SDXL/dreamshaperXL.safetensors", "checkpoints/SDXL/juggernautXL_v9.preview.png",
                   "checkpoints/SDXL/juggernautXL_v9.safetensors", "checkpoints/SDXL/realvisXL.safetensors", "checkpoints/mine/fluxDev.safetensors",
                   "checkpoints/mystery.safetensors", "checkpoints/realvisXL.safetensors", "diffusion_models/Wan/smoothMixWan2214B_i2vV20High.safetensors", "diffusion_models/Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
                   "diffusion_models/Wan/wan22Enhanced_nsfwV2Q8High.safetensors",
                   "loras/Pony/pony_style_v2.safetensors"]
    assert model_folders.unmoved == ["checkpoints/realvisXL.safetensors"]
    assert user.families(c) == {"Flux/odd_one.safetensors": "flux"}
    assert model_folders.tidy(root) == 0  # nothing more to do


def test_explore_downloads_into_the_family_s_folder_its_base_model_names():
    f = {"name": "x.safetensors", "downloadUrl": "https://civitai.com/api/download/models/1", "type": "Model"}
    assert civitai._file(f, "LORA", "Pony")["folder"] == "loras/Pony"
    assert civitai._file(f, "Checkpoint", "SDXL 1.0")["folder"] == "checkpoints/SDXL"
    assert civitai._file(f, "Checkpoint", "Wan Video 2.2 I2V-A14B")["folder"] == "diffusion_models/Wan"  # Wan only comes as a diffusion model alone
    assert civitai._file(f, "Checkpoint", "Some new thing")["folder"] == "checkpoints"
    assert civitai._file({**f, "type": "VAE"}, "Checkpoint", "SDXL 1.0")["folder"] == "vae"


def test_a_job_naming_a_file_where_it_was_finds_it_in_its_new_folder():
    class Engine:
        def combo(self, node, key):
            return {"lora_name": ["SDXL/detail.safetensors"], "ckpt_name": ["SDXL/juggernautXL_v9.safetensors"]}.get(key, [])
    graph = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "juggernautXL_v9.safetensors"}},
             "2": {"class_type": "LoraLoader", "inputs": {"lora_name": "detail.safetensors"}}}
    assert shelf.resolve(Engine(), graph)
    assert graph["1"]["inputs"]["ckpt_name"] == "SDXL/juggernautXL_v9.safetensors" and graph["2"]["inputs"]["lora_name"] == "SDXL/detail.safetensors"


def test_a_moved_file_is_not_missing_and_does_not_stop_a_job():
    from app import graph as graph_mod
    lists = {"unet_name": ["Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"], "lora_name": ["Wan/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"]}

    class Engine:
        def combo(self, node, key):
            return lists.get(key, [])
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
             "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "strength_model": 1.0}}}
    sampled = {**graph, "3": {"class_type": "KSampler", "inputs": {"model": ["2", 0], "seed": 1, "steps": 4, "cfg": 1.0, "sampler_name": "euler",
                                                                 "scheduler": "simple", "denoise": 1.0, "positive": ["9", 0], "negative": ["9", 0], "latent_image": ["9", 0]}},
               "9": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 480, "batch_size": 1}}}
    assert shelf.missing(Engine(), sampled) == []  # where it was written: found by its name in Wan/
    defs = {"UNETLoader": {"input": {"required": {"unet_name": [lists["unet_name"]], "weight_dtype": [["default"]]}}, "output": ["MODEL"]},
            "LoraLoaderModelOnly": {"input": {"required": {"model": ["MODEL"], "lora_name": [lists["lora_name"]], "strength_model": ["FLOAT", {}]}}, "output": ["MODEL"]}}
    assert graph_mod.check(graph, defs.get) == []
    graph["2"]["inputs"]["lora_name"] = "another.safetensors"
    assert len(graph_mod.check(graph, defs.get)) == 1  # a file the engine has under no name: still refused


def test_a_file_moved_a_moment_ago_into_a_folder_of_your_own_is_not_missing():
    """The engine's list of files is kept for a minute: a file a job names and not in it is asked about again, and
    the job finds it where it is now."""
    from app import shelf as shelf_mod

    class Client:
        _seen = None
        def __init__(self):
            self.lists = {60: ["wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"], 0: ["my own/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"]}
        def combo(self, node, field, cache_s=60):
            return self.lists[60]
        def fresh_combo(self, node, field):
            return self.lists[0]
    cl = Client()
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"}}}
    cl.lists[60] = ["other.safetensors"]  # the kept list, from before the move
    assert shelf_mod.resolve(cl, graph) and graph["1"]["inputs"]["unet_name"] == "my own/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"


def test_a_missing_upscale_model_is_offered_like_any_other_file():
    """An upscaler's file (model_name) is one of a workflow's files: missing, it is listed with where to get it, and
    a model_name that is not a file (an online model's name) is left alone."""
    class Engine:
        def combo(self, node, key):
            return ["ltx-2.3-spatial-upscaler-x2-1.1.safetensors"] if key == "model_name" else []

        def fresh_combo(self, node, key):
            return self.combo(node, key)
    graph = {"1": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"}},
             "2": {"class_type": "SomeOnlineNode", "inputs": {"model_name": "gpt-image-1"}},
             "3": {"class_type": "KSampler", "inputs": {"model": ["9", 0], "seed": 1, "steps": 4, "cfg": 1.0, "sampler_name": "euler",
                                                        "scheduler": "simple", "denoise": 1.0, "positive": ["9", 0], "negative": ["9", 0], "latent_image": ["9", 0]}},
             "9": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 480, "batch_size": 1}}}
    got = shelf.missing(Engine(), graph)
    assert [(m["node"], m["file"], m["kind"]) for m in got] == [("1", "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", "upscale model")]


def test_a_text_encoder_in_another_precision_is_not_missing_and_the_job_uses_it():
    """The H3 templates name the NVFP4 text encoder: with the int8 one on disk, nothing is offered for download, and
    the job sent to the engine names the int8 file."""
    have = ["qwen3vl_32b_minimax_h3_int8_convrot.safetensors"]

    class Engine:
        def combo(self, node, key):
            return have if key == "clip_name" else []

        def fresh_combo(self, node, key):
            return self.combo(node, key)
    graph = {"1": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax"}},
             "3": {"class_type": "KSampler", "inputs": {"model": ["9", 0], "seed": 1, "steps": 4, "cfg": 1.0, "sampler_name": "euler",
                                                        "scheduler": "simple", "denoise": 1.0, "positive": ["9", 0], "negative": ["9", 0], "latent_image": ["9", 0]}},
             "9": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 480, "batch_size": 1}}}
    assert shelf.missing(Engine(), graph) == []
    assert shelf.resolve(Engine(), graph) and graph["1"]["inputs"]["clip_name"] == have[0]
