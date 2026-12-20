from .._parts import load_image, save_video, video_size
from .._wan_more import MODELS, Base  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Image to video along motion paths (WanMove)",
    "purpose": "Bring a picture to life, moving things along the paths you set.",
    "description": "The picture is the first frame, and WanMove moves what lies under each path along it: a skier down a slope, "
                   "a hand to a cup. Each path runs from its start through its middle to its end, in fractions of the picture "
                   "(0 is the left or top edge, 1 the right or bottom). Tracks and spread set how wide an area moves. 81 frames, "
                   "5 seconds at 16 frames a second, in 20 steps.",
    "tags": ["Video", "Image to Video", "Wan 2.1"],
    "vram": 24,
}

PROMPT = "A man is skiing down the slope, snow spraying behind him."
PATHS = [  # start, middle, end (x, y), tracks, spread
    ((0.6, 0.27), (0.46, 0.44), (0.22, 0.45), 5, 0.007),
    ((0.48, 0.97), (0.88, 0.72), (0.96, 0.16), 7, 0.017),
]


def build(b):
    w = Base(b, PROMPT)
    unet = b.add("UNETLoader", title="WanMove model", unet_name="Wan21-WanMove_fp8_scaled_e4m3fn_KJ.safetensors", weight_dtype="default")[0]
    model = b.add("ModelSamplingSD3", model=unet, shift=8)[0]
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img)
    with b.stage("Motion paths"):
        tracks = None
        for i, (s, m, e, n, spread) in enumerate(PATHS, 1):
            t = b.add("GenerateTracks", title=f"Path {i}", width=width, height=height, start_x=s[0], start_y=s[1], mid_x=m[0], mid_y=m[1],
                      end_x=e[0], end_y=e[1], num_frames=81, num_tracks=n, track_spread=spread, bezier=True, interpolation="linear")[0]
            tracks = t if tracks is None else b.add("WanMoveConcatTrack", tracks_1=tracks, tracks_2=t)[0]
    with b.stage("Generate"):
        v = b.add("WanMoveTrackToVideo", title="Size and length", strength=1, width=width, height=height, length=81, batch_size=1, positive=w.pos,
                  negative=w.neg, vae=w.vae, start_image=img, tracks=tracks, clip_vision_output=w.vision(b, img))
        lat = b.add("KSampler", title="Video", model=model, positive=v[0], negative=v[1], latent_image=v[2], seed=0, steps=20, cfg=6,
                    sampler_name="er_sde", scheduler="simple", denoise=1)[0]
        frames = b.add("VAEDecode", samples=lat, vae=w.vae)[0]
    save_video(b, frames, 16)
