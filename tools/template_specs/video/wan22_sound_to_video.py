from .._parts import load_image, save_video, video_size
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Picture to video from a voice or a song (Wan 2.2 S2V)",
    "purpose": "A person in a picture who talks or sings along with a sound.",
    "description": "Wan 2.2 S2V makes the person in the picture speak or sing along with the sound you give: lips, face and "
                   "body follow it. Describe what they do. The video is made in 3 parts of 77 frames, each part going on from "
                   "the one before, about 14 seconds at 16 frames a second, with your sound. The video takes the picture's "
                   "shape at about 640×640. A 4-step LoRA keeps it fast.",
    "tags": ["Video", "Image to Video", "Audio", "Wan 2.2"],
    "vram": 24,
}

PROMPT = "The man is playing the guitar. He looks down at his hands and sings gently."
PARTS, LENGTH = 3, 77


def build(b):
    w = Base(b, PROMPT)
    unet = b.add("UNETLoader", title="Wan 2.2 S2V model", unet_name="wan2.2_s2v_14B_fp8_scaled.safetensors", weight_dtype="default")[0]
    fast = b.add("LoraLoaderModelOnly", title="4-step LoRA", lora_name="wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", strength_model=1, model=unet)[0]
    model = b.add("ModelSamplingSD3", model=fast, shift=8)[0]
    with b.stage("Picture and sound"):
        img, _ = load_image(b, "Picture")
        img, width, height = video_size(b, img, megapixels=0.39)
        audio = b.add("LoadAudio", title="Voice or song", audio="example.mp3")[0]
        enc = b.add("AudioEncoderLoader", title="Sound encoder", audio_encoder_name="wav2vec2_large_english_fp16.safetensors")[0]
        heard = b.add("AudioEncoderEncode", audio_encoder=enc, audio=audio)[0]
    ks = dict(seed=0, steps=4, cfg=1, sampler_name="uni_pc", scheduler="simple", denoise=1, model=model)
    with b.stage("Part 1"):
        v = b.add("WanSoundImageToVideo", title="Size and length", width=width, height=height, length=LENGTH, batch_size=1, positive=w.pos,
                  negative=w.neg, vae=w.vae, audio_encoder_output=heard, ref_image=img)
        video = b.add("KSampler", title="Part 1", positive=v[0], negative=v[1], latent_image=v[2], **ks)[0]
    for k in range(2, PARTS + 1):
        with b.stage(f"Part {k}"):
            v = b.add("WanSoundImageToVideoExtend", title=f"Part {k}: length", length=LENGTH, positive=w.pos, negative=w.neg, vae=w.vae,
                      video_latent=video, audio_encoder_output=heard, ref_image=img)
            part = b.add("KSampler", title=f"Part {k}", positive=v[0], negative=v[1], latent_image=v[2], **ks)[0]
            video = b.add("LatentConcat", title=f"Parts 1 to {k}", dim="t", samples1=video, samples2=part)[0]
    with b.stage("Save"):
        first = b.add("LatentCut", title="First frame", dim="t", index=0, amount=1, samples=video)[0]
        video = b.add("LatentConcat", dim="t", samples1=first, samples2=video)[0]
        frames = b.add("VAEDecode", samples=video, vae=w.vae)[0]
        frames = b.add("ImageFromBatch", title="Without the frames before the sound starts", image=frames, batch_index=3, length=4096)[0]
    save_video(b, frames, 16, audio)
