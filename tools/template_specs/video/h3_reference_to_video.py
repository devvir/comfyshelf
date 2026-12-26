from .._h3 import FPS, H3, MODELS  # noqa: F401 - MODELS: their download links
from .._parts import cut_out, load_image, save_video

SPEC = {
    "title": 'Characters from pictures to video (MiniMax H3)',
    "purpose": 'A new scene with the people or things in your pictures.',
    "description": "Give up to nine pictures of the characters, objects or places, and describe a new scene with them. Call each one by its picture's tag in the prompt: the man in <Picture 1>, the cafe in <Picture 2>. MiniMax H3's reference model keeps how they look and makes the video and its sound. The video is 864×480 at 24 frames a second, in 20 steps. Seconds sets the length.",
    "tags": ["Video", 'Image to Video', "MiniMax H3"],
    "vram": 32,
    "applies_to": "images", "menu": "Characters in a new scene (MiniMax H3)",  # Convert to video, with several pictures picked
    "together": {"min": 2, "max": 9, "tag": "<Picture {n}>"},  # one video from all of them (built again with as many)
    "cuts_out": True,  # it can take who is in a picture without what is behind them (alone)
    "scenes": True,  # it makes the scenes of a film too, each from the pictures it names (app/films.py)
    "own_model": True,  # the reference model is no version of the family's others: your default does not take its place
    "tips": {
        "Prompt": "The new scene. Call each picture by its number, such as the man in picture 1, then say what they do and what is heard.",
        "MiniMax H3 reference model": "The model that keeps how the people and things in the pictures look.",
        "Width": "The video's width in pixels.",
        "Height": "The video's height in pixels.",
        "Seconds": "The length of the video. H3 was made for 5 to 15 seconds, and a longer video takes longer to make.",
    },
}


def build(b, pictures=2, turbo=False, alone=()):
    """alone: the pictures (0, 1...) whose people are cut out of them first. turbo: with LightX2V's LoRA, in 8 steps (h3_reference_to_video_turbo.py)."""
    m = H3(b, "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "MiniMax H3 reference model")
    model, steps = m.model, {}
    if turbo:
        model = b.add("LoraLoaderModelOnly", title="MiniMax H3 Turbo LoRA", lora_name="minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors",
                      strength_model=1, model=model)[0]
        model = b.add("MiniMaxH3SigmaShift", title="Turbo shift", shift_video=6, shift_audio=3, model=model)[0]
        steps = {"steps": 8, "sampler": "euler"}
    prompt = m.prompt(b, 'The man in <Picture 1> and the woman in <Picture 2> sit across a small table in a cafe. He slides a gift box toward her; she opens it and laughs. The camera moves from a wide shot to a close-up of her face. Audio: soft jazz, cups clinking.')
    with b.stage("Pictures"):
        given = [load_image(b, f"Picture {i}")[0] for i in range(1, pictures + 1)]
        if alone:
            cutter = b.add("LoadBackgroundRemovalModel", title="Background removal model", bg_removal_name="birefnet.safetensors")[0]
            given = [cut_out(b, p, cutter, f"Picture {i + 1}") if i in alone else p for i, p in enumerate(given)]
    with b.stage("Size and length"):
        _, width, height = m.size(b)
        frames = m.length(b)
    cond, lat = m.references(b, prompt, width, height, frames, given)
    frames, sound = m.sample(b, cond, lat, model=model, **steps)
    save_video(b, frames, FPS, sound)
