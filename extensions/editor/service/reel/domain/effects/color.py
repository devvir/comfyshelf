from . import EffectKind, Param

KIND = EffectKind(
    name="color",
    label="Colour",
    tip="Brightness, contrast, saturation, gamma and hue of the picture.",
    applies_to="video",
    params=(
        Param("brightness", "number", "Brightness", "Adds light to every pixel. 0 leaves the picture as it is.", 0.0, -1.0, 1.0, 0.01),
        Param("contrast", "number", "Contrast", "Spreads darks and lights apart. 1 leaves the picture as it is.", 1.0, 0.0, 3.0, 0.01),
        Param("saturation", "number", "Saturation", "How strong the colours are. 0 is black and white, 1 is unchanged.", 1.0, 0.0, 3.0, 0.01),
        Param("gamma", "number", "Gamma", "Lifts or deepens the mid tones without moving black or white. 1 is unchanged.", 1.0, 0.1, 4.0, 0.01),
        Param("hue", "number", "Hue", "Turns every colour around the colour wheel, in degrees.", 0.0, -180.0, 180.0, 1.0),
    ),
)
