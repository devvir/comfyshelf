"""Whether a model file is whole (app/model_check.py): told from its own header, not its name."""
import json
import struct

from app import model_check


def _safetensors(n: int) -> bytes:
    head = json.dumps({"__metadata__": {"format": "pt"}, "a": {"dtype": "F16", "shape": [n // 2], "data_offsets": [0, n]}}).encode()
    return struct.pack("<Q", len(head)) + head + b"\0" * n


def _gguf(n_floats: int) -> bytes:
    s = lambda t: struct.pack("<Q", len(t)) + t
    kv = s(b"general.name") + struct.pack("<I", 8) + s(b"tiny")
    tensor = s(b"w") + struct.pack("<I", 1) + struct.pack("<Q", n_floats) + struct.pack("<I", 0) + struct.pack("<Q", 0)  # F32 at 0
    head = b"GGUF" + struct.pack("<IQQ", 3, 1, 1) + kv + tensor
    head += b"\0" * (-len(head) % 32)
    return head + b"\0" * (4 * n_floats)


def test_a_whole_safetensors_file_is_whole_and_one_cut_short_is_not(tmp_path):
    p = tmp_path / "m.safetensors"
    whole = _safetensors(1 << 20)
    p.write_bytes(whole)
    assert model_check.complete(p) is True
    p.write_bytes(whole[:-1])  # one byte short: a copy that stopped
    assert model_check.complete(p) is False
    p.write_bytes(b"\0" * 100)  # no header at all
    assert model_check.complete(p) is False


def test_a_header_this_cannot_read_is_never_called_incomplete(tmp_path):
    """Headers padded with NUL bytes, or metadata in another encoding: whole when the file is long enough, and
    "cannot tell" (never incomplete) when the header cannot be read at all."""
    import json
    import struct
    p = tmp_path / "m.safetensors"
    head = json.dumps({"__metadata__": {"name": "caf\u00e9"}, "w": {"dtype": "U8", "shape": [10], "data_offsets": [0, 10]}}).encode()
    head = head.replace("caf\\u00e9".encode(), b"caf\xe9") + b"\0" * 7  # Latin-1 in the metadata, NUL padding
    p.write_bytes(struct.pack("<Q", len(head)) + head + b"x" * 10)
    assert model_check.complete(p) is True
    p.write_bytes(struct.pack("<Q", 12) + b"not json at!" + b"x" * 10)
    assert model_check.complete(p) is None


def test_a_gguf_file_is_checked_by_its_tensors_table(tmp_path):
    p = tmp_path / "m.gguf"
    whole = _gguf(1000)
    p.write_bytes(whole)
    assert model_check.complete(p) is True
    p.write_bytes(whole[:-10])
    assert model_check.complete(p) is False


def test_a_format_that_cannot_tell_is_not_judged(tmp_path):
    p = tmp_path / "m.ckpt"
    p.write_bytes(b"\0" * 10)
    assert model_check.complete(p) is None
