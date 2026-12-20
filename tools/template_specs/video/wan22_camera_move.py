from .._parts import decode_video, load_image, save_video, video_size
from .._wan_more import MODELS, Base, experts, two_experts  # noqa: F401 - MODELS: their download links

SPEC = {
    "title": "Image to video with a camera move (Wan 2.2 Fun Camera)",
    "purpose": "Bring a picture to life with the camera move you choose.",
    "description": "The picture is the first frame, and the camera moves as you choose in camera move: pan up, down, left or "
                   "right, zoom in or out, or turn. Camera speed sets how far it goes. Wan 2.2 Fun Camera makes 81 frames, 5 seconds at 16 "
                   "frames a second, in 20 steps. The video takes the picture's shape at about 832×480. Describe what moves in "
                   "the scene; the camera move comes from the setting.",
    "tags": ["Video", "Image to Video", "Wan 2.2"],
    "vram": 24,
}

PROMPT = "Two rovers race past, leaving clear tracks. The tower's antenna flashes, and a ship speeds toward the giant planet."


def build(b):
    w = Base(b, PROMPT)
    pair = experts(b, "camera")
    with b.stage("Picture"):
        img, _ = load_image(b, "First frame")
        img, width, height = video_size(b, img)
    with b.stage("Camera"):
        cam = b.add("WanCameraEmbedding", title="Camera", camera_pose="Zoom In", width=width, height=height, length=81, speed=1, fx=0.5, fy=0.5, cx=0.5, cy=0.5)
    with b.stage("Generate"):
        v = b.add("WanCameraImageToVideo", title="Size and length", width=cam[1], height=cam[2], length=cam[3], batch_size=1, positive=w.pos,
                  negative=w.neg, vae=w.vae, start_image=img, camera_conditions=cam[0])
        frames = decode_video(b, two_experts(b, pair, v[0], v[1], v[2]), w.vae)
    save_video(b, frames, 16)
