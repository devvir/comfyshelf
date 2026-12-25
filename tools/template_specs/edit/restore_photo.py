from .._parts import load_image, model_upscale, save

RESTORE = ("Restore this old photograph. Remove the scratches, dust, stains, creases and tears. Fix the faded contrast and "
           "the yellowed tones. Keep the photograph's own softness, focus and grain: do not sharpen it and do not add "
           "detail. Keep every face exactly as it is, as soft as the rest of the picture. Keep the clothes, the "
           "background and the framing as they are.")
COLOURS = "Colourise the photograph with natural, realistic colours and natural skin tones."

SPEC = {
    "title": "Restore an old photograph (Qwen-Image-Edit)",
    "purpose": "Repair a scanned photograph: scratches, stains, fading.",
    "description": "Qwen-Image-Edit restores the photograph, and with Keep the photograph on only its colours and tones "
                   "are used: each thing gets its restored colour and each area its restored light and dark, while "
                   "every edge, face and grain stays the photograph's own, at the photograph's size. Nothing the model "
                   "drew replaces a face. Turn it off to keep the model's picture instead, which also removes "
                   "scratches and stains but draws everything again: on a soft or blurred photograph it invents the "
                   "faces. Colourise colours a black and white photograph. Enlarge 2× makes a larger file with an "
                   "upscale model, which sharpens edges.",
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
    with b.stage("Keep the photograph"):
        # the photograph itself, its detail its own, given the colours and tones of the restored picture: nothing the
        # model drew replaces a face (engine/comfyshelf_photo)
        own = b.add("ShelfKeepPhoto", title="The photograph in the restored colours", photo=photo, restored=out, strength=1.0, detail=0.5)[0]
        out = b.add("ComfySwitchNode", title="Keep the photograph", switch=True, on_false=out, on_true=own)[0]
    with b.stage("Enlarge"):
        out = b.add("ComfySwitchNode", title="Enlarge 2×", switch=False, on_false=out, on_true=model_upscale(b, out, 2))[0]
    save(b, out)
