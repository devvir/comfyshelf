"""Where models are found: each source's answer read into Found models (stand-in answers), the merged search, and
a failing source costing its results only."""
import time

from app import sources
from app.sources import civitai, huggingface

HF = [{"id": "someone/flux-loras", "downloads": 900, "tags": ["lora", "flux"], "pipeline_tag": "text-to-image",
       "siblings": [{"rfilename": "README.md"}, {"rfilename": "detail.safetensors"}, {"rfilename": "unet/model-00001-of-00002.safetensors"}]},
      {"id": "city96/FLUX.1-dev-gguf", "downloads": 500, "tags": ["gguf"], "siblings": [{"rfilename": "flux1-dev-Q4_K_S.gguf"}]}]
CIVITAI = {"items": [{"id": 7, "name": "Juggernaut XL", "type": "Checkpoint", "description": "<p>A <b>model</b></p>", "stats": {"downloadCount": 10},
                      "modelVersions": [{"name": "v9", "baseModel": "SDXL 1.0", "files": [
                          {"name": "juggernaut.safetensors", "type": "Model", "sizeKB": 6_800_000, "downloadUrl": "https://civitai.com/api/download/models/1"},
                          {"name": "vae.safetensors", "type": "VAE", "downloadUrl": "https://civitai.com/api/download/models/2"}]}]}]}


def test_hugging_face_files_and_their_folders(monkeypatch):
    monkeypatch.setattr(huggingface, "get_json", lambda url, headers=None: HF)
    found = huggingface.search("flux", 10)
    assert [(f.filename, f.folder) for f in found] == [("detail.safetensors", "loras"), ("flux1-dev-Q4_K_S.gguf", "diffusion_models")]
    assert found[0].url == "https://huggingface.co/someone/flux-loras/resolve/main/detail.safetensors" and found[0].page.endswith("someone/flux-loras")
    assert huggingface.search("  ", 10) == []


def test_civitai_the_versions_model_file(monkeypatch):
    seen = []
    monkeypatch.setattr(civitai, "get_json", lambda url, headers=None: seen.append((url, headers)) or CIVITAI)
    [f] = civitai.search("juggernaut", 10)
    assert (f.filename, f.folder, f.base, f.size, f.description) == ("juggernaut.safetensors", "checkpoints", "SDXL 1.0", "6.5 GB", "A  model")
    assert "query=juggernaut" in seen[0][0] and seen[0][1] is None  # no key set: none sent
    gguf = {"items": [{**CIVITAI["items"][0], "modelVersions": [{"name": "q4", "files": [{"name": "z_q4_k_m.gguf", "type": "Model", "downloadUrl": "https://civitai.com/x"}]}]}]}
    monkeypatch.setattr(civitai, "get_json", lambda url, headers=None: gguf)
    assert civitai.search("z", 10)[0].folder == "diffusion_models"  # a GGUF "checkpoint" is a diffusion model alone


def test_search_merges_sources_and_a_failing_one_costs_its_results_only(monkeypatch):
    def broken(q, limit):
        raise OSError("down")

    monkeypatch.setattr(huggingface, "get_json", lambda url, headers=None: HF)
    monkeypatch.setattr(sources.BY_ID["civitai"], "search", broken)
    monkeypatch.setattr(sources.BY_ID["comfyui-manager"], "search", lambda q, limit: [sources.Found("4x", "4x.pth", "https://x/4x.pth", "upscale_models")])
    r = sources.search("x", ["comfyui-manager", "huggingface", "civitai"])
    assert [(f["source"], f["filename"]) for f in r["found"]] == [("comfyui-manager", "4x.pth"), ("huggingface", "detail.safetensors"),
                                                                  ("huggingface", "flux1-dev-Q4_K_S.gguf")]
    assert r["failed"] == {"civitai": "down"}
    assert sources.search("x", ["comfyui-manager"])["found"][0]["source"] == "comfyui-manager"


def test_a_slow_source_does_not_hold_the_others(monkeypatch):
    monkeypatch.setattr(sources, "TIMEOUT", 0)
    monkeypatch.setattr(sources.BY_ID["civitai"], "search", lambda q, limit: time.sleep(8) or [])
    monkeypatch.setattr(sources.BY_ID["comfyui-manager"], "search", lambda q, limit: [])
    t = time.time()
    r = sources.search("x", ["comfyui-manager", "civitai"])
    assert time.time() - t < 7 and r["failed"] == {"civitai": "no answer in time"}


def test_folder_guesses():
    g = sources.guess_folder
    assert [g("4x-UltraSharp.pth"), g("t5xxl_fp16.safetensors"), g("sd_xl_base_1.0.safetensors"), g("ae.safetensors", "vae")] == \
        ["upscale_models", "text_encoders", "checkpoints", "vae"]


def test_civitai_red_is_civitais_twin(monkeypatch):
    """civitai.red: the same API on its own site; off by default; when on, civitai.com isn't asked as well."""
    from app import prefs
    from app.sources import civitai_red
    seen = []
    monkeypatch.setattr(civitai, "get_json", lambda url, headers=None: seen.append(url) or CIVITAI)
    [f] = civitai_red.SOURCE.search("juggernaut", 10)
    assert seen[0].startswith("https://civitai.red/api/v1/models?") and f.page == "https://civitai.red/models/7"
    assert "civitai-red" not in prefs.Tokens().sources and "civitai" in prefs.Tokens().sources
    seen.clear()
    r = sources.search("juggernaut", ["civitai", "civitai-red"])
    assert len(seen) == 1 and {x["source"] for x in r["found"]} == {"civitai-red"}


def test_downloads_carry_their_sources_key(monkeypatch):
    from app import prefs
    keys = {"comfy.tokens.civitai": "CK", "comfy.tokens.huggingface": "HK"}
    monkeypatch.setattr(prefs, "get", lambda k: keys.get(k, ""))
    t = sources.token_for
    assert [t("https://civitai.red/api/download/models/1"), t("https://civitai.com/x"), t("https://huggingface.co/a/b"), t("https://example.com/x")] == \
        ["CK", "CK", "HK", ""]
