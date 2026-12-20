from .._parts import load_image, save_video, video_size
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Talking picture from a voice (InfiniteTalk)",
    "purpose": "A person in a picture who says what is in a recording.",
    "description": "InfiniteTalk on Wan 2.1 makes the person in the picture speak the recording you give, with lips, face, "
                   "head and hands that follow the voice. The video is made in 3 parts of 81 frames, each going on from the "
                   "one before, about 9 seconds at 25 frames a second, with the voice. The video takes the picture's shape at "
                   "about 832×480. Describe the camera and the mood.",
    "tags": ["Video", "Image to Video", "Audio", "Wan 2.1"],
    "vram": 24,
}

PROMPT = "The camera slowly zooms in. A woman is talking warmly to the camera."
PARTS = 3


def build(b):
    w = Base(b, PROMPT, vae="Wan2_1_VAE_bf16.safetensors")
    unet = b.add("UNETLoader", title="Wan 2.1 image-to-video model", unet_name="Wan2_1-I2V-14B-480p_fp8_e4m3fn_scaled_KJ.safetensors", weight_dtype="default")[0]
    model = b.add("LoraLoaderModelOnly", title="Fast LoRA", lora_name="lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", strength_model=1, model=unet)[0]
    patch = b.add("ModelPatchLoader", title="InfiniteTalk", name="wan2.1_infiniteTalk_multi_fp16.safetensors")[0]
    neg = b.add("ConditioningZeroOut", conditioning=w.pos)[0]
    with b.stage("Picture and voice"):
        img, _ = load_image(b, "Picture")
        img, width, height = video_size(b, img)
        audio = b.add("LoadAudio", title="Voice", audio="example.mp3")[0]
        enc = b.add("AudioEncoderLoader", title="Voice encoder", audio_encoder_name="wav2vec2-chinese-base_fp16.safetensors")[0]
        heard = b.add("AudioEncoderEncode", audio_encoder=enc, audio=audio)[0]
    video, before = None, None
    for k in range(1, PARTS + 1):
        with b.stage(f"Part {k}"):
            extra = {"previous_frames": before} if before is not None else {}
            v = b.add("WanInfiniteTalkToVideo", title=f"Part {k}: size and length", mode="single_speaker", width=width, height=height, length=81,
                      motion_frame_count=9, audio_scale=1, model=model, model_patch=patch, positive=w.pos, negative=neg, vae=w.vae,
                      audio_encoder_output_1=heard, start_image=img, **extra)
            lat = b.add("SamplerCustomAdvanced", title=f"Part {k}", noise=b.add("RandomNoise", noise_seed=0)[0],
                        guider=b.add("CFGGuider", cfg=1, model=v[0], positive=v[1], negative=v[2])[0], sampler=b.add("KSamplerSelect", sampler_name="euler")[0],
                        sigmas=b.add("BasicScheduler", scheduler="normal", steps=6, denoise=1, model=v[0])[0], latent_image=v[3])[0]
            before = b.add("VAEDecode", samples=lat, vae=w.vae)[0]
            video = before if video is None else b.add("BatchImagesNode", title=f"Parts 1 to {k}", **{"images.image0": video, "images.image1": before})[0]
    save_video(b, video, 25, audio)
