"""The family a model file is of, told by what is in it: tensors only that family has, and the size of a few.

The rules are ComfyUI's own (comfy/model_detection.py), so a file is taken for what the engine will load it as. They
are data: a family is added by adding its line. The first line that fits wins, so the narrower of two that share
tensors comes first (Chroma has all of Flux's). Where two families cannot be told apart there is no line, and the
file's name and folder say."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import families
from .model_header import Header

VERSION = 1  # raised when a line is added or changed: every file is looked at again
ANY = "any"  # starts: from text or from a picture


@dataclass(frozen=True)
class Sign:
    family: str
    has: tuple[str, ...]                                # tensors it has
    lacks: tuple[str, ...] = ()                         # tensors it does not
    size: dict[str, tuple[int, int]] = field(default_factory=dict)  # tensor: (which dimension, how long)
    starts: str | None = None                           # a video model: t2v (text only), i2v (a picture only), any. None: this does not tell
    noted: str = ""                                     # a word in the configuration its maker noted in it


@dataclass(frozen=True)
class Told:
    family: str
    starts: str | None = None


_S, _KEY = Sign, "double_blocks.0.img_attn.norm.key_norm.*"  # name.*: with .weight or .scale at its end
_WAN = ("head.modulation", "patch_embedding.weight")
_WAN_OTHER = ("vace_patch_embedding.weight", "control_adapter.conv.weight", "casual_audio_encoder.encoder.final_linear.weight",
              "audio_proj.audio_proj_glob_1.layer.bias", "face_adapter.fuser_blocks.0.k_norm.weight", "patch_embedding_mask.weight",
              "patch_embedding_pose.weight", "patch_embedding_global.weight", "lq_proj_in.conv1.weight", "fps_embedding.weight")
SIGNS = (
    _S("sdxl", ("input_blocks.0.0.weight",), size={"input_blocks.0.0.weight": (0, 320), "input_blocks.4.1.transformer_blocks.0.attn2.to_k.weight": (1, 2048)}),
    _S("sd15", ("input_blocks.0.0.weight",), size={"input_blocks.0.0.weight": (0, 320), "input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight": (1, 768)}),
    _S("sd35", ("joint_blocks.0.context_block.attn.qkv.weight",)),
    _S("auraflow", ("double_layers.0.attn.w1q.weight",)),
    # Hunyuan Video 1.5 is left out: Capybara is built the same way
    _S("hunyuan_video", ("txt_in.individual_token_refiner.blocks.0.norm1.weight", "vector_in.in_layer.weight"), ("vision_in.proj.0.weight",)),
    _S("flux3_klein", ("content_mode_blocks.image.0.attn_out.weight", "single_stream_modulations.txt.lin.weight")),
    _S("chroma_radiance", (_KEY, "distilled_guidance_layer.norms.0.*", "nerf_blocks.0.norm.*")),
    _S("chroma", (_KEY, "distilled_guidance_layer.norms.0.*")),
    _S("flux2", (_KEY, "double_stream_modulation_img.lin.weight"), size={"txt_in.weight": (1, 15360)}),
    _S("flux2_klein9b", (_KEY, "double_stream_modulation_img.lin.weight"), size={"txt_in.weight": (1, 12288)}),
    _S("flux2_klein4b", (_KEY, "double_stream_modulation_img.lin.weight"), size={"txt_in.weight": (1, 7680)}),
    _S("ovis", (_KEY, "double_blocks.0.img_mlp.gate_proj.weight", "txt_norm.*")),
    _S("longcat", (_KEY,), ("vector_in.in_layer.weight", "double_stream_modulation_img.lin.weight"), {"txt_in.weight": (1, 3584)}),
    _S("flux", (_KEY, "vector_in.in_layer.weight"), size={"txt_in.weight": (1, 4096)}),
    _S("minimax_h3", ("video_patch_proj.weight", "condition_proj.weight")),
    _S("ltx", ("adaln_single.emb.timestep_embedder.linear_1.bias", "patchify_proj.weight"), ("pos_embed.proj.bias",), starts=ANY),
    _S("pixeldit", ("core.pixel_embedder.proj.weight",)),
    _S("newbie", ("cap_embedder.1.weight", "noise_refiner.0.attention.k_norm.weight", "clip_text_pooled_proj.0.weight")),
    _S("lumina2", ("noise_refiner.0.attention.k_norm.weight",), size={"cap_embedder.1.weight": (0, 2304)}),
    _S("ming", ("noise_refiner.0.attention.k_norm.weight", "__ming_image__"), size={"cap_embedder.1.weight": (0, 3840)}),
    _S("ming", ("noise_refiner.0.attention.k_norm.weight",), size={"cap_embedder.1.weight": (0, 3840)}, noted="ming_image"),
    _S("ming", ("noise_refiner.0.attention.k_norm.weight",), ("cap_pad_token", "dec_net.cond_embed.weight"), {"cap_embedder.1.weight": (0, 3840)}),
    _S("zimage", ("noise_refiner.0.attention.k_norm.weight", "cap_pad_token"), size={"cap_embedder.1.weight": (0, 3840)}),
    _S("zimage", ("noise_refiner.0.attention.k_norm.weight", "dec_net.cond_embed.weight"), size={"cap_embedder.1.weight": (0, 3840)}),
    # a Wan model with something added to it (VACE, Animate, a camera, a voice...): Wan, and its name says what it starts from
    *(_S("wan", (*_WAN, k)) for k in _WAN_OTHER),
    _S("wan", _WAN, ("img_emb.proj.0.bias",), {"patch_embedding.weight": (1, 16)}, "t2v"),
    _S("wan", _WAN, size={"patch_embedding.weight": (1, 36)}, starts="i2v"),  # room for the picture beside the noise
    _S("wan", _WAN, size={"patch_embedding.weight": (1, 48), "head.head.weight": (0, 192)}, starts=ANY),  # Wan 2.2 5B
    _S("wan", _WAN),
    _S("hidream_o1", ("t_embedder1.mlp.0.weight", "x_embedder.proj1.weight")),
    _S("hidream", ("caption_projection.0.linear.weight",)),
    _S("anima", ("blocks.0.mlp.layer1.weight", "llm_adapter.blocks.0.cross_attn.q_proj.weight")),
    _S("boogu", ("double_stream_layers.0.img_instruct_attn.processor.img_to_q.weight",)),
    _S("omnigen2", ("time_caption_embed.timestep_embedder.linear_1.bias",)),
    _S("lens", ("transformer_blocks.0.attn.norm_added_q.weight", "transformer_blocks.0.img_mlp.w1.weight")),
    _S("mage_flow", (), size={"txt_norm.weight": (0, 2560), "proj_out.weight": (0, 128)}),
    _S("qwen_image2", ("txt_in.text_norm.weight", "modulation.1.weight", "transformer_blocks.0.attn.norm_q.weight", "img_in.weight", "proj_out.weight")),
    _S("qwen_image", ("transformer_blocks.0.attn.norm_added_q.weight",), size={"txt_norm.weight": (0, 3584)}),
    _S("ideogram4", ("embed_image_indicator.weight", "final_layer.linear.weight")),
    _S("moss", ("shared_block_modulation.weight", "layers.0.proj.ffn_up_gate.weight")),
    _S("krea2", ("txtfusion.projector.weight",)),
    _S("ernie", ("layers.0.mlp.linear_fc2.weight",)),
    _S("kandinsky5", ("visual_transformer_blocks.0.cross_attention.key_norm.weight",), size={"visual_embeddings.in_layer.bias": (0, 2560)}),
)
_WITHIN = ("model.diffusion_model.", "diffusion_model.", "net.", "model.")  # where a file keeps its diffusion model, the longest first
# what a LoRA's trainer calls the model it was made for, where that is not how the model is named
_TRAINED_ON = {"sd_v1": "sd15", "stable-diffusion-v1": "sd15"}


def _own(shapes: dict[str, tuple[int, ...]]) -> dict[str, tuple[int, ...]]:
    """The diffusion model's tensors, named as if they were alone in the file."""
    for p in _WITHIN:
        found = {k[len(p):]: v for k, v in shapes.items() if k.startswith(p)}
        if len(found) > 5:
            return found
    return shapes


def _fits(s: Sign, shapes: dict[str, tuple[int, ...]], config: str) -> bool:
    def there(k: str) -> bool:
        return any(k[:-1] + end in shapes for end in ("weight", "scale")) if k.endswith(".*") else k in shapes

    def long(k: str, at: int, n: int) -> bool:
        shape = shapes.get(k, ())
        return at < len(shape) and shape[at] == n
    return s.noted in config and all(map(there, s.has)) and not any(map(there, s.lacks)) and all(long(k, *v) for k, v in s.size.items())


def tell(h: Header | None) -> Told | None:
    """None: no family this knows, or one that cannot be told from what is in the file."""
    if h is None:
        return None
    shapes = _own(h.shapes)
    for s in SIGNS:
        if _fits(s, shapes, h.notes.get("config", "")):
            return Told(s.family, s.starts)
    for said in (h.notes.get("modelspec.architecture"), h.notes.get("ss_base_model_version")):  # a LoRA: what it was trained on
        if said:
            family = next((f for k, f in _TRAINED_ON.items() if said.startswith(k)), None) or families.of_base(said)
            if family:
                return Told(family)
    return None
