from .._parts import load_video, save_video, video_size
from .._wan_more import MODELS, Base, frames_up_to  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Outpaint a video (Wan VACE)",
    "purpose": "A video made wider or taller: the new borders drawn in.",
    "description": "Left, top, right and bottom set how many pixels to add on each side. Wan 2.1 VACE draws the new borders "
                   "in every frame, moving with the scene. Describe the whole scene, borders included. Up to 81 frames are "
                   "used, at the video's frame rate, with its sound, in 3 steps with the CausVid LoRA.",
    "tags": ["Video", "Outpaint", "Video to Video", "Wan 2.1"],
    "vram": 32,
}

PROMPT = "A portrait of a woman with her eyes closed, surrounded by white glass flowers. The camera slowly moves in, and she smiles."


def build(b):
    w = Base(b, PROMPT)
    unet = b.add("UNETLoader", title="Wan 2.1 VACE model", unet_name="wan2.1_vace_14B_fp16.safetensors", weight_dtype="default")[0]
    fast = b.add("LoraLoaderModelOnly", title="CausVid LoRA", lora_name="Wan21_CausVid_14B_T2V_lora_rank32.safetensors", strength_model=0.4, model=unet)[0]
    model = b.add("ModelSamplingSD3", model=fast, shift=8)[0]
    with b.stage("Video"):
        frames, audio, fps = load_video(b, seconds=12.0)  # 81 frames at most
    with b.stage("New borders"):
        frames, _, _ = video_size(b, frames, megapixels=0.3)
        length = frames_up_to(b, frames)
        frames = b.add("ImageFromBatch", title="Frames used", image=frames, batch_index=0, length=length)[0]
        pad = b.add("ImagePadForOutpaint", title="New borders", image=frames, left=128, top=0, right=128, bottom=0, feathering=0)
        size = b.add("GetImageSize", title="New size", image=pad[0])
    with b.stage("Generate"):
        v = b.add("WanVaceToVideo", title="Size and length", width=size[0], height=size[1], length=length, batch_size=1, strength=1,
                  positive=w.pos, negative=w.neg, vae=w.vae, control_video=pad[0], control_masks=pad[1])
        lat = b.add("KSampler", title="Video", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, steps=3, cfg=1,
                    sampler_name="uni_pc", scheduler="simple", denoise=1)[0]
        lat = b.add("TrimVideoLatent", trim_amount=v[3], samples=lat)[0]
        out = b.add("VAEDecode", samples=lat, vae=w.vae)[0]
    save_video(b, out, fps, audio)
