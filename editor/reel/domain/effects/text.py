"""Text over the clip's picture: a title or a caption, with an optional outline, background and fade."""
from . import EffectKind, Param, Value


def _join(a: dict[str, Value], b: dict[str, Value]) -> dict[str, Value] | None:
    """Two parts join when they differ only in the fades at the outer ends; a fade where they meet would be lost."""
    inner = lambda p: {**p, "fade_in": 0.0, "fade_out": 0.0}
    if a["fade_out"] or b["fade_in"] or inner(a) != inner(b):
        return None
    return {**a, "fade_out": b["fade_out"]}


KIND = EffectKind(
    name="text",
    label="Text",
    tip="Writes a title or a caption over the picture.",
    applies_to="video",
    params=(
        Param("text", "text", "Text", "What is written. Press Enter for a new line.", "Title"),
        Param("font", "choice", "Font", "The family of letters.", "Sans", choices=("Sans", "Serif", "Mono")),
        Param("bold", "bool", "Bold", "Thicker letters, easier to read over a busy picture.", True),
        Param("size", "number", "Size", "The letters' height, in percent of the frame's height.", 8.0, 1.0, 40.0, 0.5),
        Param("color", "color", "Colour", "The letters' colour.", "#ffffff"),
        Param("outline", "number", "Outline", "A line around each letter, in percent of the letters' size. 0 for none.", 4.0, 0.0, 20.0, 0.5),
        Param("outline_color", "color", "Outline colour", "The colour of the line around the letters.", "#000000"),
        Param("place", "choice", "Place", "Where the text sits in the frame, from top to bottom.", "Bottom", choices=("Top", "Middle", "Bottom")),
        Param("align", "choice", "Align", "Where the text sits in the frame, from left to right.", "Centre", choices=("Left", "Centre", "Right")),
        Param("box", "bool", "Background", "A box behind the text, so it reads over any picture.", False),
        Param("box_color", "color", "Background colour", "The colour of the box behind the text.", "#000000", when="box"),
        Param("box_opacity", "number", "Background opacity", "Percent. Lower lets the picture show through the box.", 60.0, 0.0, 100.0, 1.0, when="box"),
        Param("fade_in", "number", "Fade in", "Seconds for the text to appear at the clip's start. 0 shows it at once.", 0.0, 0.0, 10.0, 0.1),
        Param("fade_out", "number", "Fade out", "Seconds for the text to disappear at the clip's end. 0 keeps it to the last frame.", 0.0, 0.0, 10.0, 0.1),
    ),
    split=lambda p, at: ({**p, "fade_out": 0.0}, {**p, "fade_in": 0.0}),  # the fade in stays at the start, the fade out at the end
    join=lambda a, b, at: _join(a, b),
)
