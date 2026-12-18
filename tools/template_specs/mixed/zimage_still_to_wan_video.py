from .._parts import Wan, generate, keep, save_video, smoother, zimage

SPEC = {
    "title": "Z-Image still, animated with Wan 2.2",
    "purpose": "A video whose first frame you control as well as a picture.",
    "description": "Text-to-video models place things less exactly than image models. Here Z-Image Turbo makes the first "
                   "frame from a detailed prompt, Wan 2.2 animates it from a second, short prompt about the motion, and "
                   "frame interpolation doubles the frames for smooth 32 frames a second. Each model gets the prompt it "
                   "reads best.",
    "tags": ["Video", "Text to Video", "Image to Video", "Z-Image", "Wan 2.2"],
    "vram": 24,
}


def build(b):
    z = zimage(b, "A woman in a yellow raincoat stands on a wet city street at night, neon signs reflected in the puddles, "
                  "rain falling. Cinematic photograph, wide shot.", named="Picture ")
    w = Wan(b, "i2v", "She opens a transparent umbrella and looks up at the rain; raindrops fall, neon lights flicker. The camera slowly pushes in.")
    with b.stage("First frame (Z-Image)"):
        still = generate(b, z, 1248, 720, latent="EmptySD3LatentImage")
        still = keep(b, b.add("ImageScale", image=still, upscale_method="lanczos", width=832, height=480, crop="center")[0], "First frame")
    with b.stage("Animate (Wan 2.2)"):
        v = b.add("WanImageToVideo", title="Size and length", positive=w.pos, negative=w.neg, vae=w.vae, start_image=still,
                  width=832, height=480, length=81, batch_size=1)
        frames = w.sample(b, v[0], v[1], v[2])
    save_video(b, smoother(b, frames), 32)
