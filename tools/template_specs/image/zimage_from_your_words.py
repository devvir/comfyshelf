from .._parts import generate, helper_model, keep, model_upscale, redraw, save, write, your_words, zimage

SPEC = {
    "title": "Z-Image from your words, in any language",
    "purpose": "Say what you want in your own language; the prompt is written for you.",
    "description": "Write what you want in any language, as plainly as you like. The prompt helper, a small language "
                   "model, writes the detailed English prompt Z-Image follows best, and the canvas shows it. Your "
                   "corrections from New task's prompt helper guide it. Z-Image then generates, a hires pass adds detail, "
                   "and a last 2× upscale gives the final image. The helper uses the same model file as Z-Image's text "
                   "encoder.",
    "tags": ["Image", "Text to Image", "Prompt helper", "Upscale", "Z-Image"],
    "vram": 18,
}


def build(b):
    words = your_words(b, "un faro en un acantilado al atardecer, con olas rompiendo y nubes naranjas")
    llm = helper_model(b)
    prompt = write(b, llm, words, "natural", "Z-Image prompt")
    f = zimage(b, prompt)
    with b.stage("Generate"):
        img = keep(b, generate(b, f, 1024, 1024, latent="EmptySD3LatentImage"), "Before hires pass")
    with b.stage("Hires pass"):
        img = redraw(b, f, model_upscale(b, img, 1.5), 0.3)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
