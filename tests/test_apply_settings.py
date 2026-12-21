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
    applying._named(None, s)
    assert s[0]["labels"] == {files[2]: "Remix High"} and "labels" not in s[2]
