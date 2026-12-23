from .._parts import decode_video, load_image, load_video, save_video, video_size
from .._wan_more import MODELS, Base, experts, frames_up_to, two_experts  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Restyle a video by its outlines (Wan 2.2 Fun Control)",
    "purpose": "The motion of a video, drawn again with a new look.",
    "description": "The outlines of every frame of your video (Canny edges) guide Wan 2.2 Fun Control, so people and things move "
                   "as in your video. The picture gives the new look: the first frame restyled, by an image edit or by hand, "
                   "works best. Describe the new look in the prompt too. Up to 81 frames are used, at the video's frame rate, "
                   "in 20 steps; the video's sound is kept. Low and high threshold set how many outlines are found.",
    "tags": ["Video", "Video to Video", "Wan 2.2"],
    "vram": 24,
}

PROMPT = "A girl with white curly hair in a sunny summer park, bright warm light, dreamy pastel colours, soft clouds."


def build(b):
    w = Base(b, PROMPT)
    pair = experts(b, "control")
    with b.stage("Video and look"):
        frames, audio, fps = load_video(b, seconds=12.0)  # 81 frames at most
        look, _ = load_image(b, "New look")
    with b.stage("Outlines"):
        frames, width, height = video_size(b, frames)
        length = frames_up_to(b, frames)
        edges = b.add("Canny", title="Outlines", image=frames, low_threshold=0.2, high_threshold=0.5)[0]
        look = b.add("ImageScale", title="New look, at the video's size", image=look, upscale_method="lanczos", width=width, height=height, crop="center")[0]
    with b.stage("Generate"):
        v = b.add("Wan22FunControlToVideo", title="Size and length", width=width, height=height, length=length, batch_size=1, positive=w.pos,
                  negative=w.neg, vae=w.vae, ref_image=look, control_video=edges)
        out = decode_video(b, two_experts(b, pair, v[0], v[1], v[2]), w.vae)
    save_video(b, out, fps, audio)
