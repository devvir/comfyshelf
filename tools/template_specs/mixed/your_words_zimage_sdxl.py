from .._parts import detail, generate, helper_model, keep, model_upscale, redraw, save, sdxl, write, your_words, zimage

SPEC = {
    "title": "Your words: Z-Image composition, SDXL finish",
    "purpose": "One description in any language drives both models, each with the prompt it reads best.",
    "description": "Z-Image follows long sentences; SDXL reads short tag lists. Here you describe the picture once, in any "
                   "language, and the prompt helper writes both: plain sentences for Z-Image and tags for SDXL. Z-Image "
                   "composes the picture, an SDXL checkpoint restyles it at a low denoise, SDXL repairs faces and hands, "
                   "and a hires pass and a 2× upscale finish it. Both written prompts show on the canvas.",
    "tags": ["Image", "Text to Image", "Image to Image", "Prompt helper", "Upscale", "Face", "Hands", "Z-Image", "SDXL"],
    "vram": 22,
}


def build(b):
    words = your_words(b, "dos amigos riendo en la mesa de un café junto a la ventana; ella sostiene una taza blanca con las dos manos, "
                          "luz de la mañana, foto realista")
    llm = helper_model(b)
    zp = write(b, llm, words, "natural", "Z-Image prompt")
    xp = write(b, llm, words, "tags", "SDXL prompt")
    z = zimage(b, zp, named="Z-Image ")
    x = sdxl(b, xp, named="SDXL ")
    with b.stage("Compose (Z-Image)"):
        img = keep(b, generate(b, z, 1024, 1024, latent="EmptySD3LatentImage"), "Z-Image composition")
    with b.stage("Restyle (SDXL)"):
        img = keep(b, redraw(b, x, img, 0.3), "Before faces")
    with b.stage("Fix faces"):
        img = keep(b, detail(b, x, img, "face", 0.4), "Before hands")
    with b.stage("Fix hands"):
        img = keep(b, detail(b, x, img, "hand", 0.45), "Before hires pass")
    with b.stage("Hires pass"):
        img = redraw(b, x, model_upscale(b, img, 1.5), 0.25, tiled=True, steps=20)
    with b.stage("Upscale"):
        img = model_upscale(b, img, 2)
    save(b, img)
