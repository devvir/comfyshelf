"""What a template's window offers for its model settings (routes/applying.py)."""
from app.routes import applying


def test_a_low_noise_setting_follows_the_high_noise_one_and_files_go_by_their_aliases(monkeypatch):
    files = ["Wan/wan2.2_i2v_high_noise_14B.safetensors", "Wan/wan2.2_i2v_low_noise_14B.safetensors",
             "Wan/Remix_high_v3.safetensors", "Wan/Remix_low_v3.safetensors", "Wan/alone_high.safetensors"]
    s = [{"name": "Wan high-noise model", "kind": "COMBO", "value": files[0], "options": files},
         {"name": "Wan low-noise model", "kind": "COMBO", "value": files[1], "options": files},
         {"name": "length", "kind": "INT", "value": 81, "options": None}]
    applying._paired(s)
    assert "follows" not in s[0] and "follows" not in s[2]
    assert s[1]["follows"] == {"setting": "Wan high-noise model", "pairs": {files[0]: files[1], files[2]: files[3]}}  # none for the one alone
    monkeypatch.setattr(applying.db, "aliases", lambda c: {("model", "Remix_high_v3"): "Remix High", ("lora", "x"): "X"})
    monkeypatch.setattr(applying.shelf_mod, "family_overrides", lambda c: {})
    monkeypatch.setattr(applying.shelf_mod, "known_families", lambda c: {})
    applying._named(None, s)
    assert s[0]["labels"] == {files[2]: "Remix High"} and "labels" not in s[2]


def test_a_model_setting_offers_its_family_s_models_only(monkeypatch):
    """A Wan template's model setting listed every diffusion model the engine has (Kandinsky, LTX, Krea...)."""
    monkeypatch.setattr(applying.db, "aliases", lambda c: {})
    monkeypatch.setattr(applying.shelf_mod, "family_overrides", lambda c: {"odd name.safetensors": applying.shelf_mod.family_source("Wan/x.safetensors", {}, {})[0]})
    monkeypatch.setattr(applying.shelf_mod, "known_families", lambda c: {})
    files = ["Kandinsky 5/kandinsky5lite_i2v_5s.safetensors", "LTX/ltx-2.5-22b-distilled.safetensors", "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
             "Wan2.2-Remix-HIGH-Q6_K.gguf", "odd name.safetensors", "who knows.safetensors"]
    s = [{"name": "Wan high-noise model", "kind": "COMBO", "value": files[2], "options": list(files), "_model": True},
         {"name": "sampler", "kind": "COMBO", "value": "euler", "options": ["euler", "ltx"], "_model": False}]
    applying._named(None, s)
    assert s[0]["options"] == files[2:]  # Wan's by folder, by name and as set in the Library, and one whose family cannot be told
    assert s[1]["options"] == ["euler", "ltx"] and "_model" not in s[0]


def test_a_loader_given_a_gguf_file_becomes_the_gguf_loader():
    """ComfyUI's own loaders do not read GGUF: a template's Load Diffusion Model set to a .gguf file is sent as the
    GGUF loader, with the inputs that loader has."""
    from app import canvas
    job = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan2.2-Remix-HIGH-Q6_K.gguf", "weight_dtype": "default"}},
           "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/wan2.2_low.safetensors", "weight_dtype": "default"}},
           "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5-xxl-Q8_0.gguf", "type": "wan", "device": "default"}}}
    defs = {"UnetLoaderGGUF": {"input": {"required": {"unet_name": [["a.gguf"]]}}},
            "CLIPLoaderGGUF": {"input": {"required": {"clip_name": [["b.gguf"]], "type": [["wan"]]}}}}
    canvas.gguf_loaders(job, defs.get)
    assert job["1"] == {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Wan2.2-Remix-HIGH-Q6_K.gguf"}}
    assert job["2"]["class_type"] == "UNETLoader" and job["2"]["inputs"]["weight_dtype"] == "default"  # any other file: as it was
    assert job["3"] == {"class_type": "CLIPLoaderGGUF", "inputs": {"clip_name": "umt5-xxl-Q8_0.gguf", "type": "wan"}}
    bare = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "x.gguf", "weight_dtype": "default"}}}
    canvas.gguf_loaders(bare, {}.get)  # the GGUF nodes not installed: still named, so the window says which nodes are missing
    assert bare["1"] == {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "x.gguf"}}
