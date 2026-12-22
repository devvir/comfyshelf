from .._parts import helper_model, story_parts, write, your_words
from .._svi import MODELS, choose_parts, long_video  # noqa: F401 - MODELS: where its files come from

PARTS = 6

SPEC = {
    "title": "Long story from your words (Wan 2.2 + SVI, 4 steps)",
    "purpose": "Tell a story of any length in your own language, with the same person and clothes from start to end.",
    "description": "Write the whole story once, in any language. The prompt helper splits it into parts of about five "
                   "seconds, with about the same amount of action in each, and writes a Wan 2.2 prompt for every part. "
                   "Every part continues the motion of the part before and keeps to the first picture, so faces and clothes "
                   "stay the same even when they leave the frame between parts. Stable Video Infinity 2.0 Pro LoRAs on both "
                   "Wan 2.2 models are made for this. Choose the number of parts in New task: six parts make about half a "
                   "minute, twelve about a minute. The split and every prompt show on the canvas.",
    "tags": ["Video", "Image to Video", "Long video", "Prompt helper", "Wan 2.2"],
    "choose_parts": choose_parts(PARTS),
    "vram": 24,
}


def build(b, parts: int = PARTS):
    words = your_words(b, "Una mujer sentada junto a la ventana deja el libro y sonríe. Se levanta, abre la ventana y mira la calle "
                          "mientras la cortina se mueve con el viento. Después vuelve, se sienta en el sofá y toma un café.")
    llm = helper_model(b)
    split = story_parts(b, llm, words, parts)
    long_video(b, [write(b, llm, p, "video", f"Part {k} prompt") for k, p in enumerate(split, 1)])
