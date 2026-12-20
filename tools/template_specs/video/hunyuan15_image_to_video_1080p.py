from .._hunyuan import MODELS, Hunyuan  # noqa: F401 - MODELS: their download links
from .._parts import load_image, save_video, video_size

SPEC = {
    "title": "Image to video at 1080p (HunyuanVideo 1.5)",
    "purpose": "Bring a still picture to life, at 1080p.",
    "description": "The picture is the first frame, and HunyuanVideo 1.5 makes 121 frames, 5 seconds at 24 frames a second, in 20 "
                   "steps. The video takes the picture's shape at about 1280×720. The video is then enlarged to 1080p and redrawn by HunyuanVideo's super-resolution model, which adds real detail. Describe what moves and how the camera "
                   "moves, not what the picture already shows.",
    "tags": ["Video", "Image to Video", "HunyuanVideo 1.5"],
    "vram": 32,
}

PROMPT = 'The animal moves forward through the forest, looking around alertly. Sunlight flickers through the trees. The camera tracks beside it.'


def build(b):
    m = Hunyuan(b, "i2v", PROMPT)
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img, megapixels=0.88)
    video = m.image_to_video(b, img, width, height)
    video = m.to_1080p(b, video, width, height)
    save_video(b, m.decode(b, video), 24)
