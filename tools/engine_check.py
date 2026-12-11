"""The engine's own patches (engine/comfyshelf_live) at work in the built engine, on the CPU: CI pipes this into the
engine's Python. A model stored at half precision keeps it in memory and computes at full precision."""
import sys

sys.path.insert(0, "/opt/comfyui")
sys.path.insert(0, "/opt/comfyui/custom_nodes")

import torch  # noqa: E402

from comfy.cli_args import args  # noqa: E402

args.cpu = True  # as the engine runs on CI (its command line is not this script's)
import comfy.model_management as mm  # noqa: E402
import comfy.ops  # noqa: E402
import comfyshelf_live  # noqa: E402, F401 - its patches

full = [torch.float16, torch.bfloat16, torch.float32]
for half in (torch.float16, torch.bfloat16):
    kept = mm.unet_dtype(model_params=2_600_000_000, supported_dtypes=full, weight_dtype=half)
    assert kept == half, kept
    assert mm.unet_manual_cast(kept, torch.device("cpu"), full) == torch.float32
assert mm.unet_dtype(model_params=1, supported_dtypes=full, weight_dtype=torch.float32) == torch.float32

# a layer stored at half precision computes at full precision on the CPU, as ComfyUI's manual cast does it
layer = comfy.ops.manual_cast.Linear(64, 32, dtype=torch.float16)
layer.weight.data.normal_()
layer.bias.data.normal_()
x = torch.randn(4, 64)
want = torch.nn.functional.linear(x, layer.weight.float(), layer.bias.float())
got = layer(x)
assert got.dtype == torch.float32 and torch.allclose(got, want, atol=1e-5), (got - want).abs().max()
print("the CPU keeps half-precision weights and computes at full precision")
