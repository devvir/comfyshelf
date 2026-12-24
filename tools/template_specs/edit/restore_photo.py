from .._parts import load_image, model_upscale, save

RESTORE = ("Restore this old photograph. Remove the scratches, dust, stains, creases and tears. Fix the faded contrast and "
           "the yellowed tones. Keep the photograph's own softness, focus and grain: do not sharpen it and do not add "
           "detail. Keep every face exactly as it is, as soft as the rest of the picture. Keep the clothes, the "
           "background and the framing as they are.")
COLOURS = "Colourise the photograph with natural, realistic colours and natural skin tones."

SPEC = {
    "title": "Restore an old photograph (Qwen-Image-Edit)",
    "purpose": "Repair a scanned photograph: scratches, stains, fading.",
    "description": "Qwen-Image-Edit restores the photograph: scratches, dust, stains and creases removed, faded contrast "
                   "and colours fixed. With Colours only on, the photograph itself is kept, every pixel its own, and "
                   "takes just the restored colours and contrast: nothing is redrawn, so faces stay the photograph's. "
                   "Turn it off to keep the model's picture, which also repairs damage but draws everything again: on a "
                   "soft or blurred photograph it invents the faces. Colourise colours a black and white photograph. "
                   "Enlarge 2× makes a larger file with an upscale model, which sharpens edges. For more natural "
                   "results with Colours only off, remove the 4-step LoRA and set 40 steps and CFG 4.",
    "tags": ["Image", "Image Edit", "Qwen-Image", "Upscale"],
    "vram": 24,
}


def build(b):
    unet = b.add("UNETLoader", title="Qwen-Image-Edit model", unet_name="qwen_image_edit_2511_fp8mixed.safetensors", weight_dtype="default")
    clip = b.add("CLIPLoader", clip_name="qwen_2.5_vl_7b_fp8_scaled.safetensors", type="qwen_image", device="default")
    vae = b.add("VAELoader", vae_name="qwen_image_vae.safetensors")[0]
    model = b.add("ModelSamplingAuraFlow", model=unet[0], shift=3.1)
    model = b.add("CFGNorm", model=model[0], strength=1.0)
    model = b.add("LoraLoaderModelOnly", title="4-step LoRA", model=model[0], lora_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", strength_model=1.0)
    with b.stage("Photograph"):
        photo, _ = load_image(b, "Photograph to restore")
        img = b.add("FluxKontextImageScale", title="A size the model knows", image=photo)[0]
    with b.stage("What to do"):
        restore = b.add("PrimitiveStringMultiline", title="What to restore", value=RESTORE)[0]
        both = b.add("StringConcatenate", title="Restore and colourise", string_a=restore, string_b=COLOURS, delimiter=" ")[0]
        words = b.add("ComfySwitchNode", title="Colourise", switch=False, on_false=restore, on_true=both)[0]
        pos = b.add("TextEncodeQwenImageEditPlus", title="The instructions", clip=clip[0], vae=vae, image1=img, prompt=words)[0]
        neg = b.add("TextEncodeQwenImageEditPlus", title="Negative prompt", clip=clip[0], vae=vae, image1=img, prompt="")[0]
        pos = b.add("FluxKontextMultiReferenceLatentMethod", conditioning=pos, reference_latents_method="index_timestep_zero")[0]
        neg = b.add("FluxKontextMultiReferenceLatentMethod", conditioning=neg, reference_latents_method="index_timestep_zero")[0]
    with b.stage("Restore"):
        lat = b.add("VAEEncode", pixels=img, vae=vae)
        s = b.add("KSampler", model=model[0], positive=pos, negative=neg, latent_image=lat[0], seed=0, steps=4, cfg=1.0,
                  sampler_name="euler", scheduler="simple", denoise=1.0)
        out = b.add("VAEDecode", samples=s[0], vae=vae)[0]
    with b.stage("Colours only"):
        # the photograph itself, every pixel its own, given the colours of the restored picture: nothing is redrawn,
        # so no face is invented where the photograph holds none to restore
        own = b.add("ColorTransfer", title="The photograph in the restored colours", image_target=photo, image_ref=out,
                    method="mkl_lab", source_stats="per_frame", strength=1.0)[0]
        out = b.add("ComfySwitchNode", title="Colours only", switch=True, on_false=out, on_true=own)[0]
    with b.stage("Enlarge"):
        out = b.add("ComfySwitchNode", title="Enlarge 2×", switch=False, on_false=out, on_true=model_upscale(b, out, 2))[0]
    save(b, out)
