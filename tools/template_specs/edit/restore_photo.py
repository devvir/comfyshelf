from .._parts import load_image, model_upscale, save

RESTORE = ("Restore this old photograph. Remove the scratches, dust, stains, creases and tears. Fix the faded contrast and "
           "the yellowed tones. Keep every face, the clothes and the background exactly as they are, and keep the "
           "photograph's own framing.")
COLOURS = "Colourise the photograph with natural, realistic colours and natural skin tones."

SPEC = {
    "title": "Restore an old photograph (Qwen-Image-Edit)",
    "purpose": "Repair a scanned photograph: scratches, stains, fading.",
    "description": "Qwen-Image-Edit removes scratches, dust, stains and creases and fixes faded contrast, keeping the "
                   "faces and everything else as they are. Turn Colourise on to colour a black and white photograph. "
                   "An upscale model then enlarges the result 2× without drawing anything again. The restore text "
                   "can be changed, for example to name a damaged corner. The model draws the whole picture again at "
                   "about one megapixel, so compare the faces with the original before keeping the result.",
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
        img, _ = load_image(b, "Photograph to restore")
        img = b.add("FluxKontextImageScale", title="A size the model knows", image=img)[0]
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
    with b.stage("Enlarge"):
        out = model_upscale(b, out, 2)
    save(b, out)
