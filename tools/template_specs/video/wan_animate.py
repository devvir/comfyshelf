from .._parts import load_image, load_video, save_video, video_size
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "A picture that moves like a video (Wan Animate 2)",
    "purpose": "The person in a picture doing what someone does in a video.",
    "description": "Give a picture of a character (Character picture) and a video of someone moving: dancing, walking, talking. Wan Animate 2 makes "
                   "the character move like the person in the video, with their pose and expressions, in 10 steps. Describe the "
                   "character in Character and the motion in Motion. Up to 81 frames of the video are used, at its frame rate, "
                   "with its sound. The video's shape is kept at about 0.4 megapixels.",
    "tags": ["Video", "Image to Video", "Video to Video", "Wan 2.1"],
    "vram": 24,
}

CHARACTER = ("A realistic collectible action figure of a male street dancer: black hoodie, dark cargo pants, white sneakers, "
             "standing in a relaxed, confident pose, full body.")
MOTION = "A man doing an energetic street dance with popping body waves and fast spins, rain falling around him."


def build(b):
    w = Base(b, CHARACTER, vae="Wan2_1_VAE_bf16.safetensors", title="Character")
    unet = b.add("UNETLoader", title="Wan Animate 2 model", unet_name="wan_animate_2_distill_int8_convrot.safetensors", weight_dtype="default")[0]
    cached = b.add("WanAnimate2Cache", model=unet, device="cpu", dtype="int8")[0]
    model = b.add("ModelSamplingSD3", model=cached, shift=5)[0]
    with b.stage("Prompt"):
        motion = b.text(w.clip, MOTION, "Motion")
    with b.stage("Character and motion"):
        img, _ = load_image(b, "Character picture")
        frames, audio, fps = load_video(b, "Motion video", seconds=12.0)  # 81 frames at most
    with b.stage("Size"):
        frames, width, height = video_size(b, frames, megapixels=0.4)
        n = b.add("GetImageSize", title="Frames in the video", image=frames)[2]
        length = b.add("ComfyMathExpression", title="Length", expression="min(81, a - (a - 1) % 4)", **{"values.a": n})[1]
        img = b.add("ImageScale", title="Character, at the video's size", image=img, upscale_method="lanczos", width=width, height=height, crop="center")[0]
        first = b.add("ImageFromBatch", title="The video's first frame", image=frames, batch_index=0, length=1)[0]
    with b.stage("Generate"):
        v = b.add("WanAnimate2ToVideo", title="Size and length", width=width, height=height, length=length, batch_size=1, video_frame_offset=0,
                  pose_strength=1, pose_start_percent=0, pose_end_percent=1, reference_image_strength=1, positive=w.pos, negative=w.neg,
                  vae=w.vae, reference_image=img, pose_video=frames, clip_vision_output=w.vision(b, img, "none"), positive_pose=motion,
                  clip_vision_output_pose=w.vision(b, first, "none"))
        out = b.add("SamplerCustom", title="Video", add_noise=True, noise_seed=0, cfg=1, model=model, positive=v[0], negative=v[1],
                    sampler=b.add("KSamplerSelect", sampler_name="lcm")[0],
                    sigmas=b.add("BasicScheduler", title="Steps", scheduler="simple", steps=10, denoise=1, model=cached)[0], latent_image=v[2])[0]
        out = b.add("TrimVideoLatent", trim_amount=v[3], samples=out)[0]
        out = b.add("VAEDecode", samples=out, vae=w.vae)[0]
    save_video(b, out, fps, audio)
