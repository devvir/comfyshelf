from .._parts import load_image, save

SPEC = {
    "title": "Edit with words (Qwen-Image-Edit)",
    "purpose": "Change a picture by saying what to change.",
    "description": "Write what to change, such as \"replace the cat with a dalmatian\" or \"make it night, with the street "
                   "lights on\". Qwen-Image-Edit changes that and keeps the rest of the picture, including faces and text. "
                   "It can also change the style, add or remove things, and turn a person or the camera. A Lightning LoRA "
                   "brings the edit down to 4 steps. Remove the LoRA and set 40 steps and CFG 4 for the full-quality model.",
    "tags": ["Image", "Image Edit", "Qwen-Image"],
    "vram": 24,
    "applies_to": "images", "menu": "Edit with words",  # the Enhance menu of a picture
    "also_kind": True,  # and still offered where a picture is changed with a prompt (New task)
    "tips": {  # what each setting of the window does, shown on its name
        "What to change": "The change, in a sentence. Say what must stay the same too, such as the face, the clothes and the background.",
        "Negative prompt": "What the model should avoid. Usually left empty.",
        "Qwen-Image-Edit model": "The model that edits the picture.",
    },
}


def build(b):
    unet = b.add("UNETLoader", title="Qwen-Image-Edit model", unet_name="qwen_image_edit_2511_fp8mixed.safetensors", weight_dtype="default")
    clip = b.add("CLIPLoader", clip_name="qwen_2.5_vl_7b_fp8_scaled.safetensors", type="qwen_image", device="default")
    vae = b.add("VAELoader", vae_name="qwen_image_vae.safetensors")[0]
    model = b.add("ModelSamplingAuraFlow", model=unet[0], shift=3.1)
    model = b.add("CFGNorm", model=model[0], strength=1.0)
    model = b.add("LoraLoaderModelOnly", title="4-step LoRA", model=model[0], lora_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", strength_model=1.0)
    with b.stage("Picture"):
        img, _ = load_image(b, "Picture to edit")
        img = b.add("FluxKontextImageScale", title="A size the model knows", image=img)[0]
    with b.stage("Prompt"):
        pos = b.add("TextEncodeQwenImageEditPlus", title="What to change", clip=clip[0], vae=vae, image1=img,
                    prompt="Make it night. The street lights and the shop windows are on, and the sky is dark blue.")[0]
        neg = b.add("TextEncodeQwenImageEditPlus", title="Negative prompt", clip=clip[0], vae=vae, image1=img, prompt="")[0]
        pos = b.add("FluxKontextMultiReferenceLatentMethod", conditioning=pos, reference_latents_method="index_timestep_zero")[0]
        neg = b.add("FluxKontextMultiReferenceLatentMethod", conditioning=neg, reference_latents_method="index_timestep_zero")[0]
    with b.stage("Edit"):
        lat = b.add("VAEEncode", pixels=img, vae=vae)
        s = b.add("KSampler", model=model[0], positive=pos, negative=neg, latent_image=lat[0], seed=0, steps=4, cfg=1.0,
                  sampler_name="euler", scheduler="simple", denoise=1.0)
        out = b.add("VAEDecode", samples=s[0], vae=vae)[0]
    save(b, out)
