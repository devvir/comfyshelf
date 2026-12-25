from .._parts import load_image, save_video
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Video from a reference picture (Wan VACE)",
    "purpose": "A new video with the character or thing in a picture.",
    "description": "Wan 2.1 VACE keeps how the character or object in your picture looks and puts it in the scene you describe. "
                   "Unlike image to video, the picture is not the first frame: the pose, place and camera can be anything. "
                   "81 frames, 5 seconds at 16 frames a second, at 768×768, in 4 steps with the CausVid LoRA.",
    "tags": ["Video", "Image to Video", "Wan 2.1"],
    "guides": True,  # its picture is not the first frame: it cannot go on from the end of a video
    "vram": 32,
}

PROMPT = ("An ice dragon lunges forward, mouth wide open, breathing a stream of icy mist. Blue light flickers beneath its frosted "
          "scales as it twists. The camera circles slowly.")


def build(b):
    w = Base(b, PROMPT)
    unet = b.add("UNETLoader", title="Wan 2.1 VACE model", unet_name="wan2.1_vace_14B_fp16.safetensors", weight_dtype="default")[0]
    fast = b.add("LoraLoaderModelOnly", title="CausVid LoRA", lora_name="Wan21_CausVid_14B_T2V_lora_rank32.safetensors", strength_model=0.3, model=unet)[0]
    model = b.add("ModelSamplingSD3", model=fast, shift=8)[0]
    with b.stage("Reference"):
        ref, _ = load_image(b, "Reference")
    with b.stage("Generate"):
        v = b.add("WanVaceToVideo", title="Size and length", width=768, height=768, length=81, batch_size=1, strength=1, positive=w.pos,
                  negative=w.neg, vae=w.vae, reference_image=ref)
        lat = b.add("KSampler", title="Video", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, steps=4, cfg=1,
                    sampler_name="uni_pc", scheduler="simple", denoise=1)[0]
        lat = b.add("TrimVideoLatent", trim_amount=v[3], samples=lat)[0]
        frames = b.add("VAEDecode", samples=lat, vae=w.vae)[0]
    save_video(b, frames, 16)
