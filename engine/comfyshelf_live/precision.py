"""On the CPU, ComfyUI widens a model stored at half precision (FP16 or BF16) to full precision when it loads it:
twice the memory (SDXL's UNet: 10 GB instead of 5). Here the weights stay as the file stores them, and each layer is
widened only while it computes (ComfyUI's manual cast). The arithmetic is still full precision, so images come out
the same, or within rounding where a LoRA is applied to the weights.

CPU_PRECISION (the engine's environment, from .env): auto (this) or full (ComfyUI's own way). A precision named on
ComfyUI's command line (--fp16-unet, --force-fp32 and the like) wins."""
import os

NAMED = ("fp32_unet", "fp64_unet", "bf16_unet", "fp16_unet", "fp8_e4m3fn_unet", "fp8_e5m2_unet", "fp8_e8m0fnu_unet", "force_fp32")


def keep_the_files_precision() -> bool:
    """Patch ComfyUI's choice of a model's weight type; True when it now keeps the file's on the CPU."""
    import torch

    import comfy.model_management as mm
    from comfy.cli_args import args

    if os.environ.get("CPU_PRECISION", "auto") == "full" or any(getattr(args, a, False) for a in NAMED) or not mm.cpu_mode():
        return False
    half = (torch.float16, torch.bfloat16)
    chosen = mm.unet_dtype

    def unet_dtype(device=None, model_params=0, supported_dtypes=(torch.float16, torch.bfloat16, torch.float32), weight_dtype=None):
        if weight_dtype in half and weight_dtype in supported_dtypes and (device is None or mm.is_device_cpu(device)):
            return weight_dtype
        return chosen(device=device, model_params=model_params, supported_dtypes=list(supported_dtypes), weight_dtype=weight_dtype)

    mm.unet_dtype = unet_dtype
    return True
